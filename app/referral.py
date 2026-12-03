"""Código de recomendación de planners y venues (comisión D-031).

El enlace wa.me de cada planner lleva un texto inicial como «Hola, vengo de parte de REF-ANA01».
"""
from __future__ import annotations

import re

_CODE = re.compile(r"\bREF[\s:#-]+([A-Z0-9]{2,20})\b", re.IGNORECASE)


def extract_ref_code(text: str | None) -> str | None:
    for m in _CODE.finditer(text or ""):
        code = m.group(1).upper()
        if any(ch.isdigit() for ch in code):
            return f"REF-{code}"
    return None
