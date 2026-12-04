"""Configuración del bot, leída de variables de entorno."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "si", "sí"}


def norm_mx(number: str | None) -> str:
    """Normaliza números: solo dígitos y móviles de México como 521 + 10 dígitos (formato wa_id)."""
    digits = "".join(ch for ch in (number or "") if ch.isdigit())
    if digits.startswith("52") and len(digits) == 12:
        return "521" + digits[2:]
    return digits


@dataclass(frozen=True)
class Settings:
    whatsapp_token: str = ""
    app_secret: str = ""
    verify_token: str = ""
    phone_number_id: str = ""
    graph_api_version: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    lalo_number: str = ""      # único que aprueba contrataciones (decisión de Rafael, 2026-11-29)
    rafael_number: str = ""    # solo recibe avisos operativos
    fable_monthly_cap_usd: float = 12.0
    db_path: str = "bot.db"
    dry_run: bool = True
    privacy_url: str = ""
    calendar_id: str = ""
    rates_path: str = "rates.json"
    rates_json: str = ""

    @property
    def approver_numbers(self) -> frozenset[str]:
        return frozenset({norm_mx(self.lalo_number)} - {""})

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        return cls(
            whatsapp_token=e("WHATSAPP_TOKEN", ""),
            app_secret=e("WHATSAPP_APP_SECRET", ""),
            verify_token=e("WHATSAPP_VERIFY_TOKEN", ""),
            phone_number_id=e("WHATSAPP_PHONE_NUMBER_ID", ""),
            graph_api_version=e("GRAPH_API_VERSION", ""),
            anthropic_api_key=e("ANTHROPIC_API_KEY", ""),
            groq_api_key=e("GROQ_API_KEY", ""),
            lalo_number=norm_mx(e("LALO_NUMBER", "")),
            rafael_number=norm_mx(e("RAFAEL_NUMBER", "")),
            fable_monthly_cap_usd=float(e("FABLE_MONTHLY_CAP_USD", "12") or 12),
            db_path=e("DB_PATH", "bot.db"),
            dry_run=_bool(e("DRY_RUN"), True),
            privacy_url=e("PRIVACY_URL", ""),
            calendar_id=e("CALENDAR_ID", ""),
            rates_path=e("RATES_PATH", "rates.json"),
            rates_json=e("RATES_JSON", ""),
        )
