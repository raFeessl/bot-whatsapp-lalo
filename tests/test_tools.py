import json

import httpx
import pytest

from app.config import Settings
from app.store import Store
from app.tools.calendar import consultar_disponibilidad
from app.tools.rates import evaluar_oferta, precio_publico
from app.tools.requests import pedir_aprobacion, registrar_solicitud
from app.tools.registry import TOOL_DEFINITIONS, ToolContext, run_tool
from app.whatsapp.client import WhatsAppClient

RATES = {"puede_decir_precio": "lista", "anticipo_pct": 50,
         "eventos": {"boda": {"lista_mxn": 18000, "minimo_mxn": 13500, "duracion_min": 90},
                     "bar": {"lista_mxn": None, "minimo_mxn": None, "duracion_min": None}}}


def test_evaluar_oferta_alcanza():
    assert evaluar_oferta("boda", 14000, RATES) == {"resultado": "alcanza"}


def test_evaluar_oferta_no_alcanza():
    assert evaluar_oferta("boda", 9000, RATES) == {"resultado": "no_alcanza"}


def test_evaluar_oferta_never_returns_amounts():
    for monto in (1, 9000, 13499, 13500, 50000):
        out = json.dumps(evaluar_oferta("boda", monto, RATES))
        assert "13500" not in out and "18000" not in out and "13,500" not in out


def test_sin_tarifa():
    assert evaluar_oferta("bar", 5000, RATES) == {"resultado": "sin_tarifa"}
    assert evaluar_oferta("festival", 5000, RATES) == {"resultado": "sin_tarifa"}


def test_precio_publico_modes():
    assert precio_publico("boda", RATES) == "$18,000 MXN (90 min)"
    assert precio_publico("boda", {**RATES, "puede_decir_precio": "desde"}) == "desde $18,000 MXN"
    assert precio_publico("boda", {**RATES, "puede_decir_precio": "no"}) is None
    assert precio_publico("bar", RATES) is None


async def test_disponibilidad_sin_calendario_es_none():
    out = await consultar_disponibilidad("2027-02-14", Settings(calendar_id=""))
    assert out["libre"] is None


async def test_disponibilidad_busy():
    async def fb(t0, t1):
        return [{"start": "2027-02-14T20:00:00-06:00", "end": "2027-02-14T23:00:00-06:00"}]
    out = await consultar_disponibilidad("2027-02-14", Settings(calendar_id="c"), freebusy=fb)
    assert out["libre"] is False


async def test_disponibilidad_libre():
    async def fb(t0, t1):
        assert t0.startswith("2027-02-14T00:00:00") and t1.startswith("2027-02-15T00:00:00")
        return []
    out = await consultar_disponibilidad("2027-02-14", Settings(calendar_id="c"), freebusy=fb)
    assert out["libre"] is True


async def test_disponibilidad_fecha_invalida():
    out = await consultar_disponibilidad("14 de febrero", Settings(calendar_id="c"))
    assert out["libre"] is None and "AAAA-MM-DD" in out["nota"]


@pytest.fixture
async def ctx(tmp_path):
    s = Settings(db_path=str(tmp_path / "b.db"), approver_numbers=frozenset({"5215511111111", "5215522222222"}))
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        yield ToolContext(settings=s, store=store, client=WhatsAppClient(s, http, store), rates=RATES, phone="5215512345678")


async def test_pedir_aprobacion_sends_to_all_approvers_only(ctx):
    folio = registrar_solicitud(ctx.store, ctx.phone, {"tipo_evento": "boda", "fecha": "2027-02-14", "oferta_mxn": 14000})
    await pedir_aprobacion(ctx.store, ctx.client, ctx.settings, folio)
    phones = sorted(o["phone"] for o in ctx.store.outbox())
    assert phones == ["5215511111111", "5215522222222"]
    body = ctx.store.outbox()[0]["body"]
    assert folio in body and "APROBAR" in body and "CONTRA" in body and "RECHAZAR" in body


def test_tool_definitions_names():
    names = {t["name"] for t in TOOL_DEFINITIONS}
    assert names == {"consultar_disponibilidad", "evaluar_oferta", "registrar_solicitud", "pedir_aprobacion"}
    for t in TOOL_DEFINITIONS:
        assert t["input_schema"]["type"] == "object"


async def test_run_tool_registrar_y_pedir(ctx):
    out = await run_tool("registrar_solicitud", {"tipo_evento": "boda", "fecha": "2027-02-14", "ciudad": "CDMX"}, ctx)
    assert out["folio"] == "L-0001"
    out2 = await run_tool("pedir_aprobacion", {"folio": "L-0001"}, ctx)
    assert out2["enviado"] is True


async def test_run_tool_pedir_aprobacion_other_clients_folio_rejected(ctx):
    ctx.store.create_request("5210000000000", {"tipo_evento": "bar"})
    out = await run_tool("pedir_aprobacion", {"folio": "L-0001"}, ctx)
    assert "error" in out and ctx.store.outbox() == []


async def test_run_tool_unknown(ctx):
    assert "error" in await run_tool("borrar_todo", {}, ctx)
