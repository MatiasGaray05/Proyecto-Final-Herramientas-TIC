"""Pruebas sin red ni créditos: todo el consumo de la IA está mockeado."""
import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openai import RateLimitError
from pydantic import ValidationError

from src.ai.client import AIClient, AIInvalidResponseError, AIServiceError
from src.ai.prompts import build_system_prompt
from src.ai.schemas import TriajeIA
from src.api import routes_triaje as rt

TARIFARIO = [{"nombre": "Limpieza dental", "precio": 80, "moneda": "PEN"},
             {"nombre": "Extracción simple", "precio": 120, "moneda": "PEN"}]


def triaje_json(**over):
    base = {"urgencia": "baja", "tratamiento_sugerido": "Limpieza dental",
            "requiere_alerta": False, "brecha_tarifario": False,
            "resumen_odontologo": "Solicita limpieza de rutina.",
            "respuesta_paciente": "¡Hola! Con gusto te ayudamos a agendar tu limpieza."}
    base.update(over)
    return base


class FakeOpenAI:
    """Simula AsyncOpenAI: cada elemento de `script` es un str (respuesta) o una excepción."""

    def __init__(self, script):
        self.script, self.calls = list(script), 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls += 1
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=item))])


def make_client(script, **kw):
    fake = FakeOpenAI(script)
    return AIClient(provider="openai", client=fake, base_delay=0, **kw), fake


def rate_limit():
    resp = httpx.Response(429, request=httpx.Request("POST", "http://x"))
    return RateLimitError("rate limit", response=resp, body=None)


# ---------- contrato JSON ----------
def test_contrato_valido_tiene_6_campos():
    assert len(TriajeIA.model_fields) == 6
    assert "respuesta_paciente" in TriajeIA.model_fields


@pytest.mark.parametrize("campo", list(TriajeIA.model_fields))
def test_campo_faltante_falla(campo):
    data = triaje_json()
    data.pop(campo)
    with pytest.raises(ValidationError):
        TriajeIA.model_validate(data)


def test_campo_extra_y_urgencia_invalida_fallan():
    with pytest.raises(ValidationError):
        TriajeIA.model_validate(triaje_json(extra="x"))
    with pytest.raises(ValidationError):
        TriajeIA.model_validate(triaje_json(urgencia="critica"))


# ---------- reglas de clasificación ----------
def test_urgencia_alta_fuerza_alerta():
    t = TriajeIA.model_validate(triaje_json(urgencia="alta", requiere_alerta=False))
    assert t.requiere_alerta is True


def test_media_y_baja_no_fuerzan_alerta():
    for u in ("baja", "media"):
        assert TriajeIA.model_validate(triaje_json(urgencia=u)).requiere_alerta is False


def test_prompt_inyecta_tarifario_y_reglas():
    p = build_system_prompt(TARIFARIO)
    assert "Limpieza dental: 80 PEN" in p and "Extracción simple: 120 PEN" in p
    assert "hinchazón" in p and "respuesta_paciente" in p and "brecha_tarifario" in p


def test_prompt_con_tarifario_vacio():
    assert "tarifario vacío" in build_system_prompt([])


# ---------- cliente: parseo, reintentos, errores ----------
def test_triaje_ok():
    client, fake = make_client([json.dumps(triaje_json())])
    out = asyncio.run(client.triaje("sys", "quiero limpieza"))
    assert out.urgencia == "baja" and fake.calls == 1


def test_acepta_json_con_fences_markdown():
    client, _ = make_client(["```json\n" + json.dumps(triaje_json()) + "\n```"])
    assert asyncio.run(client.triaje("sys", "hola")).tratamiento_sugerido == "Limpieza dental"


def test_reintenta_ante_rate_limit_y_luego_ok():
    client, fake = make_client([rate_limit(), rate_limit(), json.dumps(triaje_json())])
    asyncio.run(client.triaje("sys", "hola"))
    assert fake.calls == 3


def test_agota_reintentos_lanza_error_controlado():
    client, fake = make_client([rate_limit()] * 4, max_retries=3)
    with pytest.raises(AIServiceError):
        asyncio.run(client.triaje("sys", "hola"))
    assert fake.calls == 4


def test_json_invalido_se_repara_una_vez():
    client, fake = make_client(["no es json", json.dumps(triaje_json())])
    assert asyncio.run(client.triaje("sys", "hola")).urgencia == "baja"
    assert fake.calls == 2


def test_json_invalido_persistente_lanza_invalid_response():
    client, _ = make_client(["basura", json.dumps({"urgencia": "baja"})])
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(client.triaje("sys", "hola"))


# ---------- endpoint ----------
class FakeRepo:
    def __init__(self):
        self.consultas, self.brechas = [], []

    def obtener_tarifario(self):
        return TARIFARIO

    def guardar_consulta(self, **kw):
        self.consultas.append(kw)
        return 42

    def registrar_brecha(self, **kw):
        self.brechas.append(kw)


class FakeAI:
    def __init__(self, resultado):
        self.resultado = resultado

    async def triaje(self, system_prompt, mensaje):
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return TriajeIA.model_validate(self.resultado)


def make_app(ai_result):
    repo, alertas = FakeRepo(), []

    async def sender(payload):
        alertas.append(payload)
        return True

    app = FastAPI()
    app.include_router(rt.router)
    app.dependency_overrides[rt.get_repo] = lambda: repo
    app.dependency_overrides[rt.get_ai_client] = lambda: FakeAI(ai_result)
    app.dependency_overrides[rt.get_alert_sender] = lambda: sender
    return TestClient(app), repo, alertas


BODY = {"paciente": "Ana", "canal": "whatsapp", "mensaje": "me duele mucho la muela"}


def test_endpoint_urgencia_alta_envia_alerta():
    client, repo, alertas = make_app(triaje_json(urgencia="alta"))
    r = client.post("/api/triaje", json=BODY)
    assert r.status_code == 200
    assert r.json()["alerta_enviada"] is True and r.json()["consulta_id"] == 42
    assert len(repo.consultas) == 1 and len(alertas) == 1
    assert alertas[0]["paciente"] == "Ana" and alertas[0]["urgencia"] == "alta"


def test_endpoint_urgencia_baja_no_envia_alerta():
    client, repo, alertas = make_app(triaje_json())
    r = client.post("/api/triaje", json=BODY)
    assert r.json()["alerta_enviada"] is False and alertas == []


def test_endpoint_requiere_alerta_con_urgencia_media():
    client, _, alertas = make_app(triaje_json(urgencia="media", requiere_alerta=True))
    client.post("/api/triaje", json=BODY)
    assert len(alertas) == 1


def test_endpoint_registra_brecha():
    client, repo, _ = make_app(triaje_json(brecha_tarifario=True, tratamiento_sugerido="Blanqueamiento láser"))
    client.post("/api/triaje", json=BODY)
    assert repo.brechas[0]["tratamiento"] == "Blanqueamiento láser"


def test_endpoint_error_ia_devuelve_502_sin_persistir():
    client, repo, alertas = make_app(AIServiceError("caída"))
    assert client.post("/api/triaje", json=BODY).status_code == 502
    assert repo.consultas == [] and alertas == []


def test_endpoint_valida_entrada():
    client, _, _ = make_app(triaje_json())
    assert client.post("/api/triaje", json={"paciente": "Ana"}).status_code == 422