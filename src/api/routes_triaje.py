"""POST /api/triaje: tarifario -> IA -> validación -> persistencia -> alerta n8n."""
import asyncio
import logging
import os
from functools import lru_cache
from typing import Any, Protocol

import httpx
from fastapi import APIRouter, Depends, HTTPException

from src.ai.client import AIClient, AIServiceError
from src.ai.prompts import build_system_prompt
from src.ai.schemas import TriajeRequest, TriajeResponse

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["triaje"])

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://n8n:5678/webhook/alerta-urgencia")


class TriajeRepo(Protocol):
    """Interfaz que se asume de la capa del Integrante 1 (síncrona). Ajustar nombres si difieren."""

    def obtener_tarifario(self) -> list[dict[str, Any]]: ...
    def guardar_consulta(self, *, paciente: str, canal: str, mensaje: str,
                         triaje: dict[str, Any]) -> int | str: ...
    def registrar_brecha(self, *, consulta_id: int | str, mensaje: str,
                         tratamiento: str) -> None: ...


def get_repo() -> TriajeRepo:
    from src.db import repository  # capa del Integrante 1 (import diferido)
    return repository  # type: ignore[return-value]


@lru_cache
def get_ai_client() -> AIClient:
    return AIClient()


async def enviar_alerta_n8n(payload: dict[str, Any], reintentos: int = 3) -> bool:
    """Envía el payload al webhook de n8n. Nunca lanza: el triaje ya fue guardado."""
    async with httpx.AsyncClient(timeout=5.0) as http:
        for intento in range(reintentos):
            try:
                r = await http.post(N8N_WEBHOOK_URL, json=payload)
                r.raise_for_status()
                return True
            except httpx.HTTPError as exc:
                log.warning("Webhook n8n falló (%d/%d): %s", intento + 1, reintentos, exc)
                await asyncio.sleep(0.5 * (2 ** intento))
    return False


def get_alert_sender():
    return enviar_alerta_n8n


@router.post("/triaje", response_model=TriajeResponse)
async def post_triaje(req: TriajeRequest,
                      repo: TriajeRepo = Depends(get_repo),
                      ai: AIClient = Depends(get_ai_client),
                      enviar_alerta=Depends(get_alert_sender)) -> TriajeResponse:
    tarifario = await asyncio.to_thread(repo.obtener_tarifario)

    try:
        triaje = await ai.triaje(build_system_prompt(tarifario), req.mensaje)
    except AIServiceError as exc:
        log.error("Triaje IA falló: %s", exc)
        raise HTTPException(status_code=502, detail="Servicio de IA no disponible, intente nuevamente.")

    consulta_id = await asyncio.to_thread(
        repo.guardar_consulta, paciente=req.paciente, canal=req.canal,
        mensaje=req.mensaje, triaje=triaje.model_dump())

    if triaje.brecha_tarifario:
        await asyncio.to_thread(
            repo.registrar_brecha, consulta_id=consulta_id,
            mensaje=req.mensaje, tratamiento=triaje.tratamiento_sugerido)

    alerta_enviada = False
    if triaje.urgencia == "alta" or triaje.requiere_alerta:
        alerta_enviada = await enviar_alerta({
            "consulta_id": consulta_id, "paciente": req.paciente, "canal": req.canal,
            "mensaje": req.mensaje, **triaje.model_dump()})

    return TriajeResponse(consulta_id=consulta_id, triaje=triaje, alerta_enviada=alerta_enviada)