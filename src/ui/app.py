"""Aplicación Streamlit: portal del paciente y panel de recepción/odontología.

La UI solo consume FastAPI (API_BASE_URL); no accede a la base de datos ni a la IA.
"""

import streamlit as st

from src.ui import api_client, auth
from src.ui.styles import header_html, inject_css
from src.ui.views import paciente_view, recepcion_view

NOMBRE_CLINICA = "Clínica Dental Villegas"
SUBTITULO = "Triaje asistido por IA · Detección de brechas · Alertas multicanal"
VISTAS = ("paciente", "recepcion")  # claves internas estables para st.radio


def _etiquetas_vistas() -> dict[str, str]:
    candado = "🔓" if auth.esta_autenticado() else "🔒"
    return {"paciente": "Portal del Paciente", "recepcion": f"{candado} Panel de Recepción / Odontología"}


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
        if auth.esta_autenticado():
            st.markdown("### Sesión")
            auth.render_sesion_activa("sidebar")

    # El texto del radio cambia con la sesión (🔒/🔓) y eso renueva el widget en Streamlit;
    # por eso la vista elegida se guarda aparte y se restaura con `index`.
    actual = st.session_state.get("vista_activa", "paciente")
    clave = "nav_auth" if auth.esta_autenticado() else "nav_anon"
    vista = st.radio("Navegación", VISTAS, index=VISTAS.index(actual), horizontal=True,
                     label_visibility="collapsed", format_func=_etiquetas_vistas().get, key=clave)
    st.session_state["vista_activa"] = vista
    if vista == "paciente":
        paciente_view.render()
    else:
        recepcion_view.render()


main()
