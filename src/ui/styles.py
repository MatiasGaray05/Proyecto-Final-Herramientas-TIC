"""Sistema visual clínico: paleta, CSS global y componentes HTML reutilizables.

Paleta oficial del proyecto:
fondo #F8FAFC · tarjetas #FFFFFF (bordes #E2E8F0/#CBD5E1) · primario #0284C7 (#0369A1, #E0F2FE)
semáforo de urgencia: baja #16A34A · media #D97706 · alta #DC2626
"""

from html import escape

import streamlit as st

COLOR_FONDO = "#F8FAFC"
COLOR_TARJETA = "#FFFFFF"
COLOR_BORDE = "#E2E8F0"
COLOR_BORDE_FUERTE = "#CBD5E1"
COLOR_PRIMARIO = "#0284C7"
COLOR_PRIMARIO_OSCURO = "#0369A1"
COLOR_PRIMARIO_CLARO = "#E0F2FE"
COLOR_TEXTO = "#0F172A"
COLOR_TEXTO_SUAVE = "#64748B"

COLOR_URGENCIA = {"baja": "#16A34A", "media": "#D97706", "alta": "#DC2626"}
FONDO_URGENCIA = {"baja": "#DCFCE7", "media": "#FEF3C7", "alta": "#FEE2E2"}
ETIQUETA_URGENCIA = {"baja": "Urgencia baja", "media": "Urgencia media", "alta": "Urgencia alta"}

AVISO_CLINICO = (
    "Aviso clínico orientativo: este triaje asistido por inteligencia artificial no reemplaza "
    "la evaluación presencial de un odontólogo ni constituye un diagnóstico. Ante dolor intenso, "
    "hinchazón, fiebre o sangrado, acude de inmediato a la clínica o a un servicio de urgencias."
)

_CSS = f"""
<style>
html, body, [class*="stApp"] {{ font-family: "Inter", "Segoe UI", system-ui, sans-serif; }}
.stApp {{ background: {COLOR_FONDO}; color: {COLOR_TEXTO}; }}
#MainMenu, footer {{ visibility: hidden; }}
.block-container {{ padding-top: 1.4rem; max-width: 1180px; }}

/* Encabezado institucional */
.clinic-header {{
    background: linear-gradient(135deg, {COLOR_PRIMARIO_OSCURO} 0%, {COLOR_PRIMARIO} 100%);
    color: #FFFFFF; border-radius: 16px; padding: 1.4rem 1.8rem; margin-bottom: 1rem;
    box-shadow: 0 4px 14px rgba(3, 105, 161, .25);
}}
.clinic-header h1 {{ color: #FFFFFF; font-size: 1.65rem; margin: 0; letter-spacing: -.01em; }}
.clinic-header p {{ color: {COLOR_PRIMARIO_CLARO}; margin: .25rem 0 0; font-size: .95rem; }}

/* Navegación (radio horizontal como pestañas) */
div[role="radiogroup"] {{ gap: .5rem; }}
div[role="radiogroup"] > label {{
    background: {COLOR_TARJETA}; border: 1px solid {COLOR_BORDE_FUERTE}; border-radius: 999px;
    padding: .35rem 1.1rem; cursor: pointer;
}}
div[role="radiogroup"] > label:has(input:checked) {{
    background: {COLOR_PRIMARIO_CLARO}; border-color: {COLOR_PRIMARIO};
}}

/* Tarjetas */
.card {{
    background: {COLOR_TARJETA}; border: 1px solid {COLOR_BORDE}; border-radius: 14px;
    padding: 1rem 1.2rem; margin-bottom: .8rem; box-shadow: 0 1px 3px rgba(15, 23, 42, .06);
}}
.card-title {{ font-weight: 600; color: {COLOR_TEXTO}; margin: 0 0 .15rem; }}
.card-meta {{ color: {COLOR_TEXTO_SUAVE}; font-size: .82rem; }}
.card-label {{
    color: {COLOR_PRIMARIO_OSCURO}; font-size: .72rem; font-weight: 700;
    text-transform: uppercase; letter-spacing: .05em; margin-top: .6rem;
}}
.card-body {{ color: {COLOR_TEXTO}; font-size: .93rem; line-height: 1.5; }}
.card-resumen {{
    background: {COLOR_PRIMARIO_CLARO}; border-left: 3px solid {COLOR_PRIMARIO};
    border-radius: 8px; padding: .55rem .8rem; margin-top: .3rem; font-size: .9rem;
}}

/* KPIs */
.kpi {{
    background: {COLOR_TARJETA}; border: 1px solid {COLOR_BORDE}; border-radius: 14px;
    padding: 1rem 1.2rem; box-shadow: 0 1px 3px rgba(15, 23, 42, .06); border-top: 4px solid var(--accent);
}}
.kpi-label {{ color: {COLOR_TEXTO_SUAVE}; font-size: .8rem; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }}
.kpi-value {{ color: var(--accent); font-size: 2.1rem; font-weight: 700; line-height: 1.15; }}
.kpi-hint {{ color: {COLOR_TEXTO_SUAVE}; font-size: .78rem; }}

/* Insignias */
.badge {{
    display: inline-block; padding: .15rem .65rem; border-radius: 999px; font-size: .75rem;
    font-weight: 700; color: var(--fg); background: var(--bg); border: 1px solid var(--fg);
}}
.badge-neutral {{ --fg: {COLOR_PRIMARIO_OSCURO}; --bg: {COLOR_PRIMARIO_CLARO}; }}

/* Avisos */
.notice {{
    border-radius: 12px; padding: .8rem 1rem; font-size: .88rem; margin: .5rem 0;
    background: {COLOR_PRIMARIO_CLARO}; border: 1px solid {COLOR_PRIMARIO}; color: {COLOR_PRIMARIO_OSCURO};
}}
.notice-alta {{ background: {FONDO_URGENCIA["alta"]}; border-color: {COLOR_URGENCIA["alta"]}; color: #991B1B; }}
.notice-media {{ background: {FONDO_URGENCIA["media"]}; border-color: {COLOR_URGENCIA["media"]}; color: #92400E; }}

/* Campos de formulario legibles (texto oscuro sobre fondo blanco) */
.stApp label, .stApp p, .stApp span, .stApp li {{ color: {COLOR_TEXTO}; }}
.stTextInput input, .stTextArea textarea, .stNumberInput input,
div[data-baseweb="select"] > div, div[data-baseweb="input"], div[data-baseweb="textarea"] {{
    background-color: {COLOR_TARJETA} !important; color: {COLOR_TEXTO} !important;
    border-color: {COLOR_BORDE_FUERTE} !important; border-radius: 10px;
}}
.stTextInput input::placeholder, .stTextArea textarea::placeholder {{ color: {COLOR_TEXTO_SUAVE} !important; }}
.stTextInput input:focus, .stTextArea textarea:focus {{ border-color: {COLOR_PRIMARIO} !important; box-shadow: 0 0 0 1px {COLOR_PRIMARIO}; }}
div[data-baseweb="popover"] li, div[data-baseweb="menu"] li {{ color: {COLOR_TEXTO} !important; background: {COLOR_TARJETA}; }}
header[data-testid="stHeader"] {{ background: {COLOR_FONDO}; }}
section[data-testid="stSidebar"] * {{ color: {COLOR_TEXTO}; }}
.clinic-header, .clinic-header * {{ color: #FFFFFF !important; }}
.clinic-header p {{ color: {COLOR_PRIMARIO_CLARO} !important; }}
.card, .card * {{ color: {COLOR_TEXTO}; }}
.card .card-meta {{ color: {COLOR_TEXTO_SUAVE}; }}
.card .card-label {{ color: {COLOR_PRIMARIO_OSCURO}; }}
.notice, .notice * {{ color: {COLOR_PRIMARIO_OSCURO}; }}
.notice-alta, .notice-alta * {{ color: #991B1B; }}
.notice-media, .notice-media * {{ color: #92400E; }}
.kpi .kpi-value {{ color: var(--accent); }}
.kpi .kpi-label, .kpi .kpi-hint {{ color: {COLOR_TEXTO_SUAVE}; }}
.badge {{ color: var(--fg) !important; }}
div[role="radiogroup"] > label, div[role="radiogroup"] > label * {{ color: {COLOR_TEXTO}; }}
.stButton > button[kind="primary"] *, .stFormSubmitButton > button[kind="primary"] * {{ color: #FFFFFF !important; }}

/* Botones y pestañas */
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"],
.stButton > button, .stFormSubmitButton > button {{
    border-radius: 10px; font-weight: 600;
}}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
    background: {COLOR_PRIMARIO}; border-color: {COLOR_PRIMARIO};
}}
.stButton > button[kind="primary"]:hover, .stFormSubmitButton > button[kind="primary"]:hover {{
    background: {COLOR_PRIMARIO_OSCURO}; border-color: {COLOR_PRIMARIO_OSCURO};
}}
.stTabs [data-baseweb="tab-list"] {{ gap: .4rem; }}
.stTabs [aria-selected="true"] {{ color: {COLOR_PRIMARIO_OSCURO}; }}
section[data-testid="stSidebar"] {{ background: {COLOR_TARJETA}; border-right: 1px solid {COLOR_BORDE}; }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def _normalizar(urgencia: str | None) -> str:
    u = (urgencia or "baja").lower()
    return u if u in COLOR_URGENCIA else "baja"


def header_html(nombre: str, subtitulo: str) -> str:
    return (
        f'<div class="clinic-header"><h1>🦷 {escape(nombre)}</h1>'
        f"<p>{escape(subtitulo)}</p></div>"
    )


def badge_urgencia(urgencia: str | None) -> str:
    u = _normalizar(urgencia)
    return (
        f'<span class="badge" style="--fg:{COLOR_URGENCIA[u]};--bg:{FONDO_URGENCIA[u]}">'
        f"{ETIQUETA_URGENCIA[u]}</span>"
    )


def badge_neutral(texto: str) -> str:
    return f'<span class="badge badge-neutral">{escape(texto)}</span>'


def kpi_card(etiqueta: str, valor: int | str, color: str = COLOR_PRIMARIO, ayuda: str = "") -> str:
    hint = f'<div class="kpi-hint">{escape(ayuda)}</div>' if ayuda else ""
    return (
        f'<div class="kpi" style="--accent:{color}"><div class="kpi-label">{escape(etiqueta)}</div>'
        f'<div class="kpi-value">{escape(str(valor))}</div>{hint}</div>'
    )


def render_kpi(col, etiqueta: str, valor: int | str, color: str = COLOR_PRIMARIO, ayuda: str = "") -> None:
    col.markdown(kpi_card(etiqueta, valor, color, ayuda), unsafe_allow_html=True)


def aviso_clinico() -> None:
    st.markdown(f'<div class="notice">ℹ️ {escape(AVISO_CLINICO)}</div>', unsafe_allow_html=True)


def aviso(texto: str, urgencia: str = "baja") -> None:
    clase = {"alta": "notice-alta", "media": "notice-media"}.get(urgencia, "")
    st.markdown(f'<div class="notice {clase}">{escape(texto)}</div>', unsafe_allow_html=True)


def tarjeta_consulta_html(c: dict) -> str:
    """Tarjeta legible de una consulta (todo el texto del paciente/IA va escapado)."""
    fecha = escape(str(c.get("creado_en", ""))[:16].replace("T", " "))
    alerta = badge_neutral("Alerta enviada al odontólogo") if c.get("requiere_alerta") else ""
    brecha = badge_neutral("Brecha de conocimiento") if c.get("es_brecha") else ""
    return (
        '<div class="card">'
        f'<div class="card-title">{escape(c.get("paciente", "—"))} '
        f'{badge_urgencia(c.get("urgencia"))} {alerta} {brecha}</div>'
        f'<div class="card-meta">#{escape(str(c.get("id", "")))} · canal {escape(c.get("canal", ""))} · '
        f'{fecha} · contacto {escape(c.get("contacto") or "—")}</div>'
        f'<div class="card-label">Mensaje del paciente</div>'
        f'<div class="card-body">{escape(c.get("mensaje", ""))}</div>'
        f'<div class="card-label">Resumen clínico</div>'
        f'<div class="card-resumen">{escape(c.get("resumen_odontologo", ""))}</div>'
        f'<div class="card-label">Servicio recomendado</div>'
        f'<div class="card-body">{escape(c.get("servicio_recomendado", ""))}</div>'
        "</div>"
    )


def tarjeta_brecha_html(b: dict) -> str:
    estado = b.get("estado", "pendiente")
    color = "#16A34A" if estado == "resuelta" else "#D97706"
    fondo = "#DCFCE7" if estado == "resuelta" else "#FEF3C7"
    nota = (
        f'<div class="card-label">Nota de resolución</div>'
        f'<div class="card-body">{escape(b["nota_resolucion"])}</div>'
        if b.get("nota_resolucion") else ""
    )
    return (
        '<div class="card">'
        f'<div class="card-title">Brecha #{escape(str(b.get("id", "")))} '
        f'<span class="badge" style="--fg:{color};--bg:{fondo}">{escape(estado)}</span> '
        f'{badge_neutral(str(b.get("categoria_brecha", "sin_clasificar")).replace("_", " "))}</div>'
        f'<div class="card-meta">Consulta #{escape(str(b.get("consulta_id", "")))} · '
        f'{escape(str(b.get("creado_en", ""))[:16].replace("T", " "))}</div>'
        f'<div class="card-label">Pregunta sin cobertura</div>'
        f'<div class="card-body">{escape(b.get("pregunta_detectada", ""))}</div>{nota}'
        "</div>"
    )
