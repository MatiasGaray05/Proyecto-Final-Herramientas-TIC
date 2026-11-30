# Clínica Dental IA — Infraestructura en Render (Terraform).
#
#   render_postgres    -> PostgreSQL 16 (plan free)
#   render_web_service -> api (FastAPI) y web (Streamlit) desde imágenes de Docker Hub (plan free)
#   n8n                -> opcional; desactivado por defecto (necesita plan de pago por el disco)
#
# Terraform solo CREA los recursos (idempotente). El despliegue de cada versión lo hace el
# pipeline por la API de Render con la imagen exacta del commit (:<sha>).
# Ver .github/workflows/ci-cd.yml -> job deploy-infra.

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    render = {
      source  = "render-oss/render"
      version = "1.8.0"
    }
  }
}

provider "render" {
  api_key  = var.render_api_key
  owner_id = var.render_owner_id
}

# ---------- Base de datos ----------
resource "render_postgres" "db" {
  name    = "${var.project_name}-db"
  plan    = var.db_plan
  region  = var.region
  version = "16"

  database_name = var.postgres_db
  database_user = var.postgres_user
  # Sin ip_allow_list: solo accesible por la red privada de Render (más seguro).
  # El esquema lo aplica la API al arrancar (AUTO_INIT_DB=true).
}

# ---------- API (FastAPI) ----------
resource "render_web_service" "api" {
  name   = "${var.project_name}-api"
  plan   = var.service_plan
  region = var.region

  runtime_source = {
    image = {
      image_url = "docker.io/${var.dockerhub_username}/clinica-api"
      tag       = "latest"
    }
  }

  health_check_path = "/health"

  env_vars = merge(
    {
      DATABASE_URL = { value = render_postgres.db.connection_info.internal_connection_string }
      AUTO_INIT_DB = { value = "true" }
      AI_PROVIDER  = { value = var.ai_provider }
      AI_MODEL     = { value = var.ai_model }
      AI_API_KEY   = { value = var.ai_api_key }
    },
    # Webhook de n8n (túnel/n8n externo o el servicio de este módulo). Vacío = sin alertas externas.
    local.n8n_alert_webhook != "" ? { N8N_ALERT_WEBHOOK_URL = { value = local.n8n_alert_webhook } } : {}
  )

  lifecycle {
    # El proveedor envía `maintenance_mode` en cualquier UPDATE y la API de Render lo rechaza en
    # plan free (render-oss/terraform-provider-render#80). Terraform crea el servicio una vez y no
    # lo toca; los redeploys los dispara el pipeline por la API de Render.
    ignore_changes = all
  }
}

# ---------- Interfaz web (Streamlit) ----------
resource "render_web_service" "web" {
  name   = "${var.project_name}-web"
  plan   = var.service_plan
  region = var.region

  runtime_source = {
    image = {
      image_url = "docker.io/${var.dockerhub_username}/clinica-web"
      tag       = "latest"
    }
  }

  health_check_path = "/_stcore/health"

  env_vars = {
    API_BASE_URL = { value = render_web_service.api.url }
  }

  lifecycle {
    ignore_changes = all
  }
}

# ---------- n8n (opcional) ----------
resource "render_web_service" "n8n" {
  count = var.enable_n8n ? 1 : 0

  name   = "${var.project_name}-n8n"
  plan   = var.n8n_plan # el disco persistente exige un plan de pago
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
    var.n8n_webhook_url != "" ? { WEBHOOK_URL = { value = var.n8n_webhook_url } } : {}
  )

  lifecycle {
    ignore_changes = all
  }
}

locals {
  # Prioridad: URL explícita (túnel/n8n externo) > servicio n8n creado aquí > ninguna.
  n8n_alert_webhook = var.n8n_alert_webhook_url != "" ? var.n8n_alert_webhook_url : (
    var.enable_n8n ? "${render_web_service.n8n[0].url}/webhook/alerta-urgencia" : ""
  )
}
