"""Comandos de aprobación de Lalo (único aprobador): APROBAR / CONTRA / RECHAZAR + folio."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone

from app.config import Settings, norm_mx
from app.store import Store
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.parse import InboundMessage

CMD = re.compile(r"^\s*(aprobar|contra|rechazar)\s+l-?(\d{1,6})(?:\s+\$?\s*([\d,]+(?:\.\d{1,2})?))?\s*$", re.I)
WINDOW = timedelta(hours=24)
FINAL = {"aprobada", "contra", "rechazada"}


def _is_final(status: str) -> bool:
    return status in FINAL or status.startswith("pendiente_plantilla")


def parse_command(text: str) -> tuple[str, str, int | None] | None:
    m = CMD.match(text or "")
    if not m:
        return None
    action, n, amount = m.group(1).upper(), int(m.group(2)), m.group(3)
    value = int(amount.replace(",", "").split(".")[0]) if amount else None
    if action == "CONTRA" and not value:
        return None
    return action, f"L-{n:04d}", value


def _client_text(action: str, data: dict, amount: int | None) -> str:
    evento, fecha = data.get("tipo_evento", "evento"), data.get("fecha", "la fecha que solicitó")
    if action == "APROBAR":
        return (f"¡Buenas noticias! Lalo confirmó su {evento} del {fecha}. Para apartar la fecha le "
                "enviamos en este chat los datos del anticipo y el contrato.")
    if action == "CONTRA":
        return (f"Gracias por la espera. Para su {evento} del {fecha}, Lalo le propone ${amount:,} MXN. "
                "¿Le parece bien? Si sí, le mandamos los datos para apartar la fecha.")
    return (f"Muchas gracias por pensar en Lalo para su {evento} del {fecha}. Esta vez no le es posible; "
            "ojalá podamos coincidir en otra ocasión.")


async def handle_approval(msg: InboundMessage, store: Store, client: WhatsAppClient, settings: Settings) -> bool:
    if norm_mx(msg.from_) not in settings.approver_numbers or msg.kind != "text":
        return False
    cmd = parse_command(msg.text or "")
    if not cmd:
        return False
    action, folio, amount = cmd
    req = store.get_request(folio)
    if not req:
        await client.send_text(msg.from_, f"No encontré el folio {folio}.")
        return True
    if _is_final(req["status"]):
        await client.send_text(msg.from_, f"El folio {folio} ya estaba resuelto ({req['status']}).")
        return True
    status = {"APROBAR": "aprobada", "CONTRA": "contra", "RECHAZAR": "rechazada"}[action]
    last = store.last_inbound_at(req["phone"])
    if not last or datetime.now(timezone.utc) - last > WINDOW:
        store.set_request_status(folio, f"pendiente_plantilla:{status}", amount=amount)
        aviso = (f"{folio}: pasaron más de 24 h desde el último mensaje del cliente, WhatsApp no permite "
                 f"escribirle texto libre. Hay que usar una plantilla aprobada. Decisión guardada: {status}.")
        for n in {msg.from_, settings.rafael_number} - {""}:
            await client.send_text(n, aviso)
        return True
    store.set_request_status(folio, status, amount=amount)
    text = _client_text(action, req["data"], amount)
    await client.send_text(req["phone"], text)
    # El agente debe saber lo que se le dijo al cliente
    store.append_message(req["phone"], "assistant", json.dumps([{"type": "text", "text": text}], ensure_ascii=False))
    await client.send_text(msg.from_, f"Listo: {folio} {status}. Ya se le avisó al cliente.")
    return True
