"""Portal del Paciente: formulario de consulta y resultado de triaje."""

from html import escape

import streamlit as st

from src.ui import api_client
from src.ui.styles import aviso, aviso_clinico, badge_urgencia

_MENSAJE_URGENCIA = {
    "alta": "Tu caso fue clasificado como prioritario. Acude cuanto antes a la clínica.",
    "media": "Te recomendamos una evaluación pronta con el odontólogo.",
    "baja": "Tu consulta es de carácter informativo o de rutina.",
}


def _mostrar_resultado(data: dict) -> None:
    # Nunca se muestra `resumen_odontologo`: es contenido técnico para el odontólogo.
    urgencia = str(data.get("urgencia", "baja")).lower()
    st.markdown(
        '<div class="card">'
        f'<div class="card-title">Resultado de tu orientación {badge_urgencia(urgencia)}</div>'
        '<div class="card-label">Respuesta</div>'
        f'<div class="card-body">{escape(data.get("respuesta_paciente", ""))}</div>'
        '<div class="card-label">Servicio sugerido</div>'
        f'<div class="card-body">{escape(data.get("servicio_recomendado", "—"))}</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    aviso(_MENSAJE_URGENCIA.get(urgencia, _MENSAJE_URGENCIA["baja"]), urgencia)

    if data.get("alerta_disparada"):
        aviso("🔔 Se notificó de inmediato al odontólogo de turno sobre tu caso.", "alta")
    elif data.get("requiere_alerta"):
        aviso("🔔 Tu caso requiere atención prioritaria. La clínica fue marcada para revisarlo.", "media")
    if data.get("es_brecha"):
        aviso(
            "📌 Tu consulta incluye información que aún no tenemos disponible. "
            "Fue registrada para que el equipo de la clínica te responda.",
        )


def render() -> None:
    st.subheader("Orientación y triaje odontológico")
    st.caption("Cuéntanos qué sientes o qué necesitas y recibirás una orientación inicial al instante.")
    aviso_clinico()

    with st.form("form_triaje", clear_on_submit=False):
        c1, c2 = st.columns(2)
        paciente = c1.text_input("Nombre completo *", max_chars=150)
        contacto = c2.text_input("Teléfono de contacto (opcional)", max_chars=100)
        mensaje = st.text_area(
            "Describe tu consulta o síntoma *", height=130, max_chars=2000,
            placeholder="Ej.: Tengo dolor fuerte en una muela desde ayer y se me hinchó la mejilla.",
        )
        enviado = st.form_submit_button("Enviar consulta", type="primary", use_container_width=True)

    if not enviado:
        return
    if len(paciente.strip()) < 2 or len(mensaje.strip()) < 3:
        st.warning("Completa tu nombre y describe tu consulta (mínimo 3 caracteres).")
        return

    try:
        with st.spinner("Analizando tu consulta con el asistente de triaje…"):
            data = api_client.enviar_triaje(paciente.strip(), mensaje.strip(), contacto.strip() or None)
    except api_client.ApiError as exc:
        st.error(f"No pudimos procesar tu consulta: {exc}")
        return
    _mostrar_resultado(data)
