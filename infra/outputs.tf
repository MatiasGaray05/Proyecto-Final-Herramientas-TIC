output "api_url" {
  description = "URL pública de la API (FastAPI)."
  value       = render_web_service.api.url
}

output "api_service_id" {
  description = "ID del servicio api en Render."
  value       = render_web_service.api.id
}

output "web_url" {
  description = "URL pública de la interfaz Streamlit."
  value       = render_web_service.web.url
}

output "web_service_id" {
  description = "ID del servicio web en Render."
  value       = render_web_service.web.id
}

output "n8n_url" {
  description = "URL pública de n8n (vacía si enable_n8n = false)."
  value       = var.enable_n8n ? render_web_service.n8n[0].url : ""
}

output "postgres_id" {
  description = "ID de la base de datos PostgreSQL en Render."
  value       = render_postgres.db.id
}
