"""Reglas de los bots de WhatsApp de ABZUG (CLAUDE.md de los repos de ABZUG)."""
from app.config import Settings
from app.llm.prompt import build_system_prompt


def _p():
    return build_system_prompt({"puede_decir_precio": "no", "eventos": {}}, Settings()).lower()


def test_habla_de_usted():
    assert "de usted" in _p()


def test_dice_quien_lo_creo():
    p = _p()
    assert "abzug" in p and "abzug.com.mx/ia" in p


def test_atiende_24_7_sin_hablar_de_horario():
    assert "nunca digas que es fuera de horario" in _p()


def test_lo_muy_complejo_no_lleva_precio():
    assert "muy complejo" in _p()
