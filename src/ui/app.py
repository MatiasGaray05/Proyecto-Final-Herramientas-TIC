import os
import httpx
import streamlit as st

st.set_page_config(
    page_title="Clínica Dental Villegas - Triaje y Recepción",
    page_icon="🦷",
    layout="wide"
)

API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000")

st.title("🦷 Clínica Dental Villegas")
st.caption("Sistema Inteligente de Triaje Odontológico Multicanal, Gestión Tarifaria y Brechas de Conocimiento")

modo = st.sidebar.radio("Seleccione Vista:", ["Portal del Paciente", "Panel de Recepción"])

try:
    health = httpx.get(f"{API_BASE_URL}/health", timeout=3.0).json()
    st.sidebar.success(f"API conectada ({health.get('database', 'ok')})")
except Exception:
    st.sidebar.error("Sin conexión con FastAPI")

if modo == "Portal del Paciente":
    st.header("Orientación y Triaje Odontológico")
    with st.form("form_triaje"):
        c1, c2 = st.columns(2)
        paciente = c1.text_input("Nombre completo *")
        contacto = c2.text_input("Teléfono o WhatsApp *")
        tipo_consulta = c1.selectbox("Motivo *", ["sintoma", "precio", "general"])
        mensaje = st.text_area("Describe tu consulta o síntoma *", height=100)
        enviado = st.form_submit_button("Enviar consulta", type="primary")

    if enviado:
        if not paciente.strip() or not contacto.strip() or not mensaje.strip():
            st.warning("Completa todos los campos obligatorios (*).")
        else:
            payload = {
                "paciente": paciente.strip(),
                "contacto": contacto.strip(),
                "canal": "web",
                "tipo_consulta": tipo_consulta,
                "mensaje": mensaje.strip()
            }
            try:
                resp = httpx.post(f"{API_BASE_URL}/api/triaje", json=payload, timeout=15.0)
                if resp.status_code in (200, 201):
                    data = resp.json()
                    urg = data.get("urgencia", "baja").lower()
                    if urg == "alta":
                        st.error("🚨 PRIORIDAD ALTA: Odontólogo notificado.")
                    elif urg == "media":
                        st.warning("⚠️ PRIORIDAD MEDIA: Evaluación pronta.")
                    else:
                        st.success("✅ PRIORIDAD BAJA: Consulta informativa.")

                    st.info(data.get("respuesta_paciente", ""))
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Urgencia", urg.upper())
                    m2.metric("Servicio", data.get("servicio_recomendado") or "General")
                    m3.metric("Alerta", "Sí" if data.get("requiere_alerta") else "No")
                else:
                    st.error(f"Error HTTP {resp.status_code}: {resp.text}")
            except Exception as e:
                st.error(f"Error de conexión: {e}")
elif modo == "Panel de Recepción":
    st.header("Panel Administrativo de Recepción")
    try:
        kpis = httpx.get(f"{API_BASE_URL}/api/kpis", timeout=5.0).json()
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Total", kpis.get("total_consultas", 0))
        k2.metric("Urgencias Altas", kpis.get("urgencias_altas", 0))
        k3.metric("Web", kpis.get("total_web", 0))
        k4.metric("Telegram", kpis.get("total_telegram", 0))
        k5.metric("Brechas", kpis.get("brechas_pendientes", 0))
    except Exception:
        st.warning("No se pudieron cargar los KPIs.")

    st.divider()
    t1, t2, t3 = st.tabs(["Consultas", "Tarifario", "Brechas"])

    with t1:
        f1, f2 = st.columns(2)
        urg_f = f1.selectbox("Urgencia", ["todas", "alta", "media", "baja"])
        can_f = f2.selectbox("Canal", ["todos", "web", "telegram"])
        params = {}
        if urg_f != "todas":
            params["urgencia"] = urg_f
        if can_f != "todos":
            params["canal"] = can_f
        try:
            datos = httpx.get(f"{API_BASE_URL}/api/consultas", params=params, timeout=5.0).json()
            st.dataframe(datos, use_container_width=True)
        except Exception as e:
            st.error(f"Error: {e}")

    with t2:
        try:
            srvs = httpx.get(f"{API_BASE_URL}/api/servicios", params={"solo_activos": False}, timeout=5.0).json()
            st.dataframe(srvs, use_container_width=True)
        except Exception:
            srvs = []

        c_new, c_edit = st.columns(2)
        with c_new:
            st.subheader("Nuevo Servicio")
            with st.form("f_new"):
                cod = st.text_input("Código")
                cat = st.text_input("Categoría")
                nom = st.text_input("Nombre")
                desc = st.text_area("Descripción")
                pre = st.number_input("Precio (S/)", min_value=0.0, step=10.0)
                if st.form_submit_button("Crear"):
                    body = {
                        "codigo_servicio": cod.strip(),
                        "categoria": cat.strip(),
                        "nombre_servicio": nom.strip(),
                        "descripcion": desc.strip(),
                        "precio_ref": pre,
                        "moneda": "PEN",
                        "activo": True
                    }
                    r = httpx.post(f"{API_BASE_URL}/api/servicios", json=body, timeout=5.0)
                    if r.status_code in (200, 201):
                        st.success("Creado")
                        st.rerun()
                    else:
                        st.error(f"Error {r.status_code}")

        with c_edit:
            st.subheader("Editar Precio")
            if srvs:
                opts = {f"{s['codigo_servicio']} - {s['nombre_servicio']}": s for s in srvs}
                sel = st.selectbox("Servicio", list(opts.keys()))
                actual = opts[sel]
                with st.form("f_edit"):
                    n_pre = st.number_input("Nuevo precio", value=float(actual.get("precio_ref", 0.0)))
                    n_desc = st.text_area("Descripción", value=actual.get("descripcion", ""))
                    act = st.checkbox("Activo", value=bool(actual.get("activo", True)))
                    if st.form_submit_button("Actualizar"):
                        upd = {
                            "codigo_servicio": actual["codigo_servicio"],
                            "categoria": actual["categoria"],
                            "nombre_servicio": actual["nombre_servicio"],
                            "descripcion": n_desc.strip(),
                            "precio_ref": n_pre,
                            "moneda": "PEN",
                            "activo": act
                        }
                        rp = httpx.put(f"{API_BASE_URL}/api/servicios/{actual['id']}", json=upd, timeout=5.0)
                        if rp.status_code == 200:
                            st.success("Actualizado")
                            st.rerun()

    with t3:
        try:
            brechas = httpx.get(f"{API_BASE_URL}/api/brechas", timeout=5.0).json()
            st.dataframe(brechas, use_container_width=True)
            pend = [b for b in brechas if b.get("estado") == "pendiente"]
            if pend:
                op_b = {f"ID {b['id']} - {b.get('pregunta_detectada')}": b["id"] for b in pend}
                sel_b = st.selectbox("Brecha pendiente", list(op_b.keys()))
                nota = st.text_input("Nota de resolución")
                if st.button("Resolver"):
                    rpa = httpx.patch(
                        f"{API_BASE_URL}/api/brechas/{op_b[sel_b]}",
                        json={"estado": "resuelta", "nota_resolucion": nota.strip()},
                        timeout=5.0
                    )
                    if rpa.status_code == 200:
                        st.success("Resuelta")
                        st.rerun()
        except Exception as e:
            st.error(f"Error: {e}")
