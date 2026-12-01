"""Verificación de la firma X-Hub-Signature-256 de los webhooks de Meta."""
import hashlib
import hmac


def verify_signature(body: bytes, header: str | None, app_secret: str) -> bool:
    if not header or not app_secret or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header[len("sha256="):])
