"""Contrato estricto de entrada/salida del triaje."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TriajeIA(BaseModel):
    """6 campos: los 5 acordados + respuesta_paciente."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    urgencia: Literal["baja", "media", "alta"]
    tratamiento_sugerido: str = Field(min_length=1, max_length=200)
    requiere_alerta: bool
    brecha_tarifario: bool  # True si el servicio pedido NO está en el tarifario
    resumen_odontologo: str = Field(min_length=1, max_length=600)  # técnico, para el dentista
    respuesta_paciente: str = Field(min_length=1, max_length=800)  # empático, para el paciente

    @model_validator(mode="after")
    def _alta_implica_alerta(self):
        # Regla de negocio: urgencia alta SIEMPRE dispara alerta.
        if self.urgencia == "alta":
            self.requiere_alerta = True
        return self


class TriajeRequest(BaseModel):
    paciente: str = Field(min_length=1, max_length=120)
    canal: str = Field(min_length=1, max_length=30)  # whatsapp, web, telegram...
    mensaje: str = Field(min_length=1, max_length=2000)


class TriajeResponse(BaseModel):
    consulta_id: int | str
    triaje: TriajeIA
    alerta_enviada: bool