"""Configuración centralizada a partir de variables de entorno."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Base de datos
    database_url: str = "postgresql://clinica_user:clinica_pass@db:5432/clinica_db"

    # Proveedor de IA
    ai_provider: str = "openai"
    ai_api_key: str = ""
    ai_model: str = "gpt-4o-mini"

    # Aplica sql/init.sql y sql/seed_tarifario.sql al arrancar la API (idempotente).
    # Se activa en Render, donde no existe el initdb de Docker Compose.
    auto_init_db: bool = False

    # Comunicación interna entre servicios
    api_base_url: str = "http://api:8000"
    n8n_alert_webhook_url: str = "http://n8n:5678/webhook/alerta-urgencia"


@lru_cache
def get_settings() -> Settings:
    return Settings()
