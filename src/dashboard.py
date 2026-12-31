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


def _style(figure: go.Figure, title: str) -> go.Figure:
    figure.update_layout(title=title, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                         plot_bgcolor="rgba(0,0,0,0)", font_color="#f1f5f9",
                         separators=",.", margin=dict(l=35, r=45, t=60, b=80))
    return figure


def _empty(figure: go.Figure) -> None:
    figure.add_annotation(text="Nenhuma receita concluída para este recorte", x=0.5, y=0.5,
                          xref="paper", yref="paper", showarrow=False)


def build_monthly_revenue_figure(series: list[dict[str, object]], category: str | None = None) -> go.Figure:
    label = category.strip() if category and category.strip() else ALL_CATEGORIES_LABEL
    figure = _style(go.Figure(), f"Receita mensal — {label}")
    if not series:
        _empty(figure)
        return figure
    months = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")
    values = [float(row["revenue"]) for row in series]
    periods = [pd.Period(str(row["month"]), freq="M") for row in series]
    labels = [f"{months[period.month - 1]}/{str(period.year)[-2:]}" for period in periods]
    variation = []
    for index, value in enumerate(values):
        if index == 0 or periods[index] - 1 != periods[index - 1] or values[index - 1] == 0:
            variation.append("Não disponível")
        else:
            change = (value / values[index - 1] - 1) * 100
            variation.append(f"{change:+.2f}%".replace(".", ","))
    peak = max(values)
    figure.add_bar(x=labels, y=values, marker_color=["#10b981" if value == peak else "#38bdf8" for value in values],
                   customdata=[[format_brl(value), change] for value, change in zip(values, variation)],
                   hovertemplate="%{x}<br>%{customdata[0]}<br>Variação mensal: %{customdata[1]}<extra></extra>")
    figure.add_hline(y=sum(values) / len(values), line_dash="dash", line_color="#94a3b8", annotation_text="Média mensal")
    figure.update_xaxes(type="category", title_text="Mês")
    figure.update_yaxes(title_text="Receita", tickprefix="R$ ", separatethousands=True, automargin=True)
    return figure


def build_category_revenue_figure(series: list[dict[str, object]], category: str | None = None) -> go.Figure:
    figure = _style(go.Figure(), "Receita por categoria")
    if not series:
        _empty(figure)
        return figure
    rows = sorted(series, key=lambda row: (-float(row["revenue"]), str(row["category"])))
    figure.add_bar(y=[row["category"] for row in rows], x=[row["revenue"] for row in rows], orientation="h",
                   marker_color=["#10b981" if category and metrics._normalize(str(row["category"])) == metrics._normalize(category) else "#38bdf8" for row in rows],
                   text=[format_percent_ptbr(float(row["share_pct"])) for row in rows],
                   textposition="outside", textangle=0, cliponaxis=False,
                   customdata=[[format_brl(float(row["revenue"])), format_percent_ptbr(float(row["share_pct"]))] for row in rows],
                   hovertemplate="%{y}<br>%{customdata[0]}<br>Participação: %{customdata[1]}<extra></extra>")
    figure.update_layout(margin_r=90)
    figure.update_yaxes(autorange="reversed", automargin=True)
    figure.update_xaxes(tickprefix="R$ ", automargin=True)
    return figure


def build_top_cities_figure(series: list[dict[str, object]], category: str | None = None) -> go.Figure:
    figure = _style(go.Figure(), "Cidades com maior receita")
    if not series:
        _empty(figure)
        return figure
    rows = sorted(series, key=lambda row: (-float(row["revenue"]), str(row["city"])))
    labels = []
    for row in rows:
        value = float(row["revenue"])
        if abs(value) >= 1_000_000:
            labels.append(f"{format_brl(value / 1_000_000)} mi")
        elif abs(value) >= 1_000:
            labels.append(f"{format_brl(value / 1_000)} mil")
        else:
            labels.append(format_brl(value))
    figure.add_bar(y=[row["city"] for row in rows], x=[row["revenue"] for row in rows], orientation="h",
                   text=labels, textposition="outside", textangle=0, cliponaxis=False,
                   marker_color="#38bdf8", customdata=[[format_brl(float(row["revenue"])), row["orders"]] for row in rows],
                   hovertemplate="%{y}<br>%{customdata[0]}<br>Pedidos: %{customdata[1]}<extra></extra>")
    figure.update_layout(margin_r=120)
    figure.update_yaxes(autorange="reversed", automargin=True)
    figure.update_xaxes(tickprefix="R$ ", automargin=True)
    return figure


def build_status_breakdown_figure(series: list[dict[str, object]], category: str | None = None) -> go.Figure:
    figure = _style(go.Figure(), "Situação dos pedidos")
    if not series:
        figure.add_annotation(text="Nenhum pedido para este recorte", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
        return figure
    labels = {"concluido": "Concluídos", "pendente": "Pendentes", "cancelado": "Cancelados"}
    colors = {"concluido": "#10b981", "pendente": "#f59e0b", "cancelado": "#ef4444"}
    rows = sorted(series, key=lambda row: (-int(row["orders"]), str(row["status"])))
    counts = [format_int_ptbr(int(row["orders"])) for row in rows]
    shares = [f'{float(row["share_pct"]):.1f}'.replace(".", ",") + "%" for row in rows]
    figure.add_bar(y=[labels[row["status"]] for row in rows], x=[row["orders"] for row in rows],
                   orientation="h", marker_color=[colors[row["status"]] for row in rows],
                   text=[f"{count} ({share})" for count, share in zip(counts, shares)],
                   textposition="outside", textangle=0, cliponaxis=False,
                   customdata=list(zip(counts, shares)),
                   hovertemplate="%{y}<br>Pedidos: %{customdata[0]}<br>Participação: %{customdata[1]}<extra></extra>")
    figure.update_layout(margin_r=140, showlegend=False)
    figure.update_yaxes(autorange="reversed", automargin=True)
    figure.update_xaxes(title_text="Quantidade de pedidos", automargin=True, rangemode="tozero")
    return figure
