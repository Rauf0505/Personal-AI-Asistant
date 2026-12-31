from __future__ import annotations

import json
import time
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.time import utcnow
from app.core.security import get_current_user, parse_json
from app.db.session import get_db
from app.integrations import whatsapp, google, whatsapp_web
from app.models.entities import ApprovalRequest, ToolConnection, User
from app.services.audit import audit

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("")
async def list_integrations(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ToolConnection).where(ToolConnection.user_id == user.id))).scalars().all()
    result = {}
    for row in rows:
        meta = parse_json(row.metadata_json, {})
        result[row.provider] = {
            "id": row.id, "provider": row.provider, "status": row.status,
            "account_identifier": row.account_identifier, "display_name": row.display_name,
            "metadata": {k: v for k, v in meta.items() if k not in ("access_token", "refresh_token")},
            "last_checked_at": row.last_checked_at, "last_error": row.last_error,
        }
    return {
        "connections": result,
        "config": {
            "google_configured": bool(settings.google_client_id and settings.google_client_secret),
            "whatsapp_configured": bool(settings.whatsapp_app_id and settings.whatsapp_app_secret and settings.whatsapp_verify_token),
        },
    }


@router.delete("/{provider}")
async def disconnect(provider: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    conn = await google.get_connection(db, user.id, provider)
    if conn:
        conn.status = "disconnected"
        conn.credentials = None
        conn.last_error = None
        await audit(db, f"integration.{provider}.disconnect", user.id, "tool_connection", conn.id)
        await db.commit()
    return {"provider": provider, "status": "disconnected"}


@router.get("/google/{provider}/start")
async def google_start(provider: str, user: User = Depends(get_current_user)):
    if provider not in ("google_calendar", "gmail"):
        raise HTTPException(400, "Unsupported provider")
    return {"authorization_url": google.oauth_url(google.create_oauth_state(user.id, provider))}


@router.get("/google/callback")
async def google_callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    user_id, provider = google.parse_oauth_state(state)
    if not (await db.get(User, user_id)):
        raise HTTPException(400, "Invalid state")
    tokens = await google.exchange_code(code)
    if not tokens.get("access_token"):
        raise HTTPException(502, "Google did not return an access token.")
    info = await google.user_info(tokens["access_token"])
    conn = await google.get_connection(db, user_id, provider)
    if not conn:
        conn = ToolConnection(user_id=user_id, provider=provider)
        db.add(conn)
    conn.status = "connected"
    conn.account_identifier = info.get("email")
    conn.display_name = info.get("name") or info.get("email")
    previous = parse_json(conn.credentials, {})
    conn.credentials = json.dumps({
        "access_token": tokens.get("access_token"),
        "refresh_token": tokens.get("refresh_token") or previous.get("refresh_token"),
        "expires_at": time.time() + tokens.get("expires_in", 3600),
    })
    conn.last_checked_at = utcnow()
    conn.last_error = None
    await audit(db, f"integration.{provider}.connect", user_id, "tool_connection", conn.id, details={"account": conn.account_identifier})
    await db.commit()
    return RedirectResponse(f"{settings.origins[0]}/integrations?connected={provider}", status_code=303)


@router.get("/google/{provider}/events")
async def google_events(provider: str, q: str | None = None, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if provider == "google_calendar":
        return await google.list_calendar_events(db, user.id)
    if provider == "gmail":
        return await google.search_gmail(db, user.id, q or "in:inbox", 20)
    raise HTTPException(400, "Unsupported provider")


# ---------- WhatsApp (Meta Cloud API / Embedded Signup) ----------
@router.get("/whatsapp/setup")
async def whatsapp_setup(user: User = Depends(get_current_user)):
    if not (settings.whatsapp_app_id and settings.whatsapp_app_secret and settings.whatsapp_signup_config_id):
        return {
            "supported": True,
            "method": "meta_cloud_api",
            "ready": False,
            "message": "Configure WHATSAPP_APP_ID, WHATSAPP_APP_SECRET and WHATSAPP_SIGNUP_CONFIG_ID to begin official Embedded Signup.",
            "requirements": [
                "Meta Business account and WhatsApp Business account (WABA)",
                "Meta app with WhatsApp product enabled",
                "Embedded Signup / Business App coexistence eligibility for QR onboarding",
                "Public HTTPS webhook endpoint for /api/whatsapp/webhook",
            ],
            "authorization_url": None,
        }
    return {
        "supported": True,
        "method": "meta_embedded_signup",
        "ready": True,
        "authorization_url": whatsapp.embedded_signup_url(whatsapp.create_oauth_state(user.id)),
        "webhook_url": "/api/whatsapp/webhook",
        "verify_token_configured": bool(settings.whatsapp_verify_token),
    }


@router.get("/whatsapp/callback")
async def whatsapp_callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    user_id = whatsapp.parse_oauth_state(state)
    if not (await db.get(User, user_id)):
        raise HTTPException(400, "Invalid state")
    token_data = await whatsapp.exchange_oauth_code(code)
    access_token = token_data.get("access_token")
    if not access_token:
        raise HTTPException(502, "Meta did not return an access token")
    assets = await whatsapp.fetch_business_assets(access_token)
    phones = assets.get("phone_numbers", [])
    conn = await google.get_connection(db, user_id, "whatsapp")
    if not conn:
        conn = ToolConnection(user_id=user_id, provider="whatsapp")
        db.add(conn)
    conn.status = "connected" if phones else "error"
    conn.account_identifier = assets.get("waba_id")
    conn.display_name = assets.get("waba_name")
    conn.credentials = json.dumps({"access_token": access_token})
    conn.metadata_json = json.dumps({
        "waba_id": assets.get("waba_id"),
        "phone_number_id": phones[0].get("id") if phones else None,
        "display_phone_number": phones[0].get("display_phone_number") if phones else None,
    })
    conn.last_checked_at = utcnow()
    conn.last_error = None if phones else "No phone numbers found on this WABA"
    await audit(db, "integration.whatsapp.connect", user_id, "tool_connection", conn.id, details={"waba": assets.get("waba_id")})
    await db.commit()
    return {"status": conn.status, "account": conn.display_name, "phone_number": (phones[0].get("display_phone_number") if phones else None), "error": conn.last_error}


whatsapp_router = APIRouter(prefix="/whatsapp", tags=["whatsapp"])


@router.get("/whatsapp/status")
async def whatsapp_status(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    conn = await google.get_connection(db, user.id, "whatsapp")
    if not conn:
        return {"status": "disconnected", "setup": await whatsapp_setup(user)}
    meta = parse_json(conn.metadata_json, {})
    return {
        "status": conn.status,
        "account_identifier": conn.account_identifier,
        "display_name": conn.display_name,
        "phone_number": meta.get("display_phone_number"),
        "phone_number_id": meta.get("phone_number_id"),
        "last_error": conn.last_error,
        "last_checked_at": conn.last_checked_at,
    }


# ---------- WhatsApp Web (Unofficial - QR Code Pairing) ----------
@router.post("/whatsapp-web/connect")
async def whatsapp_web_connect(user: User = Depends(get_current_user)):
    """Start WhatsApp Web connection and return QR code."""
    result = await whatsapp_web.start_whatsapp_web(user.id)
    return result


@router.get("/whatsapp-web/status")
async def whatsapp_web_status(user: User = Depends(get_current_user)):
    """Get WhatsApp Web connection status."""
    result = await whatsapp_web.get_whatsapp_web_status(user.id)
    return result


from pydantic import BaseModel

class WhatsAppSendIn(BaseModel):
    to: str
    body: str


@router.delete("/whatsapp-web/disconnect")
async def whatsapp_web_disconnect(user: User = Depends(get_current_user)):
    """Disconnect WhatsApp Web."""
    result = await whatsapp_web.disconnect_whatsapp_web(user.id)
    return result


@whatsapp_router.get("/webhook")
async def webhook_verify(
    mode: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    challenge: str | None = Query(default=None, alias="hub.challenge"),
):
    result = whatsapp.verify_webhook(mode, token, challenge)
    if result is None:
        raise HTTPException(403, "Webhook verification failed")
    return PlainTextResponse(result)


@whatsapp_router.post("/webhook")
async def webhook_receive(request: Request, db: AsyncSession = Depends(get_db)):
    payload_bytes = await request.body()
    signature = request.headers.get("x-hub-signature-256")
    if settings.whatsapp_app_secret and not whatsapp.verify_signature(payload_bytes, signature):
        raise HTTPException(403, "Invalid webhook signature")
    try:
        body = json.loads(payload_bytes)
    except ValueError:
        raise HTTPException(400, "Invalid JSON")
    from app.agents.orchestrator import process_message
    from app.models.entities import Message
    results = []
    for msg in whatsapp.parse_webhook_messages(body):
        text = msg["text"]
        if msg["media_id"]:
            try:
                data, mime = await whatsapp.download_media(msg["media_id"])
                if mime.startswith("audio/"):
                    from app.services.voice import transcribe_audio
                    text = await transcribe_audio(data, mime)
                else:
                    text = f"[Unsupported media: {mime}]"
            except Exception as exc:  # noqa: BLE001
                text = f"[Could not process media: {exc}]"
        if not text:
            continue
        external_id = f"wa:{msg['from']}"
        conn = (await db.execute(select(ToolConnection).where(ToolConnection.provider == "whatsapp", ToolConnection.account_identifier != None))).scalars().first()  # noqa: E711
        if not conn:
            continue
        outcome = await process_message(db, conn.user_id, text, channel="whatsapp", external_id=external_id)
        meta = parse_json(conn.metadata_json, {})
        if msg.get("from") and not meta.get("notification_to_number"):
            meta["notification_to_number"] = msg["from"]
            conn.metadata_json = json.dumps(meta)
            await db.commit()
        if meta.get("phone_number_id") and msg.get("from"):
            try:
                creds = parse_json(conn.credentials, {})
                await whatsapp.send_text_message(
                    meta["phone_number_id"], msg["from"], outcome["message"]["content"], creds.get("access_token")
                )
            except Exception as exc:  # noqa: BLE001
                await audit(db, "whatsapp.reply_failed", conn.user_id, "whatsapp", msg.get("message_id"), status="failed", error=str(exc))
        results.append({"message_id": msg.get("message_id"), "conversation_id": outcome["conversation_id"], "status": "processed"})
        await audit(db, "whatsapp.incoming", conn.user_id, "whatsapp", msg.get("message_id"), channel="whatsapp", details={"type": msg["type"]})
    return {"processed": len(results), "results": results}
