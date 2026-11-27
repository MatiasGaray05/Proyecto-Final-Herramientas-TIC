"""Pruebas base del Hito 1 para verificar contratos Pydantic."""

import pytest
from pydantic import ValidationError
from src.schemas import TriajeEvaluacionIA, TriajeRequest


def test_triaje_urgencia_alta_fuerza_requiere_alerta():
    data = TriajeEvaluacionIA(
        respuesta_paciente="Por el dolor intenso y la inflamación, acude de inmediato a urgencias.",
        urgencia="alta",
        servicio_recomendado="Atención de Urgencia Odontológica",
        resumen_odontologo="Dolor agudo e inflamación molar.",
        requiere_alerta=False,  # El validador debe corregirlo automáticamente a True
        es_brecha=False,
    )
    assert data.requiere_alerta is True


def test_triaje_rechaza_canal_invalido():
    with pytest.raises(ValidationError):
        TriajeRequest(
            paciente="Carlos Ruiz",
            canal="whatsapp",  # Solo se permite 'web' o 'telegram'
            mensaje="Quisiera saber el precio de una limpieza",
        )
