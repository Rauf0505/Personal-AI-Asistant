from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.session import get_db
from app.integrations.ai_providers import PROVIDERS, connection, decrypt_key, discover_models, encrypt_key, metadata
from app.models.entities import ToolConnection, User

router = APIRouter(prefix="/ai-providers", tags=["AI providers"])


class KeyInput(BaseModel):
    api_key: str = Field(min_length=1, max_length=4096)


class ModelInput(BaseModel):
    model: str = Field(min_length=1, max_length=300)


@router.get("")
async def list_providers(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(ToolConnection).where(ToolConnection.user_id == user.id, ToolConnection.provider.like("ai:%")))).scalars().all()
    by_id = {r.provider.removeprefix("ai:"): r for r in rows}
    return [{"id": key, "name": config.label, "connected": bool((row := by_id.get(key)) and row.status == "connected" and row.credentials), "active": bool(row and metadata(row).get("active") and row.status == "connected"), "model": metadata(row).get("model") if row else None} for key, config in PROVIDERS.items()]


@router.post("/{provider}/connect")
async def connect_provider(provider: str, data: KeyInput, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    key = data.api_key.strip()
    if not key:
        raise HTTPException(400, "Enter an API key.")
    if not key.isascii() or any(char.isspace() or ord(char) < 33 or ord(char) == 127 for char in key):
        raise HTTPException(400, "The API key contains invalid or whitespace characters. Check the copied key.")
    models = await discover_models(provider, key)
    if not models:
        raise HTTPException(400, "No available models were returned for this key.")
    row = await connection(db, user.id, provider)
    if row is None:
        row = ToolConnection(user_id=user.id, provider=f"ai:{provider}")
        db.add(row)
    previous = metadata(row)
    row.credentials = encrypt_key(key)
    row.status = "connected"
    selected_model = previous.get("model") if previous.get("model") in {m["id"] for m in models} else None
    row.metadata_json = json.dumps({"model": selected_model, "active": bool(previous.get("active") and selected_model)})
    await db.commit()
    return {"provider": provider, "models": models}


@router.get("/{provider}/models")
async def list_models(provider: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    row = await connection(db, user.id, provider)
    if not row or row.status != "connected" or not row.credentials:
        raise HTTPException(404, "Connect this provider first.")
    return {"provider": provider, "models": await discover_models(provider, decrypt_key(row.credentials))}


@router.post("/{provider}/select")
async def select_model(provider: str, data: ModelInput, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    row = await connection(db, user.id, provider)
    if not row or row.status != "connected" or not row.credentials:
        raise HTTPException(404, "Connect this provider first.")
    models = await discover_models(provider, decrypt_key(row.credentials))
    if data.model not in {m["id"] for m in models}:
        raise HTTPException(400, "This model is not in the provider's current catalog.")
    rows = (await db.execute(select(ToolConnection).where(ToolConnection.user_id == user.id, ToolConnection.provider.like("ai:%")))).scalars().all()
    for other in rows:
        values = metadata(other)
        values["active"] = other.id == row.id
        if other.id == row.id:
            values["model"] = data.model
        other.metadata_json = json.dumps(values)
    await db.commit()
    return {"provider": provider, "model": data.model}


@router.delete("/{provider}")
async def disconnect_provider(provider: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if provider not in PROVIDERS:
        raise HTTPException(400, "Unsupported AI provider")
    row = await connection(db, user.id, provider)
    if row:
        await db.delete(row)
        await db.commit()
    return {"status": "disconnected"}
