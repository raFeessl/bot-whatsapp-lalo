"""Punta a punta en modo simulación: webhook firmado -> manejador -> bandeja de salida."""
import hashlib
import hmac
import json

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import Settings
from app.handler import build_app
from tests.test_agent import Block, FakeAnthropic, resp

SECRET = "s3cr3t"
CLIENTE = "5215512345678"
MEDIA_KINDS = ["text", "audio", "voice", "image", "video", "document", "sticker", "location",
               "contacts", "interactive", "button", "reaction", "unsupported"]


def sign(body):
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


@pytest.fixture
def make(tmp_path):
    def _make(n_replies=50):
        s = Settings(app_secret=SECRET, db_path=str(tmp_path / "b.db"), graph_api_version="vT",
                     whatsapp_token="T", lalo_number="5215511111111", rafael_number="5215522222222",
                     privacy_url="https://lalohernandez.com/privacidad", rates_path=str(tmp_path / "none.json"))
        fake = FakeAnthropic([resp([Block(type="text", text="Respuesta del asistente")]) for _ in range(n_replies)])
        app, store = build_app(s, anthropic=fake)
        return TestClient(app), store, fake
    return _make


def post(client, payload):
    body = json.dumps(payload).encode()
    return client.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body)})


def video_bytes(tmp_path):
    from tests.test_media import make_video
    return make_video(tmp_path / "v.mp4")


@respx.mock
@pytest.mark.parametrize("kind", MEDIA_KINDS)
def test_every_media_type_gets_a_reply(make, fixture, kind, tmp_path):
    mime = {"audio": "audio/mpeg", "voice": "audio/ogg", "image": "image/jpeg", "video": "video/mp4",
            "document": "application/pdf", "sticker": "image/webp"}.get(kind)
    data = video_bytes(tmp_path) if kind == "video" else b"DATA"
    respx.get(url__regex=r"https://graph\.facebook\.com/vT/MEDIA_.*").mock(
        return_value=httpx.Response(200, json={"url": "https://cdn.example/f", "mime_type": mime}))
    respx.get("https://cdn.example/f").mock(return_value=httpx.Response(200, content=data))
    respx.post("https://api.groq.com/openai/v1/audio/transcriptions").mock(
        return_value=httpx.Response(200, json={"text": "transcripción"}))
    client, store, fake = make()
    assert post(client, fixture(kind)).status_code == 200
    bodies = [o["body"] for o in store.outbox(CLIENTE)]
    assert "Respuesta del asistente" in bodies
    assert len(fake.calls) == 1


def test_no_real_messages_in_dry_run(make, fixture):
    with respx.mock(assert_all_called=False) as router:
        sendroute = router.post(url__regex=r".*/messages$")
        client, store, fake = make()
        post(client, fixture("text"))
        assert not sendroute.called


def test_baja_stops_everything(make, fixture):
    client, store, fake = make()
    p = fixture("text")
    p["entry"][0]["changes"][0]["value"]["messages"][0]["text"]["body"] = "BAJA"
    post(client, p)
    p2 = fixture("text")
    p2["entry"][0]["changes"][0]["value"]["messages"][0]["id"] = "wamid.2"
    post(client, p2)
    assert fake.calls == []
    assert len(store.outbox(CLIENTE)) == 1


def test_media_failure_polite_reply(make, fixture):
    with respx.mock:
        respx.get(url__regex=r"https://graph\.facebook\.com/.*").mock(return_value=httpx.Response(500))
        client, store, fake = make()
        post(client, fixture("image"))
    bodies = [o["body"] for o in store.outbox(CLIENTE)]
    assert any("No pude abrir tu archivo" in b for b in bodies)
    assert fake.calls == []


def test_long_reply_split(make, fixture, monkeypatch):
    client, store, fake = make()
    fake.responses = [resp([Block(type="text", text="a" * 5000)])]
    post(client, fixture("text"))
    parts = [o["body"] for o in store.outbox(CLIENTE) if o["body"].startswith("a")]
    assert len(parts) == 2 and all(len(p) <= 4096 for p in parts)
