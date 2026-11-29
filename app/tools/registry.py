"""Definición de herramientas para Fable y ejecución segura."""
from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.store import Store
from app.tools.calendar import FreeBusy, consultar_disponibilidad
from app.tools.rates import evaluar_oferta
from app.tools.requests import pedir_aprobacion, registrar_solicitud
from app.whatsapp.client import WhatsAppClient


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
                    "alcanza, no_alcanza o sin_tarifa; nunca da montos.",
     "input_schema": {"type": "object", "properties": {
         "tipo_evento": {"type": "string", "description": "boda, corporativo, bar, teatro, festival, cultural, serenata, casa, benefico, en_linea"},
         "monto_mxn": {"type": "integer"}}, "required": ["tipo_evento", "monto_mxn"], "additionalProperties": False}},
    {"name": "registrar_solicitud",
     "description": "Guarda la solicitud del cliente y devuelve un folio. Úsala cuando ya tengas al menos tipo de evento y fecha.",
     "input_schema": {"type": "object", "properties": {
         "tipo_evento": {"type": "string"}, "fecha": {"type": "string"}, "horario": {"type": "string"},
         "ciudad": {"type": "string"}, "lugar": {"type": "string"}, "asistentes": {"type": "integer"},
         "formato": {"type": "string"}, "oferta_mxn": {"type": "integer"}, "evaluacion": {"type": "string"},
         "nombre_cliente": {"type": "string"}, "notas": {"type": "string"}},
         "required": ["tipo_evento", "fecha"], "additionalProperties": False}},
    {"name": "pedir_aprobacion",
     "description": "Envía la solicitud con folio a Lalo y Rafael para que aprueben, hagan contraoferta o rechacen.",
     "input_schema": {"type": "object", "properties": {"folio": {"type": "string"}},
                      "required": ["folio"], "additionalProperties": False}},
]


async def run_tool(name: str, data: dict, ctx: ToolContext) -> dict:
    try:
        if name == "consultar_disponibilidad":
            return await consultar_disponibilidad(data.get("fecha", ""), ctx.settings, ctx.freebusy)
        if name == "evaluar_oferta":
            return evaluar_oferta(data.get("tipo_evento", ""), int(data.get("monto_mxn", 0)), ctx.rates)
        if name == "registrar_solicitud":
            return {"folio": registrar_solicitud(ctx.store, ctx.phone, dict(data))}
        if name == "pedir_aprobacion":
            req = ctx.store.get_request(data.get("folio", ""))
            if not req or req["phone"] != ctx.phone:
                return {"error": "Folio no encontrado para este cliente."}
            await pedir_aprobacion(ctx.store, ctx.client, ctx.settings, req["folio"])
            return {"enviado": True, "nota": "Dile al cliente que Lalo lo revisa y le respondemos pronto."}
        return {"error": f"Herramienta desconocida: {name}"}
    except (ValueError, TypeError) as exc:
        return {"error": str(exc)}
