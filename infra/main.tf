# Infraestructura como Código — Plataforma de Triaje Dental en Render.
# Aprovisiona: PostgreSQL gestionado + servicios web api, web y (opcional) n8n desde imágenes de Docker Hub.
# Los valores sensibles llegan por variables `sensitive`; nunca se escriben en este archivo.

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    render = {
      source  = "render-oss/render"
      version = "~> 1.9"
    }
  }
}

provider "render" {
  api_key  = var.render_api_key
  owner_id = var.render_owner_id
}

# ---------------------------------------------------------------------------
# Base de datos PostgreSQL gestionada
# ---------------------------------------------------------------------------
resource "render_postgres" "db" {
  name          = "${var.project_name}-db"
  plan          = var.db_plan
  region        = var.region
  version       = "16"
  database_name = var.postgres_db
  database_user = var.postgres_user

  # Vacío = solo red privada de Render. Añade tu IP/32 para cargar sql/init.sql desde tu PC.
  ip_allow_list = var.db_allowed_cidrs
}

# ---------------------------------------------------------------------------
# API (FastAPI) — imagen publicada por el pipeline CI/CD en Docker Hub
# ---------------------------------------------------------------------------
resource "render_web_service" "api" {
  name   = "${var.project_name}-api"
  plan   = var.service_plan
  region = var.region

  runtime_source = {
    image = {
      image_url = "docker.io/${var.dockerhub_username}/clinica-api"
      tag       = var.image_tag
    }
  }

  health_check_path = "/health"

  env_vars = merge(
    {
      DATABASE_URL = { value = render_postgres.db.connection_info.internal_connection_string }
      AI_PROVIDER  = { value = var.ai_provider }
      AI_MODEL     = { value = var.ai_model }
      AI_API_KEY   = { value = var.ai_api_key }
    },
    var.enable_n8n ? {
      N8N_ALERT_WEBHOOK_URL = { value = "${render_web_service.n8n[0].url}/webhook/alerta-urgencia" }
    } : {}
  )
}

# ---------------------------------------------------------------------------
# Interfaz web (Streamlit) — consume la API por su URL pública
# ---------------------------------------------------------------------------
resource "render_web_service" "web" {
  name   = "${var.project_name}-web"
  plan   = var.service_plan
  region = var.region

  runtime_source = {
    image = {
      image_url = "docker.io/${var.dockerhub_username}/clinica-web"
      tag       = var.image_tag
    }
  }

  health_check_path = "/_stcore/health"

  env_vars = {
    API_BASE_URL = { value = render_web_service.api.url }
  }
}

# ---------------------------------------------------------------------------
# n8n (automatización y alertas por Telegram) — opcional
# ---------------------------------------------------------------------------
resource "render_web_service" "n8n" {
  count = var.enable_n8n ? 1 : 0

  name   = "${var.project_name}-n8n"
  plan   = var.n8n_plan # los discos persistentes requieren un plan de pago
  region = var.region

  runtime_source = {
    image = {
      image_url = "docker.n8n.io/n8nio/n8n"
      tag       = var.n8n_image_tag
    }
  }

  disk = {
    name       = "n8n-data"
    size_gb    = 1
    mount_path = "/home/node/.n8n"
  }

  env_vars = merge(
    {
      N8N_PORT         = { value = "5678" }
      N8N_PROTOCOL     = { value = "https" }
      GENERIC_TIMEZONE = { value = "America/Lima" }
      TZ               = { value = "America/Lima" }
    },
    # Variables opcionales: solo se definen si tienen valor (Render rechaza valores vacíos).
    var.n8n_basic_auth_password != "" ? {
      N8N_BASIC_AUTH_USER     = { value = var.n8n_basic_auth_user }
      N8N_BASIC_AUTH_PASSWORD = { value = var.n8n_basic_auth_password }
    } : {},
    # URL pública HTTPS del propio servicio (se conoce tras el primer apply; se completa en un segundo apply).
    var.n8n_webhook_url != "" ? { WEBHOOK_URL = { value = var.n8n_webhook_url } } : {}
  )
}
