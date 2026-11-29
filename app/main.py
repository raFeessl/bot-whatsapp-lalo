"""Aplicación FastAPI: verificación y recepción del webhook de WhatsApp."""
from __future__ import annotations

import logging
from typing import Awaitable, Callable

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from app.config import Settings
from app.store import Store
from app.whatsapp.parse import InboundMessage, parse_webhook
from app.whatsapp.signature import verify_signature

log = logging.getLogger(__name__)
Handler = Callable[[InboundMessage], Awaitable[None]]


def create_app(settings: Settings, store: Store, handler: Handler) -> FastAPI:
    app = FastAPI(title="Asistente de contrataciones de Lalo Hernández")

    async def _safe(msg: InboundMessage) -> None:
        try:
            await handler(msg)
        except Exception:  # un mensaje que falla no debe tumbar el servicio
            log.exception("Error procesando %s de tipo %s", msg.id, msg.kind)

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.get("/webhook")
    async def verify(request: Request):
        q = request.query_params
        if (q.get("hub.mode") == "subscribe" and settings.verify_token
                and q.get("hub.verify_token") == settings.verify_token):
            return PlainTextResponse(q.get("hub.challenge", ""))
        raise HTTPException(status_code=403)

    @app.post("/webhook")
    async def receive(request: Request, background: BackgroundTasks):
        body = await request.body()
        if not verify_signature(body, request.headers.get("X-Hub-Signature-256"), settings.app_secret):
            raise HTTPException(status_code=401)
        try:
            payload = await request.json()
        except ValueError:
            return {"ok": True}
        for msg in parse_webhook(payload):
            if store.mark_processed(msg.id):
                background.add_task(_safe, msg)
        return {"ok": True}

    return app
