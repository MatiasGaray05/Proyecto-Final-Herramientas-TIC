variable "render_api_key" {
  description = "API key de Render (Account Settings > API Keys)."
  type        = string
  sensitive   = true
}

variable "render_owner_id" {
  description = "ID del usuario o equipo dueño de los recursos en Render (usr-... o tea-...)."
  type        = string
  sensitive   = true
}

variable "dockerhub_username" {
  description = "Usuario de Docker Hub donde el pipeline publica clinica-api y clinica-web."
  type        = string
}

variable "ai_api_key" {
  description = "API key del proveedor de IA (OpenAI o Groq)."
  type        = string
  sensitive   = true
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

variable "n8n_alert_webhook_url" {
  description = "URL pública del webhook de alertas de n8n (túnel o n8n externo). Vacío = sin alertas externas."
  type        = string
  default     = ""
}

variable "project_name" {
  description = "Prefijo para los nombres de los recursos."
  type        = string
  default     = "clinica-dental"
}

variable "region" {
  description = "Región de Render (frankfurt, ohio, oregon, singapore, virginia)."
  type        = string
  default     = "oregon"
}

variable "service_plan" {
  description = "Plan de los servicios web api y web."
  type        = string
  default     = "free"
}

variable "db_plan" {
  description = "Plan de PostgreSQL. 'free' permite una sola BD por cuenta y expira a los 30 días."
  type        = string
  default     = "free"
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

variable "enable_n8n" {
  description = "Desplegar n8n en Render (requiere plan de pago por el disco persistente)."
  type        = bool
  default     = false
}

variable "n8n_plan" {
  description = "Plan del servicio n8n."
  type        = string
  default     = "starter"
}

variable "n8n_image_tag" {
  description = "Versión de la imagen de n8n."
  type        = string
  default     = "2.41.7"
}

variable "n8n_webhook_url" {
  description = "URL pública HTTPS de n8n (con barra final) para WEBHOOK_URL; solo si enable_n8n = true."
  type        = string
  default     = ""
}
