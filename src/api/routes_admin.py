"""Endpoints administrativos de FastAPI (Tarifario, Consultas, KPIs y Brechas)."""

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, status
import psycopg

from src.db import gaps_engine, repository
from src.schemas import (
    BrechaOut,
    BrechaUpdate,
    ConsultaOut,
    ServicioCreate,
    ServicioOut,
    ServicioUpdate,
)

router = APIRouter(prefix="/api", tags=["Administración y Recepción"])


@router.get("/servicios", response_model=list[ServicioOut])
def get_servicios(solo_activos: bool = Query(default=False)) -> list[dict]:
    return repository.listar_servicios(solo_activos=solo_activos)


@router.post("/servicios", response_model=ServicioOut, status_code=status.HTTP_201_CREATED)
def post_servicio(payload: ServicioCreate) -> dict:
    try:
        return repository.crear_servicio(payload)
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un servicio con ese nombre o código.",
        ) from exc


@router.put("/servicios/{servicio_id}", response_model=ServicioOut)
def put_servicio(servicio_id: int, payload: ServicioUpdate) -> dict:
    try:
        actualizado = repository.actualizar_servicio(servicio_id, payload)
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El nombre o código de servicio ya está en uso.",
        ) from exc

    if not actualizado:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Servicio {servicio_id} no encontrado.",
        )
    return actualizado


@router.get("/consultas", response_model=list[ConsultaOut])
def get_consultas(
    urgencia: Optional[Literal["baja", "media", "alta"]] = Query(default=None),
    canal: Optional[Literal["web", "telegram"]] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict]:
    return repository.listar_consultas(urgencia=urgencia, canal=canal, limit=limit)


@router.get("/kpis")
def get_kpis() -> dict[str, int]:
    return repository.obtener_kpis_recepcion()


@router.get("/brechas", response_model=list[BrechaOut])
def get_brechas(
    estado: Optional[Literal["pendiente", "resuelta"]] = Query(default=None),
) -> list[dict]:
    return gaps_engine.listar_brechas(estado=estado)


@router.patch("/brechas/{brecha_id}", response_model=BrechaOut)
def patch_brecha(brecha_id: int, payload: BrechaUpdate) -> dict:
    actualizada = gaps_engine.actualizar_estado_brecha(brecha_id, payload)
    if not actualizada:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Brecha {brecha_id} no encontrada.",
        )
    return actualizada