from __future__ import annotations

import json
from datetime import timedelta
from jose import JWTError, jwt
from urllib.parse import urlencode
from typing import Any
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.core.config import settings
from app.core.time import utcnow
from app.models.entities import ToolConnection

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


def create_oauth_state(user_id: str, provider: str) -> str:
    return jwt.encode({"sub": user_id, "provider": provider, "purpose": "google-oauth", "exp": utcnow() + timedelta(minutes=10)}, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def parse_oauth_state(state: str) -> tuple[str, str]:
    try:
        payload = jwt.decode(state, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        if payload.get("purpose") != "google-oauth" or payload.get("provider") not in ("gmail", "google_calendar") or not payload.get("sub"):
            raise ValueError("Invalid state")
        return payload["sub"], payload["provider"]
    except (JWTError, ValueError, KeyError) as exc:
        raise HTTPException(400, "Invalid or expired Google authorization state. Try connecting again.") from exc


async def user_info(access_token: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get("https://www.googleapis.com/oauth2/v3/userinfo", headers={"Authorization": f"Bearer {access_token}"})
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "Google account verification failed. Try connecting again.") from exc
    if not result.get("email"):
        raise HTTPException(502, "Google did not return an account email. Try connecting again.")
    return result


def oauth_url(state: str) -> str:
    if not settings.google_client_id:
        raise HTTPException(503, "Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.")
    return GOOGLE_AUTH_URL + "?" + urlencode({
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": settings.google_scopes,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    })


async def exchange_code(code: str) -> dict[str, Any]:
    if not (settings.google_client_id and settings.google_client_secret):
        raise HTTPException(503, "Google OAuth is not configured")
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.post(GOOGLE_TOKEN_URL, data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
        })
        if res.status_code >= 400:
            raise HTTPException(502, f"Google token exchange failed: {res.status_code}")
        return res.json()


async def refresh_token(refresh: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.post(GOOGLE_TOKEN_URL, data={
            "refresh_token": refresh,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "grant_type": "refresh_token",
        })
        res.raise_for_status()
        return res.json()


async def get_connection(db: AsyncSession, user_id: str, provider: str) -> ToolConnection | None:
    return (await db.execute(select(ToolConnection).where(ToolConnection.user_id == user_id, ToolConnection.provider == provider))).scalar_one_or_none()


async def valid_access_token(db: AsyncSession, user_id: str, provider: str) -> str | None:
    conn = await get_connection(db, user_id, provider)
    if not conn or conn.status != "connected" or not conn.credentials:
        return None
    creds = json.loads(conn.credentials)
    expires_at = creds.get("expires_at")
    if expires_at and expires_at <= utcnow().timestamp():
        if not creds.get("refresh_token"):
            conn.status = "error"
            conn.last_error = "Token expired; reconnect required"
            await db.commit()
            return None
        refreshed = await refresh_token(creds["refresh_token"])
        creds["access_token"] = refreshed["access_token"]
        creds["expires_at"] = utcnow().timestamp() + refreshed.get("expires_in", 3600)
        conn.credentials = json.dumps(creds)
        conn.last_checked_at = utcnow()
        await db.commit()
    return creds.get("access_token")


async def google_get(db: AsyncSession, user_id: str, provider: str, url: str, params: dict | None = None) -> dict:
    token = await valid_access_token(db, user_id, provider)
    if not token:
        raise HTTPException(409, f"{provider} is not connected")
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.get(url, params=params, headers={"Authorization": f"Bearer {token}"})
        if res.status_code == 401:
            conn = await get_connection(db, user_id, provider)
            if conn:
                conn.status = "error"
                conn.last_error = "Authorization revoked"
                await db.commit()
            raise HTTPException(409, f"{provider} authorization expired; reconnect required")
        res.raise_for_status()
        return res.json()


async def list_calendar_events(db: AsyncSession, user_id: str, time_min: str | None = None, time_max: str | None = None) -> dict:
    params: dict[str, Any] = {"singleEvents": True, "orderBy": "startTime", "maxResults": 100}
    if time_min:
        params["timeMin"] = time_min
    if time_max:
        params["timeMax"] = time_max
    return await google_get(db, user_id, "google_calendar", "https://www.googleapis.com/calendar/v3/calendars/primary/events", params)


async def create_calendar_event(db: AsyncSession, user_id: str, body: dict) -> dict:
    token = await valid_access_token(db, user_id, "google_calendar")
    if not token:
        raise HTTPException(409, "Google Calendar is not connected")
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.post("https://www.googleapis.com/calendar/v3/calendars/primary/events", json=body, headers={"Authorization": f"Bearer {token}"})
        res.raise_for_status()
        return res.json()


async def update_calendar_event(db: AsyncSession, user_id: str, event_id: str, body: dict) -> dict:
    token = await valid_access_token(db, user_id, "google_calendar")
    if not token:
        raise HTTPException(409, "Google Calendar is not connected")
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.patch(f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event_id}", json=body, headers={"Authorization": f"Bearer {token}"})
        res.raise_for_status()
        return res.json()


async def delete_calendar_event(db: AsyncSession, user_id: str, event_id: str) -> dict:
    token = await valid_access_token(db, user_id, "google_calendar")
    if not token:
        raise HTTPException(409, "Google Calendar is not connected")
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.delete(f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event_id}", headers={"Authorization": f"Bearer {token}"})
        res.raise_for_status()
        return {"deleted": event_id}


async def search_gmail(db: AsyncSession, user_id: str, query: str, max_results: int = 10) -> dict:
    return await google_get(db, user_id, "gmail", "https://gmail.googleapis.com/gmail/v1/users/me/messages", {"q": query, "maxResults": max_results})


async def get_gmail_message(db: AsyncSession, user_id: str, message_id: str) -> dict:
    return await google_get(db, user_id, "gmail", f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{message_id}", {"format": "metadata"})


async def send_gmail_message(db: AsyncSession, user_id: str, to: str, subject: str, body: str) -> dict:
    import base64
    from email.message import EmailMessage
    token = await valid_access_token(db, user_id, "gmail")
    if not token:
        raise RuntimeError("Gmail is not connected")
    msg = EmailMessage()
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    async with httpx.AsyncClient(timeout=20) as client:
        res = await client.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send", json={"raw": raw}, headers={"Authorization": f"Bearer {token}"})
        res.raise_for_status()
        return res.json()
