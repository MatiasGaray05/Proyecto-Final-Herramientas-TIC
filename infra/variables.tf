variable "render_api_key" {
  description = "API key de Render (Account Settings > API Keys)."
  type        = string
  sensitive   = true
}

variable "render_owner_id" {
  description = "ID del workspace/owner de Render (usr-... o tea-...)."
  type        = string
}

variable "project_name" {
  description = "Prefijo para los nombres de los recursos."
  type        = string
  default     = "clinica-dental"
}

variable "region" {
  description = "Región de Render."
  type        = string
  default     = "oregon"
}

variable "dockerhub_username" {
  description = "Usuario de Docker Hub donde el pipeline publica clinica-api y clinica-web."
  type        = string
}

variable "image_tag" {
  description = "Tag de las imágenes api y web."
  type        = string
  default     = "latest"
}

variable "service_plan" {
  description = "Plan de los servicios web api y web."
  type        = string
  default     = "starter"
}

variable "db_plan" {
  description = "Plan de PostgreSQL gestionado."
  type        = string
  default     = "basic_256mb"
}

variable "postgres_db" {
  description = "Nombre de la base de datos."
  type        = string
  default     = "clinica_db"
}

variable "postgres_user" {
  description = "Usuario de la base de datos."
  type        = string
  default     = "clinica_user"
}

variable "db_allowed_cidrs" {
  description = "IPs externas autorizadas a conectarse a PostgreSQL (p. ej. tu IP pública /32). Vacío = solo red privada."
  type = list(object({
    cidr_block  = string
    description = string
  }))
  default = []
}

variable "ai_provider" {
  description = "Proveedor de IA: openai o groq."
  type        = string
  default     = "openai"

  validation {
    condition     = contains(["openai", "groq"], var.ai_provider)
    error_message = "ai_provider debe ser openai o groq."
  }
}

variable "ai_model" {
  description = "Modelo de IA."
  type        = string
  default     = "gpt-4o-mini"
}

variable "ai_api_key" {
  description = "API key del proveedor de IA."
  type        = string
  sensitive   = true
}

variable "enable_n8n" {
  description = "Desplegar n8n en Render (requiere plan de pago por el disco persistente)."
  type        = bool
  default     = true
}

variable "n8n_plan" {
  description = "Plan del servicio n8n."
  type        = string
  default     = "starter"
}

variable "n8n_image_tag" {
  description = "Versión de la imagen de n8n."
  type        = string
  default     = "1.76.4"
}

variable "n8n_basic_auth_user" {
  description = "Usuario de acceso a n8n."
  type        = string
  default     = "admin"
}

variable "n8n_basic_auth_password" {
  description = "Contraseña de acceso a n8n."
  type        = string
  sensitive   = true
  default     = ""
}

variable "n8n_webhook_url" {
  description = "URL pública HTTPS de n8n (con barra final) para WEBHOOK_URL; se conoce tras el primer apply."
  type        = string
  default     = ""
}
