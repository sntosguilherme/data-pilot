import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src import metrics
from src.chat import answer_question
from src.data_prep import load_clean_sales
from src.tools import execute_tool


ROOT = Path(__file__).resolve().parents[2]
TOOLS = [
    ("get_total_revenue", metrics.total_revenue, "BRL", "value"),
    ("get_total_orders", metrics.total_orders, "pedidos", "value"),
    ("get_average_ticket", metrics.average_ticket, "BRL", "value"),
    ("get_unique_customers", metrics.unique_customers, "clientes", "value"),
    ("get_cancellation_rate", metrics.cancellation_rate, "%", "value"),
    ("get_monthly_revenue", metrics.monthly_revenue, "BRL", "series"),
    ("get_average_revenue_per_customer", metrics.average_revenue_per_customer, "BRL/cliente", "value"),
]


@pytest.fixture(scope="module")
def sales():
    return load_clean_sales(ROOT / "data/processed/sales_clean.csv")


@pytest.mark.parametrize("name,metric,unit,field", TOOLS)
@pytest.mark.parametrize("category", [None, "eletronicos"])
def test_real_tools_against_metrics(sales, name, metric, unit, field, category):
    arguments = {} if category is None else {"category": category}
    canonical = None if category is None else "Eletrônicos"
    assert execute_tool(name, arguments, sales) == {
        "tool": name,
        "category": canonical,
        "unit": unit,
        field: metric(sales, category=canonical),
    }


def test_invalid_category_lists_real_categories(sales):
    result = execute_tool("get_total_revenue", {"category": "inexistente"}, sales)
    assert "error" in result
    assert result["available_categories"] == metrics.list_categories(sales)
    assert result["available_categories"] == ["Casa & Decoração", "Eletrônicos", "Esportes", "Livros", "Moda"]


def test_chat_executes_real_metrics(sales):
    calls = [
        SimpleNamespace(id="call_1", function=SimpleNamespace(name="get_average_revenue_per_customer", arguments='{"category":"eletronicos"}')),
        SimpleNamespace(id="call_2", function=SimpleNamespace(name="get_total_revenue", arguments="{}")),
    ]
    messages_seen = []

    def create(**kwargs):
        # captura cópias para verificar as mensagens enviadas em cada rodada
        messages_seen.append([dict(message) for message in kwargs["messages"]])
        if len(messages_seen) == 1:
            message = SimpleNamespace(content=None, tool_calls=calls)
        else:
            message = SimpleNamespace(content="Resultados calculados com sucesso.", tool_calls=[])
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    result = answer_question("Qual a receita e a média por cliente?", sales, client=client, model="modelo-teste")

    assert result.error is None
    assert result.answer == "Resultados calculados com sucesso."
    assert result.model == "modelo-teste"
    assert [call["name"] for call in result.tool_calls] == ["get_average_revenue_per_customer", "get_total_revenue"]
    assert result.tool_calls[0]["result"] == {
        "tool": "get_average_revenue_per_customer", "category": "Eletrônicos", "unit": "BRL/cliente",
        "value": metrics.average_revenue_per_customer(sales, "Eletrônicos"),
    }
    assert result.tool_calls[1]["result"] == {
        "tool": "get_total_revenue", "category": None, "unit": "BRL", "value": metrics.total_revenue(sales),
    }
    tool_messages = [message for message in messages_seen[1] if message["role"] == "tool"]
    assert [message["tool_call_id"] for message in tool_messages] == ["call_1", "call_2"]
    assert [json.loads(message["content"]) for message in tool_messages] == [call["result"] for call in result.tool_calls]


def test_real_ranking_tools(sales):
    categories = execute_tool("get_revenue_by_category", {}, sales)
    assert categories["series"] == metrics.revenue_by_category(sales)
    cities = execute_tool("get_top_cities", {"category": "eletronicos", "limit": 3}, sales)
    assert cities["category"] == "Eletrônicos"
    assert cities["series"] == metrics.top_cities_by_revenue(sales, "Eletrônicos", 3)
    assert "error" in execute_tool("get_top_cities", {"limit": 0}, sales)
    assert "error" in execute_tool("get_top_cities", {"limit": True}, sales)
    assert "error" in execute_tool("get_revenue_by_category", {"category": "Moda"}, sales)
