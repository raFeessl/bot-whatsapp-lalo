"""Convierte cualquier mensaje de WhatsApp en bloques de contenido que Fable entiende."""
from __future__ import annotations

import asyncio
import base64

import httpx

from app.config import Settings
from app.media.transcribe import transcribe
from app.media.video import extract_video
from app.whatsapp.parse import InboundMessage

IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


def _text(t: str) -> dict:
    return {"type": "text", "text": t}


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _image(data: bytes, mime: str) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": mime, "data": _b64(data)}}


async def to_content_blocks(msg: InboundMessage, client, settings: Settings, http: httpx.AsyncClient) -> list[dict]:
    k = msg.kind
    out: list[dict] = []
    if k in {"text", "interactive"}:
        return [_text(msg.text or "")]
    if k == "reaction":
        return [_text(f"[Reaccionó con {msg.text} a un mensaje]" if msg.text else "[Quitó una reacción]")]
    if k == "location":
        loc = msg.location or {}
        lat, lng = loc.get("latitude"), loc.get("longitude")
        parts = ["[Ubicación compartida]", loc.get("name"), loc.get("address"),
                 f"https://maps.google.com/?q={lat},{lng}"]
        return [_text(" ".join(p for p in parts if p))]
    if k == "contacts":
        lines = []
        for c in msg.contacts or []:
            name = (c.get("name") or {}).get("formatted_name", "Sin nombre")
            phones = ", ".join(p.get("phone", "") for p in c.get("phones") or [])
            emails = ", ".join(e.get("email", "") for e in c.get("emails") or [])
            lines.append(" · ".join(x for x in [name, phones, emails] if x))
        return [_text("[Contacto compartido] " + " | ".join(lines))]
    if k == "unsupported":
        return [_text("[El cliente mandó un tipo de mensaje que no se puede leer, por ejemplo una encuesta]")]

    data, mime = await client.download_media(msg.media_id)
    mime = (mime or msg.mime or "").split(";")[0].strip()
    if k in {"image", "sticker"} and mime in IMAGE_TYPES:
        out.append(_image(data, mime))
    elif k == "document" and mime == "application/pdf":
        out.append({"type": "document", "source": {"type": "base64", "media_type": mime, "data": _b64(data)}})
    elif k == "document" or k in {"image", "sticker"}:
        out.append(_text(f"[Archivo recibido: {msg.filename or 'sin nombre'} ({mime}); no se puede abrir aquí]"))
    elif k == "audio":
        label = "Nota de voz transcrita" if msg.voice else "Audio transcrito"
        out.append(_text(f"[{label}]: {await transcribe(data, mime, settings, http)}"))
    elif k == "video":
        frames, audio = await asyncio.to_thread(extract_video, data)
        out.append(_text(f"[Video: {len(frames)} fotogramas]"))
        out.extend(_image(f, "image/jpeg") for f in frames)
        if audio:
            out.append(_text(f"[Audio del video]: {await transcribe(audio, 'audio/ogg', settings, http)}"))
    if msg.caption:
        out.append(_text(msg.caption))
    return out
