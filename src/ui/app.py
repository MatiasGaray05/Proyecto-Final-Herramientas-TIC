"""Aplicación Streamlit: portal del paciente y panel de recepción/odontología.

La UI solo consume FastAPI (API_BASE_URL); no accede a la base de datos ni a la IA.
"""

import streamlit as st

from src.ui import api_client
from src.ui.styles import header_html, inject_css
from src.ui.views import paciente_view, recepcion_view

NOMBRE_CLINICA = "Clínica Dental Villegas"
SUBTITULO = "Triaje asistido por IA · Detección de brechas · Alertas multicanal"
VISTAS = ("Portal del Paciente", "Panel de Recepción / Odontología")


def main() -> None:
    st.set_page_config(page_title=f"{NOMBRE_CLINICA} — Triaje", page_icon="🦷", layout="wide")
    inject_css()
    st.markdown(header_html(NOMBRE_CLINICA, SUBTITULO), unsafe_allow_html=True)

    with st.sidebar:
        st.markdown("### Estado del sistema")
        try:
            estado = api_client.health()
            if estado.get("database") == "connected":
                st.success("API y base de datos conectadas")
            else:
                st.warning("API activa, base de datos sin conexión")
        except api_client.ApiError:
            st.error("Sin conexión con la API")
        st.caption(f"API: {api_client.API_BASE_URL}")

    vista = st.radio("Navegación", VISTAS, horizontal=True, label_visibility="collapsed")
    if vista == VISTAS[0]:
        paciente_view.render()
    else:
        recepcion_view.render()


main()
