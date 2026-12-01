"""Panel de Recepción / Odontología: KPIs, consultas, tarifario y brechas."""

import pandas as pd
import streamlit as st

from src.ui import api_client, auth
from src.ui.styles import (
    COLOR_PRIMARIO,
    COLOR_URGENCIA,
    render_kpi,
    tarjeta_brecha_html,
    tarjeta_consulta_html,
)


def _flash(mensaje: str) -> None:
    """Guarda una confirmación para mostrarla tras el st.rerun()."""
    st.session_state["flash"] = mensaje


def _mostrar_flash() -> None:
    mensaje = st.session_state.pop("flash", None)
    if mensaje:
        st.success(mensaje, icon="✅")


def _kpis() -> None:
    try:
        k = api_client.kpis()
    except api_client.ApiError as exc:
        st.warning(f"No se pudieron cargar los indicadores: {exc}")
        return
    c1, c2, c3 = st.columns(3)
    render_kpi(c1, "Total de consultas", k.get("total_consultas", 0), COLOR_PRIMARIO,
               f"Web {k.get('total_web', 0)} · Telegram {k.get('total_telegram', 0)}")
    render_kpi(c2, "Urgencias altas activas", k.get("urgencias_altas", 0), COLOR_URGENCIA["alta"],
               "Requieren atención prioritaria")
    render_kpi(c3, "Brechas pendientes", k.get("brechas_pendientes", 0), COLOR_URGENCIA["media"],
               "Preguntas sin cobertura")
    st.write("")


def _tab_consultas() -> None:
    f1, f2 = st.columns(2)
    urgencia = f1.selectbox("Urgencia", ["todas", "alta", "media", "baja"])
    canal = f2.selectbox("Canal", ["todos", "web", "telegram"])
    try:
        with st.spinner("Cargando consultas…"):
            datos = api_client.consultas(
                None if urgencia == "todas" else urgencia, None if canal == "todos" else canal
            )
    except api_client.ApiError as exc:
        st.error(str(exc))
        return
    if not datos:
        st.info("No hay consultas que coincidan con los filtros.")
        return
    st.caption(f"{len(datos)} consulta(s)")
    for c in datos:
        st.markdown(tarjeta_consulta_html(c), unsafe_allow_html=True)


def _tabla_servicios(servicios: list[dict]) -> None:
    df = pd.DataFrame(servicios)[["codigo_servicio", "categoria", "nombre_servicio", "precio_ref", "activo"]]
    st.dataframe(
        df, hide_index=True, use_container_width=True,
        column_config={
            "codigo_servicio": "Código", "categoria": "Categoría", "nombre_servicio": "Servicio",
            "precio_ref": st.column_config.NumberColumn("Precio ref.", format="S/ %.2f"),
            "activo": st.column_config.CheckboxColumn("Activo", disabled=True),
        },
    )


def _form_nuevo_servicio() -> None:
    st.markdown("##### Nuevo servicio")
    with st.form("form_nuevo_servicio", clear_on_submit=True):
        codigo = st.text_input("Código (opcional)")
        categoria = st.text_input("Categoría *")
        nombre = st.text_input("Nombre *")
        descripcion = st.text_area("Descripción *")
        precio = st.number_input("Precio de referencia (S/)", min_value=0.0, step=10.0)
        if st.form_submit_button("Crear servicio", type="primary"):
            datos = {
                "codigo_servicio": codigo.strip() or None,  # "" violaría el UNIQUE en BD
                "categoria": categoria.strip(), "nombre_servicio": nombre.strip(),
                "descripcion": descripcion.strip(), "precio_ref": precio, "activo": True,
            }
            try:
                with st.spinner("Guardando servicio…"):
                    api_client.crear_servicio(datos)
            except api_client.ApiError as exc:
                st.error(f"No se pudo crear el servicio: {exc}")
            else:
                _flash(f"Servicio «{datos['nombre_servicio']}» creado correctamente.")
                st.rerun()


def _form_editar_servicio(servicios: list[dict]) -> None:
    st.markdown("##### Editar servicio")
    if not servicios:
        st.info("Aún no hay servicios registrados.")
        return
    opciones = {f"{s.get('codigo_servicio') or s['id']} · {s['nombre_servicio']}": s for s in servicios}
    actual = opciones[st.selectbox("Servicio", list(opciones))]
    with st.form(f"form_editar_{actual['id']}"):
        precio = st.number_input("Precio de referencia (S/)", min_value=0.0, step=10.0,
                                 value=float(actual["precio_ref"]))
        descripcion = st.text_area("Descripción", value=actual["descripcion"])
        activo = st.checkbox("Servicio activo", value=bool(actual["activo"]))
        if st.form_submit_button("Actualizar servicio", type="primary"):
            try:
                with st.spinner("Actualizando…"):
                    api_client.actualizar_servicio(actual["id"], {
                        "precio_ref": precio, "descripcion": descripcion.strip(), "activo": activo,
                    })
            except api_client.ApiError as exc:
                st.error(f"No se pudo actualizar: {exc}")
            else:
                _flash(f"Servicio «{actual['nombre_servicio']}» actualizado.")
                st.rerun()


def _tab_tarifario() -> None:
    try:
        servicios = api_client.servicios()
    except api_client.ApiError as exc:
        st.error(str(exc))
        return
    if servicios:
        _tabla_servicios(servicios)
    c1, c2 = st.columns(2)
    with c1:
        _form_nuevo_servicio()
    with c2:
        _form_editar_servicio(servicios)


def _tab_brechas() -> None:
    estado = st.radio("Mostrar", ["pendiente", "resuelta", "todas"], horizontal=True)
    try:
        brechas = api_client.brechas(None if estado == "todas" else estado)
    except api_client.ApiError as exc:
        st.error(str(exc))
        return
    if not brechas:
        st.info("No hay brechas en este estado. 🎉" if estado == "pendiente" else "Sin resultados.")
        return
    for b in brechas:
        st.markdown(tarjeta_brecha_html(b), unsafe_allow_html=True)
        if b["estado"] == "pendiente":
            with st.form(f"form_brecha_{b['id']}", border=False):
                n1, n2 = st.columns([4, 1])
                nota = n1.text_input("Nota de resolución", key=f"nota_{b['id']}",
                                     placeholder="Ej.: Se agregó el servicio al tarifario")
                n2.write("")
                if n2.form_submit_button("Marcar como resuelta", type="primary"):
                    try:
                        with st.spinner("Resolviendo brecha…"):
                            api_client.resolver_brecha(b["id"], nota)
                    except api_client.ApiError as exc:
                        st.error(f"No se pudo resolver: {exc}")
                    else:
                        _flash(f"Brecha #{b['id']} marcada como resuelta.")
                        st.rerun()


def render() -> None:
    if not auth.esta_autenticado():
        auth.render_login()
        return
    titulo, sesion = st.columns([3, 1])
    titulo.subheader("Panel de Recepción / Odontología")
    with sesion:
        auth.render_sesion_activa("panel")
    _mostrar_flash()
    _kpis()
    t1, t2, t3 = st.tabs(["📋 Consultas", "💳 Tarifario", "🧩 Brechas de conocimiento"])
    with t1:
        _tab_consultas()
    with t2:
        _tab_tarifario()
    with t3:
        _tab_brechas()
