from app.whatsapp.parse import parse_webhook


def one(fixture, name):
    msgs = parse_webhook(fixture(name))
    assert len(msgs) == 1
    return msgs[0]


def test_text(fixture):
    m = one(fixture, "text")
    assert (m.kind, m.from_, m.id) == ("text", "5215512345678", "wamid.text")
    assert m.text.startswith("Hola")


def test_audio_file_not_voice(fixture):
    m = one(fixture, "audio")
    assert (m.kind, m.media_id, m.mime, m.voice) == ("audio", "MEDIA_AUDIO", "audio/mpeg", False)


def test_voice_note(fixture):
    m = one(fixture, "voice")
    assert (m.kind, m.voice, m.mime) == ("audio", True, "audio/ogg; codecs=opus")


def test_image_caption(fixture):
    m = one(fixture, "image")
    assert (m.kind, m.media_id, m.caption) == ("image", "MEDIA_IMG", "Así es el salón")


def test_video(fixture):
    m = one(fixture, "video")
    assert (m.kind, m.media_id, m.mime, m.caption) == ("video", "MEDIA_VID", "video/mp4", "El escenario")


def test_document_filename(fixture):
    m = one(fixture, "document")
    assert (m.kind, m.filename, m.mime) == ("document", "bases.pdf", "application/pdf")


def test_sticker(fixture):
    m = one(fixture, "sticker")
    assert (m.kind, m.media_id, m.mime) == ("sticker", "MEDIA_STK", "image/webp")


def test_location(fixture):
    m = one(fixture, "location")
    assert m.kind == "location"
    assert m.location == {"latitude": 19.4326, "longitude": -99.1332,
                          "name": "Salón Reforma", "address": "Av. Reforma 1, CDMX"}


def test_contacts(fixture):
    m = one(fixture, "contacts")
    assert m.kind == "contacts"
    assert m.contacts[0]["name"]["formatted_name"] == "Ana Pérez"


def test_interactive_button_reply_text(fixture):
    m = one(fixture, "interactive")
    assert (m.kind, m.text, m.reply_to) == ("interactive", "Sí, me interesa", "wamid.prev")


def test_template_button_is_interactive(fixture):
    m = one(fixture, "button")
    assert (m.kind, m.text) == ("interactive", "Ver fechas")


def test_reaction(fixture):
    m = one(fixture, "reaction")
    assert (m.kind, m.text, m.reply_to) == ("reaction", "👍", "wamid.prev")


def test_unsupported(fixture):
    assert one(fixture, "unsupported").kind == "unsupported"


def test_status_payload_yields_nothing(fixture):
    assert parse_webhook(fixture("status")) == []


def test_garbage_payload_yields_nothing():
    assert parse_webhook({}) == []
    assert parse_webhook({"entry": [{"changes": [{"value": None}]}]}) == []


def test_from_user_id_fallback(fixture):
    p = fixture("text")
    msg = p["entry"][0]["changes"][0]["value"]["messages"][0]
    del msg["from"]
    msg["from_user_id"] = "BSUID.1"
    assert parse_webhook(p)[0].from_ == "BSUID.1"
