"""Cliente mínimo de WhatsApp Cloud API: descargar media y enviar texto.

En modo simulación (dry_run) nunca se llama a la red: el mensaje queda en la bandeja
de salida local para revisarlo.
"""
from __future__ import annotations

import logging

import httpx

from app.config import Settings
from app.store import Store

log = logging.getLogger(__name__)
GRAPH = "https://graph.facebook.com"
MAX_TEXT = 4096


class MediaUnavailable(Exception):
    """No se pudo descargar el archivo que mandó el cliente."""


class WhatsAppClient:
    def __init__(self, settings: Settings, http: httpx.AsyncClient, store: Store):
        self.s = settings
        self.http = http
        self.store = store

    @property
    def _auth(self) -> dict:
        return {"Authorization": f"Bearer {self.s.whatsapp_token}"}

    async def download_media(self, media_id: str) -> tuple[bytes, str]:
        try:
            meta = await self.http.get(f"{GRAPH}/{self.s.graph_api_version}/{media_id}", headers=self._auth)
            meta.raise_for_status()
            info = meta.json()
            blob = await self.http.get(info["url"], headers=self._auth)
            blob.raise_for_status()
            return blob.content, info.get("mime_type", "")
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise MediaUnavailable(str(exc)) from exc

    async def send_text(self, to: str, body: str) -> dict:
        if self.s.dry_run:
            self.store.add_outbox(to, body)
            return {"dry_run": True}
        r = await self.http.post(
            f"{GRAPH}/{self.s.graph_api_version}/{self.s.phone_number_id}/messages",
            headers=self._auth,
            json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": body}},
        )
        r.raise_for_status()
        return r.json()
