from pathlib import Path

import pytest
from pandas.testing import assert_frame_equal

from src import metrics
from src.dashboard import (ALL_CATEGORIES_LABEL, build_monthly_revenue_figure,
                           compute_dashboard_kpis, ensure_clean_dataset, format_brl,
                           format_int_ptbr, format_percent_ptbr)
from src.data_prep import load_clean_sales


ROOT = Path(__file__).resolve().parents[2]


def test_formats():
    assert format_brl(3479881.54) == "R$ 3.479.881,54"
    assert format_brl(10874.63) == "R$ 10.874,63"
    assert format_brl(-1234.5) == "R$ -1.234,50"
    assert format_int_ptbr(1167) == "1.167"
    assert format_percent_ptbr(14.4) == "14,40%"


def test_kpis_and_filter():
    df = load_clean_sales(ROOT / "data/processed/sales_clean.csv")
    # compara os indicadores gerais e o recorte com as métricas reais
    result = compute_dashboard_kpis(df)
    assert len(result) == 6
    assert result["total_revenue"]["formatted"] == "R$ 3.479.881,54"
    assert result["average_revenue_per_customer"]["formatted"] == "R$ 10.874,63"
    assert result["total_orders"]["raw"] == 1167
    assert result == compute_dashboard_kpis(df, ALL_CATEGORIES_LABEL)
    assert result == compute_dashboard_kpis(df, " ")
    filtered = compute_dashboard_kpis(df, "eletronicos")
    assert filtered["total_revenue"]["raw"] == metrics.total_revenue(df, "Eletrônicos")
    assert filtered["total_orders"]["raw"] == metrics.total_orders(df, "Eletrônicos")
    assert all(set(value) == {"label", "raw", "formatted", "help"} for value in result.values())


def test_dataset_fallback(tmp_path):
    raw = tmp_path / "raw.csv"
    clean = tmp_path / "nested/clean.csv"
    with pytest.raises(FileNotFoundError, match="Dados de vendas não encontrados"):
        ensure_clean_dataset(raw, clean)
    # gera os dados limpos e confirma que a leitura posterior dispensa o bruto
    raw.write_bytes((ROOT / "data/raw/sales.csv").read_bytes())
    result = ensure_clean_dataset(raw, clean)
    assert clean.exists()
    assert_frame_equal(result, load_clean_sales(ROOT / "data/processed/sales_clean.csv"))
    raw.unlink()
    assert_frame_equal(ensure_clean_dataset(raw, clean), result)


def test_figures():
    figure = build_monthly_revenue_figure([{"month": "2025-01", "revenue": 1234.56}], "Moda")
    assert list(figure.data[0].x) == ["Jan/25"]
    assert list(figure.data[0].y) == [1234.56]
    assert figure.data[0].customdata[0][0] == "R$ 1.234,56"
    assert "Moda" in figure.layout.title.text
    assert figure.layout.separators == ",."
    # confere a mensagem amigável para uma série vazia
    empty = build_monthly_revenue_figure([])
    assert len(empty.data) == 0
    assert "Nenhuma receita" in empty.layout.annotations[0].text
    assert ALL_CATEGORIES_LABEL in empty.layout.title.text


def test_dataset_default_paths_work_outside_project(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    result = ensure_clean_dataset()
    assert_frame_equal(result, load_clean_sales(ROOT / "data/processed/sales_clean.csv"))


def test_new_figures_and_variation():
    from src.dashboard import build_category_revenue_figure, build_top_cities_figure, build_status_breakdown_figure

    monthly = build_monthly_revenue_figure([
        {"month": "2025-01", "revenue": 100.0}, {"month": "2025-02", "revenue": 150.0},
    ])
    assert list(monthly.data[0].x) == ["Jan/25", "Fev/25"]
    assert list(monthly.data[0].marker.color) == ["#38bdf8", "#10b981"]
    assert monthly.data[0].customdata[1][1] == "+50,00%"
    assert monthly.layout.shapes[0].line.dash == "dash"
    categories = build_category_revenue_figure([{"category": "Moda", "revenue": 100.0, "share_pct": 100.0}], "Moda")
    assert categories.data[0].marker.color[0] == "#10b981"
    assert categories.data[0].textposition == "outside"
    assert categories.data[0].textangle == 0 and categories.data[0].cliponaxis is False
    assert categories.layout.margin.r >= 70
    cities = build_top_cities_figure([{"city": "Recife", "revenue": 100.0, "orders": 2}])
    assert cities.data[0].customdata[0][1] == 2
    assert cities.data[0].text[0] == "R$ 100,00"
    assert cities.data[0].textposition == "outside"
    assert cities.data[0].textangle == 0 and cities.data[0].cliponaxis is False
    assert cities.layout.margin.r >= 90
    status = build_status_breakdown_figure([
        {"status": "pendente", "orders": 250, "share_pct": 16.7},
        {"status": "cancelado", "orders": 83, "share_pct": 5.5},
        {"status": "concluido", "orders": 1167, "share_pct": 77.8},
    ])
    bar = status.data[0]
    assert bar.type == "bar" and bar.orientation == "h"
    assert list(bar.y) == ["Concluídos", "Pendentes", "Cancelados"]
    assert list(bar.x) == [1167, 250, 83]
    assert list(bar.marker.color) == ["#10b981", "#f59e0b", "#ef4444"]
    assert bar.text[0] == "1.167 (77,8%)"
    assert list(bar.customdata[0]) == ["1.167", "77,8%"]
    assert bar.textposition == "outside" and bar.textangle == 0 and bar.cliponaxis is False
    assert status.layout.margin.r >= 120 and status.layout.showlegend is False
    assert status.layout.yaxis.autorange == "reversed"
    assert status.layout.xaxis.title.text == "Quantidade de pedidos"
    assert "Nenhum pedido" in build_status_breakdown_figure([]).layout.annotations[0].text
    for figure in (monthly, categories, cities, status):
        assert figure.layout.paper_bgcolor == "rgba(0,0,0,0)"
