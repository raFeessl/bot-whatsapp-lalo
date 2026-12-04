"""Costo de cada respuesta de Fable 5.2 y tope mensual de gasto."""
from __future__ import annotations

from datetime import datetime, timezone

from app.store import Store

# USD por millón de tokens, claude-fable-5-2
PRICE_INPUT = 8.0
PRICE_OUTPUT = 40.0
PRICE_CACHE_READ = 0.20
PRICE_CACHE_WRITE = 10.0  # 1.25x la entrada (escritura de caché de 5 minutos)

CAP_MESSAGE = ("Gracias por escribir. En este momento le atiende una persona del equipo; "
               "le respondemos muy pronto.")


def cost_usd(usage) -> float:
    g = lambda name: getattr(usage, name, 0) or 0  # noqa: E731
    return (g("input_tokens") * PRICE_INPUT + g("output_tokens") * PRICE_OUTPUT
            + g("cache_read_input_tokens") * PRICE_CACHE_READ
            + g("cache_creation_input_tokens") * PRICE_CACHE_WRITE) / 1_000_000


def current_month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


class Budget:
    def __init__(self, store: Store, cap_usd: float):
        self.store = store
        self.cap_usd = cap_usd

    def can_spend(self, month: str) -> bool:
        return self.store.spend(month) < self.cap_usd

    def record(self, month: str, usage) -> float:
        c = cost_usd(usage)
        self.store.add_spend(month, c)
        return c

    def should_alert(self, month: str) -> bool:
        return self.store.flag_cap_alert(month)
