"""Punto de entrada de FastAPI."""

from fastapi import FastAPI

from src.api.routes_admin import router as admin_router
from src.db.connection import check_db_health
from src.schemas import TriajeRequest, TriajeResponse

app = FastAPI(
    title="Clínica Dental IA — API Central",
    version="0.3.0",
    description="Microservicio centralizado de triaje dental, tarifario y gestión de brechas.",
)

app.include_router(admin_router)


@app.get("/health", tags=["Sistema"])
def health_check() -> dict[str, str]:
    db_ok = check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "clinica-dental-api",
        "database": "connected" if db_ok else "unreachable",
    }


@app.post("/api/triaje", response_model=TriajeResponse, tags=["Triaje"])
def triaje_mock_hito1(payload: TriajeRequest) -> TriajeResponse:
    """Mock temporal para el Hito 1. Será reemplazado por routes_triaje.py (Int. 2)."""
    texto = payload.mensaje.lower()
    es_urgente = any(p in texto for p in ("dolor fuerte", "hinchaz", "sangr", "absceso", "fractura"))
    urgencia = "alta" if es_urgente else "baja"
    return TriajeResponse(
        consulta_id=0,
        respuesta_paciente=(
            "Hemos recibido tu consulta. Esta es una respuesta orientativa de prueba (Hito 1) "
            "y no sustituye la evaluación presencial de un odontólogo."
        ),
        urgencia=urgencia,
        servicio_recomendado=(
            "Atención de Urgencia Odontológica" if es_urgente else "Consulta y Evaluación Odontológica"
        ),
        resumen_odontologo=f"[{payload.canal.upper()}] {payload.paciente}: {payload.mensaje[:120]}",
        requiere_alerta=es_urgente,
        es_brecha=False,
        alerta_disparada=False,
    )