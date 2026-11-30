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

La suite (73 pruebas) no necesita PostgreSQL, red ni créditos de IA: `test_db_gaps.py` (motor de brechas), `test_ai.py` (cliente y prompts de IA con mocks), `test_api_endpoints.py` (API completa con BD, IA y webhook simulados — fixtures en `tests/conftest.py`), `test_ui.py` (Streamlit con API simulada) y `test_schemas_hito1.py` (contratos).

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

## CI/CD (GitHub Actions)

`.github/workflows/ci-cd.yml` en push/PR a `main`:
1. **test**: `pytest` completo (Python 3.11).
2. **docker** (solo push a `main`): construye y publica `clinica-api` y `clinica-web` en Docker Hub (`:latest` y `:<sha>`).
3. **deploy**: llama al deploy hook de Render si existe el secreto.

Secretos de repositorio: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, `RENDER_DEPLOY_HOOK_URL`.

## Despliegue en Render con Terraform

```powershell
cd infra
Copy-Item terraform.tfvars.example terraform.tfvars   # completar valores (archivo ignorado por Git)
terraform init
terraform plan
terraform apply
```

Crea PostgreSQL gestionado y los servicios `api`, `web` y `n8n` a partir de las imágenes de Docker Hub. Pasos posteriores:
1. Con tu IP en `db_allowed_cidrs`, ejecutar `sql/init.sql` y luego `sql/seed_tarifario.sql` en la BD de Render (`terraform output -raw db_psql_command` da el comando `psql`; añade `-f sql/init.sql`). Después retira tu IP.
2. Completar `n8n_webhook_url` con la URL pública de n8n y repetir `terraform apply`.
3. En el flujo n8n de Telegram, cambiar `http://api:8000` por la URL pública de la API (`api_url`).
4. Copiar el *Deploy Hook* del servicio `api` a `RENDER_DEPLOY_HOOK_URL` en GitHub.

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
