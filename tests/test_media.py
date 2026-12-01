import base64
import subprocess

import httpx
import pytest
import respx

from app.config import Settings
from app.media.convert import to_content_blocks
from app.media.video import MediaTooLarge, extract_video
from app.store import Store
from app.whatsapp.client import MediaUnavailable, WhatsAppClient
from app.whatsapp.parse import InboundMessage

GROQ = "https://api.groq.com/openai/v1/audio/transcriptions"


def make_video(path, seconds=3):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=160x120:rate=10:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    return path.read_bytes()


def m(kind, **kw):
    return InboundMessage(id="x", from_="521", timestamp="0", kind=kind, **kw)


class FakeWA:
    def __init__(self, data=b"", mime="", fail=False):
        self.data, self.mime, self.fail = data, mime, fail

    async def download_media(self, media_id):
        if self.fail:
            raise MediaUnavailable("404")
        return self.data, self.mime


@pytest.fixture
def s(tmp_path):
    return Settings(groq_api_key="GK", db_path=str(tmp_path / "b.db"))


async def blocks(msg, wa, s):
    async with httpx.AsyncClient() as http:
        return await to_content_blocks(msg, wa, s, http)


async def test_text_block(s):
    assert await blocks(m("text", text="hola"), FakeWA(), s) == [{"type": "text", "text": "hola"}]


async def test_image_block_with_caption(s):
    out = await blocks(m("image", media_id="I", caption="el salón"), FakeWA(b"JPG", "image/jpeg"), s)
    assert out[0] == {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                   "data": base64.b64encode(b"JPG").decode()}}
    assert out[1] == {"type": "text", "text": "el salón"}


async def test_webp_sticker_is_image_block(s):
    out = await blocks(m("sticker", media_id="S"), FakeWA(b"WEBP", "image/webp"), s)
    assert out[0]["type"] == "image" and out[0]["source"]["media_type"] == "image/webp"


async def test_pdf_document_block(s):
    out = await blocks(m("document", media_id="D", filename="bases.pdf"), FakeWA(b"%PDF", "application/pdf"), s)
    assert out[0]["type"] == "document" and out[0]["source"]["media_type"] == "application/pdf"


async def test_other_document_described_as_text(s):
    out = await blocks(m("document", media_id="D", filename="rider.docx"),
                       FakeWA(b"PK", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"), s)
    assert out[0]["type"] == "text" and "rider.docx" in out[0]["text"]


@respx.mock
async def test_voice_note_transcribed(s):
    route = respx.post(GROQ).mock(return_value=httpx.Response(200, json={"text": "Quiero a Lalo el 14 de febrero"}))
    out = await blocks(m("audio", media_id="A", voice=True), FakeWA(b"OGG", "audio/ogg; codecs=opus"), s)
    assert out == [{"type": "text", "text": "[Nota de voz transcrita]: Quiero a Lalo el 14 de febrero"}]
    req = route.calls[0].request
    assert req.headers["Authorization"] == "Bearer GK"
    assert b"whisper-large-v3-turbo" in req.content


@respx.mock
async def test_audio_file_label(s):
    respx.post(GROQ).mock(return_value=httpx.Response(200, json={"text": "canción"}))
    out = await blocks(m("audio", media_id="A", voice=False), FakeWA(b"MP3", "audio/mpeg"), s)
    assert out[0]["text"].startswith("[Audio transcrito]")


def test_video_frames_and_audio(tmp_path):
    frames, audio = extract_video(make_video(tmp_path / "v.mp4"), max_frames=4)
    assert len(frames) == 4 and all(f[:2] == b"\xff\xd8" for f in frames)
    assert audio and audio[:4] == b"OggS"


def test_video_too_long_raises(tmp_path):
    with pytest.raises(MediaTooLarge):
        extract_video(make_video(tmp_path / "v.mp4", seconds=4), max_seconds=2)


@respx.mock
async def test_video_blocks(s, tmp_path):
    respx.post(GROQ).mock(return_value=httpx.Response(200, json={"text": "así suena el lugar"}))
    out = await blocks(m("video", media_id="V", caption="escenario"), FakeWA(make_video(tmp_path / "v.mp4"), "video/mp4"), s)
    kinds = [b["type"] for b in out]
    assert kinds.count("image") == 4
    assert any("así suena el lugar" in b.get("text", "") for b in out)
    assert any(b.get("text") == "escenario" for b in out)


async def test_download_failure_raises_media_unavailable(s):
    with pytest.raises(MediaUnavailable):
        await blocks(m("image", media_id="I"), FakeWA(fail=True), s)


async def test_location_has_maps_link(s):
    out = await blocks(m("location", location={"latitude": 19.4326, "longitude": -99.1332,
                                              "name": "Salón Reforma", "address": "Av. Reforma 1"}), FakeWA(), s)
    t = out[0]["text"]
    assert "Salón Reforma" in t and "Av. Reforma 1" in t and "https://maps.google.com/?q=19.4326,-99.1332" in t


async def test_contacts_text(s):
    out = await blocks(m("contacts", contacts=[{"name": {"formatted_name": "Ana Pérez"},
                                                "phones": [{"phone": "+52 55 1111 2222"}]}]), FakeWA(), s)
    assert "Ana Pérez" in out[0]["text"] and "+52 55 1111 2222" in out[0]["text"]


async def test_reaction_text(s):
    out = await blocks(m("reaction", text="👍"), FakeWA(), s)
    assert out == [{"type": "text", "text": "[Reaccionó con 👍 a un mensaje]"}]


async def test_unsupported_text(s):
    out = await blocks(m("unsupported"), FakeWA(), s)
    assert "no se puede leer" in out[0]["text"]
