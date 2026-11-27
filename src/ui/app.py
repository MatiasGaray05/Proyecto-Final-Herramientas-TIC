"""Esqueleto base de Streamlit (Hito 1) para verificar conectividad con FastAPI."""

import os
import httpx
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000")

st.set_page_config(page_title="Clínica Dental — Triaje Inteligente", layout="wide")
st.title("Clínica Dental — Plataforma de Triaje Inteligente (Hito 1)")
st.caption("Esqueleto base para validar la conexión entre Streamlit y FastAPI en clinica_net.")

if st.button("Verificar estado de la API (/health)"):
    try:
        resp = httpx.get(f"{API_BASE_URL}/health", timeout=5.0)
        st.success(f"Conexión exitosa con FastAPI: {resp.json()}")
    except Exception as exc:
        st.error(f"No se pudo conectar con {API_BASE_URL}: {exc}")
