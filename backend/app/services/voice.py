from __future__ import annotations

import base64
from typing import Any
import httpx

from app.core.config import settings


async def transcribe_audio(audio: bytes, mime_type: str = "audio/webm") -> str:
    """Speech-to-text using configured provider; browser mode returns a clear unsupported message."""
    if settings.stt_provider != "openai" or not (settings.stt_api_key or settings.ai_api_key):
        raise RuntimeError("Server transcription is not configured. Set STT_PROVIDER=openai and STT_API_KEY, or use browser speech recognition.")
    key = settings.stt_api_key or settings.ai_api_key
    ext = "webm" if "webm" in mime_type else "mp3" if "mpeg" in mime_type else "wav" if "wav" in mime_type else "ogg"
    async with httpx.AsyncClient(timeout=60) as client:
        res = await client.post(
            f"{settings.ai_base_url}/audio/transcriptions",
            headers={"Authorization": f"Bearer {key}"},
            data={"model": settings.stt_model},
            files={"file": (f"voice.{ext}", audio, mime_type)},
        )
        res.raise_for_status()
        return res.json().get("text", "").strip()


async def synthesize_speech(text: str) -> str:
    """Text-to-speech returning base64-encoded MP3 (openai) or an explicit error."""
    if settings.tts_provider != "openai" or not (settings.tts_api_key or settings.ai_api_key):
        raise RuntimeError("Server speech synthesis is not configured. Set TTS_PROVIDER=openai and TTS_API_KEY, or enable browser speech playback.")
    key = settings.tts_api_key or settings.ai_api_key
    async with httpx.AsyncClient(timeout=60) as client:
        res = await client.post(
            f"{settings.ai_base_url}/audio/speech",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": settings.tts_model, "voice": "alloy", "input": text[:4000], "response_format": "mp3"},
        )
        res.raise_for_status()
        return base64.b64encode(res.content).decode()
