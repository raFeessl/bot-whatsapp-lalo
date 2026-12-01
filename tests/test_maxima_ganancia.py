"""Regla de Rafael (2026-12-01): el bot negocia buscando la máxima ganancia para Lalo."""
import json

from app.config import Settings
from app.llm.prompt import build_system_prompt
from app.tools.rates import evaluar_oferta

RATES = {"puede_decir_precio": "lista", "anticipo_pct": 50,
         "hora_extra_mxn": 4000, "viaticos": "Fuera de CDMX el cliente cubre transporte, hospedaje y alimentos.",
         "eventos": {"boda": {"lista_mxn": 18000, "minimo_mxn": 13500, "duracion_min": 90},
                     "bar": {"lista_mxn": None, "minimo_mxn": 3000, "duracion_min": None}}}


def test_oferta_que_cubre_la_lista():
    assert evaluar_oferta("boda", 18000, RATES) == {"resultado": "cubre_lista"}
    assert evaluar_oferta("boda", 25000, RATES) == {"resultado": "cubre_lista"}


def test_oferta_entre_minimo_y_lista_pide_subir():
    assert evaluar_oferta("boda", 14000, RATES) == {"resultado": "abajo_de_lista"}


def test_oferta_bajo_minimo():
    assert evaluar_oferta("boda", 13499, RATES) == {"resultado": "no_alcanza"}


def test_sin_lista_solo_compara_minimo():
    assert evaluar_oferta("bar", 3000, RATES) == {"resultado": "alcanza"}


def test_resultado_nunca_trae_montos():
    for monto in (9000, 14000, 18000):
        out = json.dumps(evaluar_oferta("boda", monto, RATES))
        assert "13500" not in out and "18000" not in out


def test_prompt_negocia_a_la_alza():
    p = build_system_prompt(RATES, Settings()).lower()
    assert "abre siempre con el precio de lista" in p
    assert "nunca ofreces descuento" in p
    assert "abajo_de_lista" in p and "cubre_lista" in p
    assert "extras" in p


def test_prompt_incluye_extras_publicos():
    p = build_system_prompt(RATES, Settings())
    assert "Hora adicional: $4,000 MXN" in p
    assert "Viáticos: Fuera de CDMX el cliente cubre transporte, hospedaje y alimentos." in p
    assert "13500" not in p and "13,500" not in p


def test_prompt_sin_extras_no_inventa():
    p = build_system_prompt({"puede_decir_precio": "no", "eventos": {}}, Settings())
    assert "Hora adicional" not in p and "Viáticos:" not in p
