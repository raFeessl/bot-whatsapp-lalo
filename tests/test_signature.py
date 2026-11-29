import hashlib
import hmac

from app.whatsapp.signature import verify_signature

SECRET = "s3cr3t"
BODY = b'{"object":"whatsapp_business_account"}'


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def test_signature_valid():
    assert verify_signature(BODY, sign(BODY), SECRET) is True


def test_signature_tampered_body():
    assert verify_signature(BODY + b" ", sign(BODY), SECRET) is False


def test_signature_missing_header():
    assert verify_signature(BODY, None, SECRET) is False
    assert verify_signature(BODY, "", SECRET) is False


def test_signature_empty_secret_rejects():
    assert verify_signature(BODY, sign(BODY), "") is False
