"""Fixtures compartidas: BD en memoria, IA y webhook n8n simulados.

Ninguna prueba que use estas fixtures toca PostgreSQL, la red ni consume créditos de IA.
"""

from datetime import datetime, timezone
from typing import Any, Optional

import psycopg
import pytest
from fastapi.testclient import TestClient

from src.api import routes_triaje as rt
from src.api.main import app
from src.db import gaps_engine, repository
from src.schemas import TriajeEvaluacionIA


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


class FakeDB:
    """Implementa en memoria la superficie de `repository` y `gaps_engine` usada por la API."""

    def __init__(self) -> None:
        self.servicios: list[dict[str, Any]] = [
            {
                "id": 1, "codigo_servicio": "PREV-01", "categoria": "Prevención",
                "nombre_servicio": "Consulta y Evaluación Odontológica",
                "descripcion": "Diagnóstico clínico integral.", "precio_ref": 50.0,
                "moneda": "PEN", "activo": True, "actualizado_en": _ahora(),
            },
            {
                "id": 2, "codigo_servicio": "URG-01", "categoria": "Urgencias",
                "nombre_servicio": "Atención de Urgencia Odontológica",
                "descripcion": "Manejo inmediato de dolor agudo.", "precio_ref": 100.0,
                "moneda": "PEN", "activo": True, "actualizado_en": _ahora(),
            },
        ]
        self.consultas: list[dict[str, Any]] = []
        self.brechas: list[dict[str, Any]] = []
        self.alertas: list[dict[str, Any]] = []

    # --- servicios ---------------------------------------------------------
    def listar_servicios(self, solo_activos: bool = False) -> list[dict]:
        return [s for s in self.servicios if s["activo"] or not solo_activos]

    def crear_servicio(self, data) -> dict:
        if any(s["nombre_servicio"].lower() == data.nombre_servicio.lower() for s in self.servicios):
            raise psycopg.errors.UniqueViolation("duplicado")
        fila = {
            "id": len(self.servicios) + 1, "moneda": "PEN", "actualizado_en": _ahora(),
            **data.model_dump(),
        }
        self.servicios.append(fila)
        return fila

    def actualizar_servicio(self, servicio_id: int, data) -> Optional[dict]:
        fila = next((s for s in self.servicios if s["id"] == servicio_id), None)
        if fila is None:
            return None
        fila.update(data.model_dump(exclude_unset=True))
        fila["actualizado_en"] = _ahora()
        return fila

    # --- consultas / alertas ----------------------------------------------
    def registrar_consulta(self, req, eval_ia: TriajeEvaluacionIA, **kw) -> int:
        consulta_id = len(self.consultas) + 1
        self.consultas.append({
            "id": consulta_id, "paciente": req.paciente, "contacto": req.contacto,
            "canal": req.canal, "tipo_consulta": kw.get("tipo_consulta", "general"),
            "mensaje": req.mensaje, "creado_en": _ahora(), **eval_ia.model_dump(),
        })
        return consulta_id

    def listar_consultas(self, urgencia=None, canal=None, limit: int = 100) -> list[dict]:
        filas = [
            c for c in self.consultas
            if (urgencia is None or c["urgencia"] == urgencia)
            and (canal is None or c["canal"] == canal)
        ]
        return list(reversed(filas))[:limit]

    def obtener_kpis_recepcion(self) -> dict[str, int]:
        return {
            "total_consultas": len(self.consultas),
            "urgencias_altas": sum(c["urgencia"] == "alta" for c in self.consultas),
            "total_web": sum(c["canal"] == "web" for c in self.consultas),
            "total_telegram": sum(c["canal"] == "telegram" for c in self.consultas),
            "brechas_pendientes": sum(b["estado"] == "pendiente" for b in self.brechas),
        }

    def registrar_alerta(self, consulta_id: int, estado_envio: str = "pendiente",
                         destinatario=None, mensaje_error=None) -> dict:
        fila = {"consulta_id": consulta_id, "estado_envio": estado_envio,
                "destinatario": destinatario, "mensaje_error": mensaje_error}
        self.alertas.append(fila)
        return fila

    # --- brechas ------------------------------------------------------------
    def registrar_brecha_si_aplica(self, consulta_id: int, pregunta: str, es_brecha: bool):
        if not es_brecha:
            return None
        fila = {
            "id": len(self.brechas) + 1, "consulta_id": consulta_id,
            "categoria_brecha": gaps_engine.clasificar_categoria_brecha(pregunta),
            "pregunta_detectada": pregunta, "estado": "pendiente", "nota_resolucion": None,
            "creado_en": _ahora(), "actualizado_en": _ahora(), "resuelta_en": None,
        }
        self.brechas.append(fila)
        return fila

    def listar_brechas(self, estado=None) -> list[dict]:
        return [b for b in self.brechas if estado is None or b["estado"] == estado]

    def actualizar_estado_brecha(self, brecha_id: int, payload) -> Optional[dict]:
        fila = next((b for b in self.brechas if b["id"] == brecha_id), None)
        if fila is None:
            return None
        fila["estado"] = payload.estado
        fila["nota_resolucion"] = payload.nota_resolucion
        fila["resuelta_en"] = _ahora() if payload.estado == "resuelta" else None
        return fila


class FakeAI:
    """IA simulada: devuelve el JSON configurado o lanza la excepción configurada."""

    provider, model = "openai", "gpt-4o-mini"

    def __init__(self) -> None:
        self.resultado: Any = None
        self.mensajes: list[str] = []

    async def triaje(self, system_prompt: str, mensaje: str) -> TriajeEvaluacionIA:
        self.mensajes.append(mensaje)
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return TriajeEvaluacionIA.model_validate(self.resultado)


def ia_json(**over: Any) -> dict[str, Any]:
    """Salida válida de la IA con los 6 campos del contrato; `over` pisa valores."""
    base = {
        "respuesta_paciente": "Hola, con gusto te ayudamos a agendar tu evaluación dental.",
        "urgencia": "baja",
        "servicio_recomendado": "Consulta y Evaluación Odontológica",
        "resumen_odontologo": "Paciente solicita evaluación de rutina.",
        "requiere_alerta": False,
        "es_brecha": False,
    }
    base.update(over)
    return base


@pytest.fixture
def db(monkeypatch: pytest.MonkeyPatch) -> FakeDB:
    """BD en memoria enlazada a las funciones reales que consume la API."""
    fake = FakeDB()
    for nombre in ("listar_servicios", "crear_servicio", "actualizar_servicio",
                   "listar_consultas", "obtener_kpis_recepcion"):
        monkeypatch.setattr(repository, nombre, getattr(fake, nombre))
    for nombre in ("listar_brechas", "actualizar_estado_brecha"):
        monkeypatch.setattr(gaps_engine, nombre, getattr(fake, nombre))
    return fake


@pytest.fixture
def ia() -> FakeAI:
    fake = FakeAI()
    fake.resultado = ia_json()
    return fake


@pytest.fixture
def alertas_n8n() -> dict[str, Any]:
    """Webhook n8n simulado: registra payloads y permite forzar fallo."""
    estado: dict[str, Any] = {"enviados": [], "ok": True}

    async def sender(payload: dict) -> tuple[bool, Optional[str]]:
        estado["enviados"].append(payload)
        return (True, None) if estado["ok"] else (False, "ConnectError: n8n caído")

    estado["sender"] = sender
    return estado


@pytest.fixture
def client(db: FakeDB, ia: FakeAI, alertas_n8n: dict[str, Any],
           monkeypatch: pytest.MonkeyPatch):
    """TestClient sobre la app real con BD, IA y webhook simulados."""
    monkeypatch.setattr("src.api.main.check_db_health", lambda: True)
    app.dependency_overrides[rt.get_repo] = lambda: db
    app.dependency_overrides[rt.get_gaps] = lambda: db
    app.dependency_overrides[rt.get_ai_client] = lambda: ia
    app.dependency_overrides[rt.get_alert_sender] = lambda: alertas_n8n["sender"]
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
