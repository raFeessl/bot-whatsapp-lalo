# ABZUG — instrucciones para Claude

ABZUG es una firma de ingeniería para la transformación digital: sitios web, cotizadores, paneles a la medida y asistentes de IA por WhatsApp que se rentan como servicio. Este archivo aplica a todos los repos de ABZUG. La sección final es propia de cada repo.

## Reglas que no se rompen

1. **Todo el código vive en GitHub.** Ningún cambio llega a producción sin pasar por el repo. El flujo es siempre: rama, commit, push de la rama, pull request y merge a la rama de producción. Nunca se hace push directo a esa rama. El merge lo hace Claude en cuanto las pruebas del pull request están en verde y le avisa al Director General con el enlace; si una prueba falla, no hay merge. El despliegue lo dispara el repo (integración de GitHub con Vercel, Render o Cloudflare Workers Builds).
2. **Nunca publicar directo a producción.** Están prohibidos, aunque estén disponibles:
   - `vercel --prod`, `vercel deploy` o `wrangler deploy` desde una máquina local o desde la sesión.
   - Las herramientas de conector que suben o promueven sin commit: crear despliegues, subir archivos, promover o revertir en Vercel; disparar despliegues en Render; ejecutar cambios de código por la API de Cloudflare.
   - Editar archivos en el servidor o en el panel del proveedor.
   Si el repo está desactualizado o no se puede hacer push, detenerse y avisar. No buscar un atajo.

   **Única excepción, para incidentes:** con la aprobación del Director General en esa misma conversación, se permite revertir en Vercel o en Cloudflare a un despliegue anterior, o volver a desplegar en Render el commit que ya está en la rama de producción. Ninguna de las dos mete código fuera del repo. Después se abre de inmediato un pull request de revert o de corrección para que el repo vuelva a coincidir con lo que está en producción.
3. **Nunca escribirle a un cliente sin autorización.** No enviar correos ni mensajes a Evan (Empaques GO) ni a ningún otro contacto de un cliente sin la autorización explícita del Director General en esa misma conversación. Redactar el borrador y esperar. Esto incluye Gmail, Resend y WhatsApp.

   La regla se refiere a mensajes que manda Claude. Los avisos automáticos del sistema que ya están en producción y fueron autorizados (por ejemplo, los avisos del bot de Empaques GO a la dirección) no cuentan, y se puede trabajar en su código. Al probarlos, los envíos van a direcciones de prueba (las de prueba de Resend o el correo del Director General), nunca a un cliente.
4. **Ninguna demo sale sin aprobación.** Nada se le muestra a un cliente o prospecto hasta que el Director General lo apruebe.
5. **Demos y pruebas viven en `abzug.app`**, nunca en `abzug.com.mx`. Cuando una demo se mueve a `abzug.app`, o el Director General pide quitar un dominio, en el mismo trabajo se quita el dominio viejo de donde se sirve (proyecto de Vercel, rutas del worker en `wrangler.toml` por pull request, y registro DNS en Cloudflare) y se comprueba que ya no responde. Una demo no se da por movida mientras el dominio viejo siga activo.
6. **Pedir autorización antes de gastar.** Aplica a trabajos que consumen tokens (maquetas, prototipos, análisis), a contratar servicios y a subir de plan. Las respuestas de los bots y el trabajo programado de los agentes ya están autorizados.
7. **Secretos fuera del código.** Llaves, tokens y teléfonos personales van en los secretos del proveedor. Nunca en archivos, commits, registros ni respuestas. Mostrar sólo el nombre de la variable, nunca su valor.
8. **Proteger la identidad del Director General.** Su nombre y sus datos personales no aparecen en nada que vea un cliente. Ante clientes, ABZUG firma como «El Equipo de Ingeniería».

## Cómo trabajar

- Responder en español y de tú.
- Si una decisión parece un error, decirlo abiertamente y explicar por qué antes de ejecutarla.
- Toda cotización en tokens y pesos incluye pruebas en su escenario esperado. No presentar escenarios de una sola pasada.
- Antes de dar un cambio por terminado, correr las pruebas del repo y reportar el resultado real, incluidos los fallos.
- Un pull request por cambio, con descripción de qué se hizo, cómo se probó y qué falta.
- Todo caso de empresa grande es Custom: no se da precio y se indica que requiere evaluación de ingeniería. Nunca ofrecer un plan de emprendedores a una multinacional.

## Superpowers e Impeccable (skills del repo)

Algunos repos traen en `.claude/skills/` los skills de Superpowers (método para trabajo grande: diseño previo, plan, pruebas primero, revisión) y de Impeccable (diseño de interfaces). «Específico de este repo» dice cuáles trae; origen y versión en `.claude/FUENTES-SKILLS.md`. Estas reglas son instrucciones explícitas del Director General y mandan sobre lo que digan los skills, incluido «úsalo si hay 1 % de probabilidad».

- **Cambio chico: no se usa ninguno de los dos.** Es chico si lo pidió con precisión, toca pocos archivos (hasta 3, unas 50 líneas) y no cambia el comportamiento más allá de lo pedido. Ejemplos: textos, traducciones, precios, enlaces, imágenes, metadatos, un ajuste de estilo puntual, un error con causa clara en un solo lugar, configuración o dependencias. Se hace directo: sin `brainstorming`, sin plan escrito, sin worktree, sin subagentes y sin pasada de diseño. Siguen las reglas de siempre: correr las pruebas del repo y, si se corrige un error en código que tiene pruebas, agregar la prueba que lo cubre.
- **Trabajo grande: Superpowers.** Función o pantalla nueva, cambio en el flujo de un bot o del cotizador, cambios en varios módulos, integraciones, migraciones de datos, o un error sin causa clara (`systematic-debugging`). Flujo: `brainstorming` → `writing-plans` → `executing-plans` con `test-driven-development` → `requesting-code-review` → `verification-before-completion`. `subagent-driven-development` gasta bastantes más tokens: sólo si el Director General lo pide (regla 6).
- **Diseño: Impeccable.** Sólo para página o sección nueva, rediseño o revisión de diseño (`critique`, `audit`, `polish`), o cuando el Director General lo invoca con `/impeccable`. Nunca en un cambio chico, aunque sea de estilo. Aparte, la regla «Diseño visual: análisis y contrapropuesta» aplica siempre, en su versión corta para cambios chicos de estilo.
- **Palabras clave:** «rápido» = cambio chico aunque parezca grande; «a fondo» o «con Superpowers» = flujo completo. En duda, trátalo como chico y al final di en una línea si convenía el flujo completo.
- **Sin el Director General presente** (tareas programadas, agentes, issues `propuesta-aprobada`): no uses `brainstorming` ni esperes aprobación de un diseño; la tarea o el issue es la especificación.
- **El flujo de ABZUG manda:** al terminar, siempre pull request y merge con pruebas en verde (regla 1); se ignoran las demás salidas de `finishing-a-development-branch` (merge local, conservar o descartar la rama). Los diseños y planes que escriba Superpowers no se muestran a clientes. Donde un skill diga `superpowers:<nombre>`, es el skill `<nombre>` de `.claude/skills/`.

## Reglas de los bots de WhatsApp

Aplican cuando el repo contiene código o prompts de un bot.

- Atienden 24/7. Nunca dicen que es fuera de horario o día inhábil.
- Hablan de «usted», aunque el cliente sea informal.
- Si preguntan quién los creó o si son una IA, responden que los creó ABZUG y dan `abzug.com.mx/ia`.
- Ninguna nota o registro interno debe llegar al cliente. Todo mensaje saliente se inspecciona antes de enviarse.
- Si lo que pide el cliente es muy complejo, no dan precio: es Custom.
- El bot de Empaques GO no agenda llamadas. Lo que no puede calcular lo pasa a un asesor. A quien busca empleo le indica los canales oficiales y no lo pasa a un asesor.

## Plataformas

| Función | Plataforma |
|---------|------------|
| Código y revisión | GitHub (repos privados) |
| Sitios y paneles | Vercel |
| DNS, acceso protegido, reenvío de correo y workers (bots, formulario de contacto, prototipos) | Cloudflare |
| Cotizador de Empaques GO | Render |
| Correo saliente | Resend |
| Errores y monitoreo | Sentry |
| Bots | WhatsApp Business (Meta) |

## Diseño visual: análisis y contrapropuesta

Regla del Director General (27 nov 2026). Aplica en todo proyecto activo y en cada despliegue nuevo que tenga interfaz gráfica.

- Todo cambio que altere lo que ve un usuario (página, pantalla, componente, demo, correo HTML o marca) lleva **análisis y contrapropuesta** con el skill `director-de-arte-abzug` (`.claude/skills/director-de-arte-abzug/`). Ningún diseño se entrega plano: ABZUG también vende lo visual.
- El PR de ese cambio incluye la sección «Diseño: análisis y contrapropuesta»: calificación de la rúbrica, capturas antes y después (escritorio y celular) y la contrapropuesta. Sin esa sección no hay merge de un cambio visual.
- **Tamaño:** en diseño nuevo, rediseño o trabajo grande, versión completa. En un cambio chico de estilo, versión corta: 3 a 5 líneas de análisis y una alternativa concreta, sin frenar el cambio. Los cambios sólo de texto, precio, enlace o metadatos no la necesitan.
- La contrapropuesta es una propuesta: se puede prototipar en una rama, pero no se publica sin aprobación del Director General. No cambia ninguna regla de despliegue.
- **Tendencias:** el agente consulta la bitácora `diseno/tendencias.md` del proyecto «Arquitectura de Abzug», que se actualiza cada lunes. Fuera de ese proyecto, hace una búsqueda rápida en las galerías top.

## Herramientas del arnés

Las reglas de arriba mandan sobre esta sección. Esto solo dice qué herramienta usar en cada paso.

- **Tamaño del trabajo:** cambio pequeño, directo y verificado. Trabajo grande, el flujo Superpowers (brainstorming, writing-plans, test-driven-development) según lo que ya dice este archivo.
- **Documentación de librerías y APIs:** Context7 primero; si no conecta, Firecrawl.
- **Errores o pruebas que fallan:** superpowers:systematic-debugging. En producción, empieza por Sentry y luego los logs de la plataforma.
- **Verificar antes de decir "listo":** `node test/prueba.mjs`; muestra la salida.
- **Antes del PR:** pr-review-toolkit (code-reviewer y silent-failure-hunter) y una revisión de seguridad del diff. Commits y PR con commit-commands.
- **Al cerrar una sesión con aprendizajes:** claude-md-management:revise-claude-md. Un error que no debe repetirse se convierte en regla de hookify.
- **Reglas de hookify en `.claude/`:** bloquean `rm -rf` peligroso, force push a main, secretos en el código y despliegues directos (`vercel deploy`, `vercel --prod`, `wrangler deploy`); avisan al tocar `.env` o credenciales y al terminar sin haber corrido pruebas.

## Específico de este repo

- **Propósito:** asistente de contrataciones por WhatsApp de Lalo Hernández (cantautor, cliente de ABZUG). Atiende a quien quiere contratarlo, entiende texto, audios, fotos, videos, PDF, ubicaciones y contactos, negocia a la máxima ganancia (abre con el precio de lista, nunca descuenta por su cuenta) y pide aprobación por folio. **Solo Lalo aprueba contrataciones** (`SI`, `NO` o `CONTRA` con el folio). Servidor FastAPI (Python 3.12) en Docker sobre Render, modelo Fable.
- **Instalar:** `pip install -r requirements.txt` (y `ffmpeg` en el sistema para videos).
- **Correr en local:** `uvicorn app.handler:app_from_env --factory --port 8000` con `DRY_RUN=true`.
- **Pruebas:** `python -m pytest -q` (también corren en GitHub Actions en cada push y pull request).
- **Rama de producción:** `main` (se despliega sola al hacer merge; `autoDeployTrigger: commit` en `render.yaml`).
- **Carpetas clave:** `app/handler.py` (orden fijo: aprobaciones, privacidad, medios, agente), `app/llm/` (prompt y ciclo del agente), `app/tools/` (calendario, tarifas, solicitudes), `app/approvals.py`, `app/whatsapp/`, `app/media/`, `tests/`, `render.yaml`, `Dockerfile`.
- **No tocar sin preguntar:** `DRY_RUN` (en `true` ningún WhatsApp sale; solo el Director General autoriza quitarlo), el mínimo confidencial de `rates.json` (nunca sale del módulo `app/tools/rates.py`) y el tope `FABLE_MONTHLY_CAP_USD` (USD 12).
- **Secretos:** `ANTHROPIC_API_KEY` (clave `bot-lalo`, aparte de la de ABZUG), `WHATSAPP_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_PHONE_NUMBER_ID`, `LALO_NUMBER`, `RAFAEL_NUMBER` y las credenciales de Google van solo en Render. `rates.json` vive en el disco `/data`, nunca en el repo.
