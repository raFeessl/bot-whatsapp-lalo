"""Transcripción de audio con Groq (whisper-large-v3-turbo)."""
from __future__ import annotations

import httpx

from app.config import Settings

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
EXT = {"audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/aac": "aac", "audio/amr": "amr",
       "audio/wav": "wav", "audio/webm": "webm"}


async def transcribe(audio: bytes, mime: str, settings: Settings, http: httpx.AsyncClient) -> str:
    base = (mime or "audio/ogg").split(";")[0].strip()
    files = {"file": (f"audio.{EXT.get(base, 'ogg')}", audio, base)}
    data = {"model": "whisper-large-v3-turbo", "language": "es", "response_format": "json"}
    r = await http.post(GROQ_URL, headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                        files=files, data=data, timeout=60)
    r.raise_for_status()
    return (r.json().get("text") or "").strip()
