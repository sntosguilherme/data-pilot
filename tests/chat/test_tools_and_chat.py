import json
from types import SimpleNamespace as NS

import httpx
import pytest
from openai import APIStatusError, RateLimitError, APITimeoutError, APIConnectionError

from src import chat
from src.tools import TOOLS, execute_tool


# define os resultados esperados para as sete métricas simuladas
SPECS = {
    "get_total_revenue": ("total_revenue", "BRL", "value", 123.45),
    "get_total_orders": ("total_orders", "pedidos", "value", 3),
    "get_average_ticket": ("average_ticket", "BRL", "value", 41.15),
    "get_unique_customers": ("unique_customers", "clientes", "value", 2),
    "get_cancellation_rate": ("cancellation_rate", "%", "value", 25.0),
    "get_monthly_revenue": ("monthly_revenue", "BRL", "series", [{"month": "2024-01", "revenue": 123.45}]),
    "get_average_revenue_per_customer": ("average_revenue_per_customer", "BRL/cliente", "value", 61.73),
}


@pytest.fixture
def registry():
    result = {metric: (lambda df, category=None, value=value: value) for metric, _, _, value in SPECS.values()}
    result["resolve_category"] = lambda df, category: "Eletrônicos" if category.strip().lower() in ("eletronicos", "eletrônicos") else None
    result["list_categories"] = lambda df: ["Eletrônicos", "Moda"]
    return result


# verifica os schemas e a distinção entre médias por pedido e por cliente
def test_schemas():
    assert len(TOOLS) == 9
    assert {tool["function"]["name"] for tool in TOOLS} == set(SPECS) | {"get_revenue_by_category", "get_top_cities"}
    for tool in TOOLS:
        assert tool["type"] == "function"
        function = tool["function"]
        assert function["description"] and "categoria" in function["description"]
        parameters = function["parameters"]
        assert parameters["type"] == "object"
        if function["name"] != "get_revenue_by_category":
            assert parameters["properties"]["category"]["type"] == "string"
        if function["name"] == "get_top_cities":
            assert parameters["properties"]["limit"] == {"type": "integer", "minimum": 1, "default": 5}
        assert parameters["required"] == [] and parameters["additionalProperties"] is False
    descriptions = {x["function"]["name"]: x["function"]["description"] for x in TOOLS}
    assert "por pedido" in descriptions["get_average_ticket"]
    assert "por cliente" in descriptions["get_average_revenue_per_customer"]


# exercita argumentos e categorias para todas as ferramentas
@pytest.mark.parametrize("name", SPECS)
@pytest.mark.parametrize("arguments,category", [(None, None), ("", None), ({}, None), ('{"category":" eletronicos "}', "Eletrônicos"), ({"category": "eletronicos"}, "Eletrônicos"), ({"category": "  "}, None)])
def test_tools(name, arguments, category, registry):
    _, unit, field, value = SPECS[name]
    assert execute_tool(name, arguments, object(), metric_registry=registry) == {"tool": name, "category": category, "unit": unit, field: value}


@pytest.mark.parametrize("arguments", ["{", "[]", "null", 12, [], {"category": None}, {"x": 1}])
def test_invalid_arguments(arguments, registry):
    assert "error" in execute_tool("get_total_orders", arguments, None, metric_registry=registry)


def test_unknown_tool_and_category(registry):
    assert "get_total_orders" in execute_tool("inexistente", {}, None, metric_registry=registry)["error"]
    result = execute_tool("get_total_orders", {"category": "inexistente"}, None, metric_registry=registry)
    assert result["available_categories"] == ["Eletrônicos", "Moda"] and "error" in result


# isola a configuração e a criação do cliente sem acesso à rede
def test_config_and_client(monkeypatch):
    monkeypatch.setattr(chat, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setenv("OPENROUTER_API_KEY", " chave ")
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    assert chat.load_openrouter_config() == (" chave ", "openrouter/free")
    monkeypatch.setenv("OPENROUTER_MODEL", "modelo/teste")
    assert chat.load_openrouter_config()[1] == "modelo/teste"
    monkeypatch.setattr(chat, "OpenAI", lambda **kwargs: kwargs)
    assert chat.create_openrouter_client() == {"api_key": "chave", "base_url": chat.OPENROUTER_BASE_URL}
    assert chat.create_openrouter_client("outra", "https://exemplo.test") == {"api_key": "outra", "base_url": "https://exemplo.test"}
    monkeypatch.delenv("OPENROUTER_API_KEY")
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        chat.create_openrouter_client()


def call(name="get_total_orders", arguments="{}", identifier="id1"):
    return NS(id=identifier, function=NS(name=name, arguments=arguments))


def response(content=None, calls=None):
    return NS(choices=[NS(message=NS(content=content, tool_calls=calls))])


# simula respostas sucessivas e registra as mensagens enviadas
class FakeClient:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []
        self.chat = NS(completions=self)

    def create(self, **kwargs):
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        result = next(self.responses)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture(autouse=True)
def no_dotenv(monkeypatch):
    monkeypatch.setattr(chat, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)


# verifica o ciclo de ferramentas e a preservação do histórico
def test_chat_one_call_and_history(registry):
    client = FakeClient([response(calls=[call()]), response("Foram 3 pedidos.")])
    history = [{"role": "user", "content": "Olá"}, {"role": "assistant", "content": "Olá!"}]
    result = chat.answer_question("Quantos pedidos?", None, history=history, client=client, metric_registry=registry)
    assert result.answer == "Foram 3 pedidos." and result.error is None
    assert result.tool_calls == [{"name": "get_total_orders", "arguments": "{}", "result": {"tool": "get_total_orders", "category": None, "unit": "pedidos", "value": 3}}]
    assert client.requests[0]["messages"][1:3] == history
    assert client.requests[0]["tools"] == TOOLS and client.requests[0]["tool_choice"] == "auto"
    messages = client.requests[1]["messages"]
    assert messages[-2]["role"] == "assistant" and messages[-1]["tool_call_id"] == "id1"
    assert json.loads(messages[-1]["content"])["value"] == 3


def test_multiple_rounds_and_calls(registry):
    client = FakeClient([response(calls=[call(), call("get_total_revenue", identifier="id2")]), response(calls=[call("get_unique_customers", identifier="id3")]), response("Resposta")])
    result = chat.answer_question("Pergunta", None, client=client, model="modelo", metric_registry=registry)
    assert [item["name"] for item in result.tool_calls] == ["get_total_orders", "get_total_revenue", "get_unique_customers"]
    assert result.answer == "Resposta" and result.model == "modelo"
    assert len(client.requests) == 3


# cobre respostas vazias, limite de rodadas e ausência de chave
def test_final_empty_limit_and_missing_key(registry):
    assert chat.answer_question(" ", None, client=FakeClient([])).error
    assert chat.answer_question("Oi", None).error
    assert chat.answer_question("Oi", None, client=FakeClient([response("")])).error
    assert chat.answer_question("Oi", None, client=FakeClient([NS(choices=[])])).error
    client = FakeClient([response(calls=[call()]), response(calls=[call(identifier="id2")])])
    result = chat.answer_question("Oi", None, client=client, metric_registry=registry, max_tool_rounds=1)
    assert result.error and len(result.tool_calls) == 1
    assert chat.answer_question("Oi", None, client=FakeClient([response("Olá")])).answer == "Olá"


# simula falhas do provedor sem expor detalhes sensíveis
@pytest.mark.parametrize("kind", ["rate", "status", "timeout", "connection"])
def test_api_failures(kind):
    request = httpx.Request("POST", "https://example.test")
    response_http = httpx.Response(429 if kind == "rate" else 503, request=request)
    errors = {
        "rate": lambda: RateLimitError("segredo", response=response_http, body=None),
        "status": lambda: APIStatusError("segredo", response=response_http, body=None),
        "timeout": lambda: APITimeoutError(request=request),
        "connection": lambda: APIConnectionError(request=request),
    }
    result = chat.answer_question("Oi", None, client=FakeClient([errors[kind]()]))
    assert result.error and "segredo" not in result.answer


# confirma que o registro parcial importa apenas a dependência necessária
def test_partial_registry_imports_only_missing_helpers(monkeypatch, registry):
    import src.tools as tools

    imported = []
    fake_metrics = NS(list_categories=lambda df: ["Moda"])
    monkeypatch.setattr(tools.importlib, "import_module", lambda name: imported.append(name) or fake_metrics)
    partial = {"resolve_category": registry["resolve_category"]}
    result = execute_tool("get_total_orders", {"category": "inexistente"}, None, metric_registry=partial)
    assert result["available_categories"] == ["Moda"]
    assert imported == ["src.metrics"]


def test_config_loads_project_env_from_other_directory(monkeypatch, tmp_path):
    from dotenv import load_dotenv

    monkeypatch.setattr(chat, "load_dotenv", load_dotenv)
    project = tmp_path / "project"
    project.mkdir()
    (project / ".env").write_text("OPENROUTER_API_KEY=teste-local\nOPENROUTER_MODEL=modelo-local\n", encoding="utf-8")
    monkeypatch.setattr(chat, "PROJECT_ROOT", project)
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_MODEL", raising=False)
    assert chat.load_openrouter_config() == ("teste-local", "modelo-local")
