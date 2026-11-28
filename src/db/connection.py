"""Gestión de conexiones y verificación de salud de PostgreSQL."""

from contextlib import contextmanager
from typing import Iterator

import psycopg
from psycopg.rows import dict_row

from src.config import get_settings


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    """Abre una conexión transaccional a PostgreSQL con filas tipo dict."""
    settings = get_settings()
    conn = psycopg.connect(settings.database_url, row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def check_db_health() -> bool:
    """Ejecuta SELECT 1 para comprobar conectividad real con PostgreSQL."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                return cur.fetchone() is not None
    except Exception:
        return False