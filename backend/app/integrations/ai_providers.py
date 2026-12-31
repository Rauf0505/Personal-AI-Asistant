"""Provider catalog and per-user connection storage for the assistant."""
from __future__ import annotations

import json
import os
from pathlib import Path
from dataclasses import dataclass

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.entities import ToolConnection


@dataclass(frozen=True)
class Provider:
    label: str
    base_url: str
    models_url: str


PROVIDERS = {
    "openai": Provider("OpenAI", "https://api.openai.com/v1", "https://api.openai.com/v1/models"),
    "groq": Provider("Groq", "https://api.groq.com/openai/v1", "https://api.groq.com/openai/v1/models"),
    "gemini": Provider("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "https://generativelanguage.googleapis.com/v1beta/models"),
    "openrouter": Provider("OpenRouter", "https://openrouter.ai/api/v1", "https://openrouter.ai/api/v1/models/user"),
    "nvidia": Provider("NVIDIA NIM", "https://integrate.api.nvidia.com/v1", "https://integrate.api.nvidia.com/v1/models"),
    "anthropic": Provider("Claude", "https://api.anthropic.com/v1", "https://api.anthropic.com/v1/models"),
}


def _cipher() -> Fernet:
    key = settings.ai_credentials_encryption_key.encode()
    if not key:
        if settings.ai_credentials_key_file:
            path = Path(settings.ai_credentials_key_file)
        elif settings.environment.lower() == "development":
            path = Path(__file__).resolve().parents[2] / ".local-data" / "ai-credentials.key"
        else:
            raise HTTPException(503, "Set AI_CREDENTIALS_ENCRYPTION_KEY or AI_CREDENTIALS_KEY_FILE before connecting an AI provider.")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "wb") as file:
                    file.write(Fernet.generate_key())
            key = path.read_bytes().strip()
        except OSError as exc:
            raise HTTPException(503, "The AI credentials key file is not accessible. Check the server storage configuration.") from exc
    try:
        return Fernet(key)
    except ValueError as exc:
        raise HTTPException(503, "AI_CREDENTIALS_ENCRYPTION_KEY is invalid; it must be a Fernet key.") from exc


def encrypt_key(key: str) -> str:
    return _cipher().encrypt(key.encode()).decode()


def decrypt_key(token: str) -> str:
    try:
        return _cipher().decrypt(token.encode()).decode()
    except (InvalidToken, ValueError) as exc:
        raise HTTPException(503, "Saved provider key cannot be decrypted. Reconnect the provider.") from exc


async def discover_models(provider: str, key: str) -> list[dict[str, str]]:
    if provider not in PROVIDERS:
        raise HTTPException(400, "Unsupported AI provider")
    config = PROVIDERS[provider]
    headers = {"Authorization": f"Bearer {key}"}
    if provider == "anthropic":
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    elif provider == "gemini":
        headers = {"x-goog-api-key": key}
    results: list[dict[str, str]] = []
    params: dict[str, str] = {"pageSize": "1000"} if provider == "gemini" else {"limit": "1000"} if provider == "anthropic" else {}
    seen_cursors: set[str] = set()
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            for _ in range(20):
                response = await client.get(config.models_url, headers=headers, params=params)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("Invalid provider response")
                entries = data.get("models", []) if provider == "gemini" else data.get("data", [])
                if not isinstance(entries, list):
                    raise ValueError("Invalid model list")
                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    if provider == "gemini":
                        if "generateContent" not in entry.get("supportedGenerationMethods", []):
                            continue
                        raw_name = entry.get("name")
                        if not isinstance(raw_name, str):
                            continue
                        model_id = raw_name.removeprefix("models/")
                        label = entry.get("displayName") or model_id
                    else:
                        model_id = entry.get("id", "")
                        label = entry.get("display_name") or entry.get("name") or model_id
                    if isinstance(model_id, str) and model_id:
                        results.append({"id": model_id, "name": str(label)})
                cursor = data.get("nextPageToken") if provider == "gemini" else data.get("last_id") if provider == "anthropic" and data.get("has_more") else None
                if not cursor:
                    break
                if not isinstance(cursor, str) or cursor in seen_cursors:
                    raise ValueError("Invalid pagination cursor")
                seen_cursors.add(cursor)
                params["pageToken" if provider == "gemini" else "after_id"] = cursor
            else:
                raise ValueError("Provider catalog exceeded the page limit")
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        if code in (401, 403):
            raise HTTPException(400, "The provider rejected this key or its permissions.") from exc
        raise HTTPException(502, f"The provider returned HTTP {code} while listing models.") from exc
    except (httpx.RequestError, ValueError) as exc:
        raise HTTPException(502, "Could not retrieve models from the provider. Please try again.") from exc
    return sorted({item["id"]: item for item in results}.values(), key=lambda item: item["name"].lower())


async def connection(db: AsyncSession, user_id: str, provider: str) -> ToolConnection | None:
    return (await db.execute(select(ToolConnection).where(ToolConnection.user_id == user_id, ToolConnection.provider == f"ai:{provider}"))).scalar_one_or_none()


def metadata(row: ToolConnection) -> dict:
    try:
        return json.loads(row.metadata_json or "{}")
    except (ValueError, TypeError):
        return {}
