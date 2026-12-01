"""Definición de herramientas para Fable y ejecución segura."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import Settings
from app.store import Store
from app.tools.calendar import FreeBusy, consultar_disponibilidad
from app.tools.rates import evaluar_oferta
from app.tools.requests import pedir_aprobacion, registrar_solicitud
from app.whatsapp.client import WhatsAppClient

log = logging.getLogger(__name__)


@dataclass
class ToolContext:
    settings: Settings
    store: Store
    client: WhatsAppClient
    rates: dict
    phone: str
    freebusy: FreeBusy | None = None


TOOL_DEFINITIONS: list[dict] = [
    {"name": "consultar_disponibilidad",
     "description": "Dice si Lalo está libre u ocupado en una fecha según su calendario. No confirma nada.",
     "input_schema": {"type": "object", "properties": {"fecha": {"type": "string", "description": "AAAA-MM-DD"}},
                      "required": ["fecha"], "additionalProperties": False}},
    {"name": "evaluar_oferta",
     "description": "Compara la oferta del cliente con el mínimo confidencial de Lalo. Responde solo "
                    "cubre_lista, abajo_de_lista (llega al mínimo pero no a la lista), alcanza (no hay lista), "
                    "no_alcanza o sin_tarifa; nunca da montos.",
     "input_schema": {"type": "object", "properties": {
         "tipo_evento": {"type": "string", "description": "boda, corporativo, bar, teatro, festival, cultural, serenata, casa, benefico, en_linea"},
         "monto_mxn": {"type": "integer"}}, "required": ["tipo_evento", "monto_mxn"], "additionalProperties": False}},
    {"name": "registrar_solicitud",
     "description": "Guarda la solicitud del cliente y devuelve un folio. Úsala cuando ya tengas al menos tipo de evento y fecha.",
     "input_schema": {"type": "object", "properties": {
         "tipo_evento": {"type": "string"}, "fecha": {"type": "string"}, "horario": {"type": "string"},
         "ciudad": {"type": "string"}, "lugar": {"type": "string"}, "asistentes": {"type": "integer"},
         "formato": {"type": "string"}, "oferta_mxn": {"type": "integer"},
         "nombre_cliente": {"type": "string"}, "notas": {"type": "string"}},
         "required": ["tipo_evento", "fecha"], "additionalProperties": False}},
    {"name": "pedir_aprobacion",
     "description": "Envía la solicitud con folio a Lalo para que apruebe, hagan contraoferta o rechacen.",
     "input_schema": {"type": "object", "properties": {"folio": {"type": "string"}},
                      "required": ["folio"], "additionalProperties": False}},
]


async def run_tool(name: str, data: dict, ctx: ToolContext) -> dict:
    try:
        if name == "consultar_disponibilidad":
            return await consultar_disponibilidad(data.get("fecha", ""), ctx.settings, ctx.freebusy)
        if name == "evaluar_oferta":
            tipo = (data.get("tipo_evento") or "").strip().lower()
            if not ctx.store.mark_evaluated(ctx.phone, tipo):
                return {"resultado": "ya_evaluado",
                        "nota": "Ya se evaluó una oferta para este evento. No vuelvas a evaluar: registra la "
                                "solicitud y pide aprobación a Lalo con la mejor oferta del cliente."}
            return evaluar_oferta(tipo, int(data.get("monto_mxn", 0)), ctx.rates)
        if name == "registrar_solicitud":
            datos = dict(data)
            datos.pop("evaluacion", None)
            if datos.get("oferta_mxn"):
                datos["evaluacion"] = evaluar_oferta(datos.get("tipo_evento", ""), int(datos["oferta_mxn"]),
                                                     ctx.rates)["resultado"]
            return {"folio": registrar_solicitud(ctx.store, ctx.phone, datos)}
        if name == "pedir_aprobacion":
            req = ctx.store.get_request(data.get("folio", ""))
            if not req or req["phone"] != ctx.phone:
                return {"error": "Folio no encontrado para este cliente."}
            await pedir_aprobacion(ctx.store, ctx.client, ctx.settings, req["folio"])
            return {"enviado": True, "nota": "Dile al cliente que Lalo lo revisa y le respondemos pronto."}
        return {"error": f"Herramienta desconocida: {name}"}
    except Exception as exc:  # nunca dejar un tool_use sin tool_result
        log.exception("Herramienta %s falló", name)
        return {"error": f"No se pudo completar ({type(exc).__name__}). Dile al cliente que lo revisas con Lalo."}
