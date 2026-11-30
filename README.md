# Plataforma de Triaje Dental Inteligente — Grupo 04

Herramientas de Desarrollo Profesional – TIC (UTP). Plataforma de **triaje dental asistido por IA**, **detección automática de brechas de conocimiento** y **alertas multicanal** (web y Telegram) para una clínica dental (Clínica Dental Villegas).

## Arquitectura

```
Paciente ──► Streamlit (web, :8501) ─┐
                                      ├─► FastAPI (api, :8000) ──► PostgreSQL 16 (db)
Paciente ──► Telegram ─► n8n (:5678) ─┘        │      ▲
                                               │      └─ tarifario real inyectado al prompt
                                               ├─► IA (OpenAI / Groq): JSON de 6 campos validado con Pydantic v2
                                               └─► (urgencia alta o requiere_alerta) webhook n8n ─► Telegram del odontólogo
```

Los 4 servicios corren en la red Docker `clinica_net`:

| Servicio | Imagen / Dockerfile | Puerto | Función |
|---|---|---|---|
| `db` | `postgres:16-alpine` | 5432 (solo localhost) | 4 tablas: `servicios_tarifario`, `consultas_pacientes`, `alertas_urgencia`, `brechas_conocimiento` |
| `api` | `docker/Dockerfile.api` | 8000 | FastAPI: triaje, CRUD tarifario, consultas, KPIs, brechas, `/health` |
| `web` | `docker/Dockerfile.web` | 8501 | Streamlit: Portal del Paciente y Panel de Recepción/Odontología |
| `n8n` | `n8nio/n8n:1.76.4` | 5678 | Flujos de Telegram y de alerta de urgencia |

Contrato de salida de la IA (`src/schemas.py`): `respuesta_paciente`, `urgencia` (`baja|media|alta`), `servicio_recomendado`, `resumen_odontologo`, `requiere_alerta`, `es_brecha`.

## Ejecución local con Docker Compose

```powershell
Copy-Item .env.example .env   # completar POSTGRES_PASSWORD, AI_API_KEY, etc.
docker compose up --build
```

Si ya existía un volumen de una versión anterior del esquema: `docker compose down -v`.

- API (Swagger): http://localhost:8000/docs · salud: http://localhost:8000/health
- Interfaz web: http://localhost:8501
- n8n: http://localhost:5678 (importar `n8n/workflows/*.json`, ver [n8n/README.md](n8n/README.md))

> Usa una contraseña de BD sin caracteres especiales de URL (`@ : / ?`), porque `DATABASE_URL` se arma con ella.

## Pruebas

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest -v
```

La suite (78 pruebas) no necesita PostgreSQL, red ni créditos de IA: `test_db_gaps.py` (motor de brechas), `test_ai.py` (cliente y prompts de IA con mocks), `test_api_endpoints.py` (API completa con BD, IA y webhook simulados — fixtures en `tests/conftest.py`), `test_ui.py` (Streamlit con API simulada) y `test_schemas_hito1.py` (contratos).

## Variables de entorno

Plantilla completa en [.env.example](.env.example). **Nunca** subas `.env`.

| Variable | Uso |
|---|---|
| `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Conexión y credenciales de PostgreSQL |
| `AI_PROVIDER` (`openai`/`groq`), `AI_API_KEY`, `AI_MODEL` | Proveedor de IA |
| `API_BASE_URL` | URL de la API que usa la UI (`http://api:8000` en Docker) |
| `N8N_ALERT_WEBHOOK_URL` | Webhook de alertas (`http://n8n:5678/webhook/alerta-urgencia`) |
| `N8N_BASIC_AUTH_USER`, `N8N_BASIC_AUTH_PASSWORD` | Acceso a n8n |
| `WEBHOOK_URL` | URL pública HTTPS de n8n (requerida por Telegram) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ODONTOLOGO_CHAT_ID` | Referencia; en n8n se cargan como credencial y en el nodo de alerta |

## CI/CD y despliegue automático en Render (GitHub Actions + Terraform)

Todo se hace desde el pipeline `.github/workflows/ci-cd.yml`; **no necesitas instalar Terraform**. En cada push a `main`:

1. **test**: `pytest` completo (también corre en los Pull Requests).
2. **build-and-push**: publica `clinica-api` y `clinica-web` en Docker Hub (`:latest` y `:<sha>`) y verifica la imagen.
3. **deploy-infra**: instala Terraform, `init` + `validate` + `apply` (crea PostgreSQL y los servicios en Render la primera vez; luego no-op), despliega la imagen del commit por la API de Render y espera a que `/health` responda con la BD conectada.

El esquema SQL lo aplica la API sola al arrancar en Render (`AUTO_INIT_DB=true`, idempotente), por lo que la BD no se expone a internet.

### Dónde poner tus variables

En GitHub: repo → **Settings → Secrets and variables → Actions**.

| Pestaña | Nombre | Valor | Obligatorio |
|---|---|---|---|
| Secrets | `DOCKERHUB_USERNAME` | tu usuario de Docker Hub | Sí |
| Secrets | `DOCKERHUB_TOKEN` | Access Token de Docker Hub (Read & Write) | Sí |
| Secrets | `RENDER_API_KEY` | API key de Render (Account Settings → API Keys) | Sí |
| Secrets | `RENDER_OWNER_ID` | `usr-...` o `tea-...` de Render | Sí |
| Secrets | `AI_API_KEY` | clave de OpenAI o Groq | Sí |
| Secrets | `N8N_ALERT_WEBHOOK_URL` | URL pública de n8n `.../webhook/alerta-urgencia` (túnel o n8n externo) | No (sin ella no hay alertas por Telegram en Render) |
| Variables | `AI_PROVIDER` | `openai` o `groq` (por defecto `openai`) | No |
| Variables | `AI_MODEL` | por defecto `gpt-4o-mini` (con Groq: `llama-3.3-70b-versatile`) | No |

`POSTGRES_*`, `DATABASE_URL`, `API_BASE_URL` y `AUTO_INIT_DB` **no se cargan**: Terraform y Render los generan solos. `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ODONTOLOGO_CHAT_ID` y `N8N_BASIC_AUTH_*` solo se usan en tu `.env` local y dentro de n8n.

### Notas del plan free de Render

- Solo se permite **una** PostgreSQL free por cuenta y **expira a los 30 días**; si ya tienes una, bórrala antes del primer deploy.
- Los servicios se duermen tras ~15 min sin tráfico (el primer acceso tarda).
- n8n no se despliega en Render por defecto (necesita disco de pago). Lo habitual es dejar n8n local con un túnel HTTPS y poner esa URL en `N8N_ALERT_WEBHOOK_URL`; el flujo de Telegram debe apuntar a la URL pública de la API (`https://<tu-api>.onrender.com/api/triaje`).
- El estado de Terraform se guarda en la caché de Actions (igual que en el proyecto anterior). Si la caché expira, un nuevo `apply` intentaría recrear los recursos: en ese caso borra los servicios en Render y vuelve a ejecutar el workflow.
- Terraform no actualiza los servicios (`ignore_changes = all`); para cambiar `AI_API_KEY` u otras variables después del primer deploy, edítalas en el panel de Render.

## Estructura

```
src/api, src/ai, src/db, src/ui   Código (FastAPI, IA, repositorio PostgreSQL, Streamlit)
sql/                              Esquema y tarifario base
n8n/                              Flujos y guía de integración con Telegram
docker/, docker-compose.yml       Contenedores
infra/                            Terraform (Render)
tests/                            Pruebas automatizadas
entregables/                      Estructura del ZIP final e informe (secciones del Integrante 5)
scripts/build_zip.ps1             Genera dist/PROYECTO_FINAL_GRUPO_04.zip sin secretos
```
