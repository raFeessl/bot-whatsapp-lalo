import httpx
import pytest

from app.config import Settings
from app.privacy import first_contact_notice, handle_privacy, is_opt_out_text
from app.store import Store
from app.whatsapp.client import WhatsAppClient
from app.whatsapp.parse import InboundMessage

URL = "https://lalohernandez.com/privacidad"


def msg(text, phone="521", mid="m1"):
    return InboundMessage(id=mid, from_=phone, timestamp="0", kind="text", text=text)


@pytest.fixture
async def env(tmp_path):
    s = Settings(db_path=str(tmp_path / "b.db"), privacy_url=URL)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        yield s, store, WhatsAppClient(s, http, store)


@pytest.mark.parametrize("t", ["BAJA", "baja", " Baja. ", "stop", "Ya no", "ya no me escribas", "No me escribas"])
def test_baja_variants(t):
    assert is_opt_out_text(t) is True


@pytest.mark.parametrize("t", ["hola", "¿cuánto cobra?", "bajar el precio", "no", "ya nos vimos"])
def test_not_baja(t):
    assert is_opt_out_text(t) is False


def test_first_contact_notice_has_url_and_baja():
    n = first_contact_notice(URL)
    assert URL in n and "BAJA" in n


async def test_opt_out_deletes_history_and_confirms_once(env):
    s, store, wa = env
    store.append_message("521", "user", "[]")
    assert await handle_privacy(msg("BAJA"), store, wa, s) is True
    assert store.is_opted_out("521") and store.history("521") == []
    assert len(store.outbox("521")) == 1
    assert await handle_privacy(msg("BAJA", mid="m2"), store, wa, s) is True
    assert len(store.outbox("521")) == 1


async def test_opted_out_number_gets_no_reply(env):
    s, store, wa = env
    store.opt_out("521")
    assert await handle_privacy(msg("hola"), store, wa, s) is True
    assert store.outbox("521") == []


async def test_first_contact_gets_notice_with_url(env):
    s, store, wa = env
    assert await handle_privacy(msg("hola"), store, wa, s) is False
    assert URL in store.outbox("521")[0]["body"]


async def test_second_contact_no_notice(env):
    s, store, wa = env
    await handle_privacy(msg("hola"), store, wa, s)
    store.append_message("521", "user", "[]")
    await handle_privacy(msg("otra cosa", mid="m2"), store, wa, s)
    assert len(store.outbox("521")) == 1
