import pytest
from app.config import Settings
from app.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "bot.db"))


def test_mark_processed_once(store):
    assert store.mark_processed("wamid.1") is True
    assert store.mark_processed("wamid.1") is False


def test_history_append_only_order(store):
    store.append_message("5215500000000", "user", '[{"type":"text","text":"hola"}]')
    store.append_message("5215500000000", "assistant", '[{"type":"text","text":"buenas"}]')
    h = store.history("5215500000000")
    assert [m["role"] for m in h] == ["user", "assistant"]
    assert h[0]["content"] == [{"type": "text", "text": "hola"}]


def test_folio_sequence(store):
    assert store.create_request("521", {"tipo": "boda"}) == "L-0001"
    assert store.create_request("522", {"tipo": "bar"}) == "L-0002"
    r = store.get_request("L-0001")
    assert r["phone"] == "521" and r["data"] == {"tipo": "boda"} and r["status"] == "pendiente"
    store.set_request_status("L-0001", "contra", amount=15000)
    assert store.get_request("L-0001")["amount"] == 15000
    assert store.get_request("L-9999") is None


def test_opt_out_and_delete_history(store):
    store.append_message("521", "user", "[]")
    store.opt_out("521")
    store.delete_history("521")
    assert store.is_opted_out("521") is True
    assert store.history("521") == []
    assert store.is_opted_out("522") is False


def test_spend_accumulates_per_month(store):
    store.add_spend("2026-11", 1.5)
    store.add_spend("2026-11", 2.25)
    store.add_spend("2026-12", 9)
    assert store.spend("2026-11") == pytest.approx(3.75)
    assert store.spend("2027-01") == 0


def test_cap_alert_only_once(store):
    assert store.flag_cap_alert("2026-11") is True
    assert store.flag_cap_alert("2026-11") is False
    assert store.flag_cap_alert("2026-12") is True


def test_last_inbound_at(store):
    assert store.last_inbound_at("521") is None
    store.append_message("521", "user", "[]")
    assert store.last_inbound_at("521") is not None


def test_settings_dry_run_defaults_true(monkeypatch):
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.setenv("LALO_NUMBER", "+5215511111111")
    monkeypatch.setenv("RAFAEL_NUMBER", "5215522222222")
    s = Settings.from_env()
    assert s.dry_run is True
    assert s.fable_monthly_cap_usd == 12.0
    assert s.lalo_number == "5215511111111"
    assert s.approver_numbers == frozenset({"5215511111111"})
