import json

from app.tools.rates import load_rates


def test_sin_archivo_usa_las_tarifas_de_la_variable(tmp_path):
    raw = json.dumps({"puede_decir_precio": "lista", "eventos": {"boda": {"solo": {"lista_mxn": 14000, "minimo_mxn": 11500}}}})
    r = load_rates(str(tmp_path / "no-existe.json"), raw)
    assert r["eventos"]["boda"]["solo"]["lista_mxn"] == 14000


def test_el_archivo_manda_sobre_la_variable(tmp_path):
    f = tmp_path / "rates.json"
    f.write_text(json.dumps({"puede_decir_precio": "lista", "eventos": {"boda": {"lista_mxn": 1, "minimo_mxn": 1}}}))
    r = load_rates(str(f), json.dumps({"puede_decir_precio": "lista", "eventos": {}}))
    assert r["eventos"]["boda"]["lista_mxn"] == 1


def test_variable_invalida_no_inventa_precios(tmp_path):
    r = load_rates(str(tmp_path / "no.json"), "{roto")
    assert r == {"puede_decir_precio": "no", "eventos": {}}


def test_render_declara_la_variable_secreta_y_modo_en_vivo():
    y = open("render.yaml").read()
    assert "key: RATES_JSON" in y
    assert 'key: DRY_RUN\n        value: "false"' in y
