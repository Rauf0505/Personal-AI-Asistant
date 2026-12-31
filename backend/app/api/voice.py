from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from app.core.security import get_current_user
from app.core.config import settings
from app.models.entities import User
from app.services.voice import transcribe_audio, synthesize_speech
from app.agents.orchestrator import process_message
from app.db.session import get_db
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/voice", tags=["voice"])


@router.get("/config")
async def voice_config():
    return {
        "transcription": "openai" if settings.stt_provider == "openai" and (settings.stt_api_key or settings.ai_api_key) else "browser",
        "speech": "openai" if settings.tts_provider == "openai" and (settings.tts_api_key or settings.ai_api_key) else "browser",
    }


@router.post("/transcribe")
async def transcribe(file: UploadFile = File(...), user: User = Depends(get_current_user)):
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "Audio file too large (max 20 MB)")
    try:
        text = await transcribe_audio(data, file.content_type or "audio/webm")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, str(exc)) from exc
    return {"text": text}


@router.post("/converse")
async def converse(
    file: UploadFile = File(...),
    conversation_id: str | None = Form(default=None),
    provide_audio: bool = Form(default=True),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(413, "Audio file too large")
    try:
        transcript = await transcribe_audio(data, file.content_type or "audio/webm")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(503, str(exc)) from exc
    if not transcript:
        raise HTTPException(400, "Could not transcribe audio")
    outcome = await process_message(db, user.id, transcript, channel="voice", conversation_id=conversation_id)
    audio_b64 = None
    audio_error = None
    if provide_audio:
        try:
            audio_b64 = await synthesize_speech(outcome["message"]["content"])
        except Exception as exc:  # noqa: BLE001
            audio_error = str(exc)
    return {"transcript": transcript, "reply": outcome["message"], "conversation_id": outcome["conversation_id"], "approvals": outcome["approvals"], "audio_base64": audio_b64, "audio_error": audio_error}
