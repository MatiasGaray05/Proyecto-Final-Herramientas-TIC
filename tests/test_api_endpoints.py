"""Pruebas de integración de la API (FastAPI TestClient) con BD, IA y n8n simulados."""

import pytest

from conftest import ia_json
from src.ai.client import AIServiceError

BODY = {"paciente": "Ana Torres", "canal": "web", "mensaje": "Me duele mucho una muela",
        "contacto": "999111222"}


# --------------------------------------------------------------------------- /health
def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "clinica-dental-api", "database": "connected"}


def test_health_degradado_si_bd_caida(client, monkeypatch):
    monkeypatch.setattr("src.api.main.check_db_health", lambda: False)
    d = client.get("/health").json()
    assert d["status"] == "degraded" and d["database"] == "unreachable"


# --------------------------------------------------------------------------- POST /api/triaje
def test_triaje_baja_persiste_sin_alerta(client, db, alertas_n8n):
    r = client.post("/api/triaje", json=BODY)
    assert r.status_code == 200
    d = r.json()
    assert set(d) >= {"respuesta_paciente", "urgencia", "servicio_recomendado",
                      "resumen_odontologo", "requiere_alerta", "es_brecha"}
    assert d["urgencia"] == "baja" and d["alerta_disparada"] is False
    assert len(db.consultas) == 1 and db.alertas == [] and alertas_n8n["enviados"] == []


def test_triaje_alta_dispara_webhook_y_registra_alerta(client, db, ia, alertas_n8n):
    ia.resultado = ia_json(urgencia="alta", requiere_alerta=False,
                           resumen_odontologo="Dolor agudo molar con inflamación.")
    d = client.post("/api/triaje", json=BODY).json()
    assert d["requiere_alerta"] is True and d["alerta_disparada"] is True
    enviado = alertas_n8n["enviados"][0]
    assert enviado["paciente"] == "Ana Torres" and enviado["canal"] == "web"
    assert enviado["resumen_odontologo"] == "Dolor agudo molar con inflamación."
    assert db.alertas[0]["estado_envio"] == "enviada"


def test_triaje_requiere_alerta_en_media_tambien_dispara(client, ia, alertas_n8n):
    ia.resultado = ia_json(urgencia="media", requiere_alerta=True)
    client.post("/api/triaje", json=BODY)
    assert len(alertas_n8n["enviados"]) == 1


def test_triaje_n8n_caido_no_rompe_respuesta(client, db, ia, alertas_n8n):
    ia.resultado = ia_json(urgencia="alta")
    alertas_n8n["ok"] = False
    r = client.post("/api/triaje", json=BODY)
    assert r.status_code == 200 and r.json()["alerta_disparada"] is False
    assert db.alertas[0]["estado_envio"] == "fallida"


def test_triaje_brecha_se_registra_en_brechas_conocimiento(client, db, ia):
    ia.resultado = ia_json(es_brecha=True, servicio_recomendado="Derivación a evaluación presencial")
    client.post("/api/triaje", json={**BODY, "mensaje": "¿Aceptan seguro Rimac EPS?"})
    assert len(db.brechas) == 1
    assert db.brechas[0]["categoria_brecha"] == "seguros_eps"


def test_triaje_ia_caida_devuelve_502_y_no_persiste(client, db, ia):
    ia.resultado = AIServiceError("caída simulada")
    assert client.post("/api/triaje", json=BODY).status_code == 502
    assert db.consultas == []


@pytest.mark.parametrize("body", [
    {"paciente": "Ana Torres"},
    {**BODY, "canal": "whatsapp"},
    {**BODY, "mensaje": "x"},
])
def test_triaje_valida_entrada(client, body):
    assert client.post("/api/triaje", json=body).status_code == 422


def test_triaje_contacto_es_opcional(client):
    sin_contacto = {k: v for k, v in BODY.items() if k != "contacto"}
    assert client.post("/api/triaje", json=sin_contacto).status_code == 200


# --------------------------------------------------------------------------- GET /api/consultas
def test_consultas_lista_y_filtra_por_urgencia(client, ia):
    client.post("/api/triaje", json=BODY)
    ia.resultado = ia_json(urgencia="alta")
    client.post("/api/triaje", json={**BODY, "canal": "telegram"})

    todas = client.get("/api/consultas").json()
    altas = client.get("/api/consultas", params={"urgencia": "alta"}).json()
    tg = client.get("/api/consultas", params={"canal": "telegram"}).json()
    assert len(todas) == 2
    assert [c["urgencia"] for c in altas] == ["alta"]
    assert [c["canal"] for c in tg] == ["telegram"]


def test_consultas_rechaza_urgencia_invalida(client):
    assert client.get("/api/consultas", params={"urgencia": "critica"}).status_code == 422


def test_kpis_reflejan_consultas_y_brechas(client, ia):
    ia.resultado = ia_json(urgencia="alta", es_brecha=True)
    client.post("/api/triaje", json=BODY)
    k = client.get("/api/kpis").json()
    assert k["total_consultas"] == 1 and k["urgencias_altas"] == 1 and k["brechas_pendientes"] == 1


# --------------------------------------------------------------------------- /api/servicios
NUEVO = {"codigo_servicio": "TEST-01", "categoria": "Prueba", "nombre_servicio": "Servicio de prueba",
         "descripcion": "Descripción de prueba", "precio_ref": 75.5, "activo": True}


def test_servicios_get_lista_tarifario(client):
    r = client.get("/api/servicios")
    assert r.status_code == 200 and len(r.json()) == 2


def test_servicios_post_crea_201(client):
    r = client.post("/api/servicios", json=NUEVO)
    assert r.status_code == 201
    assert r.json()["nombre_servicio"] == "Servicio de prueba" and r.json()["moneda"] == "PEN"


def test_servicios_post_duplicado_409(client):
    client.post("/api/servicios", json=NUEVO)
    assert client.post("/api/servicios", json=NUEVO).status_code == 409


def test_servicios_post_precio_negativo_422(client):
    assert client.post("/api/servicios", json={**NUEVO, "precio_ref": -1}).status_code == 422


def test_servicios_put_actualiza_precio(client):
    r = client.put("/api/servicios/1", json={"precio_ref": 65.0})
    assert r.status_code == 200 and r.json()["precio_ref"] == 65.0


def test_servicios_put_inexistente_404(client):
    assert client.put("/api/servicios/999", json={"precio_ref": 1}).status_code == 404


def test_servicios_solo_activos(client):
    client.put("/api/servicios/2", json={"activo": False})
    assert len(client.get("/api/servicios", params={"solo_activos": True}).json()) == 1


# --------------------------------------------------------------------------- /api/brechas
def _crear_brecha(client, ia):
    ia.resultado = ia_json(es_brecha=True)
    client.post("/api/triaje", json={**BODY, "mensaje": "¿Colocan implantes dentales?"})


def test_brechas_get_y_filtro_por_estado(client, ia):
    _crear_brecha(client, ia)
    assert len(client.get("/api/brechas").json()) == 1
    assert len(client.get("/api/brechas", params={"estado": "pendiente"}).json()) == 1
    assert client.get("/api/brechas", params={"estado": "resuelta"}).json() == []


def test_brechas_patch_resuelve(client, ia):
    _crear_brecha(client, ia)
    r = client.patch("/api/brechas/1", json={"estado": "resuelta", "nota_resolucion": "Agregado"})
    assert r.status_code == 200
    assert r.json()["estado"] == "resuelta" and r.json()["nota_resolucion"] == "Agregado"
    assert client.get("/api/brechas", params={"estado": "pendiente"}).json() == []


def test_brechas_patch_inexistente_404(client):
    assert client.patch("/api/brechas/999", json={"estado": "resuelta"}).status_code == 404


def test_brechas_patch_estado_invalido_422(client):
    assert client.patch("/api/brechas/1", json={"estado": "otro"}).status_code == 422
