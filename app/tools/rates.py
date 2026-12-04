"""Tarifas de Lalo. El mínimo nunca sale de este módulo: solo se compara."""
from __future__ import annotations

import json
import logging
from datetime import date
from pathlib import Path

DIAS = ["lun", "mar", "mie", "jue", "vie", "sab", "dom"]

log = logging.getLogger(__name__)


def load_rates(path: str, raw: str | None = None) -> dict:
    """Tarifas del archivo privado; si no existe, las de la variable secreta RATES_JSON (texto JSON)."""
    p = Path(path)
    if p.exists():
        return json.loads(p.read_text())
    if raw:
        try:
            return json.loads(raw)
        except ValueError:
            log.error("RATES_JSON no es JSON válido; el bot no dará precios")
    return {"puede_decir_precio": "no", "eventos": {}}


def _evento(tipo: str, rates: dict) -> dict:
    return (rates.get("eventos") or {}).get((tipo or "").strip().lower()) or {}


def _tarifa(tipo: str, formato: str | None, rates: dict) -> dict:
    """Tarifa de un tipo de evento y formato. Acepta la tabla plana (un solo formato) o por formato."""
    ev = _evento(tipo, rates)
    if _es_plana(ev):
        return ev
    return ev.get((formato or "").strip().lower()) or {}


def _es_plana(ev: dict) -> bool:
    return "lista_mxn" in ev or "minimo_mxn" in ev


def _falta_formato(tipo: str, formato: str | None, rates: dict) -> bool:
    ev = _evento(tipo, rates)
    return bool(ev) and not _es_plana(ev) and not ev.get("siempre_lalo") and not (formato or "").strip()


def _fecha(fecha_iso: str | None) -> date | None:
    try:
        return date.fromisoformat((fecha_iso or "").strip())
    except ValueError:
        return None


def recargo_pct(fecha_iso: str | None, rates: dict, hoy: date | None = None) -> int:
    """Suma de los recargos que aplican a la fecha del evento (fechas fijas, rangos con días, urgencia)."""
    f = _fecha(fecha_iso)
    if not f:
        return 0
    hoy = hoy or date.today()
    md = f.strftime("%m-%d")
    total = 0
    for r in rates.get("recargos") or []:
        pct = int(r.get("pct") or 0)
        if "fechas" in r and md in r["fechas"]:
            total += pct
        elif "rango" in r and r["rango"][0] <= md <= r["rango"][1] and (
                not r.get("dias") or DIAS[f.weekday()] in r["dias"]):
            total += pct
        elif "urgente_dias" in r and 0 <= (f - hoy).days < int(r["urgente_dias"]):
            total += pct
    return total


def _con_recargo(monto: int, pct: int) -> int:
    return round(int(monto) * (100 + pct) / 100)


def evaluar_oferta(tipo_evento: str, monto_mxn: int, rates: dict, formato: str | None = None,
                   fecha: str | None = None, hoy: date | None = None) -> dict:
    if _evento(tipo_evento, rates).get("siempre_lalo"):
        return {"resultado": "consultar_lalo"}
    if _falta_formato(tipo_evento, formato, rates):
        return {"resultado": "falta_formato"}
    t = _tarifa(tipo_evento, formato, rates)
    minimo, lista = t.get("minimo_mxn"), t.get("lista_mxn")
    if not minimo:
        return {"resultado": "sin_tarifa"}
    pct = recargo_pct(fecha, rates, hoy)
    monto = int(monto_mxn)
    if monto < _con_recargo(minimo, pct):
        return {"resultado": "no_alcanza"}
    if not lista:
        return {"resultado": "alcanza"}
    return {"resultado": "cubre_lista" if monto >= _con_recargo(lista, pct) else "abajo_de_lista"}


def hora_extra(formato: str | None, rates: dict) -> int | None:
    h = rates.get("hora_extra_mxn")
    if isinstance(h, dict):
        return h.get((formato or "").strip().lower())
    return h


def cotizar(tipo_evento: str, formato: str | None, fecha: str | None, rates: dict,
            hoy: date | None = None) -> dict:
    """Precio de lista con recargos para una fecha. Nunca incluye el mínimo."""
    if rates.get("puede_decir_precio", "no") == "no" or _evento(tipo_evento, rates).get("siempre_lalo"):
        return {"precio": "lo_da_lalo"}
    if _falta_formato(tipo_evento, formato, rates):
        return {"precio": "falta_formato"}
    t = _tarifa(tipo_evento, formato, rates)
    if not t.get("lista_mxn"):
        return {"precio": "sin_tarifa"}
    pct = recargo_pct(fecha, rates, hoy)
    clave = "precio_desde_mxn" if rates.get("puede_decir_precio") == "desde" else "precio_lista_mxn"
    out = {clave: _con_recargo(t["lista_mxn"], pct), "recargo_pct": pct}
    if t.get("duracion_min"):
        out["duracion_min"] = t["duracion_min"]
    if hora_extra(formato, rates):
        out["hora_extra_mxn"] = int(hora_extra(formato, rates))
    return out


def formatos(tipo: str, rates: dict) -> list[str | None]:
    ev = _evento(tipo, rates)
    if _es_plana(ev):
        return [None]
    return [k for k, v in ev.items() if isinstance(v, dict)]


def precio_publico(tipo_evento: str, rates: dict, formato: str | None = None) -> str | None:
    t = _tarifa(tipo_evento, formato, rates)
    lista = t.get("lista_mxn")
    modo = rates.get("puede_decir_precio", "no")
    if not lista or modo == "no":
        return None
    if modo == "desde":
        return f"desde ${lista:,} MXN"
    dur = f" ({t['duracion_min']} min)" if t.get("duracion_min") else ""
    return f"${lista:,} MXN{dur}"
