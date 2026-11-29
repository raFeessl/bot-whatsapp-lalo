"""Pruebas de los hallazgos de la revisión final (cada una falló antes del arreglo)."""
import asyncio
import json
import subprocess

import httpx
import pytest

from app.approvals import handle_approval, parse_command
from app.config import Settings, norm_mx
from app.handler import build_app
from app.media.video import extract_video
from app.privacy import handle_privacy
from app.store import Store
from app.tools.registry import ToolContext, run_tool
from app.whatsapp.client import MediaUnavailable, WhatsAppClient
from app.whatsapp.parse import InboundMessage
from tests.test_agent import Block, FakeAnthropic, resp

CLIENTE, LALO, RAFA = "5215512345678", "5215511111111", "5215522222222"
RATES = {"puede_decir_precio": "no", "eventos": {"boda": {"lista_mxn": 18000, "minimo_mxn": 13500}}}


def m(text, phone=CLIENTE, mid="m1"):
    return InboundMessage(id=mid, from_=phone, timestamp="0", kind="text", text=text)


def settings(tmp_path, **kw):
    return Settings(db_path=str(tmp_path / "b.db"), lalo_number=LALO, rafael_number=RAFA,
                    rates_path=str(tmp_path / "none.json"), **kw)


def valid_history(h):
    for i, msg in enumerate(h):
        uses = [b["id"] for b in msg["content"] if isinstance(b, dict) and b.get("type") == "tool_use"]
        if uses:
            nxt = h[i + 1] if i + 1 < len(h) else None
            got = [b.get("tool_use_id") for b in (nxt or {}).get("content", []) if isinstance(b, dict)]
            if not nxt or nxt["role"] != "user" or sorted(got) != sorted(uses):
                return False
    return True


class SlowFake(FakeAnthropic):
    async def _create(self, **kw):
        await asyncio.sleep(0.02)
        return await super()._create(**kw)


# Crítico 1: mensajes simultáneos del mismo cliente
async def test_concurrent_messages_keep_history_valid(tmp_path):
    tool = resp([Block(type="tool_use", id="t1", name="consultar_disponibilidad", input={"fecha": "2027-02-14"})], stop="tool_use")
    tool2 = resp([Block(type="tool_use", id="t2", name="consultar_disponibilidad", input={"fecha": "2027-02-15"})], stop="tool_use")
    fake = SlowFake([tool, resp([Block(type="text", text="a")]), tool2, resp([Block(type="text", text="b")])])
    app, store = build_app(settings(tmp_path), anthropic=fake)
    await asyncio.gather(app.state.handle(m("hola", mid="a")), app.state.handle(m("otra", mid="b")))
    assert valid_history(store.history(CLIENTE))


# Crítico 2: excepción dentro de una herramienta
async def test_tool_exception_becomes_error_result(tmp_path):
    s = settings(tmp_path)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        wa = WhatsAppClient(s, http, store)

        async def boom(*a, **k):
            raise httpx.ConnectError("caído")
        wa.send_text = boom
        store.create_request(CLIENTE, {"tipo_evento": "boda"})
        ctx = ToolContext(settings=s, store=store, client=wa, rates=RATES, phone=CLIENTE)
        out = await run_tool("pedir_aprobacion", {"folio": "L-0001"}, ctx)
    assert "error" in out


# Importante 3: bisección del mínimo
async def test_evaluar_oferta_limited_per_event(tmp_path):
    s = settings(tmp_path)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        ctx = ToolContext(settings=s, store=store, client=WhatsAppClient(s, http, store), rates=RATES, phone=CLIENTE)
        first = await run_tool("evaluar_oferta", {"tipo_evento": "boda", "monto_mxn": 9000}, ctx)
        second = await run_tool("evaluar_oferta", {"tipo_evento": "boda", "monto_mxn": 12000}, ctx)
    assert first == {"resultado": "no_alcanza"}
    assert second["resultado"] == "ya_evaluado"
    assert "13500" not in json.dumps(second)


async def test_evaluacion_computed_on_server(tmp_path):
    s = settings(tmp_path)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        ctx = ToolContext(settings=s, store=store, client=WhatsAppClient(s, http, store), rates=RATES, phone=CLIENTE)
        await run_tool("registrar_solicitud", {"tipo_evento": "boda", "fecha": "2027-02-14", "oferta_mxn": 9000,
                                               "evaluacion": "alcanza"}, ctx)
    assert store.get_request("L-0001")["data"]["evaluacion"] == "no_alcanza"


# Importante 4: error del agente -> respuesta de respaldo
async def test_agent_error_sends_fallback_reply(tmp_path):
    class Broken(FakeAnthropic):
        async def _create(self, **kw):
            raise RuntimeError("400 del API")
    app, store = build_app(settings(tmp_path), anthropic=Broken([]))
    await app.state.handle(m("hola"))
    bodies = [o["body"] for o in store.outbox(CLIENTE)]
    assert any("problema" in b for b in bodies)
    assert store.outbox(RAFA)


async def test_huge_image_rejected_before_agent(tmp_path):
    fake = FakeAnthropic([])
    app, store = build_app(settings(tmp_path), anthropic=fake)

    async def big(self, media_id):
        return b"x" * (6 * 1024 * 1024), "image/jpeg"
    WhatsAppClient.download_media, orig = big, WhatsAppClient.download_media
    try:
        await app.state.handle(InboundMessage(id="i", from_=CLIENTE, timestamp="0", kind="image", media_id="M"))
    finally:
        WhatsAppClient.download_media = orig
    assert fake.calls == []
    assert any("muy pesado" in o["body"] for o in store.outbox(CLIENTE))


# Importante 5: video corrupto
def test_corrupt_video_raises_media_unavailable():
    with pytest.raises(MediaUnavailable):
        extract_video(b"esto no es un video")


# Importante 6 y 7: decisión tardía y montos con decimales
async def test_late_decision_preserved(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    s = settings(tmp_path)
    store = Store(s.db_path)
    store.create_request(CLIENTE, {"tipo_evento": "boda"})
    monkeypatch.setattr(store, "last_inbound_at", lambda p: datetime.now(timezone.utc) - timedelta(hours=30))
    async with httpx.AsyncClient() as http:
        await handle_approval(m("RECHAZAR L-0001", phone=LALO), store, WhatsAppClient(s, http, store), s)
    assert store.get_request("L-0001")["status"] == "pendiente_plantilla:rechazada"


@pytest.mark.parametrize("text,amount", [("CONTRA L-1 15000.00", 15000), ("CONTRA L-1 $15,000.50", 15000),
                                         ("CONTRA L-1 15.000", None)])
def test_contra_decimals(text, amount):
    out = parse_command(text)
    assert (out[2] if out else None) == amount


# Importante 8: el agente sabe lo que decidió Lalo
async def test_decision_added_to_client_history(tmp_path):
    s = settings(tmp_path)
    store = Store(s.db_path)
    store.append_message(CLIENTE, "user", '[{"type":"text","text":"hola"}]')
    store.create_request(CLIENTE, {"tipo_evento": "boda", "fecha": "2027-02-14"})
    async with httpx.AsyncClient() as http:
        await handle_approval(m("CONTRA L-0001 15000", phone=LALO), store, WhatsAppClient(s, http, store), s)
    last = store.history(CLIENTE)[-1]
    assert last["role"] == "assistant" and "$15,000" in last["content"][0]["text"]


# Importante 10: formato de número mexicano
def test_norm_mx():
    assert norm_mx("+52 55 1111 1111") == "5215511111111"
    assert norm_mx("5215511111111") == "5215511111111"
    assert norm_mx("14155550100") == "14155550100"


async def test_lalo_recognized_without_the_1(tmp_path):
    s = Settings(db_path=str(tmp_path / "b.db"), lalo_number="525511111111")
    store = Store(s.db_path)
    store.append_message(CLIENTE, "user", "[]")
    store.create_request(CLIENTE, {"tipo_evento": "boda"})
    async with httpx.AsyncClient() as http:
        assert await handle_approval(m("APROBAR L-0001", phone=LALO), store, WhatsAppClient(s, http, store), s) is True


# Importante 11: volver después de BAJA
async def test_alta_after_baja(tmp_path):
    s = settings(tmp_path)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        wa = WhatsAppClient(s, http, store)
        await handle_privacy(m("BAJA"), store, wa, s)
        assert "ALTA" in store.outbox(CLIENTE)[0]["body"]
        assert await handle_privacy(m("ALTA", mid="m2"), store, wa, s) is True
        assert store.is_opted_out(CLIENTE) is False
