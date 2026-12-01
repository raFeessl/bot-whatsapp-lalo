"""Disponibilidad de Lalo con Google Calendar freeBusy (solo libre u ocupado)."""
from __future__ import annotations

import asyncio
from datetime import date, datetime, time, timedelta
from typing import Awaitable, Callable
from zoneinfo import ZoneInfo

from app.config import Settings

TZ = ZoneInfo("America/Mexico_City")
FreeBusy = Callable[[str, str], Awaitable[list]]


def google_freebusy(settings: Settings) -> FreeBusy:
    """FreeBusy real con la cuenta de servicio (GOOGLE_APPLICATION_CREDENTIALS)."""
    async def query(time_min: str, time_max: str) -> list:
        def run():
            import google.auth
            from googleapiclient.discovery import build
            creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/calendar.freebusy"])
            svc = build("calendar", "v3", credentials=creds, cache_discovery=False)
            body = {"timeMin": time_min, "timeMax": time_max, "timeZone": "America/Mexico_City",
                    "items": [{"id": settings.calendar_id}]}
            res = svc.freebusy().query(body=body).execute()
            return res["calendars"][settings.calendar_id].get("busy", [])
        return await asyncio.to_thread(run)
    return query


async def consultar_disponibilidad(fecha_iso: str, settings: Settings, freebusy: FreeBusy | None = None) -> dict:
    try:
        d = date.fromisoformat((fecha_iso or "").strip())
    except ValueError:
        return {"libre": None, "nota": "Fecha no válida; usa el formato AAAA-MM-DD."}
    if not settings.calendar_id:
        return {"libre": None, "nota": "Sin calendario conectado: dile al cliente que lo confirmas con Lalo."}
    start = datetime.combine(d, time(0, 0), TZ)
    end = start + timedelta(days=1)
    fb = freebusy or google_freebusy(settings)
    try:
        busy = await fb(start.isoformat(), end.isoformat())
    except Exception:
        return {"libre": None, "nota": "No se pudo consultar el calendario; confírmalo con Lalo."}
    if busy:
        return {"libre": False, "nota": "Lalo tiene compromisos ese día; ofrece otra fecha o pide aprobación."}
    return {"libre": True, "nota": "Libre en el calendario. Aun así la fecha solo se confirma con aprobación."}
