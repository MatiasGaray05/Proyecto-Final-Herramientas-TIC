output "api_url" {
  description = "URL pública de la API (FastAPI)."
  value       = render_web_service.api.url
}

output "web_url" {
  description = "URL pública de la interfaz Streamlit."
  value       = render_web_service.web.url
}

output "n8n_url" {
  description = "URL pública de n8n (vacía si enable_n8n = false)."
  value       = var.enable_n8n ? render_web_service.n8n[0].url : ""
}

output "api_service_id" {
  description = "ID del servicio api (útil para configurar el deploy hook en GitHub)."
  value       = render_web_service.api.id
}

output "db_psql_command" {
  description = "Comando psql para cargar sql/init.sql y sql/seed_tarifario.sql (requiere tu IP en db_allowed_cidrs)."
  value       = render_postgres.db.connection_info.psql_command
  sensitive   = true
}

output "db_internal_connection_string" {
  description = "Cadena de conexión interna de PostgreSQL."
  value       = render_postgres.db.connection_info.internal_connection_string
  sensitive   = true
}
