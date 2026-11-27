# Clínica Dental IA — Starter Kit (Hito 1 v2)

## Inicio rápido en local (4 contenedores)
1. Copiar `.env.example` como `.env` y completar tus credenciales locales.
2. Levantar todo el stack en la red `clinica_net`:
   ```bash
   docker compose up --build
   ```
   *(Si ya habías levantado la versión anterior de PostgreSQL, ejecuta primero `docker compose down -v` para inicializar el esquema v2).*
3. Accesos locales:
   - **FastAPI (Swagger UI):** http://localhost:8000/docs
   - **Streamlit (Interfaz Web):** http://localhost:8501
   - **n8n (Automatización):** http://localhost:5678
   - **PostgreSQL:** `localhost:5432` (host interno `db`)
4. Ejecutar pruebas unitarias base:
   ```bash
   pytest -v
   ```
