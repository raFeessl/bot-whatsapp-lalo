"""Convierte el JSON del webhook de WhatsApp Cloud API en mensajes normalizados."""
from __future__ import annotations

from dataclasses import dataclass

MEDIA_KINDS = {"audio", "image", "video", "document", "sticker"}


@dataclass(frozen=True)
class InboundMessage:
    id: str
    from_: str
    timestamp: str
    kind: str
    text: str | None = None
    media_id: str | None = None
    mime: str | None = None
    caption: str | None = None
    filename: str | None = None
    voice: bool = False
    location: dict | None = None
    contacts: list | None = None
    reply_to: str | None = None


def _one(m: dict) -> InboundMessage | None:
    sender = m.get("from") or m.get("from_user_id")
    if not sender or not m.get("id"):
        return None
    t = m.get("type")
    base = {"id": m["id"], "from_": sender, "timestamp": str(m.get("timestamp", "")),
            "reply_to": (m.get("context") or {}).get("id")}
    if t == "text":
        return InboundMessage(kind="text", text=(m.get("text") or {}).get("body", ""), **base)
    if t in MEDIA_KINDS:
        d = m.get(t) or {}
        return InboundMessage(kind=t, media_id=d.get("id"), mime=d.get("mime_type"),
                              caption=d.get("caption"), filename=d.get("filename"),
                              voice=bool(d.get("voice", False)), **base)
    if t == "location":
        d = m.get("location") or {}
        loc = {"latitude": d.get("latitude"), "longitude": d.get("longitude"),
               "name": d.get("name"), "address": d.get("address")}
        return InboundMessage(kind="location", location=loc, **base)
    if t == "contacts":
        return InboundMessage(kind="contacts", contacts=list(m.get("contacts") or []), **base)
    if t == "interactive":
        d = m.get("interactive") or {}
        reply = d.get(d.get("type", "")) or {}
        return InboundMessage(kind="interactive", text=reply.get("title") or reply.get("id"), **base)
    if t == "button":
        d = m.get("button") or {}
        return InboundMessage(kind="interactive", text=d.get("text") or d.get("payload"), **base)
    if t == "reaction":
        d = m.get("reaction") or {}
        base["reply_to"] = d.get("message_id")
        return InboundMessage(kind="reaction", text=d.get("emoji"), **base)
    return InboundMessage(kind="unsupported", **base)


def parse_webhook(payload: dict) -> list[InboundMessage]:
    out: list[InboundMessage] = []
    for entry in (payload or {}).get("entry") or []:
        for change in (entry or {}).get("changes") or []:
            value = (change or {}).get("value") or {}
            for m in value.get("messages") or []:
                msg = _one(m or {})
                if msg:
                    out.append(msg)
    return out
