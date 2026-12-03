"""Solicitudes de contratación con folio y petición de aprobación a Lalo (solo él aprueba)."""
from __future__ import annotations

from app.config import Settings
from app.store import Store
from app.whatsapp.client import WhatsAppClient

LABELS = [("tipo_evento", "Evento"), ("fecha", "Fecha"), ("horario", "Horario"), ("ciudad", "Ciudad"),
          ("lugar", "Lugar"), ("asistentes", "Asistentes"), ("formato", "Formato"),
          ("oferta_mxn", "Oferta del cliente (MXN)"), ("evaluacion", "Frente a tu mínimo"),
          ("nombre_cliente", "Cliente"), ("referido", "Recomendado por (comisión)"),
          ("como_supo", "Cómo supo de Lalo"), ("notas", "Notas")]


def registrar_solicitud(store: Store, phone: str, datos: dict) -> str:
    return store.create_request(phone, datos)


def resumen(folio: str, phone: str, datos: dict) -> str:
    lines = [f"Nueva solicitud {folio} (cliente +{phone})"]
    lines += [f"{label}: {datos[k]}" for k, label in LABELS if datos.get(k) not in (None, "")]
    lines.append(f"Responde: APROBAR {folio} · CONTRA {folio} 15000 · RECHAZAR {folio}")
    return "\n".join(lines)


async def pedir_aprobacion(store: Store, client: WhatsAppClient, settings: Settings, folio: str) -> None:
    req = store.get_request(folio)
    if not req:
        raise ValueError(f"folio {folio} no existe")
    text = resumen(req["folio"], req["phone"], req["data"])
    for approver in sorted(settings.approver_numbers):
        await client.send_text(approver, text)
    store.set_request_status(req["folio"], "esperando_aprobacion")
