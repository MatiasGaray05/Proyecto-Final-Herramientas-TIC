"""Motor de detección, categorización y gestión de brechas de conocimiento."""

from typing import Any, Optional

from src.db.connection import get_connection
from src.schemas import BrechaUpdate

REGLAS_CATEGORIA: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("seguros_eps", ("eps", "seguro", "rimac", "pacifico", "mapfre", "sanitas", "aseguradora")),
    ("financiamiento_pagos", ("cuotas", "financia", "yape", "plin", "tarjeta", "factura", "descuento")),
    ("horarios_ubicacion", ("horario", "atienden", "abierto", "direccion", "ubica", "domingo", "feriado")),
    ("medicamentos_receta", ("pastilla", "antibiotico", "ibuprofeno", "receta", "medicamento", "dosis")),
    ("tratamiento_no_listado", ("implante", "carilla", "protesis", "invisalign", "alineador", "cirugia maxilofacial")),
)


def clasificar_categoria_brecha(pregunta: str) -> str:
    """Asigna una categoría operativa a la consulta fuera de cobertura."""
    texto = pregunta.lower().strip()
    for categoria, palabras in REGLAS_CATEGORIA:
        if any(palabra in texto for palabra in palabras):
            return categoria
    return "sin_clasificar"


def registrar_brecha_si_aplica(
    consulta_id: int,
    pregunta_detectada: str,
    es_brecha: bool,
) -> Optional[dict[str, Any]]:
    """Registra la brecha en PostgreSQL solo si la IA marcó es_brecha=True."""
    if not es_brecha:
        return None

    categoria = clasificar_categoria_brecha(pregunta_detectada)
    query = """
        INSERT INTO brechas_conocimiento (
            consulta_id, categoria_brecha, pregunta_detectada
        )
        VALUES (%s, %s, %s)
        ON CONFLICT (consulta_id) DO NOTHING
        RETURNING id, consulta_id, categoria_brecha, pregunta_detectada,
                  estado, nota_resolucion, creado_en, actualizado_en, resuelta_en;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (consulta_id, categoria, pregunta_detectada))
            return cur.fetchone()


def listar_brechas(estado: Optional[str] = None) -> list[dict[str, Any]]:
    query = """
        SELECT id, consulta_id, categoria_brecha, pregunta_detectada,
               estado, nota_resolucion, creado_en, actualizado_en, resuelta_en
        FROM brechas_conocimiento
    """
    params: list[Any] = []
    if estado:
        query += " WHERE estado = %s"
        params.append(estado)
    query += " ORDER BY creado_en DESC;"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, tuple(params))
            return list(cur.fetchall())


def actualizar_estado_brecha(
    brecha_id: int, payload: BrechaUpdate
) -> Optional[dict[str, Any]]:
    """Actualiza estado y nota; el trigger en PostgreSQL sincroniza resuelta_en."""
    query = """
        UPDATE brechas_conocimiento
        SET estado = %s,
            nota_resolucion = %s
        WHERE id = %s
        RETURNING id, consulta_id, categoria_brecha, pregunta_detectada,
                  estado, nota_resolucion, creado_en, actualizado_en, resuelta_en;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (payload.estado, payload.nota_resolucion, brecha_id))
            return cur.fetchone()