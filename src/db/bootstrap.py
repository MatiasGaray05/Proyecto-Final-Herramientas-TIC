"""Inicialización idempotente del esquema (para Render, que no tiene initdb de Compose).

Ejecuta sql/init.sql y sql/seed_tarifario.sql. Ambos son seguros de repetir:
CREATE ... IF NOT EXISTS, DROP TRIGGER IF EXISTS y ON CONFLICT DO NOTHING.
"""

import logging
import time
from pathlib import Path

import psycopg

from src.config import get_settings

log = logging.getLogger(__name__)

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"
SCRIPTS = ("init.sql", "seed_tarifario.sql")


def inicializar_bd(reintentos: int = 6, espera: float = 5.0, sql_dir: Path = SQL_DIR) -> bool:
    """Devuelve True si aplicó los scripts. Nunca lanza: la API debe poder arrancar igualmente."""
    ultimo_error: Exception | None = None
    for intento in range(1, reintentos + 1):
        try:
            with psycopg.connect(get_settings().database_url, autocommit=True) as conn:
                for nombre in SCRIPTS:
                    conn.execute((sql_dir / nombre).read_text(encoding="utf-8"))
            log.info("Esquema de BD verificado/aplicado (%s).", ", ".join(SCRIPTS))
            return True
        except Exception as exc:  # BD aún arrancando, script ausente, etc.
            ultimo_error = exc
            log.warning("Init de BD falló (%d/%d): %s", intento, reintentos, exc)
            if intento < reintentos:
                time.sleep(espera)
    log.error("No se pudo inicializar la BD: %s", ultimo_error)
    return False
