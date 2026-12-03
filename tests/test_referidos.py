"""Comisión a planners y venues (D-031): cada solicitud guarda quién recomendó al cliente."""
from app.config import Settings
from app.llm.prompt import build_system_prompt
from app.referral import extract_ref_code
from app.store import Store
from app.tools.registry import ToolContext, run_tool
from app.tools.requests import resumen
from tests.test_end_to_end import CLIENTE, make, post  # noqa: F401  (fixture make)


def test_extrae_codigo_del_texto_inicial():
    assert extract_ref_code("Hola, vengo de parte de REF-ANA01, quiero info") == "REF-ANA01"
    assert extract_ref_code("hola ref ana01") == "REF-ANA01"
    assert extract_ref_code("Hola, quiero contratar a Lalo") is None
    assert extract_ref_code("mi referencia es la boda") is None
    assert extract_ref_code(None) is None


def test_store_guarda_el_primer_codigo(tmp_path):
    s = Store(str(tmp_path / "b.db"))
    s.set_referral(CLIENTE, "REF-ANA01")
    s.set_referral(CLIENTE, "REF-OTRO9")
    assert s.get_referral(CLIENTE) == "REF-ANA01"
    s.delete_history(CLIENTE)
    assert s.get_referral(CLIENTE) is None


async def test_solicitud_lleva_el_codigo(tmp_path):
    s = Store(str(tmp_path / "b.db"))
    s.set_referral(CLIENTE, "REF-ANA01")
    ctx = ToolContext(settings=Settings(), store=s, client=None, rates={}, phone=CLIENTE)
    out = await run_tool("registrar_solicitud", {"tipo_evento": "boda", "fecha": "2027-05-08",
                                                 "referido": "REF-FALSO"}, ctx)
    data = s.get_request(out["folio"])["data"]
    assert data["referido"] == "REF-ANA01"


async def test_sin_codigo_guarda_como_supo(tmp_path):
    s = Store(str(tmp_path / "b.db"))
    ctx = ToolContext(settings=Settings(), store=s, client=None, rates={}, phone=CLIENTE)
    out = await run_tool("registrar_solicitud", {"tipo_evento": "boda", "fecha": "2027-05-08",
                                                 "como_supo": "Me lo recomendó mi wedding planner, Ana"}, ctx)
    data = s.get_request(out["folio"])["data"]
    assert "referido" not in data
    assert data["como_supo"] == "Me lo recomendó mi wedding planner, Ana"


def test_folio_a_lalo_muestra_quien_recomendo():
    txt = resumen("L-0001", CLIENTE, {"tipo_evento": "boda", "referido": "REF-ANA01",
                                     "como_supo": "Instagram"})
    assert "Recomendado por (comisión): REF-ANA01" in txt
    assert "Cómo supo de Lalo: Instagram" in txt


def test_prompt_pregunta_como_supo():
    p = build_system_prompt({"puede_decir_precio": "no", "eventos": {}}, Settings())
    assert "¿Cómo supo de Lalo?" in p


def test_webhook_guarda_codigo_del_primer_mensaje(make, fixture):  # noqa: F811
    client, store, fake = make()
    p = fixture("text")
    p["entry"][0]["changes"][0]["value"]["messages"][0]["text"]["body"] = "Hola, vengo de parte de REF-ANA01"
    post(client, p)
    assert store.get_referral(CLIENTE) == "REF-ANA01"
