"""Agente con Claude Fable 5.2: bucle manual de herramientas, historial solo de agregado."""
from __future__ import annotations

import json
import logging

from app.budget import CAP_MESSAGE, Budget, current_month
from app.config import Settings
from app.llm.prompt import build_system_prompt
from app.store import Store
from app.tools.registry import TOOL_DEFINITIONS, ToolContext, run_tool
from app.whatsapp.client import WhatsAppClient

log = logging.getLogger(__name__)
MODEL = "claude-fable-5-2"
MAX_ROUNDS = 6
REFUSAL_TEXT = "Gracias por su mensaje. Una persona del equipo lo revisa y le responde pronto."
STUCK_TEXT = "Permítame revisarlo con Lalo y le escribo en cuanto tenga respuesta."


def _dump(block) -> dict:
    return block.to_dict() if hasattr(block, "to_dict") else dict(block)


class Agent:
    def __init__(self, anthropic, store: Store, budget: Budget, client: WhatsAppClient,
                 settings: Settings, rates: dict):
        self.anthropic = anthropic
        self.store = store
        self.budget = budget
        self.client = client
        self.settings = settings
        self.system = build_system_prompt(rates, settings)

    async def _alert(self, text: str) -> None:
        if self.settings.rafael_number:
            await self.client.send_text(self.settings.rafael_number, text)

    async def reply(self, phone: str, new_blocks: list[dict], ctx: ToolContext) -> str:
        self.store.append_message(phone, "user", json.dumps(new_blocks, ensure_ascii=False))
        month = current_month()
        for _ in range(MAX_ROUNDS):
            if not self.budget.can_spend(month):
                if self.budget.should_alert(month):
                    await self._alert(f"Aviso: se llegó al tope de USD {self.budget.cap_usd:.2f} de Fable este mes. "
                                      "El asistente ya no responde con IA hasta el próximo mes o hasta que subas el tope.")
                return CAP_MESSAGE
            resp = await self.anthropic.beta.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=self.system,
                cache_control={"type": "ephemeral"},
                tools=TOOL_DEFINITIONS,
                tool_choice={"type": "auto"},
                output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                messages=self.store.history(phone, limit=1000),
            )
            self.budget.record(month, resp.usage)
            if resp.stop_reason == "refusal":
                await self._alert(f"El modelo se negó a responder al cliente +{phone}. Revisa la conversación.")
                return REFUSAL_TEXT
            content = [_dump(b) for b in resp.content]
            self.store.append_message(phone, "assistant", json.dumps(content, ensure_ascii=False))
            if resp.stop_reason != "tool_use":
                return "\n".join(b["text"] for b in content if b.get("type") == "text").strip() or STUCK_TEXT
            results = []
            for b in content:
                if b.get("type") == "tool_use":
                    out = await run_tool(b["name"], b.get("input") or {}, ctx)
                    results.append({"type": "tool_result", "tool_use_id": b["id"],
                                    "content": json.dumps(out, ensure_ascii=False), **({"is_error": True} if "error" in out else {})})
            self.store.append_message(phone, "user", json.dumps(results, ensure_ascii=False))
        log.warning("Se alcanzó el máximo de vueltas de herramientas para %s", phone)
        return STUCK_TEXT
