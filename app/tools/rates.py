"""Tarifas de Lalo. El mínimo nunca sale de este módulo: solo se compara."""
from __future__ import annotations

import json
from pathlib import Path


def load_rates(path: str) -> dict:
    p = Path(path)
    if not p.exists():
        return {"puede_decir_precio": "no", "eventos": {}}
    return json.loads(p.read_text())


def _evento(tipo: str, rates: dict) -> dict:
    return (rates.get("eventos") or {}).get((tipo or "").strip().lower()) or {}


def evaluar_oferta(tipo_evento: str, monto_mxn: int, rates: dict) -> dict:
    minimo = _evento(tipo_evento, rates).get("minimo_mxn")
    if not minimo:
        return {"resultado": "sin_tarifa"}
    return {"resultado": "alcanza" if int(monto_mxn) >= int(minimo) else "no_alcanza"}


def precio_publico(tipo_evento: str, rates: dict) -> str | None:
    ev = _evento(tipo_evento, rates)
    lista = ev.get("lista_mxn")
    modo = rates.get("puede_decir_precio", "no")
    if not lista or modo == "no":
        return None
    if modo == "desde":
        return f"desde ${lista:,} MXN"
    dur = f" ({ev['duracion_min']} min)" if ev.get("duracion_min") else ""
    return f"${lista:,} MXN{dur}"
