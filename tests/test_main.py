import hashlib
import hmac
import json

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.store import Store

SECRET = "s3cr3t"


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture
def ctx(tmp_path):
    seen = []

    async def handler(msg):
        seen.append(msg)

    s = Settings(app_secret=SECRET, verify_token="vtok", db_path=str(tmp_path / "b.db"))
    app = create_app(s, Store(s.db_path), handler)
    return TestClient(app), seen


def test_health(ctx):
    client, _ = ctx
    assert client.get("/health").json() == {"ok": True}


def test_verify_get_ok(ctx):
    client, _ = ctx
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "vtok", "hub.challenge": "123"})
    assert r.status_code == 200 and r.text == "123"


def test_verify_get_wrong_token_403(ctx):
    client, _ = ctx
    r = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "123"})
    assert r.status_code == 403


def test_post_bad_signature_401(ctx, fixture):
    client, seen = ctx
    body = json.dumps(fixture("text")).encode()
    r = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": "sha256=bad"})
    assert r.status_code == 401 and seen == []


def test_post_valid_returns_200_and_calls_handler_once(ctx, fixture):
    client, seen = ctx
    body = json.dumps(fixture("text")).encode()
    r = client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)})
    assert r.status_code == 200
    assert [m.id for m in seen] == ["wamid.text"]


def test_duplicate_delivery_processed_once(ctx, fixture):
    client, seen = ctx
    body = json.dumps(fixture("text")).encode()
    for _ in range(3):
        client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)})
    assert len(seen) == 1


def test_handler_error_does_not_break_webhook(tmp_path, fixture):
    async def boom(msg):
        raise RuntimeError("falla")

    s = Settings(app_secret=SECRET, db_path=str(tmp_path / "b.db"))
    client = TestClient(create_app(s, Store(s.db_path), boom))
    body = json.dumps(fixture("text")).encode()
    assert client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)}).status_code == 200
