"""Repositorio SQL para tarifario, consultas de pacientes y alertas."""

from typing import Any, Optional

from src.db.connection import get_connection
from src.schemas import (
    ServicioCreate,
    ServicioUpdate,
    TriajeEvaluacionIA,
    TriajeRequest,
)


# -----------------------------------------------------------------------------
# Tarifario y servicios (servicios_tarifario)
# -----------------------------------------------------------------------------

def listar_servicios(solo_activos: bool = False) -> list[dict[str, Any]]:
    query = """
        SELECT id, codigo_servicio, categoria, nombre_servicio, descripcion,
               precio_ref, moneda, activo, actualizado_en
        FROM servicios_tarifario
    """
    if solo_activos:
        query += " WHERE activo = TRUE"
    query += " ORDER BY categoria, nombre_servicio;"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            return list(cur.fetchall())


def obtener_servicio_por_id(servicio_id: int) -> Optional[dict[str, Any]]:
    query = """
        SELECT id, codigo_servicio, categoria, nombre_servicio, descripcion,
               precio_ref, moneda, activo, actualizado_en
        FROM servicios_tarifario
        WHERE id = %s;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (servicio_id,))
            return cur.fetchone()


def buscar_servicio_por_nombre(nombre: str) -> Optional[dict[str, Any]]:
    query = """
        SELECT id, codigo_servicio, categoria, nombre_servicio, descripcion,
               precio_ref, moneda, activo, actualizado_en
        FROM servicios_tarifario
        WHERE LOWER(nombre_servicio) = LOWER(%s)
        LIMIT 1;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (nombre.strip(),))
            return cur.fetchone()


def crear_servicio(data: ServicioCreate) -> dict[str, Any]:
    query = """
        INSERT INTO servicios_tarifario (
            codigo_servicio, categoria, nombre_servicio, descripcion, precio_ref, activo
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id, codigo_servicio, categoria, nombre_servicio, descripcion,
                  precio_ref, moneda, activo, actualizado_en;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    data.codigo_servicio,
                    data.categoria,
                    data.nombre_servicio,
                    data.descripcion,
                    data.precio_ref,
                    data.activo,
                ),
            )
            return cur.fetchone()


def actualizar_servicio(
    servicio_id: int, data: ServicioUpdate
) -> Optional[dict[str, Any]]:
    campos = data.model_dump(exclude_unset=True)
    if not campos:
        return obtener_servicio_por_id(servicio_id)

    set_clauses = [f"{col} = %s" for col in campos.keys()]
    valores = list(campos.values()) + [servicio_id]

    query = f"""
        UPDATE servicios_tarifario
        SET {', '.join(set_clauses)}
        WHERE id = %s
        RETURNING id, codigo_servicio, categoria, nombre_servicio, descripcion,
                  precio_ref, moneda, activo, actualizado_en;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, tuple(valores))
            return cur.fetchone()


# -----------------------------------------------------------------------------
# Consultas de pacientes y KPIs (consultas_pacientes)
# -----------------------------------------------------------------------------

def registrar_consulta(
    req: TriajeRequest,
    eval_ia: TriajeEvaluacionIA,
    *,
    tipo_consulta: str = "general",
    servicio_id: Optional[int] = None,
    proveedor_ia: Optional[str] = "openai",
    modelo_ia: Optional[str] = None,
    version_prompt: Optional[str] = None,
) -> int:
    query = """
        INSERT INTO consultas_pacientes (
            paciente, contacto, canal, tipo_consulta, mensaje,
            respuesta_paciente, urgencia, servicio_recomendado,
            resumen_odontologo, requiere_alerta, es_brecha,
            servicio_id, proveedor_ia, modelo_ia, version_prompt
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    req.paciente,
                    req.contacto,
                    req.canal,
                    tipo_consulta,
                    req.mensaje,
                    eval_ia.respuesta_paciente,
                    eval_ia.urgencia,
                    eval_ia.servicio_recomendado,
                    eval_ia.resumen_odontologo,
                    eval_ia.requiere_alerta,
                    eval_ia.es_brecha,
                    servicio_id,
                    proveedor_ia,
                    modelo_ia,
                    version_prompt,
                ),
            )
            row = cur.fetchone()
            return int(row["id"])


def listar_consultas(
    urgencia: Optional[str] = None,
    canal: Optional[str] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    filtros: list[str] = []
    params: list[Any] = []

    if urgencia:
        filtros.append("urgencia = %s")
        params.append(urgencia)
    if canal:
        filtros.append("canal = %s")
        params.append(canal)

    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    params.append(limit)

    query = f"""
        SELECT id, paciente, contacto, canal, tipo_consulta, mensaje,
               respuesta_paciente, urgencia, servicio_recomendado,
               resumen_odontologo, requiere_alerta, es_brecha, creado_en
        FROM consultas_pacientes
        {where_sql}
        ORDER BY creado_en DESC
        LIMIT %s;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, tuple(params))
            return list(cur.fetchall())


def obtener_kpis_recepcion() -> dict[str, int]:
    query = """
        SELECT
            (SELECT COUNT(*) FROM consultas_pacientes) AS total_consultas,
            (SELECT COUNT(*) FROM consultas_pacientes WHERE urgencia = 'alta') AS urgencias_altas,
            (SELECT COUNT(*) FROM consultas_pacientes WHERE canal = 'web') AS total_web,
            (SELECT COUNT(*) FROM consultas_pacientes WHERE canal = 'telegram') AS total_telegram,
            (SELECT COUNT(*) FROM brechas_conocimiento WHERE estado = 'pendiente') AS brechas_pendientes;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            row = cur.execute(query).fetchone()
            return {k: int(v) for k, v in row.items()}


# -----------------------------------------------------------------------------
# Alertas de urgencia (alertas_urgencia)
# -----------------------------------------------------------------------------

def registrar_alerta(
    consulta_id: int,
    estado_envio: str = "pendiente",
    destinatario: Optional[str] = None,
    mensaje_error: Optional[str] = None,
) -> dict[str, Any]:
    query = """
        INSERT INTO alertas_urgencia (
            consulta_id, estado_envio, destinatario, mensaje_error
        )
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (consulta_id) DO UPDATE
        SET estado_envio = EXCLUDED.estado_envio,
            destinatario = COALESCE(EXCLUDED.destinatario, alertas_urgencia.destinatario),
            intentos = alertas_urgencia.intentos + 1,
            mensaje_error = EXCLUDED.mensaje_error,
            enviado_en = NOW()
        RETURNING id, consulta_id, estado_envio, canal_alerta, destinatario,
                  intentos, mensaje_error, enviado_en;
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, (consulta_id, estado_envio, destinatario, mensaje_error))
            return cur.fetchone()