"""Cliente HTTP de la UI: único punto de contacto con FastAPI (sin SQL ni IA directa)."""

import os
from typing import Any, Optional

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000").rstrip("/")


class ApiError(Exception):
    """Error legible para mostrar al usuario."""


def _detalle(resp: httpx.Response) -> str:
    try:
        detalle = resp.json().get("detail")
    except Exception:
        detalle = None
    if isinstance(detalle, list):  # errores de validación 422
        detalle = "; ".join(str(d.get("msg", d)) for d in detalle)
    return str(detalle or resp.text or f"HTTP {resp.status_code}")


def _request(metodo: str, ruta: str, *, timeout: float = 10.0, **kwargs: Any) -> Any:
    try:
        resp = httpx.request(metodo, f"{API_BASE_URL}{ruta}", timeout=timeout, **kwargs)
    except httpx.HTTPError as exc:
        raise ApiError(f"No se pudo conectar con el servicio ({API_BASE_URL}).") from exc
    if resp.status_code >= 400:
        raise ApiError(_detalle(resp))
    return resp.json()


def health() -> dict[str, Any]:
    # Holgado: en Render (plan free) la API puede tardar en despertar del arranque en frío.
    return _request("GET", "/health", timeout=20.0)


def enviar_triaje(paciente: str, mensaje: str, contacto: Optional[str] = None) -> dict[str, Any]:
    body = {"paciente": paciente, "canal": "web", "mensaje": mensaje}
    if contacto:
        body["contacto"] = contacto
    # La IA puede tardar: timeout holgado.
    return _request("POST", "/api/triaje", json=body, timeout=45.0)


def kpis() -> dict[str, int]:
    return _request("GET", "/api/kpis")


def consultas(urgencia: Optional[str] = None, canal: Optional[str] = None) -> list[dict]:
    params = {k: v for k, v in {"urgencia": urgencia, "canal": canal}.items() if v}
    return _request("GET", "/api/consultas", params=params)


def servicios(solo_activos: bool = False) -> list[dict]:
    return _request("GET", "/api/servicios", params={"solo_activos": solo_activos})


def crear_servicio(datos: dict[str, Any]) -> dict:
    return _request("POST", "/api/servicios", json=datos)


def actualizar_servicio(servicio_id: int, datos: dict[str, Any]) -> dict:
    return _request("PUT", f"/api/servicios/{servicio_id}", json=datos)


def brechas(estado: Optional[str] = None) -> list[dict]:
    params = {"estado": estado} if estado else {}
    return _request("GET", "/api/brechas", params=params)


def resolver_brecha(brecha_id: int, nota: str = "") -> dict:
    body = {"estado": "resuelta", "nota_resolucion": nota.strip() or None}
    return _request("PATCH", f"/api/brechas/{brecha_id}", json=body)
