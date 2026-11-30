# Secciones del informe — Integrante 5 (Infraestructura, CI/CD e Integración)

## 3.1 Entorno, herramientas y versiones

| Componente | Versión | Uso |
|---|---|---|
| Python | 3.11 (imágenes Docker y CI); 3.13 en el equipo de desarrollo del Integrante 5 | Backend, UI y pruebas |
| FastAPI / Uvicorn | 0.115.6 / 0.34.0 | API REST |
| Pydantic / pydantic-settings | 2.10.4 / 2.7.0 | Contratos de datos y configuración |
| psycopg (binary) | 3.2.3 | Acceso a PostgreSQL |
| openai / groq (SDK) | 1.58.1 / 0.13.1 | Proveedores de IA |
| Streamlit / pandas / httpx | 1.41.1 / 2.2.3 / 0.28.1 | Interfaz web y cliente HTTP |
| pytest / pytest-cov | 8.3.4 / 6.0.0 | Pruebas |
| PostgreSQL | 16 (`postgres:16-alpine`) | Base de datos |
| n8n | 2.41.7 (`docker.n8n.io/n8nio/n8n`) | Automatización y Telegram |
| Docker Engine / Compose | 27.5.1 / v2 | Contenedores |
| GitHub Actions | `checkout@v4`, `setup-python@v5`, `docker/login-action@v3`, `build-push-action@v6` | CI/CD |
| Terraform + proveedor `render-oss/render` | ≥ 1.5.0 / ~> 1.5 | Infraestructura como código |
| Sistema operativo de desarrollo | Windows 11 Home | Entorno local |

## 3.2 Estructura modular del repositorio y componentes

```
src/api/      main.py (app y /health), routes_triaje.py (POST /api/triaje), routes_admin.py (servicios, consultas, kpis, brechas)
src/ai/       client.py (cliente OpenAI/Groq con reintentos y reparación de JSON), prompts.py (prompt con tarifario real)
src/db/       connection.py, repository.py (SQL), gaps_engine.py (brechas)
src/ui/       app.py, api_client.py, styles.py, views/paciente_view.py, views/recepcion_view.py
sql/          init.sql (4 tablas), seed_tarifario.sql
n8n/          Flujos de Telegram y alerta de urgencia
docker/       Dockerfile.api, Dockerfile.web, requirements-web.txt
infra/        main.tf, variables.tf, outputs.tf, terraform.tfvars.example
tests/        conftest.py, test_api_endpoints.py, test_db_gaps.py, test_ai.py, test_ui.py, test_schemas_hito1.py
.github/workflows/ci-cd.yml
```

Componentes aportados por el Integrante 5: contenedores y orquestación, pipeline CI/CD, Terraform, suite de pruebas de endpoints y de UI, rediseño visual de la interfaz y auditoría de integración.

## 3.6 Contenedores

- **`docker/Dockerfile.api`**: `python:3.11-slim`, dependencias antes del código (caché de capas), usuario no root (`uid 10001`), `EXPOSE 8000`, `HEALTHCHECK` contra `/health`, arranque con Uvicorn.
- **`docker/Dockerfile.web`**: misma base, instala solo `streamlit`, `httpx` y `pandas` (`docker/requirements-web.txt`), copia únicamente `src/ui`, `PYTHONPATH=/app`, `EXPOSE 8501`, `HEALTHCHECK` en `/_stcore/health`. La UI no incluye SDK de IA ni driver de BD.
- **`docker-compose.yml`**: cuatro servicios en la red bridge `clinica_net`.
  - `db`: PostgreSQL 16 con `init.sql` y `seed_tarifario.sql` montados en `docker-entrypoint-initdb.d`; `healthcheck` con `pg_isready`; puerto publicado solo en `127.0.0.1`.
  - `api`: `depends_on: db (service_healthy)`; `DATABASE_URL` construida desde las variables de PostgreSQL; webhook por defecto `http://n8n:5678/webhook/alerta-urgencia`.
  - `web`: `API_BASE_URL=http://api:8000`; `depends_on: api (service_healthy)`.
  - `n8n`: volumen persistente `n8n_data`, zona horaria `America/Lima`, flujos montados en solo lectura, `depends_on: api (service_healthy)`.
- Imágenes publicadas: `<usuario>/clinica-api` y `<usuario>/clinica-web` (Docker Hub), con etiquetas `latest` y el SHA del commit.

## 3.7 CI/CD

Archivo `.github/workflows/ci-cd.yml`, disparado por *push* y *pull request* a `main` (y manualmente). Los jobs están encadenados con `needs`.

| Etapa | Condición | Acciones |
|---|---|---|
| `test` | push y PR | Python 3.11, `pytest -v --cov=src`. Sin BD ni créditos de IA (mocks). |
| `build-and-push` | push a `main`, tras `test` | Login en Docker Hub con secretos, build y push de `clinica-api` y `clinica-web` (`latest` y SHA) y verificación de la imagen publicada. |
| `deploy-infra` | push a `main`, tras `build-and-push` | Instala Terraform, `init`, `validate` y `apply` (crea PostgreSQL y los servicios en Render con plan free), despliega la imagen del commit con la API de Render y espera a que `/health` confirme la BD conectada. |

El esquema SQL se aplica solo al arrancar la API en Render (`AUTO_INIT_DB`, idempotente). Secretos: `DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`, `RENDER_API_KEY`, `RENDER_OWNER_ID`, `AI_API_KEY` (y opcional `N8N_ALERT_WEBHOOK_URL`). Ningún secreto se escribe en el repositorio.

## 4.5 Evidencia y estructura de ejecución

Capturas a incluir en `05_EVIDENCIAS/` (pendientes de ejecución real con credenciales):

| Evidencia | Archivo sugerido | Qué debe verse |
|---|---|---|
| GitHub Actions | `ci_actions_verde.png` | Las tres etapas (`test`, `docker`, `deploy`) en verde |
| Pruebas | `pytest_78_passed.png` | Salida de `pytest -v` con 78 pruebas aprobadas |
| Docker Hub | `dockerhub_repos.png` | Repositorios `clinica-api` y `clinica-web` con etiquetas `latest` y SHA |
| Docker Compose | `compose_ps_healthy.png` | `docker compose ps` con `db`, `api` y `web` en estado *healthy* |
| Terraform | `terraform_plan_apply.png` | `terraform plan` y `apply` con recursos creados |
| Render | `render_servicios.png` | Servicios `api`, `web`, `n8n` y la base de datos activos |
| Flujo completo | `telegram_alerta.png`, `ui_portal.png`, `ui_recepcion.png` | Consulta web/Telegram y aviso al odontólogo |

## 4.6 Resultados, incidencias y correcciones

**Resultado de pruebas (verificado localmente): 78 aprobadas, 0 fallidas.**

| Módulo | Pruebas | Resultado |
|---|---|---|
| Motor de brechas y administración (`test_db_gaps.py`) | 7 | Aprobadas |
| IA, prompts y endpoint de triaje (`test_ai.py`) | 34 | Aprobadas |
| Endpoints de la API (`test_api_endpoints.py`) | 26 | Aprobadas |
| UI Streamlit (`test_ui.py`) | 4 | Aprobadas |
| Contratos (`test_schemas_hito1.py`) | 2 | Aprobadas |
| Bootstrap de BD (`test_bootstrap.py`) | 5 | Aprobadas |

| # | Incidencia detectada en la integración | Corrección aplicada |
|---|---|---|
| 1 | **Integrante 2:** la rama `feat/ai-triaje` (cliente de IA, prompts y `routes_triaje.py`) no estaba fusionada; `main` seguía con un endpoint `/api/triaje` simulado (mock del Hito 1) | Se fusionó `feat/ai-triaje`; `main.py` registra `routes_triaje` y las pruebas confirman que la app expone el endpoint real y no el mock |
| 2 | **Integrante 3:** la UI era un único `app.py` (sin `api_client.py`, `styles.py` ni `views/`) y enviaba `codigo_servicio=""`, lo que viola la restricción `UNIQUE` de PostgreSQL al crear un segundo servicio sin código | Se separó en `api_client.py`, `styles.py` y `views/`; el código vacío se envía como `null` (prueba incluida) |
| 3 | **Integrante 3:** la UI enviaba campos fuera del contrato (`tipo_consulta` en el triaje y `moneda` en el tarifario), exigía el teléfono y no mostraba el aviso clínico en todas las pantallas | Payload ajustado a `{paciente, canal, mensaje, contacto?}`; contacto opcional; aviso clínico siempre visible; `resumen_odontologo` nunca se muestra al paciente (prueba incluida) |
| 4 | Imagen web instalaba SDK de IA y copiaba todo `src/` | Imagen mínima con `requirements-web.txt` y solo `src/ui` |
| 5 | Contenedores ejecutaban como root, sin `HEALTHCHECK`; `web` y `n8n` no esperaban a una API sana | Usuario no root, `HEALTHCHECK` y `depends_on: service_healthy` |
| 6 | Contraseña de BD con valor por defecto en `docker-compose.yml`; `env_file` obligatorio; imagen `n8n:latest`; BD publicada en todas las interfaces | `POSTGRES_PASSWORD` obligatoria, `.env` opcional, n8n fijada a 2.41.7, puerto de BD solo en `127.0.0.1` |
| 7 | No existían pruebas de endpoints, CI/CD, Terraform ni documentación de despliegue | Se crearon `conftest.py`, `test_api_endpoints.py`, `test_ui.py`, `ci-cd.yml`, `infra/` y README |
| 8 | Tag de n8n sin verificar (`1.76.1`) | Verificado en la API de Docker Hub; se fijó `2.41.7`: el tag `1.76.4` existe pero su Telegram Trigger solo soporta v1/1.1 y los flujos del Integrante 4 usan v1.5 (nodos "?" al importar) |
| 9 | Terraform escrito de memoria: sintaxis sin contrastar con el proveedor | Contrastado con la documentación oficial de `render-oss/render` (v1.9.1): `runtime_source.image`, `disk`, `env_vars` y `connection_info` correctos; proveedor fijado a `1.8.0` (versión ya probada en el proyecto previo) |
| 10 | Render no ejecuta el `initdb` de Compose: la BD gestionada quedaba sin tablas, y abrirla a internet para cargarlas era inseguro | Módulo `src/db/bootstrap.py`: la API aplica `init.sql` y `seed_tarifario.sql` (idempotentes) al arrancar con `AUTO_INIT_DB=true`; la BD queda solo en red privada |
| 11 | Despliegue dependía de un deploy hook manual y de ejecutar Terraform a mano | Terraform integrado en el pipeline (patrón del proyecto TA1): estado en caché de Actions, `ignore_changes = all` por limitación del plan free y despliegue de la imagen `:<sha>` por la API de Render |

**Desviaciones de nomenclatura (no bloqueantes, documentadas):** el módulo de IA se llama `src/ai/client.py` (el plan indicaba `triage_service.py`), sus pruebas `tests/test_ai.py` (plan: `test_ai_triage.py`) y los flujos n8n se llaman `01 - Atención por Telegram.json` y `02 - Alerta de urgencia.json` (plan: `flujo_telegram_triaje.json`, `flujo_alerta_urgencia.json`). No se renombraron para no romper importaciones ni la documentación de los compañeros.

**Pendientes que dependen de credenciales o de terceros:** ejecución real de GitHub Actions y publicación en Docker Hub (secretos), `terraform apply` en Render (API key de Render), validación de n8n con bot y chat reales de Telegram (el flujo de alerta conserva el marcador `CONFIGURAR_CHAT_ID_ODONTOLOGO`), y pruebas de la pila con Docker Desktop encendido (no pudo validarse en este equipo porque el motor de Docker estaba apagado). `terraform validate` tampoco se ejecutó por no tener Terraform instalado.

## Referencias y anexos

- FastAPI: https://fastapi.tiangolo.com · Pydantic v2: https://docs.pydantic.dev · Streamlit: https://docs.streamlit.io
- PostgreSQL 16: https://www.postgresql.org/docs/16/ · Docker Compose: https://docs.docker.com/compose/
- GitHub Actions: https://docs.github.com/actions · Docker Hub: https://docs.docker.com/docker-hub/
- Render: https://render.com/docs · Deploy hooks: https://render.com/docs/deploy-hooks · Proveedor Terraform: https://registry.terraform.io/providers/render-oss/render
- n8n: https://docs.n8n.io · Telegram Bot API: https://core.telegram.org/bots/api
- Repositorio: `https://github.com/MatiasGaray05/Proyecto-Final-Herramientas-TIC` *(verificar URL exacta con `git remote -v`)*.

### Guía rápida de variables y despliegue
Ver `README.md` (secciones «Variables de entorno» y «Despliegue en Render con Terraform») y `.env.example`.

### Puntos clave para la sustentación (3 minutos)
1. **Qué hice (30 s):** contenerización de 4 servicios en `clinica_net`, con *healthchecks* y orden de arranque garantizado.
2. **Calidad (45 s):** 78 pruebas automáticas sin red ni créditos de IA; las pruebas de endpoints usan una BD en memoria y mocks de IA y n8n.
3. **CI/CD (45 s):** cada *push* a `main` prueba, publica las imágenes en Docker Hub y dispara Render.
4. **IaC y seguridad (30 s):** Terraform aprovisiona BD y servicios con variables sensibles; auditoría sin secretos en código ni en el historial de Git.
5. **Integración (30 s):** unifiqué las ramas de IA y UI; la UI solo consume la API, nunca muestra `resumen_odontologo` al paciente y siempre exhibe el aviso clínico.
