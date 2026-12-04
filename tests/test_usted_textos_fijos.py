"""Regla de ABZUG: los bots hablan de «usted». Los textos fijos que recibe el cliente también."""
import re

from app import budget, handler
from app.approvals import _client_text
from app.llm import agent
from app.privacy import OPT_IN_CONFIRM, OPT_OUT_CONFIRM, first_contact_notice

TU = re.compile(r"\b(tu|tus|te|ti|quieres|escríbe|cuéntame|describes|pediste|funciona\?)\b", re.I)


def _textos():
    datos = {}
    return [OPT_OUT_CONFIRM, OPT_IN_CONFIRM, first_contact_notice("https://x.test/privacidad"), first_contact_notice(""),
            agent.REFUSAL_TEXT, agent.STUCK_TEXT, budget.CAP_MESSAGE, handler.MEDIA_FAIL, handler.AGENT_ERROR,
            _client_text("APROBAR", datos, None), _client_text("CONTRA", datos, 20000), _client_text("RECHAZAR", datos, None)]


def test_textos_fijos_de_usted():
    for t in _textos():
        assert not TU.search(t), t


def test_aviso_sin_url_no_deja_hueco():
    assert "Aviso de privacidad" not in first_contact_notice("")
    assert "https://x.test/privacidad" in first_contact_notice("https://x.test/privacidad")
