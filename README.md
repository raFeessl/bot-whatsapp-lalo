# Asistente de contrataciones de Lalo Hernández (WhatsApp)

Bot de WhatsApp que atiende a quienes quieren contratar a Lalo, con Claude Fable 5.2.
Entiende texto, notas de voz, audios, fotos, stickers, videos, PDF, ubicaciones y contactos.
**Nunca** fija precios ni confirma fechas: arma la solicitud con folio y **solo Lalo** la aprueba
desde WhatsApp (`APROBAR L-0001`, `CONTRA L-0001 15000`, `RECHAZAR L-0001`).

## Seguridad y gasto
- `DRY_RUN=true` por defecto: los mensajes quedan en la tabla `outbox` y no salen a WhatsApp.
- Tope de Fable: `FABLE_MONTHLY_CAP_USD` (12). Al llegar, responde un texto fijo y avisa a Rafael una vez.
- Firma `X-Hub-Signature-256` obligatoria, deduplicación por id de mensaje, aviso de privacidad y `BAJA`.
- El mínimo de Lalo vive en `/data/rates.json` y nunca entra al prompt: solo se compara.

## Correr pruebas
```
pip install -r requirements.txt
pytest -q
```

## Desplegar (requiere permiso de Rafael)
`render.yaml` crea un web service Docker (USD 7/mes) con disco de 1 GB (USD 0.25/mes).
Antes: cuenta de API de Anthropic con límite de gasto, número nuevo en Meta, cuenta de Groq,
calendario de Lalo compartido como "solo libre/ocupado" con la cuenta de servicio, y `rates.json`
llenado con el formulario de Lalo. Ver `.env.example`.

## Pendientes antes del primer despliegue real
- **Plantilla de WhatsApp para aprobaciones:** Meta solo deja mandar texto libre dentro de 24 h desde el
  último mensaje de esa persona. Si Lalo no le ha escrito al bot ese día, la solicitud con folio no le
  llega. Hay que crear y aprobar en Meta una plantilla de utilidad («Nueva solicitud {{1}}…») y usarla
  en `pedir_aprobacion` y en los avisos a Rafael.
- Definir con Legal cuánto tiempo se guardan las solicitudes de clientes que pidieron BAJA.
- Subir `/data/rates.json` y las credenciales de Google (`GOOGLE_APPLICATION_CREDENTIALS`) en Render.
- Números: `LALO_NUMBER` y `RAFAEL_NUMBER` aceptan +52 55… o 521 55…; se normalizan solos.
