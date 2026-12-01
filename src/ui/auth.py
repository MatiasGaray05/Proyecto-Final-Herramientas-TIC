"""Control de acceso del Panel de Recepción (solo capa de interfaz).

Las credenciales vienen de RECEPCION_USER y RECEPCION_PASSWORD. Los valores por defecto
solo sirven para el entorno local; en Render deben definirse como variables de entorno.
"""

import hmac
import os
from html import escape
from typing import Optional

import streamlit as st

from src.ui.styles import aviso

KEY_AUTH = "recepcion_autenticada"
KEY_USER = "recepcion_usuario"
USUARIO_POR_DEFECTO = "recepcion"
PASSWORD_POR_DEFECTO = "clinica2026"


def _credenciales() -> tuple[str, str]:
    return (
        os.getenv("RECEPCION_USER", USUARIO_POR_DEFECTO),
        os.getenv("RECEPCION_PASSWORD", PASSWORD_POR_DEFECTO),
    )


def esta_autenticado() -> bool:
    return bool(st.session_state.get(KEY_AUTH, False))


def usuario_actual() -> Optional[str]:
    return st.session_state.get(KEY_USER)


def verificar(usuario: str, password: str) -> bool:
    """Compara ambas credenciales en tiempo constante, sin cortocircuito."""
    esperado_u, esperado_p = _credenciales()
    ok_u = hmac.compare_digest(usuario.encode("utf-8"), esperado_u.encode("utf-8"))
    ok_p = hmac.compare_digest(password.encode("utf-8"), esperado_p.encode("utf-8"))
    return ok_u and ok_p


def iniciar_sesion(usuario: str) -> None:
    st.session_state[KEY_AUTH] = True
    st.session_state[KEY_USER] = usuario
    # Mensaje de bienvenida que el panel muestra tras el st.rerun()
    st.session_state["flash"] = f"Sesión iniciada. Bienvenido/a, {usuario}."


def cerrar_sesion() -> None:
    st.session_state[KEY_AUTH] = False
    st.session_state.pop(KEY_USER, None)


def render_sesion_activa(clave: str) -> None:
    """Muestra el usuario con sesión activa y el botón para cerrarla."""
    st.caption(f"Sesión activa: {usuario_actual() or '—'}")
    if st.button("Cerrar sesión", key=f"cerrar_sesion_{clave}"):
        cerrar_sesion()
        st.rerun()


def render_login() -> None:
    """Pantalla de acceso centrada. No realiza ninguna llamada a la API."""
    _, centro, _ = st.columns([1, 1.4, 1])
    with centro:
        st.markdown(
            '<div class="card"><div class="card-title">'
            "🔒 Acceso restringido — Personal de la clínica</div>"
            '<div class="card-meta">Ingresa con tu usuario para ver las consultas, '
            "el tarifario y las brechas de conocimiento.</div></div>",
            unsafe_allow_html=True,
        )
        with st.form("form_login_recepcion"):
            usuario = st.text_input("Usuario")
            password = st.text_input("Contraseña", type="password")
            enviado = st.form_submit_button("Ingresar", type="primary", use_container_width=True)
        if enviado:
            if verificar(usuario.strip(), password):
                iniciar_sesion(usuario.strip())
                st.rerun()
            st.error("Usuario o contraseña incorrectos.")
        if "RECEPCION_PASSWORD" not in os.environ:
            aviso("Se están usando las credenciales de desarrollo. "
                  "Define RECEPCION_USER y RECEPCION_PASSWORD antes de desplegar.", "media")
        st.caption(escape("El Portal del Paciente sigue siendo de acceso libre."))
