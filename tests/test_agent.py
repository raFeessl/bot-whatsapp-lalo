import json
from types import SimpleNamespace

import httpx
import pytest

from app.budget import CAP_MESSAGE, Budget
from app.config import Settings
from app.llm.agent import MODEL, REFUSAL_TEXT, Agent
from app.llm.prompt import build_system_prompt
from app.store import Store
from app.tools.registry import ToolContext
from app.whatsapp.client import WhatsAppClient

RATES = {"puede_decir_precio": "desde", "anticipo_pct": 50, "bio_corta": "Cantautor de CDMX.",
         "eventos": {"boda": {"lista_mxn": 18000, "minimo_mxn": 13500, "duracion_min": 90}}}
CLIENTE, RAFA, LALO = "5215512345678", "5215522222222", "5215511111111"


class Block:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def to_dict(self):
        return dict(self.__dict__)


def resp(blocks, stop="end_turn", i=1000, o=100):
    return SimpleNamespace(content=blocks, stop_reason=stop, stop_details=None,
                           usage=SimpleNamespace(input_tokens=i, output_tokens=o,
                                                 cache_read_input_tokens=0, cache_creation_input_tokens=0))


class FakeAnthropic:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(json.loads(json.dumps(kwargs, default=str)))
        return self.responses.pop(0)


@pytest.fixture
async def deps(tmp_path):
    s = Settings(db_path=str(tmp_path / "b.db"), lalo_number=LALO, rafael_number=RAFA)
    store = Store(s.db_path)
    async with httpx.AsyncClient() as http:
        wa = WhatsAppClient(s, http, store)
        yield s, store, wa, ToolContext(settings=s, store=store, client=wa, rates=RATES, phone=CLIENTE)


def agent(deps, fake, cap=12.0):
    s, store, wa, ctx = deps
    return Agent(anthropic=fake, store=store, budget=Budget(store, cap), client=wa, settings=s, rates=RATES)


TEXT_IN = [{"type": "text", "text": "¿Lalo está libre el 14 de febrero para mi boda?"}]


async def test_no_thinking_param_and_auto_tool_choice(deps):
    fake = FakeAnthropic([resp([Block(type="text", text="¡Hola! Con gusto te ayudo.")])])
    out = await agent(deps, fake).reply(CLIENTE, TEXT_IN, deps[3])
    assert out == "¡Hola! Con gusto te ayudo."
    kw = fake.calls[0]
    assert kw["model"] == MODEL == "claude-fable-5-2"
    assert "thinking" not in kw
    assert kw["tool_choice"] == {"type": "auto"}
    assert kw["fallbacks"] == "default"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert kw["output_config"] == {"effort": "medium"}
    assert kw["messages"][-1] == {"role": "user", "content": TEXT_IN}


async def test_tool_loop_calls_evaluar_oferta(deps):
    fake = FakeAnthropic([
        resp([Block(type="thinking", thinking="", signature="sig"),
              Block(type="tool_use", id="tu1", name="evaluar_oferta", input={"tipo_evento": "boda", "monto_mxn": 9000})],
             stop="tool_use"),
        resp([Block(type="text", text="Lo consulto con Lalo.")]),
    ])
    out = await agent(deps, fake).reply(CLIENTE, TEXT_IN, deps[3])
    assert out == "Lo consulto con Lalo."
    second = fake.calls[1]["messages"]
    assert second[-2]["role"] == "assistant" and second[-2]["content"][0]["type"] == "thinking"
    tr = second[-1]["content"][0]
    assert tr["type"] == "tool_result" and tr["tool_use_id"] == "tu1"
    assert json.loads(tr["content"]) == {"resultado": "no_alcanza"}


async def test_history_is_append_only(deps):
    fake = FakeAnthropic([resp([Block(type="text", text="uno")]), resp([Block(type="text", text="dos")])])
    a = agent(deps, fake)
    await a.reply(CLIENTE, TEXT_IN, deps[3])
    await a.reply(CLIENTE, [{"type": "text", "text": "¿y el 15?"}], deps[3])
    first, second = fake.calls[0]["messages"], fake.calls[1]["messages"]
    assert second[:len(first)] == first
    assert second[len(first)] == {"role": "assistant", "content": [{"type": "text", "text": "uno"}]}


async def test_refusal_returns_fixed_text_and_alerts(deps):
    s, store, wa, ctx = deps
    fake = FakeAnthropic([resp([], stop="refusal")])
    out = await agent(deps, fake).reply(CLIENTE, TEXT_IN, ctx)
    assert out == REFUSAL_TEXT
    assert any(CLIENTE in o["body"] for o in store.outbox(RAFA))


async def test_budget_blocked_skips_api_call(deps):
    s, store, wa, ctx = deps
    store.add_spend(__import__("app.budget", fromlist=["x"]).current_month(), 12.0)
    fake = FakeAnthropic([])
    a = agent(deps, fake)
    assert await a.reply(CLIENTE, TEXT_IN, ctx) == CAP_MESSAGE
    assert await a.reply(CLIENTE, TEXT_IN, ctx) == CAP_MESSAGE
    assert fake.calls == []
    assert len(store.outbox(RAFA)) == 1


async def test_spend_recorded(deps):
    s, store, wa, ctx = deps
    fake = FakeAnthropic([resp([Block(type="text", text="ok")], i=1_000_000, o=0)])
    await agent(deps, fake).reply(CLIENTE, TEXT_IN, ctx)
    assert store.spend(__import__("app.budget", fromlist=["x"]).current_month()) == pytest.approx(8.0)


async def test_max_tool_rounds(deps):
    loop = resp([Block(type="tool_use", id="t", name="consultar_disponibilidad", input={"fecha": "2027-02-14"})], stop="tool_use")
    fake = FakeAnthropic([loop] * 6)
    out = await agent(deps, fake).reply(CLIENTE, TEXT_IN, deps[3])
    assert len(fake.calls) == 6 and "Lalo" in out


def test_system_prompt_has_no_minimum():
    p = build_system_prompt(RATES, Settings())
    assert "13500" not in p and "13,500" not in p
    assert "desde $18,000 MXN" in p
    assert "Cantautor de CDMX." in p
    assert "nunca" in p.lower()
