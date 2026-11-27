"""Contratos únicos de datos (Pydantic v2) compartidos por todo el equipo."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


# -----------------------------------------------------------------------------
# Contratos centrales de Triaje (POST /api/triaje)
# -----------------------------------------------------------------------------

class TriajeRequest(BaseModel):
    paciente: str = Field(..., min_length=2, max_length=150, description="Nombre del paciente")
    canal: Literal["web", "telegram"] = Field(..., description="Canal de origen de la consulta")
    contacto: Optional[str] = Field(
        default=None, max_length=100, description="Teléfono o chat_id de Telegram"
    )
    mensaje: str = Field(
        ..., min_length=3, max_length=2000, description="Síntoma o consulta del paciente"
    )


class TriajeEvaluacionIA(BaseModel):
    """Contrato estricto de salida del módulo de IA (6 claves obligatorias)."""

    respuesta_paciente: str = Field(
        ..., min_length=10, description="Mensaje empático y orientativo dirigido al paciente"
    )
    urgencia: Literal["baja", "media", "alta"] = Field(
        ..., description="Clasificación clínica orientativa de prioridad"
    )
    servicio_recomendado: str = Field(
        ..., min_length=2, max_length=150, description="Servicio del tarifario o derivación"
    )
    resumen_odontologo: str = Field(
        ..., min_length=5, description="Síntesis técnica breve para el odontólogo"
    )
    requiere_alerta: bool = Field(
        ..., description="True si debe disparar alerta inmediata al odontólogo vía n8n"
    )
    es_brecha: bool = Field(
        ..., description="True si la consulta no está cubierta en el tarifario/base actual"
    )

    @model_validator(mode="after")
    def garantizar_alerta_en_urgencia_alta(self) -> "TriajeEvaluacionIA":
        if self.urgencia == "alta":
            self.requiere_alerta = True
        return self


class TriajeResponse(TriajeEvaluacionIA):
    """Respuesta completa devuelta por POST /api/triaje tras persistir en BD."""

    consulta_id: Optional[int] = Field(default=None, description="ID asignado en PostgreSQL")
    alerta_disparada: bool = Field(
        default=False, description="Indica si n8n confirmó la recepción de la alerta"
    )


# -----------------------------------------------------------------------------
# Contratos administrativos (Recepción / CRUD FastAPI)
# -----------------------------------------------------------------------------

class ServicioBase(BaseModel):
    codigo_servicio: Optional[str] = Field(default=None, max_length=30)
    categoria: str = Field(..., min_length=2, max_length=80)
    nombre_servicio: str = Field(..., min_length=2, max_length=150)
    descripcion: str = Field(..., min_length=5)
    precio_ref: float = Field(..., ge=0)
    activo: bool = True


class ServicioCreate(ServicioBase):
    pass


class ServicioUpdate(BaseModel):
    codigo_servicio: Optional[str] = Field(default=None, max_length=30)
    categoria: Optional[str] = Field(default=None, min_length=2, max_length=80)
    nombre_servicio: Optional[str] = Field(default=None, min_length=2, max_length=150)
    descripcion: Optional[str] = Field(default=None, min_length=5)
    precio_ref: Optional[float] = Field(default=None, ge=0)
    activo: Optional[bool] = None


class ServicioOut(ServicioBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    moneda: str = "PEN"
    actualizado_en: datetime


class ConsultaOut(TriajeEvaluacionIA):
    model_config = ConfigDict(from_attributes=True)
    id: int
    paciente: str
    contacto: Optional[str] = None
    canal: Literal["web", "telegram"]
    tipo_consulta: Literal["sintoma", "precio", "general"] = "general"
    mensaje: str
    creado_en: datetime


class BrechaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    consulta_id: int
    categoria_brecha: str = "sin_clasificar"
    pregunta_detectada: str
    estado: Literal["pendiente", "resuelta"]
    nota_resolucion: Optional[str] = None
    creado_en: datetime
    actualizado_en: Optional[datetime] = None
    resuelta_en: Optional[datetime] = None


class BrechaUpdate(BaseModel):
    estado: Literal["pendiente", "resuelta"]
    nota_resolucion: Optional[str] = Field(default=None, max_length=500)
