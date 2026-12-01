from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.approvals import handle_approval, parse_command
from app.config import Settings
from app.store import Store
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.parse import InboundMessage

LALO, RAFA, CLIENTE = "5215511111111", "5215522222222", "5215512345678"


@pytest.mark.parametrize("text,expected", [
    ("APROBAR L-0001", ("APROBAR", "L-0001", None)),
    ("aprobar l-1", ("APROBAR", "L-0001", None)),
    ("CONTRA L-0001 15000", ("CONTRA", "L-0001", 15000)),
    ("contra L-0001 $15,000", ("CONTRA", "L-0001", 15000)),
    ("RECHAZAR L-0002", ("RECHAZAR", "L-0002", None)),
])
def test_parse_commands(text, expected):
    assert parse_command(text) == expected


@pytest.mark.parametrize("text", ["hola", "CONTRA L-0001", "APROBAR", "aprobar la boda"])
def test_parse_invalid(text):
    assert parse_command(text) is None


@pytest.fixture
async def env(tmp_path):
    s = Settings(db_path=str(tmp_path / "b.db"), lalo_number=LALO, rafael_number=RAFA)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        wa = WhatsAppClient(s, http, store)
        store.append_message(CLIENTE, "user", "[]")
        folio = store.create_request(CLIENTE, {"tipo_evento": "boda", "fecha": "2027-02-14"})
        yield s, store, wa, folio


def msg(phone, text):
    return InboundMessage(id="m", from_=phone, timestamp="0", kind="text", text=text)


async def test_non_approver_command_ignored(env):
    s, store, wa, folio = env
    assert await handle_approval(msg(CLIENTE, f"APROBAR {folio}"), store, wa, s) is False
    assert store.get_request(folio)["status"] == "pendiente"


async def test_approver_plain_text_not_handled(env):
    s, store, wa, folio = env
    assert await handle_approval(msg(LALO, "hola, ¿cómo vamos?"), store, wa, s) is False


async def test_unknown_folio_replies_error_to_approver(env):
    s, store, wa, folio = env
    assert await handle_approval(msg(LALO, "APROBAR L-0099"), store, wa, s) is True
    assert "L-0099" in store.outbox(LALO)[0]["body"]


async def test_approve_notifies_client(env):
    s, store, wa, folio = env
    assert await handle_approval(msg(LALO, f"APROBAR {folio}"), store, wa, s) is True
    assert store.get_request(folio)["status"] == "aprobada"
    body = store.outbox(CLIENTE)[0]["body"]
    assert "2027-02-14" in body and "confirm" in body.lower()
    assert store.outbox(LALO)  # acuse al aprobador


async def test_contra_sends_amount(env):
    s, store, wa, folio = env
    await handle_approval(msg(LALO, f"CONTRA {folio} 15000"), store, wa, s)
    assert store.get_request(folio)["amount"] == 15000
    assert "$15,000" in store.outbox(CLIENTE)[0]["body"]


async def test_reject_polite(env):
    s, store, wa, folio = env
    await handle_approval(msg(LALO, f"RECHAZAR {folio}"), store, wa, s)
    assert store.get_request(folio)["status"] == "rechazada"
    assert "gracias" in store.outbox(CLIENTE)[0]["body"].lower()


async def test_already_decided_not_resent(env):
    s, store, wa, folio = env
    await handle_approval(msg(LALO, f"APROBAR {folio}"), store, wa, s)
    await handle_approval(msg(LALO, f"RECHAZAR {folio}"), store, wa, s)
    assert store.get_request(folio)["status"] == "aprobada"
    assert len(store.outbox(CLIENTE)) == 1


async def test_outside_24h_no_free_text(env, monkeypatch):
    s, store, wa, folio = env
    old = datetime.now(timezone.utc) - timedelta(hours=25)
    monkeypatch.setattr(store, "last_inbound_at", lambda phone: old)
    await handle_approval(msg(LALO, f"APROBAR {folio}"), store, wa, s)
    assert store.outbox(CLIENTE) == []
    assert store.get_request(folio)["status"] == "pendiente_plantilla:aprobada"
    assert any(folio in o["body"] for o in store.outbox(RAFA))


async def test_rafael_cannot_approve(env):
    s, store, wa, folio = env
    assert await handle_approval(msg(RAFA, f"APROBAR {folio}"), store, wa, s) is False
    assert store.get_request(folio)["status"] == "pendiente"
    assert store.outbox(CLIENTE) == []
