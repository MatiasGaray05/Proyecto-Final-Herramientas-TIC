"""Pruebas unitarias del motor de brechas y endpoints administrativos."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from src.api.main import app
from src.db import gaps_engine, repository

client = TestClient(app)


def test_clasificar_categoria_brecha_eps():
    assert gaps_engine.clasificar_categoria_brecha("¿Aceptan seguro Rimac EPS?") == "seguros_eps"


def test_clasificar_categoria_brecha_pagos():
    assert gaps_engine.clasificar_categoria_brecha("¿Puedo pagar en cuotas con Yape?") == "financiamiento_pagos"


def test_clasificar_categoria_brecha_tratamiento():
    assert gaps_engine.clasificar_categoria_brecha("¿Colocan implantes dentales?") == "tratamiento_no_listado"


def test_clasificar_categoria_brecha_sin_clasificar():
    assert gaps_engine.clasificar_categoria_brecha("¿Tienen estacionamiento privado?") == "sin_clasificar"


def test_registrar_brecha_ignora_cuando_es_falso():
    assert gaps_engine.registrar_brecha_si_aplica(1, "Precio de limpieza", False) is None


def test_get_servicios_devuelve_200(monkeypatch):
    ahora = datetime.now(timezone.utc)
    fake_rows = [
        {
            "id": 1,
            "codigo_servicio": "PREV-01",
            "categoria": "Prevención",
            "nombre_servicio": "Consulta y Evaluación Odontológica",
            "descripcion": "Diagnóstico clínico integral.",
            "precio_ref": 50.0,
            "moneda": "PEN",
            "activo": True,
            "actualizado_en": ahora,
        }
    ]
    monkeypatch.setattr(repository, "listar_servicios", lambda solo_activos=False: fake_rows)

    resp = client.get("/api/servicios")
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["codigo_servicio"] == "PREV-01"


def test_patch_brecha_inexistente_devuelve_404(monkeypatch):
    monkeypatch.setattr(gaps_engine, "actualizar_estado_brecha", lambda brecha_id, payload: None)

    resp = client.patch("/api/brechas/999", json={"estado": "resuelta", "nota_resolucion": "Agregado al tarifario"})
    assert resp.status_code == 404