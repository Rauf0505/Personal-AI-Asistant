from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timedelta
import pytest

from app.core.config import settings
from app.core.time import as_utc, utcnow
from app.integrations import whatsapp
from app.models.entities import ApprovalRequest, ToolConnection, User
from app.db.session import AsyncSessionLocal
from app.tools.registry import payload_hash


@pytest.mark.asyncio
async def test_voice_config_and_transcription_unconfigured(client, auth):
    res = await client.get("/api/voice/config")
    assert res.status_code == 200
    assert res.json() == {"transcription": "browser", "speech": "browser"}
    upload = await client.post("/api/voice/transcribe", headers=auth, files={"file": ("a.webm", b"fake-audio", "audio/webm")})
    assert upload.status_code == 503
    assert "not configured" in upload.json()["detail"]


@pytest.mark.asyncio
async def test_google_oauth_requires_configuration(client, auth):
    old = settings.google_client_id
    settings.google_client_id = ""
    res = await client.get("/api/integrations/google/google_calendar/start", headers=auth)
    assert res.status_code == 503
    settings.google_client_id = old


async def test_google_callback_verifies_state_and_account(client, auth, monkeypatch):
    from urllib.parse import parse_qs, urlparse
    monkeypatch.setattr(settings, "google_client_id", "test-client")
    async def exchange(code):
        assert code == "test-code"
        return {"access_token": "test-access", "refresh_token": "test-refresh", "expires_in": 3600}
    async def user_info(token):
        assert token == "test-access"
        return {"email": "owner@example.com", "name": "Owner"}
    monkeypatch.setattr("app.integrations.google.exchange_code", exchange)
    monkeypatch.setattr("app.integrations.google.user_info", user_info)
    start = await client.get("/api/integrations/google/gmail/start", headers=auth)
    state = parse_qs(urlparse(start.json()["authorization_url"]).query)["state"][0]
    assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {state}"})).status_code == 401
    bad = await client.get("/api/integrations/google/callback", params={"code": "test-code", "state": "tampered"})
    assert bad.status_code == 400
    callback = await client.get("/api/integrations/google/callback", params={"code": "test-code", "state": state}, follow_redirects=False)
    assert callback.status_code == 303
    assert callback.headers["location"].endswith("/integrations?connected=gmail")
    result = await client.get("/api/integrations", headers=auth)
    assert result.json()["connections"]["gmail"]["account_identifier"] == "owner@example.com"


@pytest.mark.asyncio
async def test_whatsapp_setup_and_signature_verification(client, auth, monkeypatch):
    old_app, old_secret, old_token = settings.whatsapp_app_id, settings.whatsapp_app_secret, settings.whatsapp_verify_token
    settings.whatsapp_app_id = ""
    settings.whatsapp_app_secret = ""
    setup = await client.get("/api/integrations/whatsapp/setup", headers=auth)
    assert setup.status_code == 200
    assert setup.json()["ready"] is False
    assert setup.json()["authorization_url"] is None
    status = await client.get("/api/integrations/whatsapp/status", headers=auth)
    assert status.json()["status"] == "disconnected"

    settings.whatsapp_app_id = "app-123"
    settings.whatsapp_app_secret = "secret-abc"
    settings.whatsapp_verify_token = "token-xyz"
    monkeypatch.setattr(settings, "whatsapp_signup_config_id", "")
    missing_config = await client.get("/api/integrations/whatsapp/setup", headers=auth)
    assert missing_config.json()["ready"] is False
    monkeypatch.setattr(settings, "whatsapp_signup_config_id", "config-123")
    setup2 = await client.get("/api/integrations/whatsapp/setup", headers=auth)
    assert setup2.json()["ready"] is True
    assert setup2.json()["authorization_url"].startswith("https://www.facebook.com/")
    assert "app_id=app-123" in setup2.json()["authorization_url"]
    assert "config_id=config-123" in setup2.json()["authorization_url"]

    payload = b'{"object":"whatsapp_business_account"}'
    good = whatsapp.verify_signature(payload, "sha256=" + hmac.new(b"secret-abc", payload, hashlib.sha256).hexdigest())
    assert good is True
    assert whatsapp.verify_signature(payload, "sha256=invalid") is False
    bad_post = await client.post("/api/whatsapp/webhook", content=payload, headers={"x-hub-signature-256": "sha256=invalid"})
    assert bad_post.status_code == 403
    settings.whatsapp_app_id, settings.whatsapp_app_secret, settings.whatsapp_verify_token = old_app, old_secret, old_token


async def test_whatsapp_callback_requires_signed_state(client, auth, monkeypatch):
    from urllib.parse import parse_qs, urlparse
    from jose import jwt
    from app.integrations import google

    monkeypatch.setattr(settings, "whatsapp_app_id", "test-app")
    monkeypatch.setattr(settings, "whatsapp_app_secret", "test-secret")
    monkeypatch.setattr(settings, "whatsapp_signup_config_id", "test-config")
    setup = await client.get("/api/integrations/whatsapp/setup", headers=auth)
    query = parse_qs(urlparse(setup.json()["authorization_url"]).query)
    state = query["state"][0]
    user_id = whatsapp.parse_oauth_state(state)
    assert query["redirect_uri"][0].endswith("/api/integrations/whatsapp/callback")
    assert (await client.get("/api/auth/me", headers={"Authorization": f"Bearer {state}"})).status_code == 401
    expired = jwt.encode({"sub": user_id, "purpose": "whatsapp-oauth", "exp": utcnow() - timedelta(seconds=1)}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    for invalid in (f"{user_id}:whatsapp", "tampered", expired, google.create_oauth_state(user_id, "gmail")):
        response = await client.get("/api/integrations/whatsapp/callback", params={"code": "test-code", "state": invalid})
        assert response.status_code == 400

    async def exchange(code):
        assert code == "test-code"
        return {"access_token": "test-access"}

    async def assets(token):
        assert token == "test-access"
        return {"waba_id": "test-business", "waba_name": "Test", "phone_numbers": [{"id": "test-phone"}]}

    monkeypatch.setattr(whatsapp, "exchange_oauth_code", exchange)
    monkeypatch.setattr(whatsapp, "fetch_business_assets", assets)
    response = await client.get("/api/integrations/whatsapp/callback", params={"code": "test-code", "state": state})
    assert response.status_code == 200
    assert response.json()["status"] == "connected"


@pytest.mark.asyncio
async def test_approval_expiry_and_tamper_detection(client, auth):
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        user = (await db.execute(select(User).where(User.email == "test@kanso.local"))).scalar_one()
        payload = {"to": "someone@example.com", "subject": "Hi", "body": "Hello"}
        expired = ApprovalRequest(
            user_id=user.id, action_type="send_email", summary="Send email",
            payload=json.dumps(payload, sort_keys=True), payload_hash=payload_hash("send_email", payload),
            risk_category="external", status="pending", expires_at=utcnow() - timedelta(minutes=1),
        )
        db.add(expired)
        await db.commit()
        expired_id = expired.id
    res = await client.post(f"/api/approvals/{expired_id}/approve", headers=auth)
    assert res.status_code == 410

    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        user = (await db.execute(select(User).where(User.email == "test@kanso.local"))).scalar_one()
        payload = {"to": "someone@example.com", "subject": "Hi", "body": "Hello"}
        tampered = ApprovalRequest(
            user_id=user.id, action_type="send_email", summary="Send email",
            payload=json.dumps(payload, sort_keys=True), payload_hash="0" * 64,
            risk_category="external", status="pending", expires_at=utcnow() + timedelta(hours=1),
        )
        db.add(tampered)
        await db.commit()
        tampered_id = tampered.id
    res2 = await client.post(f"/api/approvals/{tampered_id}/approve", headers=auth)
    assert res2.status_code == 409
    assert "altered" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_disconnect_and_notification_read_flow(client, auth):
    async with AsyncSessionLocal() as db:
        from sqlalchemy import select
        user = (await db.execute(select(User).where(User.email == "test@kanso.local"))).scalar_one()
        db.add(ToolConnection(user_id=user.id, provider="gmail", status="connected", account_identifier="me@example.com"))
        await db.commit()
    assert (await client.get("/api/integrations", headers=auth)).json()["connections"]["gmail"]["status"] == "connected"
    assert (await client.delete("/api/integrations/gmail", headers=auth)).json()["status"] == "disconnected"
    assert (await client.get("/api/integrations", headers=auth)).json()["connections"]["gmail"]["status"] == "disconnected"

    res = await client.post("/api/notifications/read-all", headers=auth)
    assert res.status_code == 200
    assert all(n["is_read"] for n in (await client.get("/api/notifications", headers=auth)).json())


@pytest.mark.asyncio
async def test_conversation_continuity_and_snooze(client, auth):
    first = await client.post("/api/chat", headers=auth, json={"content": "Remind me tomorrow at 9 AM to call the client", "channel": "web"})
    conv_id = first.json()["conversation_id"]
    second = await client.post(f"/api/conversations/{conv_id}/messages", headers=auth, json={"content": "Give me today's briefing", "channel": "web"})
    assert second.json()["conversation_id"] == conv_id
    convo = await client.get(f"/api/conversations/{conv_id}", headers=auth)
    assert len(convo.json()["messages"]) == 4
    reminders = (await client.get("/api/reminders", headers=auth)).json()
    snoozed = await client.post(f"/api/reminders/{reminders[0]['id']}/snooze", headers=auth, json={"minutes": 30})
    assert snoozed.status_code == 200
    assert as_utc(datetime.fromisoformat(snoozed.json()["due_at"])) > as_utc(datetime.fromisoformat(reminders[0]["due_at"]))
