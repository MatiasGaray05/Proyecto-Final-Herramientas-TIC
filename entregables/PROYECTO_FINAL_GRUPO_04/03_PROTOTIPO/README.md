# 03_PROTOTIPO

Prototipo funcional: plataforma de triaje dental con interfaz Streamlit, API FastAPI, PostgreSQL y n8n.

## Cómo ejecutarlo
1. Descomprimir `04_CODIGO_Y_CONFIGURACION/` y entrar en esa carpeta.
2. `Copy-Item .env.example .env` y completar `POSTGRES_PASSWORD` y `AI_API_KEY`.
3. `docker compose up --build`
4. Abrir http://localhost:8501 (interfaz), http://localhost:8000/docs (API) y http://localhost:5678 (n8n).

## Material a colocar en esta carpeta (lo aportan los integrantes)
- `video_demo.mp4`: recorrido de 2–3 minutos (consulta web, alerta en Telegram, panel de recepción, resolver brecha).
- Capturas de pantalla: `portal_paciente.png`, `panel_recepcion.png`, `brechas.png`, `alerta_telegram.png`.

No incluir `.env`, tokens ni capturas donde se vean credenciales.
