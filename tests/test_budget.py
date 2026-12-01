from types import SimpleNamespace

import pytest

from app.budget import CAP_MESSAGE, Budget, cost_usd
from app.store import Store


def usage(i=0, o=0, cr=0, cw=0):
    return SimpleNamespace(input_tokens=i, output_tokens=o, cache_read_input_tokens=cr, cache_creation_input_tokens=cw)


def test_cost_known_usage():
    assert cost_usd(usage(i=1_000_000, o=100_000)) == pytest.approx(12.00)


def test_cost_cache_tokens():
    assert cost_usd(usage(cr=1_000_000)) == pytest.approx(0.20)
    assert cost_usd(usage(cw=1_000_000)) == pytest.approx(10.00)


def test_cost_handles_missing_fields():
    assert cost_usd(SimpleNamespace(input_tokens=1_000_000, output_tokens=0)) == pytest.approx(8.0)


def test_record_accumulates(tmp_path):
    b = Budget(Store(str(tmp_path / "b.db")), cap_usd=12)
    b.record("2026-11", usage(i=500_000))
    b.record("2026-11", usage(i=500_000))
    assert b.store.spend("2026-11") == pytest.approx(8.0)


def test_can_spend_false_at_cap(tmp_path):
    b = Budget(Store(str(tmp_path / "b.db")), cap_usd=12)
    assert b.can_spend("2026-11") is True
    b.record("2026-11", usage(i=1_000_000, o=100_000))
    assert b.can_spend("2026-11") is False
    assert b.can_spend("2026-12") is True


def test_cap_alert_sent_once(tmp_path):
    b = Budget(Store(str(tmp_path / "b.db")), cap_usd=1)
    assert b.should_alert("2026-11") is True
    assert b.should_alert("2026-11") is False


def test_cap_message_is_human():
    assert "persona" in CAP_MESSAGE
