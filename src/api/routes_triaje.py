"""POST /api/triaje: tarifario -> IA -> validación -> persistencia -> alerta n8n."""
import asyncio
import logging
import re
from functools import lru_cache
from typing import Any

import httpx
from fastapi import APIRouter, Depends, HTTPException

from src.ai.client import AIClient, AIServiceError
from src.ai.prompts import PROMPT_VERSION, build_system_prompt
from src.config import get_settings
from src.db import gaps_engine, repository
from src.schemas import TriajeRequest, TriajeResponse

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Triaje"])

_RE_PRECIO = re.compile(r"\b(precio|costo|cuesta|cuanto|cuánto|tarifa|cobran)\b", re.I)


def get_repo():
    """Capa de datos (Integrante 1). Se sobreescribe en pruebas."""
    return repository


def get_gaps():
    return gaps_engine


@lru_cache
def get_ai_client() -> AIClient:
    return AIClient()


async def enviar_alerta_n8n(payload: dict[str, Any], reintentos: int = 3) -> tuple[bool, str | None]:
    """Envía la alerta a n8n. Nunca lanza. Devuelve (enviada, mensaje_error)."""
    url = get_settings().n8n_alert_webhook_url
    ultimo_error = None
    async with httpx.AsyncClient(timeout=5.0) as http:
        for intento in range(reintentos):
            try:
                r = await http.post(url, json=payload)
                r.raise_for_status()
                return True, None
            except httpx.HTTPError as exc:
                ultimo_error = f"{type(exc).__name__}: {exc}"[:300]
                log.warning("Webhook n8n falló (%d/%d): %s", intento + 1, reintentos, ultimo_error)
                if intento < reintentos - 1:
                    await asyncio.sleep(0.5 * (2 ** intento))
    return False, ultimo_error


def get_alert_sender():
    return enviar_alerta_n8n


def _tipo_consulta(mensaje: str, urgencia: str) -> str:
    """Mapea a los valores permitidos por la BD: sintoma | precio | general."""
    if urgencia in ("media", "alta"):
        return "sintoma"
    return "precio" if _RE_PRECIO.search(mensaje) else "general"


def _servicio_id(servicios: list[dict], nombre: str) -> int | None:
    n = nombre.strip().lower()
    return next((s["id"] for s in servicios if s["nombre_servicio"].lower() == n), None)


@router.post("/triaje", response_model=TriajeResponse)
async def post_triaje(req: TriajeRequest,
                      repo=Depends(get_repo),
                      gaps=Depends(get_gaps),
                      ai: AIClient = Depends(get_ai_client),
                      enviar_alerta=Depends(get_alert_sender)) -> TriajeResponse:
    servicios = await asyncio.to_thread(repo.listar_servicios, solo_activos=True)

    try:
        evaluacion = await ai.triaje(build_system_prompt(servicios), req.mensaje)
    except AIServiceError as exc:
        log.error("Triaje IA falló: %s", exc)
        raise HTTPException(status_code=502,
                            detail="Servicio de IA no disponible, intente nuevamente.")

    consulta_id = await asyncio.to_thread(
        repo.registrar_consulta, req, evaluacion,
        tipo_consulta=_tipo_consulta(req.mensaje, evaluacion.urgencia),
        servicio_id=_servicio_id(servicios, evaluacion.servicio_recomendado),
        proveedor_ia=ai.provider, modelo_ia=ai.model, version_prompt=PROMPT_VERSION)

    if evaluacion.es_brecha:
        try:
            await asyncio.to_thread(gaps.registrar_brecha_si_aplica,
                                    consulta_id, req.mensaje, True)
        except Exception:  # la consulta ya está guardada: no romper la respuesta al paciente
            log.exception("No se pudo registrar la brecha de la consulta %s", consulta_id)

    alerta_disparada = False
    if evaluacion.urgencia == "alta" or evaluacion.requiere_alerta:
        alerta_disparada, error = await enviar_alerta({
            "paciente": req.paciente, "canal": req.canal,
            "resumen_odontologo": evaluacion.resumen_odontologo,
            "consulta_id": consulta_id, "urgencia": evaluacion.urgencia,
            "contacto": req.contacto, "servicio_recomendado": evaluacion.servicio_recomendado})
        try:
            await asyncio.to_thread(
                repo.registrar_alerta, consulta_id,
                estado_envio="enviada" if alerta_disparada else "fallida",
                mensaje_error=error)
        except Exception:
            log.exception("No se pudo auditar la alerta de la consulta %s", consulta_id)

    return TriajeResponse(**evaluacion.model_dump(), consulta_id=consulta_id,
                          alerta_disparada=alerta_disparada)