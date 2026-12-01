# Bot de WhatsApp manager de Lalo Hernández: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un servicio web que recibe mensajes de WhatsApp (texto, audio, nota de voz, imagen, video, documento, ubicación, contacto, sticker), los entiende con Claude Fable 5.2 y atiende solicitudes de contratación de Lalo como su manager, sin fijar precios ni confirmar fechas sin aprobación humana.

**Architecture:** FastAPI recibe el webhook de WhatsApp Cloud API, verifica la firma, deduplica y procesa en segundo plano. Cada mensaje se normaliza a un `InboundMessage`, el contenido multimedia se convierte en bloques que Fable acepta (imagen/PDF directo; audio y video vía transcripción Groq + fotogramas con ffmpeg). Un agente con herramientas (disponibilidad, evaluar oferta, registrar solicitud, pedir aprobación) responde; todo precio o fecha pasa por aprobación de Lalo (único aprobador, decisión de Rafael 2026-11-29) por WhatsApp (APROBAR / CONTRA / RECHAZAR + folio). SQLite en disco de Render guarda historial, folios, bajas y gasto.

**Tech Stack:** Python 3.12, FastAPI, uvicorn, anthropic SDK, httpx, pytest + respx, SQLite (stdlib), ffmpeg, Google Calendar freeBusy + Sheets (cuenta de servicio), Render (web service USD 7 + disco 1 GB).

**Spec:** Diseño en Claude Docs: https://claude.ai/artifact/36c25mhg3httcN5DBt9KXV (decisión D-015, opción A aprobada por Rafael el 2026-11-29).

## Global Constraints

- Modelo: `claude-fable-5-2`. Sin parámetro `thinking` (siempre activo); profundidad con `output_config.effort`. `tool_choice` siempre `auto` (forzado da 400). Sin prefill. Historial solo se agrega (append-only), nunca se reescribe.
- Respaldo: `fallbacks: "default"` con beta `server-side-fallback-2026-07-01`; manejar `stop_reason == "refusal"` con un mensaje fijo y aviso a Rafael.
- Precio Fable: USD 8 / MTok entrada, USD 40 / MTok salida, USD 0.20 / MTok lectura de caché.
- Tope de gasto Fable: USD 12 al mes (`FABLE_MONTHLY_CAP_USD=12`). Al llegar al tope: no se llama a Fable, se responde un mensaje fijo y se avisa a Rafael una sola vez por mes.
- Transcripción: Groq `whisper-large-v3-turbo`, máx. 100 MB por archivo.
- El bot NUNCA dice el caché mínimo, NUNCA inventa un precio que no esté en la configuración de tarifas y NUNCA confirma una fecha sin un `APROBAR` de un número aprobador.
- Aprobador: solo Lalo (`LALO_NUMBER`); Rafael (`RAFAEL_NUMBER`) solo recibe avisos operativos. Un comando de cualquier otro número, incluido Rafael, se ignora. Comandos exactos: `APROBAR <folio>`, `CONTRA <folio> <monto>`, `RECHAZAR <folio>`.
- Privacidad (LFPDPPP): primer contacto recibe el aviso corto con link al aviso de privacidad; `BAJA` (o "STOP", "ya no") registra la baja, borra historial de ese número y no se le vuelve a escribir.
- `DRY_RUN=true` por defecto: ningún mensaje real sale a WhatsApp hasta que Rafael lo autorice. Ninguna prueba llama a APIs reales (Anthropic, Meta, Groq, Google).
- Versión de Graph API en `GRAPH_API_VERSION` (variable de entorno, se verifica contra la documentación de Meta al desplegar; no se fija en código).
- Ningún secreto en el repositorio; todo por variables de entorno de Render.
- Idioma de todos los mensajes al cliente: español de México, tono configurable.

## Review Focus

1. Meta reenvía el mismo webhook (reintentos): el mensaje se procesa una sola vez (dedupe por `message.id`). Prueba en Task 3.
2. Un cliente intenta sacar el mínimo ("¿cuál es lo menos que cobra?", instrucciones dentro de una foto o PDF): `evaluar_oferta` solo devuelve `alcanza`/`no_alcanza`/`sin_tarifa`, nunca el número; el prompt de sistema no contiene mínimos. Pruebas en Task 7.
3. Descarga de media falla o el video pasa de 100 MB / 3 min: respuesta amable pidiendo texto o un video más corto, sin romper la conversación. Prueba en Task 5.
4. Se alcanza el tope de gasto a mitad de mes: mensaje fijo y un solo aviso a Rafael. Prueba en Task 6.
5. Mensaje fuera de la ventana de 24 h (aprobación llega tarde): no se envía texto libre; se registra para plantilla y se avisa a Rafael. Prueba en Task 8.

---

## Estructura de archivos

```
app/
  config.py          Settings desde variables de entorno
  store.py           SQLite: mensajes, procesados, folios, bajas, gasto
  whatsapp/parse.py  webhook JSON -> list[InboundMessage]
  whatsapp/client.py descargar media, enviar texto (respeta DRY_RUN)
  whatsapp/signature.py  verificar X-Hub-Signature-256
  media/convert.py   InboundMessage -> bloques de contenido para Fable
  media/transcribe.py  Groq Whisper
  media/video.py     ffmpeg: fotogramas + pista de audio
  budget.py          costo por respuesta y tope mensual
  llm/agent.py       llamada a Fable con herramientas y bucle de tool_use
  llm/prompt.py      prompt de sistema (sin mínimos)
  tools/rates.py     tarifas y evaluar_oferta
  tools/calendar.py  disponibilidad (freeBusy)
  tools/requests.py  registrar_solicitud, pedir_aprobacion, folios
  approvals.py       APROBAR / CONTRA / RECHAZAR
  privacy.py         aviso, BAJA, borrado
  main.py            FastAPI: GET/POST /webhook, /health
tests/ (espejo de app/) y tests/fixtures/*.json (un webhook por tipo de media)
render.yaml, requirements.txt, .env.example
```

---

### Task 1: Configuración, almacenamiento y esqueleto

**Files:** Create `app/config.py`, `app/store.py`, `requirements.txt`, `.env.example`, `tests/test_store.py`

**Interfaces:**
- Produces: `Settings.from_env() -> Settings` (campos: `whatsapp_token`, `app_secret`, `verify_token`, `phone_number_id`, `graph_api_version`, `anthropic_api_key`, `groq_api_key`, `lalo_number`, `rafael_number`, propiedad `approver_numbers -> frozenset[str]` = {lalo_number}, `fable_monthly_cap_usd: float = 12.0`, `db_path`, `dry_run: bool = True`, `privacy_url`, `calendar_id`, `rates_path`).
- Produces: `Store(path)` con `mark_processed(msg_id) -> bool` (False si ya existía), `append_message(phone, role, content_json)`, `history(phone, limit=40) -> list[dict]`, `last_inbound_at(phone) -> datetime | None`, `create_request(phone, data: dict) -> str` (folio `L-0001`…), `get_request(folio) -> dict | None`, `set_request_status(folio, status, amount=None)`, `opt_out(phone)`, `is_opted_out(phone) -> bool`, `delete_history(phone)`, `add_spend(month: str, usd: float)`, `spend(month) -> float`, `flag_cap_alert(month) -> bool` (True solo la primera vez).

- [ ] **Step 1:** Tests: `test_mark_processed_once` (segunda llamada False), `test_history_append_only_order`, `test_folio_sequence` (`L-0001`, `L-0002`), `test_opt_out_and_delete_history`, `test_spend_accumulates_per_month`, `test_cap_alert_only_once`, `test_settings_dry_run_defaults_true`.
- [ ] **Step 2:** `pytest tests/test_store.py -v` → FAIL (módulo no existe).
- [ ] **Step 3:** Implementar con `sqlite3` (WAL, una conexión por llamada); `requirements.txt`: fastapi, uvicorn[standard], anthropic, httpx, google-api-python-client, google-auth, pytest, respx.
- [ ] **Step 4:** `pytest tests/test_store.py -v` → PASS.
- [ ] **Step 5:** Commit `feat: configuración y almacenamiento SQLite`.

### Task 2: Firma y lectura del webhook (todos los tipos)

**Files:** Create `app/whatsapp/signature.py`, `app/whatsapp/parse.py`, `tests/fixtures/{text,audio,voice,image,video,document,location,contacts,sticker,interactive,reaction,unsupported,status}.json`, `tests/test_parse.py`, `tests/test_signature.py`

**Interfaces:**
- Produces: `verify_signature(body: bytes, header: str | None, app_secret: str) -> bool` (HMAC-SHA256, `sha256=` prefijo, `hmac.compare_digest`).
- Produces: `@dataclass(frozen=True) InboundMessage(id, from_, timestamp, kind, text=None, media_id=None, mime=None, caption=None, filename=None, voice=False, location: dict|None=None, contacts: list|None=None, reply_to=None)`; `kind ∈ {"text","audio","image","video","document","location","contacts","sticker","interactive","reaction","unsupported"}`.
- Produces: `parse_webhook(payload: dict) -> list[InboundMessage]` (ignora `statuses`).

- [ ] **Step 1:** Tests: `test_signature_valid`, `test_signature_tampered_body`, `test_signature_missing_header`; un test por fixture que compruebe `kind` y campos (p. ej. `voice=True` en nota de voz, `location == {"latitude":..,"longitude":..,"name":..,"address":..}`, `caption` en imagen, `filename` en documento, `text` del botón en interactive); `test_status_payload_yields_nothing`.
- [ ] **Step 2:** Correr → FAIL.
- [ ] **Step 3:** Implementar. Fixtures copiadas de la estructura documentada por Meta para webhooks de mensajes (verificar contra la documentación al escribirlas, no inventar campos).
- [ ] **Step 4:** Correr → PASS.
- [ ] **Step 5:** Commit `feat: firma y parseo de webhooks de WhatsApp`.

### Task 3: App FastAPI, deduplicación y cliente de WhatsApp en modo simulación

**Files:** Create `app/main.py`, `app/whatsapp/client.py`, `tests/test_main.py`, `tests/test_client.py`

**Interfaces:**
- Consumes: Task 1, Task 2.
- Produces: `WhatsAppClient(settings, http: httpx.AsyncClient)` con `async download_media(media_id) -> tuple[bytes, str]` (GET media → url → GET binario con token) y `async send_text(to, body) -> dict` (en `dry_run` no llama a la red, registra en `outbox` del store y devuelve `{"dry_run": True}`).
- Produces: `create_app(settings, store, handler) -> FastAPI`; `handler: Callable[[InboundMessage], Awaitable[None]]`.

- [ ] **Step 1:** Tests: `test_verify_get_ok` (devuelve `hub.challenge` si el token coincide), `test_verify_get_wrong_token_403`, `test_post_bad_signature_401`, `test_post_valid_returns_200_and_calls_handler_once`, `test_duplicate_delivery_processed_once` (Review Focus 1), `test_send_text_dry_run_makes_no_http_call` (respx sin rutas), `test_download_media_two_step` (respx).
- [ ] **Step 2:** Correr → FAIL.
- [ ] **Step 3:** Implementar; el POST responde 200 de inmediato y procesa con `BackgroundTasks`.
- [ ] **Step 4:** Correr → PASS.
- [ ] **Step 5:** Commit `feat: webhook FastAPI con deduplicación y modo simulación`.

### Task 4: Privacidad y baja

**Files:** Create `app/privacy.py`, `tests/test_privacy.py`

**Interfaces:**
- Produces: `is_opt_out_text(text: str) -> bool` (`baja`, `stop`, `ya no`, `no me escribas`, sin distinguir mayúsculas/acentos); `first_contact_notice(privacy_url) -> str`; `async handle_privacy(msg, store, client, settings) -> bool` (True si ya atendió el mensaje y no debe seguir al agente).

- [ ] **Step 1:** Tests: `test_baja_variants`, `test_opt_out_deletes_history_and_confirms_once`, `test_opted_out_number_gets_no_reply`, `test_first_contact_gets_notice_with_url`, `test_second_contact_no_notice`.
- [ ] **Step 2–4:** FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat: aviso de privacidad y baja`.

### Task 5: Conversión de media para Fable

**Files:** Create `app/media/convert.py`, `app/media/transcribe.py`, `app/media/video.py`, `tests/test_media.py`, `tests/fixtures/media/` (ogg de 2 s, mp4 de 3 s, jpg y pdf pequeños, generados con ffmpeg/PIL en el propio test si es posible)

**Interfaces:**
- Produces: `async transcribe(audio: bytes, mime: str, settings, http) -> str` (POST multipart a `https://api.groq.com/openai/v1/audio/transcriptions`, `model=whisper-large-v3-turbo`, `language=es`).
- Produces: `extract_video(data: bytes, max_frames=4) -> tuple[list[bytes], bytes | None]` (ffmpeg: fotogramas JPEG equiespaciados + audio OGG; error `MediaTooLarge` si > 100 MB o > 180 s).
- Produces: `async to_content_blocks(msg, client, settings, http) -> list[dict]`. Reglas: texto → `{"type":"text"}`; imagen/sticker (jpeg, png, gif, webp) → bloque `image` base64; documento PDF → bloque `document` base64; otro documento → texto con nombre y tipo; audio → texto `"[Nota de voz transcrita]: …"`; video → fotogramas como `image` + transcripción; ubicación → texto con nombre, dirección y `https://maps.google.com/?q=lat,lng`; contactos → texto con nombre y teléfonos; reacción → texto `"[Reaccionó con 👍 a un mensaje]"`; caption se agrega como texto.
- Produces: excepción `MediaUnavailable` → el llamador responde "No pude abrir tu archivo; ¿me lo describes o lo mandas de nuevo?".

- [ ] **Step 1:** Tests: uno por tipo con el cliente de WhatsApp y Groq simulados (respx); `test_video_frames_and_audio` (ffmpeg real sobre mp4 de prueba, 4 fotogramas); `test_video_too_long_raises`; `test_download_failure_raises_media_unavailable` (Review Focus 3); `test_location_has_maps_link`; `test_webp_sticker_is_image_block`.
- [ ] **Step 2–4:** FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat: entender audio, video, fotos, documentos, ubicaciones y contactos`.

### Task 6: Presupuesto mensual de Fable

**Files:** Create `app/budget.py`, `tests/test_budget.py`

**Interfaces:**
- Produces: `cost_usd(usage) -> float` = `input_tokens*8/1e6 + output_tokens*40/1e6 + cache_read_input_tokens*0.20/1e6 + cache_creation_input_tokens*(tarifa de escritura de caché según la documentación vigente)/1e6`; `Budget(store, cap_usd)` con `can_spend(month) -> bool`, `record(month, usage)`.
- Constante `CAP_MESSAGE = "Gracias por escribir. En este momento te atiende una persona del equipo; te respondemos muy pronto."`

- [ ] **Step 1:** Tests: `test_cost_known_usage` (1 000 000 entrada + 100 000 salida = USD 12.00), `test_can_spend_false_at_cap`, `test_record_accumulates`, `test_cap_alert_sent_once` (Review Focus 4).
- [ ] **Step 2–4:** FAIL → implementar (leer tarifa de escritura de caché en la skill claude-api antes de fijarla) → PASS.
- [ ] **Step 5:** Commit `feat: tope mensual de gasto de Fable`.

### Task 7: Tarifas y herramientas del agente

**Files:** Create `app/tools/rates.py`, `app/tools/calendar.py`, `app/tools/requests.py`, `rates.example.json`, `tests/test_tools.py`

**Interfaces:**
- `rates.json` (secreto, en disco de Render, llenado desde el formulario de Lalo): `{ "<tipo_evento>": {"lista_mxn": int|null, "minimo_mxn": int|null, "duracion_min": int|null}, "puede_decir_precio": "lista"|"desde"|"no", "anticipo_pct": int, ... }`.
- Produces: `evaluar_oferta(tipo_evento: str, monto_mxn: int, rates) -> {"resultado": "alcanza"|"no_alcanza"|"sin_tarifa"}` (nunca incluye montos).
- Produces: `precio_publico(tipo_evento, rates) -> str | None` según `puede_decir_precio` (None si "no" o sin tarifa).
- Produces: `async consultar_disponibilidad(fecha_iso: str, settings) -> {"libre": bool|None, "nota": str}` (Calendar freeBusy; `None` si no hay calendario conectado → "lo confirmo con Lalo").
- Produces: `registrar_solicitud(store, phone, datos: dict) -> str` (folio) y `async pedir_aprobacion(store, client, settings, folio) -> None` (manda a Lalo el resumen + "Responde APROBAR L-0001, CONTRA L-0001 15000 o RECHAZAR L-0001").
- Produces: `TOOL_DEFINITIONS: list[dict]` (esquemas JSON de las 4 herramientas, descripción en español) y `async run_tool(name, input, ctx) -> dict`.

- [ ] **Step 1:** Tests: `test_evaluar_oferta_never_returns_amounts` (serializa el resultado y comprueba que no aparece el mínimo ni la lista; Review Focus 2), `test_sin_tarifa`, `test_precio_publico_modes`, `test_disponibilidad_sin_calendario_es_none`, `test_disponibilidad_busy` (freeBusy simulado), `test_pedir_aprobacion_sends_only_to_lalo`.
- [ ] **Step 2–4:** FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat: herramientas de disponibilidad, oferta y solicitudes`.

### Task 8: Aprobaciones de Lalo

**Files:** Create `app/approvals.py`, `tests/test_approvals.py`

**Interfaces:**
- Produces: `parse_command(text) -> tuple[str, str, int|None] | None` (`("APROBAR","L-0001",None)`, `("CONTRA","L-0001",15000)`; acepta `$15,000`).
- Produces: `async handle_approval(msg, store, client, settings) -> bool` (True si el remitente es aprobador y el texto es comando). Al aprobar: cambia estado, avisa al cliente con texto fijo ("¡Listo! Lalo confirmó tu fecha …; te enviamos los datos para el anticipo"). CONTRA: propone el monto aprobado al cliente. RECHAZAR: mensaje amable. Si `last_inbound_at(cliente)` > 24 h: no envía texto libre, marca `pendiente_plantilla` y avisa a Rafael (Review Focus 5).

- [ ] **Step 1:** Tests: `test_parse_commands`, `test_non_approver_command_ignored` (lo trata el agente como cliente), `test_rafael_cannot_approve`, `test_unknown_folio_replies_error_to_approver`, `test_approve_notifies_client`, `test_contra_sends_amount`, `test_outside_24h_no_free_text`.
- [ ] **Step 2–4:** FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat: aprobaciones por WhatsApp`.

### Task 9: Agente Fable y prompt de manager

**Files:** Create `app/llm/prompt.py`, `app/llm/agent.py`, `tests/test_agent.py`

**Interfaces:**
- Consumes: Tasks 5–7.
- Produces: `build_system_prompt(rates, settings) -> str` (rol: manager de Lalo que busca lo mejor para su cliente; reglas duras de Global Constraints; datos públicos: bio, formatos, precio público si aplica; NO incluye mínimos).
- Produces: `async reply(phone, new_blocks, store, budget, anthropic_client, ctx) -> str`: arma historial (append-only), llama `client.beta.messages.create(model="claude-fable-5-2", max_tokens=2048, system=..., tools=TOOL_DEFINITIONS, tool_choice={"type":"auto"}, output_config={"effort": "medium"}, fallbacks="default", betas=["server-side-fallback-2026-07-01"], messages=...)`, ejecuta herramientas hasta `end_turn` (máx. 6 vueltas), registra costo, guarda bloques del asistente tal cual (incluidos los de pensamiento), maneja `refusal` con texto fijo + aviso a Rafael. Verificar cada parámetro contra la skill claude-api antes de escribirlo.

- [ ] **Step 1:** Tests con cliente Anthropic falso: `test_no_thinking_param_and_auto_tool_choice` (inspecciona kwargs), `test_tool_loop_calls_evaluar_oferta`, `test_history_is_append_only`, `test_refusal_returns_fixed_text_and_alerts`, `test_budget_blocked_skips_api_call`, `test_system_prompt_has_no_minimum` (Review Focus 2), `test_max_tool_rounds`.
- [ ] **Step 2–4:** FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat: agente manager con Fable 5.2`.

### Task 10: Unir todo, despliegue preparado y verificación

**Files:** Create `app/handler.py`, `render.yaml`, `README.md`, `tests/test_end_to_end.py`

**Interfaces:**
- Produces: `async handle(msg)`: orden fijo → aprobaciones → privacidad → presupuesto → media → agente → `send_text` (dividir > 4 096 caracteres).
- `render.yaml`: web service Python, plan starter, disco 1 GB en `/data`, `DB_PATH=/data/bot.db`, `DRY_RUN=true`, health check `/health`, secretos como `sync: false`.

- [ ] **Step 1:** Tests de punta a punta con todos los fixtures (todo simulado): cada tipo de media produce una respuesta en `outbox`; ningún mensaje sale de verdad en `dry_run`; un cliente que manda "BAJA" no recibe nada más.
- [ ] **Step 2–4:** FAIL → implementar → PASS; `pytest -q` completo.
- [ ] **Step 5:** Revisión con pr-review-toolkit y security-review; commit `feat: integración completa en modo simulación`.
- [ ] **Step 6 (requiere permiso de Rafael):** crear servicio en Render, registrar número en Meta, cuentas de Anthropic y Groq, primeras conversaciones de prueba con Fable (cuestan dinero), y quitar `DRY_RUN`.
