# Política de despliegue de ABZUG (obligatoria)

**GitHub es la única fuente de verdad.** Lo que no está en la rama `main` de su repositorio no existe y no se publica.

## Reglas

1. **Nada se publica directo.** Está prohibido subir a producción desde la terminal, la API o el panel de la plataforma (Vercel CLI o API con archivos, `wrangler deploy` desde una computadora, editar el worker en el panel de Cloudflare, arrastrar archivos, etc.). Producción sólo cambia cuando un pull request se fusiona en `main`.
2. **Flujo único:** rama → cambio → pruebas → commit → push de la rama → pull request → pruebas en verde en GitHub Actions → merge a `main` → la plataforma publica sola desde GitHub → verificación de que lo publicado es igual a `main`. Nunca se hace push directo a `main`. El merge lo hace Claude en cuanto las pruebas del pull request están en verde y le avisa al Director General con el enlace; si una prueba falla, no hay merge.
3. **Antes de cambiar algo:** `git pull` y comparar con lo publicado. Si no coinciden, primero se sincroniza el repositorio con lo publicado (pull request «Sincroniza…») y después se hace el cambio.
4. **Emergencias:** nada se publica a mano, ni siquiera en una falla grave. Con la aprobación del Director General en esa misma conversación sólo se permite revertir a un despliegue anterior (Vercel o Cloudflare) o volver a desplegar en Render el commit que ya está en `main`; ninguna de las dos mete código fuera del repositorio. Después se abre de inmediato un pull request de revert o de corrección para que `main` vuelva a coincidir con lo publicado.
5. **Secretos fuera del repositorio:** tokens, contraseñas, teléfonos y correos personales van en las variables secretas de la plataforma, nunca en el código.
6. **Cada sesión de IA o persona que trabaje en ABZUG sigue esta política.** Si una herramienta no permite publicar desde GitHub, se detiene y se avisa al Director General.

## Qué se publica desde dónde

| Repositorio | Se publica en | Plataforma |
|---|---|---|
| `abzug-web` | abzug.com.mx | Vercel, proyecto `abzug` |
| `empaquesgo-web` | empaquesgo.com | Vercel, proyecto `empaquesgo` |
| `aliadas-web` | aliadas.abzug.app (demo; `aliadas.abzug.com.mx` se quitó el 9 nov 2026) | Vercel, proyecto `aliadas` |
| `abzug-whatsapp` | wa.abzug.com.mx y panel.abzug.com.mx | Cloudflare Workers, `abzug-whatsapp` |
| `abzug-contacto` | api.abzug.com.mx (formulario de contacto) | Cloudflare Workers, `abzug-contacto` |
| `abzug-prototypes` | prototipos.abzug.app (prototipos con datos ficticios, detrás de Cloudflare Access) | Cloudflare Workers, `abzug-prototypes` |
| `miniature-giggle` | página anterior de ABZUG (workers.dev) | Cloudflare Workers, `miniature-giggle` |
| `empaques-go` | cotiza.empaquesgo.com | Render |
| `bot-whatsapp-lalo` | asistente de contrataciones de Lalo Hernández (WhatsApp) | Render |

## Candados

- **Verificación diaria (sitios en Vercel):** el workflow `.github/workflows/verifica-publicado.yml` compara cada archivo público de `main` con lo que sirve el dominio, después de cada merge a `main` y todos los días a las 8:17 (CDMX). Si algo no coincide, el workflow falla y GitHub manda un correo. Un fallo significa una de dos cosas: alguien publicó directo, o `main` tiene cambios que no se han publicado. En ambos casos se corrige antes de cualquier otro cambio.
- **Publicación sólo desde Git:** cada proyecto de Vercel y cada worker de Cloudflare queda conectado a su repositorio y publica solo cuando cambia `main`. En Vercel (plan Pro) la política del equipo sólo acepta producción desde Git y sólo de repositorios de GitHub `raFeessl`: la CLI, la API, v0, los deploy hooks y las integraciones están bloqueados. Si alguna vez se publica por otro camino, la verificación diaria lo detecta.
- **Pruebas en cada pull request:** `abzug-whatsapp`, `abzug-contacto`, `abzug-prototypes` y `empaques-go` corren sus pruebas en GitHub Actions en cada push y en cada pull request. Un pull request con pruebas en rojo no se fusiona.
- `.vercelignore` evita que esta política, `CLAUDE.md` y `.github/` se publiquen en el sitio.
