"""Pruebas de la UI Streamlit con api_client simulado (sin API, sin BD, sin IA)."""

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from src.ui import api_client, styles

RESULTADO = {
    "respuesta_paciente": "Entendemos tu molestia, te recomendamos acudir pronto.",
    "urgencia": "alta", "servicio_recomendado": "Atención de Urgencia Odontológica",
    "resumen_odontologo": "RESUMEN-TECNICO-SECRETO", "requiere_alerta": True,
    "es_brecha": True, "alerta_disparada": True, "consulta_id": 1,
}


def _app_con_api_falsa(monkeypatch):
    monkeypatch.setattr(api_client, "health", lambda: {"status": "ok", "database": "connected"})
    monkeypatch.setattr(api_client, "enviar_triaje", lambda *a, **k: RESULTADO)
    monkeypatch.setattr(api_client, "kpis", lambda: {
        "total_consultas": 3, "urgencias_altas": 1, "total_web": 2,
        "total_telegram": 1, "brechas_pendientes": 1})
    monkeypatch.setattr(api_client, "consultas", lambda *a, **k: [{
        "id": 1, "paciente": "Ana <b>Torres</b>", "canal": "web", "urgencia": "alta",
        "mensaje": "Dolor fuerte", "resumen_odontologo": "Dolor agudo", "contacto": None,
        "servicio_recomendado": "Urgencia", "requiere_alerta": True, "es_brecha": False,
        "creado_en": "2026-01-01T10:00:00"}])
    monkeypatch.setattr(api_client, "servicios", lambda *a, **k: [])
    monkeypatch.setattr(api_client, "brechas", lambda *a, **k: [])
    return AppTest.from_file("src/ui/app.py", default_timeout=15)


def test_portal_paciente_no_expone_resumen_y_muestra_avisos(monkeypatch):
    at = _app_con_api_falsa(monkeypatch).run()
    assert not at.exception
    at.text_input[0].set_value("Ana Torres")
    at.text_area[0].set_value("Me duele mucho una muela")
    at.button[0].click().run()
    html = " ".join(m.value for m in at.markdown)
    assert "Entendemos tu molestia" in html
    assert "RESUMEN-TECNICO-SECRETO" not in html
    assert "notificó de inmediato al odontólogo" in html
    assert "registrada para que el equipo" in html
    assert "no reemplaza" in html  # aviso clínico siempre visible


def test_panel_recepcion_renderiza_kpis_y_escapa_html(monkeypatch):
    at = _app_con_api_falsa(monkeypatch)
    at.session_state["recepcion_autenticada"] = True
    at.session_state["vista_activa"] = "recepcion"
    at.run()
    assert not at.exception
    html = " ".join(m.value for m in at.markdown)
    assert "Total de consultas" in html and "Urgencias altas activas" in html
    assert "Brechas pendientes" in html
    assert "<b>Torres</b>" not in html and "&lt;b&gt;Torres" in html


def test_badges_usan_colores_del_semaforo():
    assert "#16A34A" in styles.badge_urgencia("baja")
    assert "#D97706" in styles.badge_urgencia("media")
    assert "#DC2626" in styles.badge_urgencia("alta")


def test_api_client_traduce_errores(monkeypatch):
    def falso(metodo, url, **kw):
        return httpx.Response(409, json={"detail": "Ya existe"}, request=httpx.Request(metodo, url))
    monkeypatch.setattr(httpx, "request", falso)
    with pytest.raises(api_client.ApiError, match="Ya existe"):
        api_client.crear_servicio({})

    def caido(metodo, url, **kw):
        raise httpx.ConnectError("boom")
    monkeypatch.setattr(httpx, "request", caido)
    with pytest.raises(api_client.ApiError, match="No se pudo conectar"):
        api_client.kpis()


# ----------------------------------------------------------- acceso al panel
def _ir_a_recepcion(at):
    # AppTest no puede usar set_value en un radio con format_func que depende de la sesión;
    # se parte de la vista de recepción, que es lo que el usuario deja seleccionada.
    at.session_state["vista_activa"] = "recepcion"
    return at.run()


def test_panel_sin_sesion_pide_login_y_no_llama_a_la_api(monkeypatch):
    at = _app_con_api_falsa(monkeypatch)

    def prohibido(*a, **k):
        raise AssertionError("no debe consultarse la API sin sesión")
    for nombre in ("kpis", "consultas", "servicios", "brechas"):
        monkeypatch.setattr(api_client, nombre, prohibido)
    at = _ir_a_recepcion(at)
    assert not at.exception
    assert any("Acceso restringido" in m.value for m in at.markdown)
    assert "🔒" in at.radio[0].options[1]


def test_login_incorrecto_muestra_error(monkeypatch):
    monkeypatch.setenv("RECEPCION_USER", "admin")
    monkeypatch.setenv("RECEPCION_PASSWORD", "secreta")
    at = _ir_a_recepcion(_app_con_api_falsa(monkeypatch))
    at.text_input[0].set_value("admin"); at.text_input[1].set_value("mala")
    at.button[0].click().run()
    assert [e.value for e in at.error] == ["Usuario o contraseña incorrectos."]
    assert not at.session_state["recepcion_autenticada"] if "recepcion_autenticada" in at.session_state else True


def test_login_correcto_abre_panel_y_cerrar_sesion_vuelve_al_login(monkeypatch):
    monkeypatch.setenv("RECEPCION_USER", "admin")
    monkeypatch.setenv("RECEPCION_PASSWORD", "secreta")
    at = _ir_a_recepcion(_app_con_api_falsa(monkeypatch))
    at.text_input[0].set_value("admin"); at.text_input[1].set_value("secreta")
    at.button[0].click().run()
    assert at.session_state["recepcion_autenticada"] is True
    assert at.session_state["vista_activa"] == "recepcion"  # no vuelve al portal del paciente
    assert "🔓" in at.radio[0].options[1]
    assert any("Total de consultas" in m.value for m in at.markdown)
    cerrar = next(b for b in at.button if b.label == "Cerrar sesión")
    cerrar.click().run()
    assert at.session_state["recepcion_autenticada"] is False
    assert any("Acceso restringido" in m.value for m in at.markdown)


def test_verificar_credenciales_en_tiempo_constante(monkeypatch):
    from src.ui import auth
    monkeypatch.setenv("RECEPCION_USER", "u"); monkeypatch.setenv("RECEPCION_PASSWORD", "p")
    assert auth.verificar("u", "p") is True
    assert auth.verificar("u", "x") is False and auth.verificar("x", "p") is False
