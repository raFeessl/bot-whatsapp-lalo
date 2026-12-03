"""Tabla de tarifas por formato, recargos por fecha y cotización (propuesta de Precios y Rentabilidad, 2026-12-03)."""
import json
from datetime import date

from app.config import Settings
from app.llm.prompt import build_system_prompt
from app.tools.rates import cotizar, evaluar_oferta, precio_publico, recargo_pct

RATES = {
    "puede_decir_precio": "lista",
    "anticipo_pct": 50,
    "hora_extra_mxn": {"solo": 4000, "duo": 7000, "ensamble": 16000},
    "viaticos": "Fuera de CDMX el cliente cubre transporte y hospedaje.",
    "recargos": [
        {"fechas": ["12-24", "12-25", "12-31", "01-01"], "pct": 50},
        {"rango": ["12-01", "12-23"], "dias": ["vie", "sab"], "pct": 20},
        {"urgente_dias": 10, "pct": 15},
    ],
    "eventos": {
        "boda": {"solo": {"lista_mxn": 20000, "minimo_mxn": 15000, "duracion_min": 90},
                 "duo": {"lista_mxn": 32000, "minimo_mxn": 25000, "duracion_min": 120}},
        "benefico": {"siempre_lalo": True},
        "bar": {"lista_mxn": 8000, "minimo_mxn": 5000},
    },
}
HOY = date(2026, 12, 3)


def test_recargo_fecha_fija():
    assert recargo_pct("2026-12-24", RATES, HOY) == 50


def test_recargo_viernes_de_diciembre():
    assert recargo_pct("2026-12-11", RATES, HOY) == 35      # viernes, a 8 días: también urgente (20 + 15)
    assert recargo_pct("2026-12-18", RATES, HOY) == 20      # viernes, a 15 días
    assert recargo_pct("2026-12-16", RATES, HOY) == 0       # miércoles


def test_recargos_se_suman():
    assert recargo_pct("2026-12-11", RATES, date(2026, 12, 5)) == 35  # viernes dic + urgente


def test_urgente():
    assert recargo_pct("2027-03-10", RATES, date(2027, 3, 3)) == 15
    assert recargo_pct("2027-03-30", RATES, date(2027, 3, 3)) == 0


def test_fecha_invalida_sin_recargo():
    assert recargo_pct("mañana", RATES, HOY) == 0


def test_evaluar_por_formato():
    assert evaluar_oferta("boda", 30000, RATES, formato="duo")["resultado"] == "abajo_de_lista"
    assert evaluar_oferta("boda", 20000, RATES, formato="solo")["resultado"] == "cubre_lista"
    assert evaluar_oferta("boda", 20000, RATES, formato="duo")["resultado"] == "no_alcanza"


def test_sin_formato_pide_formato():
    assert evaluar_oferta("boda", 20000, RATES) == {"resultado": "falta_formato"}
    assert cotizar("boda", None, "2027-06-12", RATES, HOY) == {"precio": "falta_formato"}
    assert cotizar("boda", "", "2027-06-12", RATES, HOY) == {"precio": "falta_formato"}


def test_navidad_en_viernes_no_suma_recargo_de_viernes():
    assert date(2026, 12, 25).weekday() == 4
    assert recargo_pct("2026-12-25", RATES, date(2026, 11, 1)) == 50
    assert recargo_pct("2026-12-25", RATES, date(2026, 12, 20)) == 65  # con urgente sí se suma


def test_evaluar_con_recargo_sube_lista_y_minimo():
    # 31 dic: +50 % → lista 30,000, mínimo 22,500
    assert evaluar_oferta("boda", 20000, RATES, formato="solo", fecha="2026-12-31", hoy=date(2026, 11, 1))["resultado"] == "no_alcanza"
    assert evaluar_oferta("boda", 25000, RATES, formato="solo", fecha="2026-12-31", hoy=date(2026, 11, 1))["resultado"] == "abajo_de_lista"
    assert evaluar_oferta("boda", 30000, RATES, formato="solo", fecha="2026-12-31", hoy=date(2026, 11, 1))["resultado"] == "cubre_lista"


def test_benefico_siempre_a_lalo():
    assert evaluar_oferta("benefico", 0, RATES) == {"resultado": "consultar_lalo"}


def test_formato_inexistente_sin_tarifa():
    assert evaluar_oferta("boda", 99999, RATES, formato="ensamble") == {"resultado": "sin_tarifa"}


def test_tarifa_plana_sigue_funcionando():
    assert evaluar_oferta("bar", 6000, RATES)["resultado"] == "abajo_de_lista"


def test_evaluar_nunca_da_montos():
    for m in (10000, 20000, 40000):
        out = json.dumps(evaluar_oferta("boda", m, RATES, formato="duo", fecha="2026-12-24", hoy=HOY))
        for secreto in ("15000", "25000", "22500", "37500"):
            assert secreto not in out


def test_cotizar_con_recargo_y_hora_extra():
    c = cotizar("boda", "solo", "2026-12-24", RATES, HOY)
    assert c == {"precio_lista_mxn": 30000, "recargo_pct": 50, "duracion_min": 90, "hora_extra_mxn": 4000}


def test_cotizar_nunca_da_minimo():
    out = json.dumps(cotizar("boda", "duo", "2026-12-24", RATES, HOY))
    assert "25000" not in out and "37500" not in out and "minimo" not in out


def test_cotizar_respeta_no_decir_precio():
    r = dict(RATES, puede_decir_precio="no")
    assert cotizar("boda", "solo", "2026-12-24", r, HOY) == {"precio": "lo_da_lalo"}


def test_cotizar_sin_tarifa():
    assert cotizar("festival", "solo", "2027-01-20", RATES, HOY) == {"precio": "sin_tarifa"}


def test_precio_publico_por_formato():
    assert precio_publico("boda", RATES, formato="duo") == "$32,000 MXN (120 min)"


def test_prompt_lista_formatos_recargos_y_horas_extra():
    p = build_system_prompt(RATES, Settings())
    assert "Precio público para boda (duo): $32,000 MXN (120 min)" in p
    assert "Hora adicional (ensamble): $16,000 MXN" in p
    assert "recargo" in p.lower() and "cotizar" in p
    for secreto in ("15,000", "25,000", "15000", "25000"):
        assert secreto not in p


def test_cotizar_en_modo_desde_no_da_precio_exacto():
    r = dict(RATES, puede_decir_precio="desde")
    c = cotizar("boda", "solo", "2026-12-24", r, HOY)
    assert c == {"precio_desde_mxn": 30000, "recargo_pct": 50, "duracion_min": 90, "hora_extra_mxn": 4000}


async def test_run_tool_cotizar(tmp_path):
    from app.config import Settings
    from app.store import Store
    from app.tools.registry import ToolContext, run_tool
    ctx = ToolContext(settings=Settings(), store=Store(str(tmp_path / "b.db")), client=None, rates=RATES,
                      phone="5215500000000")
    out = await run_tool("cotizar", {"tipo_evento": "boda", "formato": "duo", "fecha": "2027-06-12"}, ctx)
    assert out["precio_lista_mxn"] == 32000 and "minimo" not in json.dumps(out)


async def test_falta_formato_no_gasta_la_evaluacion(tmp_path):
    from app.config import Settings
    from app.store import Store
    from app.tools.registry import ToolContext, run_tool
    ctx = ToolContext(settings=Settings(), store=Store(str(tmp_path / "b.db")), client=None, rates=RATES,
                      phone="5215500000000")
    assert (await run_tool("evaluar_oferta", {"tipo_evento": "boda", "monto_mxn": 30000}, ctx))["resultado"] == "falta_formato"
    out = await run_tool("evaluar_oferta", {"tipo_evento": "boda", "formato": "duo", "monto_mxn": 30000}, ctx)
    assert out["resultado"] == "abajo_de_lista"
