"""Aviso de privacidad (LFPDPPP) en el primer contacto y baja con BAJA."""
from __future__ import annotations

import re
import unicodedata

from app.config import Settings
from app.store import Store
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.parse import InboundMessage

OPT_OUT_PATTERNS = [r"baja", r"stop", r"ya no", r"ya no me escribas", r"no me escribas", r"no me escriban"]
OPT_OUT_CONFIRM = ("Listo, ya no le escribiremos y borramos esta conversación. "
                   "Si algún día desea contratar a Lalo, envíe ALTA.")
OPT_IN_CONFIRM = "¡Qué gusto saludarle de nuevo! Cuénteme qué evento tiene en mente."


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", t).strip()


def is_opt_out_text(text: str) -> bool:
    t = _norm(text)
    return any(re.fullmatch(p, t) for p in OPT_OUT_PATTERNS)


def first_contact_notice(privacy_url: str) -> str:
    aviso = f" Aviso de privacidad: {privacy_url} ." if privacy_url else ""
    return ("Hola, soy el asistente de contrataciones de Lalo Hernández. Usamos sus datos solo para "
            f"atender su solicitud.{aviso} Si no desea recibir más mensajes, envíe BAJA.")


async def handle_privacy(msg: InboundMessage, store: Store, client: WhatsAppClient, settings: Settings) -> bool:
    """Devuelve True si el mensaje ya quedó atendido y no debe pasar al agente."""
    if store.is_opted_out(msg.from_):
        if msg.kind == "text" and _norm(msg.text or "") == "alta":
            store.opt_in(msg.from_)
            await client.send_text(msg.from_, OPT_IN_CONFIRM)
        return True
    if msg.kind in {"text", "interactive"} and is_opt_out_text(msg.text or ""):
        store.opt_out(msg.from_)
        store.delete_history(msg.from_)
        await client.send_text(msg.from_, OPT_OUT_CONFIRM)
        return True
    if store.mark_noticed(msg.from_):
        await client.send_text(msg.from_, first_contact_notice(settings.privacy_url))
    return False
