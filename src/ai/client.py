"""Cliente centralizado de IA (OpenAI o Groq) con reintentos y errores controlados."""
import asyncio
import json
import logging
import os
import random

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError
from pydantic import ValidationError

from .prompts import build_user_prompt
from .schemas import TriajeIA

log = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Fallo de la API de IA (red, cuota, 5xx) tras agotar reintentos."""


class AIInvalidResponseError(AIServiceError):
    """La IA respondió, pero no cumple el contrato JSON."""


# provider -> (base_url, modelo por defecto, variable de entorno con la API key)
PROVIDERS = {
    "openai": (None, "gpt-4o-mini", "OPENAI_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", "GROQ_API_KEY"),
}


def _es_reintentable(exc: Exception) -> bool:
    if isinstance(exc, (APIConnectionError, RateLimitError)):  # incluye timeouts
        return True
    return isinstance(exc, APIStatusError) and exc.status_code >= 500


class AIClient:
    def __init__(self, provider: str | None = None, model: str | None = None,
                 max_retries: int = 3, base_delay: float = 1.0,
                 timeout: float = 20.0, client: AsyncOpenAI | None = None):
        provider = (provider or os.getenv("AI_PROVIDER", "groq")).lower()
        if provider not in PROVIDERS:
            raise ValueError(f"AI_PROVIDER inválido: {provider}")
        base_url, default_model, key_env = PROVIDERS[provider]
        self.model = model or os.getenv("AI_MODEL", default_model)
        self.max_retries = max_retries
        self.base_delay = base_delay
        self._client = client or AsyncOpenAI(
            api_key=os.getenv(key_env, "missing-key"), base_url=base_url,
            timeout=timeout, max_retries=0,  # los reintentos los controlamos aquí
        )

    async def _completion(self, messages: list[dict]) -> str:
        for intento in range(self.max_retries + 1):
            try:
                resp = await self._client.chat.completions.create(
                    model=self.model, messages=messages, temperature=0.2,
                    response_format={"type": "json_object"},
                )
                content = resp.choices[0].message.content
                if not content:
                    raise AIInvalidResponseError("Respuesta vacía de la IA")
                return content
            except AIServiceError:
                raise
            except Exception as exc:
                if _es_reintentable(exc) and intento < self.max_retries:
                    espera = self.base_delay * (2 ** intento) + random.uniform(0, self.base_delay / 4)
                    log.warning("IA falló (%s); reintento %d/%d en %.1fs",
                                type(exc).__name__, intento + 1, self.max_retries, espera)
                    await asyncio.sleep(espera)
                    continue
                raise AIServiceError(f"Error al consumir la IA: {type(exc).__name__}") from exc
        raise AIServiceError("Reintentos agotados")  # pragma: no cover

    @staticmethod
    def _parsear(texto: str) -> TriajeIA:
        texto = texto.strip()
        if texto.startswith("```"):  # defensa ante fences markdown
            texto = texto.strip("`").removeprefix("json").strip()
        return TriajeIA.model_validate(json.loads(texto))

    async def triaje(self, system_prompt: str, mensaje: str, reparaciones: int = 1) -> TriajeIA:
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": build_user_prompt(mensaje)},
        ]
        for intento in range(reparaciones + 1):
            raw = await self._completion(messages)
            try:
                return self._parsear(raw)
            except (json.JSONDecodeError, ValidationError) as exc:
                log.warning("JSON inválido de la IA (intento %d): %s", intento + 1, exc)
                if intento == reparaciones:
                    raise AIInvalidResponseError("La IA no devolvió un JSON válido") from exc
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": "Tu respuesta no cumple el esquema. "
                     "Devuelve SOLO el JSON corregido con las 6 claves exactas."},
                ]
        raise AIInvalidResponseError("Sin respuesta válida")  # pragma: no cover