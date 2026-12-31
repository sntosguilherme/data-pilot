"""Preparação dos indicadores e gráficos usados pelo painel."""

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from src import metrics
from src.data_prep import load_clean_sales, prepare_sales_file

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_PATH = PROJECT_ROOT / "data/raw/sales.csv"
DEFAULT_CLEAN_PATH = PROJECT_ROOT / "data/processed/sales_clean.csv"

ALL_CATEGORIES_LABEL = "Todas as categorias"


def format_brl(value: float) -> str:
    number = f"{value:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {number}"


def format_int_ptbr(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def format_percent_ptbr(value: float) -> str:
    return f"{value:.2f}".replace(".", ",") + "%"


def ensure_clean_dataset(raw_path=DEFAULT_RAW_PATH, clean_path=DEFAULT_CLEAN_PATH) -> pd.DataFrame:
    raw_path, clean_path = Path(raw_path), Path(clean_path)
    # prepara o arquivo limpo somente quando ele ainda não existe
    if not clean_path.exists():
        if not raw_path.exists():
            raise FileNotFoundError(f"Dados de vendas não encontrados: {clean_path} e {raw_path}")
        prepare_sales_file(raw_path, clean_path)
    return load_clean_sales(clean_path)


def compute_dashboard_kpis(df: pd.DataFrame, category: str | None = None) -> dict[str, dict[str, object]]:
    if category is None or not category.strip() or category.strip() == ALL_CATEGORIES_LABEL:
        category = None
    # associa cada indicador à métrica, formatação e explicação
    specs = (
        ("total_revenue", "Faturamento", metrics.total_revenue, format_brl, "Receita dos pedidos concluídos"),
        ("total_orders", "Pedidos Concluídos", metrics.total_orders, format_int_ptbr, "Quantidade de pedidos concluídos"),
        ("average_ticket", "Ticket Médio", metrics.average_ticket, format_brl, "Receita por pedido concluído"),
        ("unique_customers", "Clientes Únicos", metrics.unique_customers, format_int_ptbr, "Clientes distintos com pedidos concluídos"),
        ("cancellation_rate", "Taxa de Cancelamento", metrics.cancellation_rate, format_percent_ptbr, "Pedidos cancelados divididos por todos os pedidos do recorte"),
        ("average_revenue_per_customer", "Receita Média por Cliente", metrics.average_revenue_per_customer, format_brl, "Receita de pedidos concluídos dividida por clientes únicos"),
    )
    result = {}
    for key, label, function, formatter, help_text in specs:
        raw = function(df, category)
        result[key] = {"label": label, "raw": raw, "formatted": formatter(raw), "help": help_text}
    return result


def build_monthly_revenue_figure(series: list[dict[str, object]], category: str | None = None) -> go.Figure:
    label = category.strip() if category and category.strip() else ALL_CATEGORIES_LABEL
    figure = go.Figure()
    # usa valores formatados no hover e explica quando não há dados
    if series:
        values = [float(item["revenue"]) for item in series]
        figure.add_bar(x=[item["month"] for item in series], y=values,
                       customdata=[format_brl(value) for value in values],
                       marker_color="#6366f1", hovertemplate="%{x}<br>%{customdata}<extra></extra>")
        figure.update_yaxes(tickprefix="R$ ", separatethousands=True)
    else:
        figure.add_annotation(text="Nenhuma receita concluída para este recorte", x=0.5, y=0.5,
                              xref="paper", yref="paper", showarrow=False)
    figure.update_layout(title=f"Receita mensal — {label}", xaxis_title="Mês", yaxis_title="Receita",
                         template="plotly_white", separators=",.", margin=dict(l=20, r=20, t=60, b=20))
    figure.update_xaxes(type="category")
    return figure
