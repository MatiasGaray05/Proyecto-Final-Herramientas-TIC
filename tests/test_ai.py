"""Pruebas sin red, sin BD y sin créditos: IA, repositorio y n8n están mockeados."""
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
from src.api import routes_triaje as rt
from src.schemas import TriajeEvaluacionIA

SERVICIOS = [
    {"id": 1, "categoria": "Prevención", "nombre_servicio": "Profilaxis y Destartraje Ultrasónico",
     "descripcion": "Limpieza dental profunda.", "precio_ref": 120.0},
    {"id": 2, "categoria": "Endodoncia", "nombre_servicio": "Tratamiento de Conducto (Endodoncia)",
     "descripcion": "Dolor intenso o infección.", "precio_ref": 450.0},
]


def ia_json(**over):
    base = {"respuesta_paciente": "Hola, con gusto te ayudamos a agendar tu limpieza dental.",
            "urgencia": "baja", "servicio_recomendado": "Profilaxis y Destartraje Ultrasónico",
            "resumen_odontologo": "Solicita limpieza de rutina.",
            "requiere_alerta": False, "es_brecha": False}
    base.update(over)
    return base


class FakeOpenAI:
    """Simula AsyncOpenAI: cada item del guion es un str (respuesta) o una excepción."""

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


# ---------- contrato JSON (src/schemas.TriajeEvaluacionIA) ----------
def test_contrato_tiene_6_campos():
    assert set(TriajeEvaluacionIA.model_fields) == {
        "respuesta_paciente", "urgencia", "servicio_recomendado",
        "resumen_odontologo", "requiere_alerta", "es_brecha"}


@pytest.mark.parametrize("campo", list(TriajeEvaluacionIA.model_fields))
def test_campo_faltante_falla(campo):
    data = ia_json()
    data.pop(campo)
    with pytest.raises(ValidationError):
        TriajeEvaluacionIA.model_validate(data)


def test_urgencia_invalida_falla():
    with pytest.raises(ValidationError):
        TriajeEvaluacionIA.model_validate(ia_json(urgencia="critica"))


# ---------- reglas de clasificación ----------
def test_urgencia_alta_fuerza_alerta():
    assert TriajeEvaluacionIA.model_validate(ia_json(urgencia="alta")).requiere_alerta is True


@pytest.mark.parametrize("u", ["baja", "media"])
def test_urgencia_baja_media_no_fuerza_alerta(u):
    assert TriajeEvaluacionIA.model_validate(ia_json(urgencia=u)).requiere_alerta is False


def test_prompt_inyecta_tarifario_real_y_reglas():
    p = build_system_prompt(SERVICIOS)
    assert "Profilaxis y Destartraje Ultrasónico" in p and "S/ 450.00" in p
    assert "hinchazón" in p and "es_brecha" in p and "servicio_recomendado" in p


def test_prompt_tarifario_vacio():
    assert "tarifario vacío" in build_system_prompt([])


# ---------- cliente IA: parseo, reintentos, errores ----------
def test_triaje_ok():
    client, fake = make_client([json.dumps(ia_json())])
    assert asyncio.run(client.triaje("sys", "limpieza")).urgencia == "baja"
    assert fake.calls == 1


def test_acepta_json_con_fences():
    client, _ = make_client(["```json\n" + json.dumps(ia_json()) + "\n```"])
    assert asyncio.run(client.triaje("sys", "hola")).es_brecha is False


def test_reintenta_rate_limit_y_luego_ok():
    client, fake = make_client([rate_limit(), rate_limit(), json.dumps(ia_json())])
    asyncio.run(client.triaje("sys", "hola"))
    assert fake.calls == 3


def test_agota_reintentos_lanza_error_controlado():
    client, fake = make_client([rate_limit()] * 4, max_retries=3)
    with pytest.raises(AIServiceError):
        asyncio.run(client.triaje("sys", "hola"))
    assert fake.calls == 4


def test_json_invalido_se_repara_una_vez():
    client, fake = make_client(["no es json", json.dumps(ia_json())])
    assert asyncio.run(client.triaje("sys", "hola")).urgencia == "baja"
    assert fake.calls == 2


def test_json_invalido_persistente_lanza_invalid_response():
    client, _ = make_client(["basura", json.dumps({"urgencia": "baja"})])
    with pytest.raises(AIInvalidResponseError):
        asyncio.run(client.triaje("sys", "hola"))


def test_groq_con_modelo_gpt_usa_modelo_por_defecto_de_groq():
    assert AIClient(provider="groq", model="gpt-4o-mini", client=FakeOpenAI([])).model.startswith("llama")


def test_proveedor_invalido():
    with pytest.raises(ValueError):
        AIClient(provider="otro", client=FakeOpenAI([]))


# ---------- endpoint POST /api/triaje ----------
class FakeRepo:
    def __init__(self):
        self.consultas, self.alertas = [], []

    def listar_servicios(self, solo_activos=False):
        return SERVICIOS

    def registrar_consulta(self, req, eval_ia, **kw):
        self.consultas.append((req, eval_ia, kw))
        return 42

    def registrar_alerta(self, consulta_id, **kw):
        self.alertas.append((consulta_id, kw))


class FakeGaps:
    def __init__(self):
        self.llamadas = []

    def registrar_brecha_si_aplica(self, consulta_id, pregunta, es_brecha):
        self.llamadas.append((consulta_id, pregunta, es_brecha))


class FakeAI:
    provider, model = "openai", "gpt-4o-mini"

    def __init__(self, resultado):
        self.resultado = resultado

    async def triaje(self, system_prompt, mensaje):
        if isinstance(self.resultado, Exception):
            raise self.resultado
        return TriajeEvaluacionIA.model_validate(self.resultado)


def make_app(ia_result, n8n_ok=True):
    repo, gaps, enviados = FakeRepo(), FakeGaps(), []

    async def sender(payload):
        enviados.append(payload)
        return (n8n_ok, None if n8n_ok else "ConnectError: caído")

    app = FastAPI()
    app.include_router(rt.router)
    app.dependency_overrides[rt.get_repo] = lambda: repo
    app.dependency_overrides[rt.get_gaps] = lambda: gaps
    app.dependency_overrides[rt.get_ai_client] = lambda: FakeAI(ia_result)
    app.dependency_overrides[rt.get_alert_sender] = lambda: sender
    return TestClient(app), repo, gaps, enviados


BODY = {"paciente": "Ana Torres", "canal": "telegram", "mensaje": "me duele mucho la muela"}


def test_endpoint_respuesta_plana_para_n8n():
    client, repo, _, _ = make_app(ia_json())
    r = client.post("/api/triaje", json=BODY)
    assert r.status_code == 200
    d = r.json()
    assert d["respuesta_paciente"] and d["consulta_id"] == 42 and d["alerta_disparada"] is False
    assert repo.consultas[0][2]["servicio_id"] == 1
    assert repo.consultas[0][2]["proveedor_ia"] == "openai"


def test_endpoint_urgencia_alta_envia_alerta_con_contrato_n8n():
    client, repo, _, enviados = make_app(ia_json(urgencia="alta", resumen_odontologo="Dolor agudo molar."))
    d = client.post("/api/triaje", json=BODY).json()
    assert d["alerta_disparada"] is True and d["requiere_alerta"] is True
    assert {"paciente", "canal", "resumen_odontologo"} <= set(enviados[0])
    assert enviados[0]["paciente"] == "Ana Torres"
    assert repo.alertas == [(42, {"estado_envio": "enviada", "mensaje_error": None})]


def test_endpoint_n8n_caido_no_rompe_y_audita_fallo():
    client, repo, _, _ = make_app(ia_json(urgencia="alta"), n8n_ok=False)
    r = client.post("/api/triaje", json=BODY)
    assert r.status_code == 200 and r.json()["alerta_disparada"] is False
    assert repo.alertas[0][1]["estado_envio"] == "fallida"


def test_endpoint_baja_no_envia_alerta():
    client, repo, _, enviados = make_app(ia_json())
    client.post("/api/triaje", json=BODY)
    assert enviados == [] and repo.alertas == []


def test_endpoint_requiere_alerta_con_urgencia_media():
    client, _, _, enviados = make_app(ia_json(urgencia="media", requiere_alerta=True))
    client.post("/api/triaje", json=BODY)
    assert len(enviados) == 1


def test_endpoint_registra_brecha():
    client, _, gaps, _ = make_app(ia_json(es_brecha=True, servicio_recomendado="Derivación a evaluación presencial"))
    client.post("/api/triaje", json={**BODY, "mensaje": "¿Aceptan seguro Rimac?"})
    assert gaps.llamadas == [(42, "¿Aceptan seguro Rimac?", True)]


def test_endpoint_sin_brecha_no_registra():
    client, _, gaps, _ = make_app(ia_json())
    client.post("/api/triaje", json=BODY)
    assert gaps.llamadas == []


def test_endpoint_error_ia_devuelve_502_sin_persistir():
    client, repo, _, enviados = make_app(AIServiceError("caída"))
    assert client.post("/api/triaje", json=BODY).status_code == 502
    assert repo.consultas == [] and enviados == []


@pytest.mark.parametrize("body", [{"paciente": "Ana Torres"},
                                  {**BODY, "canal": "whatsapp"},
                                  {**BODY, "mensaje": "x"}])
def test_endpoint_valida_entrada(body):
    client, _, _, _ = make_app(ia_json())
    assert client.post("/api/triaje", json=body).status_code == 422


def test_tipo_consulta_valores_validos_en_bd():
    assert rt._tipo_consulta("¿Cuánto cuesta una limpieza?", "baja") == "precio"
    assert rt._tipo_consulta("me duele", "alta") == "sintoma"
    assert rt._tipo_consulta("hola", "baja") == "general"


def test_app_real_expone_triaje_y_no_el_mock():
    from src.api.main import app
    op = app.openapi()["paths"]["/api/triaje"]["post"]
    assert "post_triaje" in op["operationId"] and "mock" not in op["operationId"]