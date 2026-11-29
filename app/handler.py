"""Une todo: orden fijo aprobaciones -> privacidad -> media -> agente -> envío."""
from __future__ import annotations

import logging

import httpx

from app.approvals import handle_approval
from app.budget import Budget
from app.config import Settings
from app.llm.agent import Agent
from app.main import create_app
from app.media.convert import to_content_blocks
from app.media.video import MediaTooLarge
from app.privacy import handle_privacy
from app.store import Store
from app.tools.rates import load_rates
from app.tools.registry import ToolContext
from app.whatsapp.client import MAX_TEXT, MediaUnavailable, WhatsAppClient
from app.whatsapp.parse import InboundMessage

log = logging.getLogger(__name__)
MEDIA_FAIL = "No pude abrir tu archivo. ¿Me lo describes con palabras o lo mandas de nuevo?"
MEDIA_TOO_BIG = "Tu video es muy largo para revisarlo aquí. ¿Me mandas uno de menos de 3 minutos o me cuentas qué muestra?"


def split_text(text: str, limit: int = MAX_TEXT) -> list[str]:
    parts, rest = [], text
    while len(rest) > limit:
        cut = rest.rfind("\n", 0, limit)
        cut = cut if cut > limit // 2 else limit
        parts.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest:
        parts.append(rest)
    return parts


def build_app(settings: Settings, anthropic=None):
    store = Store(settings.db_path)
    budget = Budget(store, settings.fable_monthly_cap_usd)
    if anthropic is None:
        import anthropic as sdk
        anthropic = sdk.AsyncAnthropic(api_key=settings.anthropic_api_key or None)

    async def handle(msg: InboundMessage) -> None:
        async with httpx.AsyncClient(timeout=60) as http:
            wa = WhatsAppClient(settings, http, store)
            if await handle_approval(msg, store, wa, settings):
                return
            if await handle_privacy(msg, store, wa, settings):
                return
            try:
                blocks = await to_content_blocks(msg, wa, settings, http)
            except MediaTooLarge:
                await wa.send_text(msg.from_, MEDIA_TOO_BIG)
                return
            except (MediaUnavailable, httpx.HTTPError, OSError) as exc:
                log.warning("Media %s no disponible: %s", msg.id, exc)
                await wa.send_text(msg.from_, MEDIA_FAIL)
                return
            rates = load_rates(settings.rates_path)
            agent = Agent(anthropic=anthropic, store=store, budget=budget, client=wa, settings=settings, rates=rates)
            ctx = ToolContext(settings=settings, store=store, client=wa, rates=rates, phone=msg.from_)
            text = await agent.reply(msg.from_, blocks, ctx)
            for part in split_text(text):
                await wa.send_text(msg.from_, part)

    return create_app(settings, store, handle), store


def app_from_env():
    logging.basicConfig(level=logging.INFO)
    app, _ = build_app(Settings.from_env())
    return app
