"""Punto de entrada de FastAPI."""

from fastapi import FastAPI

from src.api.routes_admin import router as admin_router
from src.api.routes_triaje import router as triaje_router
from src.db.connection import check_db_health

app = FastAPI(
    title="Clínica Dental IA — API Central",
    version="0.4.0",
    description="Microservicio centralizado de triaje dental, tarifario y gestión de brechas.",
)

app.include_router(admin_router)
app.include_router(triaje_router)


@app.get("/health", tags=["Sistema"])
def health_check() -> dict[str, str]:
    db_ok = check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": "clinica-dental-api",
        "database": "connected" if db_ok else "unreachable",
    }