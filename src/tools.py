"""Definições e execução das ferramentas de métricas de vendas."""

import importlib
import json


# associa cada ferramenta à métrica, unidade e formato de retorno
_SPECS = {
    "get_total_revenue": ("total_revenue", "BRL", "value", "Faturamento, receita ou vendas totais em reais (BRL), somando apenas pedidos concluídos"),
    "get_total_orders": ("total_orders", "pedidos", "value", "Quantidade de pedidos, vendas ou compras concluídas, em pedidos; exclui cancelados e pendentes"),
    "get_average_ticket": ("average_ticket", "BRL", "value", "Ticket médio ou valor médio por pedido concluído em reais (BRL): faturamento dividido pelo número de pedidos concluídos; não é média por cliente"),
    "get_unique_customers": ("unique_customers", "clientes", "value", "Quantidade de clientes únicos ou distintos com pedidos concluídos, em clientes"),
    "get_cancellation_rate": ("cancellation_rate", "%", "value", "Taxa ou percentual de cancelamento (%): pedidos cancelados divididos por todos os pedidos, incluindo concluídos e pendentes"),
    "get_monthly_revenue": ("monthly_revenue", "BRL", "series", "Evolução, histórico ou faturamento mensal em reais (BRL), somando apenas pedidos concluídos por mês"),
    "get_average_revenue_per_customer": ("average_revenue_per_customer", "BRL/cliente", "value", "Receita média, faturamento médio ou gasto médio por cliente em BRL/cliente: faturamento dos pedidos concluídos dividido pelos clientes únicos; não é ticket médio por pedido"),
}

# gera os schemas enviados ao modelo a partir das mesmas definições
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description + "; opcionalmente filtre por categoria de produto",
            "parameters": {
                "type": "object",
                "properties": {"category": {"type": "string", "description": "Categoria de produto opcional, por exemplo Eletrônicos"}},
                "required": [],
                "additionalProperties": False,
            },
        },
    }
    for name, (_, _, _, description) in _SPECS.items()
]


def execute_tool(name, arguments, df, *, metric_registry=None):
    """Valida argumentos e executa uma métrica com categoria canônica."""
    # valida o nome e os argumentos antes de executar qualquer métrica
    if name not in _SPECS:
        return {"error": "Ferramenta desconhecida. Opções válidas: " + ", ".join(_SPECS)}
    if arguments is None or (isinstance(arguments, str) and not arguments.strip()):
        arguments = {}
    elif isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except (ValueError, TypeError):
            return {"error": "Argumentos JSON inválidos"}
    if not isinstance(arguments, dict):
        return {"error": "Os argumentos devem ser um objeto JSON"}
    if set(arguments) - {"category"}:
        return {"error": "Argumentos desconhecidos; somente category é permitido"}
    if "category" in arguments and not isinstance(arguments["category"], str):
        return {"error": "A categoria deve ser uma string"}

    # usa funções injetadas e importa apenas as dependências ausentes
    registry = metric_registry if metric_registry is not None else {}

    def resolve_function(key):
        if key in registry:
            return registry[key]
        return getattr(importlib.import_module("src.metrics"), key)

    # resolve a categoria para o rótulo canônico antes do cálculo
    category = arguments.get("category", "").strip() or None
    if category is not None:
        canonical = resolve_function("resolve_category")(df, category)
        if canonical is None:
            return {"error": "Categoria não encontrada", "available_categories": resolve_function("list_categories")(df)}
        category = canonical
    metric, unit, field, _ = _SPECS[name]
    result = resolve_function(metric)(df, category=category)
    return {"tool": name, "category": category, "unit": unit, field: result}
