from __future__ import annotations

import hashlib
import hmac
import json
from datetime import timedelta
from typing import Any
import httpx
from fastapi import HTTPException
from jose import JWTError, jwt

from app.core.config import settings
from app.core.time import utcnow


def create_oauth_state(user_id: str) -> str:
    return jwt.encode({"sub": user_id, "purpose": "whatsapp-oauth", "exp": utcnow() + timedelta(minutes=10)}, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def parse_oauth_state(state: str) -> str:
    try:
        payload = jwt.decode(state, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        if payload.get("purpose") != "whatsapp-oauth" or not isinstance(payload.get("sub"), str) or not payload["sub"]:
            raise ValueError("Invalid state")
        return payload["sub"]
    except (JWTError, ValueError, KeyError) as exc:
        raise HTTPException(400, "Invalid or expired WhatsApp authorization state. Try connecting again.") from exc


def verify_webhook(mode: str | None, token: str | None, challenge: str | None) -> str | None:
    """Meta Cloud API webhook verification (GET). Returns challenge when valid."""
    if mode == "subscribe" and token and settings.whatsapp_verify_token and hmac.compare_digest(token, settings.whatsapp_verify_token):
        return challenge
    return None


def verify_signature(payload: bytes, signature_header: str | None) -> bool:
    """Verify X-Hub-Signature-256 using Meta app secret."""
    if not settings.whatsapp_app_secret:
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(settings.whatsapp_app_secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


async def send_text_message(phone_number_id: str, to: str, text: str, access_token: str | None = None) -> dict[str, Any]:
    token = access_token or settings.whatsapp_access_token
    if not token:
        raise RuntimeError("WhatsApp access token is not configured")
    url = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{phone_number_id}/messages"
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text[:4096]}},
        )
        response.raise_for_status()
        return response.json()


async def download_media(media_id: str, access_token: str | None = None) -> tuple[bytes, str]:
    token = access_token or settings.whatsapp_access_token
    if not token:
        raise RuntimeError("WhatsApp access token is not configured")
    async with httpx.AsyncClient(timeout=30) as client:
        meta_res = await client.get(f"https://graph.facebook.com/{settings.whatsapp_api_version}/{media_id}", headers={"Authorization": f"Bearer {token}"})
        meta_res.raise_for_status()
        meta = meta_res.json()
        media_res = await client.get(meta["url"], headers={"Authorization": f"Bearer {token}"})
        media_res.raise_for_status()
        return media_res.content, meta.get("mime_type", "application/octet-stream")


async def exchange_oauth_code(code: str) -> dict[str, Any]:
    """Exchange Embedded Signup authorization code for a Meta user/system-user access token."""
    if not (settings.whatsapp_app_id and settings.whatsapp_app_secret):
        raise RuntimeError("Meta app credentials are not configured")
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.get(
            "https://graph.facebook.com/v21.0/oauth/access_token",
            params={
                "client_id": settings.whatsapp_app_id,
                "client_secret": settings.whatsapp_app_secret,
                "code": code,
            },
        )
        res.raise_for_status()
        return res.json()


async def fetch_business_assets(access_token: str) -> dict[str, Any]:
    """Retrieve WABA and phone numbers available to the connected Meta account."""
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.get(
            f"https://graph.facebook.com/{settings.whatsapp_api_version}/me/whatsapp_business_accounts",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        res.raise_for_status()
        data = res.json()
        waba = (data.get("data") or [{}])[0]
        waba_id = waba.get("id")
        phones: list[dict[str, Any]] = []
        if waba_id:
            phones_res = await client.get(
                f"https://graph.facebook.com/{settings.whatsapp_api_version}/{waba_id}/phone_numbers",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            phones_res.raise_for_status()
            phones = phones_res.json().get("data", [])
        return {"waba_id": waba_id, "waba_name": waba.get("name"), "phone_numbers": phones}


def embedded_signup_url(state: str) -> str:
    """Official Meta Embedded Signup / Business App coexistence onboarding URL."""
    from urllib.parse import urlencode
    params = {
        "app_id": settings.whatsapp_app_id,
        "config_id": settings.whatsapp_signup_config_id,
        "state": state,
        "response_type": "code",
        "redirect_uri": settings.whatsapp_redirect_uri,
    }
    return "https://www.facebook.com/v21.0/dialog/oauth?" + urlencode({k: v for k, v in params.items() if v})


def parse_webhook_messages(body: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract text/voice/image messages from Cloud API webhook payload."""
    out: list[dict[str, Any]] = []
    for entry in body.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                msg_type = msg.get("type")
                text = ""
                media_id = None
                if msg_type == "text":
                    text = msg.get("text", {}).get("body", "")
                elif msg_type == "voice":
                    media_id = msg.get("voice", {}).get("id")
                elif msg_type == "audio":
                    media_id = msg.get("audio", {}).get("id")
                elif msg_type == "image":
                    media_id = msg.get("image", {}).get("id")
                out.append({
                    "message_id": msg.get("id"),
                    "from": msg.get("from"),
                    "to": value.get("metadata", {}).get("phone_number_id"),
                    "type": msg_type,
                    "text": text,
                    "media_id": media_id,
                    "timestamp": msg.get("timestamp"),
                    "name": (value.get("contacts") or [{}])[0].get("profile", {}).get("name"),
                })
    return out
