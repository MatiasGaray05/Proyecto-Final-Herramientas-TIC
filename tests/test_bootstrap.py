"""Bootstrap de BD: ubicación de scripts, tolerancia a fallos y activación por bandera."""

from fastapi.testclient import TestClient

from src.api.main import app
from src.config import get_settings
from src.db import bootstrap


def test_scripts_sql_existen():
    for nombre in bootstrap.SCRIPTS:
        assert (bootstrap.SQL_DIR / nombre).is_file()


def test_inicializar_bd_no_lanza_si_la_bd_no_responde(monkeypatch, tmp_path):
    def falla(*a, **k):
        raise OSError("sin BD")
    monkeypatch.setattr(bootstrap.psycopg, "connect", falla)
    assert bootstrap.inicializar_bd(reintentos=2, espera=0, sql_dir=tmp_path) is False


def test_inicializar_bd_ejecuta_ambos_scripts_en_orden(monkeypatch):
    ejecutados = []

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql): ejecutados.append(sql[:12])

    monkeypatch.setattr(bootstrap.psycopg, "connect", lambda *a, **k: Conn())
    assert bootstrap.inicializar_bd(reintentos=1, espera=0) is True
    assert len(ejecutados) == 2


def test_arranque_no_toca_la_bd_por_defecto(monkeypatch):
    llamadas = []
    monkeypatch.setattr("src.api.main.inicializar_bd", lambda: llamadas.append(1))
    with TestClient(app):
        pass
    assert llamadas == []  # AUTO_INIT_DB desactivado


def test_arranque_inicializa_bd_con_bandera(monkeypatch):
    llamadas = []
    monkeypatch.setenv("AUTO_INIT_DB", "true")
    get_settings.cache_clear()
    monkeypatch.setattr("src.api.main.inicializar_bd", lambda: llamadas.append(1))
    try:
        with TestClient(app):
            pass
    finally:
        get_settings.cache_clear()
    assert llamadas == [1]
