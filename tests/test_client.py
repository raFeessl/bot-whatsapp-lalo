import httpx
import pytest
import respx

from app.config import Settings
from app.store import Store
from app.whatsapp.client import WhatsAppClient


@pytest.fixture
def settings(tmp_path):
    return Settings(whatsapp_token="TOK", phone_number_id="PNID", graph_api_version="vTEST",
                    db_path=str(tmp_path / "b.db"))


@respx.mock(assert_all_mocked=True)
async def test_send_text_dry_run_makes_no_http_call(settings):
    store = Store(settings.db_path)
    async with httpx.AsyncClient() as http:
        wa = WhatsAppClient(settings, http, store)
        assert await wa.send_text("5215512345678", "hola") == {"dry_run": True}
    assert store.outbox() == [{"phone": "5215512345678", "body": "hola"}]


@respx.mock
async def test_send_text_live_posts_message(settings):
    from dataclasses import replace
    live = replace(settings, dry_run=False)
    route = respx.post("https://graph.facebook.com/vTEST/PNID/messages").mock(
        return_value=httpx.Response(200, json={"messages": [{"id": "wamid.out"}]}))
    async with httpx.AsyncClient() as http:
        await WhatsAppClient(live, http, Store(live.db_path)).send_text("521", "hola")
    sent = route.calls[0].request
    assert sent.headers["Authorization"] == "Bearer TOK"
    import json
    assert json.loads(sent.content) == {"messaging_product": "whatsapp", "to": "521", "type": "text",
                                        "text": {"body": "hola"}}


@respx.mock
async def test_download_media_two_step(settings):
    respx.get("https://graph.facebook.com/vTEST/MEDIA1").mock(
        return_value=httpx.Response(200, json={"url": "https://lookaside.example/abc", "mime_type": "image/jpeg"}))
    respx.get("https://lookaside.example/abc").mock(return_value=httpx.Response(200, content=b"JPEG"))
    async with httpx.AsyncClient() as http:
        data, mime = await WhatsAppClient(settings, http, Store(settings.db_path)).download_media("MEDIA1")
    assert (data, mime) == (b"JPEG", "image/jpeg")


@respx.mock
async def test_download_media_error_raises(settings):
    from app.whatsapp.client import MediaUnavailable
    respx.get("https://graph.facebook.com/vTEST/MEDIA1").mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as http:
        with pytest.raises(MediaUnavailable):
            await WhatsAppClient(settings, http, Store(settings.db_path)).download_media("MEDIA1")
