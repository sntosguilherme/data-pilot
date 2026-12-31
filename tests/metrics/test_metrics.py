from pathlib import Path

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data_prep import load_clean_sales
from src import metrics


@pytest.fixture
def sales():
    return pd.DataFrame({
        "order_date": pd.to_datetime(["2025-03-01", "2025-01-01", "2025-02-01", "2025-02-02", "2025-01-03"]),
        "customer_id": ["C1", "C1", "C2", "C3", "C4"],
        "category": ["Eletrônicos", "Eletrônicos", "Moda", "Moda", "Moda"],
        "status": ["concluido", "concluido", "concluido", "cancelado", "pendente"],
        "revenue": [100.0, 50.0, 30.0, 90.0, 40.0],
    })


def test_categories_and_filter(sales):
    original = sales.copy(deep=True)
    assert metrics.list_categories(sales) == ["Eletrônicos", "Moda"]
    assert metrics.resolve_category(sales, "  eletronicos ") == "Eletrônicos"
    assert metrics.resolve_category(sales, "  ") is None
    assert metrics.resolve_category(sales, None) is None
    assert metrics.resolve_category(sales, "outra") is None
    assert len(metrics.filter_by_category(sales, "  ELETRONICOS ")) == 2
    assert metrics.filter_by_category(sales, "outra").empty
    assert_frame_equal(metrics.filter_by_category(sales, "  "), sales)
    assert_frame_equal(sales, original)


def test_colliding_and_empty_category_labels(sales):
    extra = sales.iloc[[0, 1, 2]].copy()
    extra["category"] = ["eletronicos", " Eletrônicos ", " "]
    combined = pd.concat([sales, extra], ignore_index=True)
    assert metrics.list_categories(combined) == [" Eletrônicos ", "Eletrônicos", "Moda", "eletronicos"]
    assert metrics.resolve_category(combined, "ELETRÔNICOS") == " Eletrônicos "
    assert len(metrics.filter_by_category(combined, "eletronicos")) == 4


def test_exact_metrics_and_recurring_customers(sales):
    assert metrics.total_revenue(sales) == 180.0
    assert metrics.total_orders(sales) == 3
    assert metrics.average_ticket(sales) == 60.0
    assert metrics.unique_customers(sales) == 2
    assert metrics.average_revenue_per_customer(sales) == 90.0
    assert metrics.cancellation_rate(sales) == 20.0
    assert metrics.total_revenue(sales, "eletronicos") == 150.0
    assert metrics.total_orders(sales, "eletronicos") == 2
    assert metrics.average_ticket(sales, "eletronicos") == 75.0
    assert metrics.unique_customers(sales, "eletronicos") == 1
    assert metrics.average_revenue_per_customer(sales, "eletronicos") == 150.0
    assert metrics.cancellation_rate(sales, "moda") == 33.33
    assert metrics.monthly_revenue(sales) == [
        {"month": "2025-01", "revenue": 50.0},
        {"month": "2025-02", "revenue": 30.0},
        {"month": "2025-03", "revenue": 100.0},
    ]
    text_dates = sales.copy()
    text_dates["order_date"] = text_dates["order_date"].dt.strftime("%Y-%m-%d")
    assert metrics.monthly_revenue(text_dates) == metrics.monthly_revenue(sales)


@pytest.mark.parametrize("category", [None, "inexistente"])
def test_empty_dataframe_and_unmatched_filter(sales, category):
    empty = sales.iloc[0:0] if category is None else sales
    assert metrics.total_revenue(empty, category) == 0.0
    assert metrics.total_orders(empty, category) == 0
    assert metrics.average_ticket(empty, category) == 0.0
    assert metrics.unique_customers(empty, category) == 0
    assert metrics.cancellation_rate(empty, category) == 0.0
    assert metrics.monthly_revenue(empty, category) == []
    assert metrics.average_revenue_per_customer(empty, category) == 0.0
    if category is None:
        assert metrics.list_categories(empty) == []
        assert metrics.resolve_category(empty, "moda") is None
        assert metrics.filter_by_category(empty).empty


def test_no_completed_and_cancellation_extremes(sales):
    cancelled = sales[sales.status == "cancelado"]
    assert metrics.cancellation_rate(cancelled) == 100.0
    assert metrics.total_revenue(cancelled) == 0.0
    assert metrics.total_orders(cancelled) == 0
    assert metrics.average_ticket(cancelled) == 0.0
    assert metrics.unique_customers(cancelled) == 0
    assert metrics.average_revenue_per_customer(cancelled) == 0.0
    assert metrics.monthly_revenue(cancelled) == []
    assert metrics.cancellation_rate(sales[sales.status == "concluido"]) == 0.0


@pytest.mark.parametrize("function", [metrics.list_categories, metrics.resolve_category, metrics.filter_by_category,
    metrics.total_revenue, metrics.total_orders, metrics.average_ticket, metrics.unique_customers,
    metrics.cancellation_rate, metrics.monthly_revenue, metrics.average_revenue_per_customer])
def test_missing_columns_are_rejected(sales, function):
    args = (None,) if function is metrics.resolve_category else ()
    with pytest.raises(ValueError, match="order_date.*revenue"):
        function(sales.drop(columns=["order_date", "revenue"]), *args)
    with pytest.raises(ValueError, match="customer_id"):
        function(sales.iloc[0:0].drop(columns="customer_id"), *args)


def test_real_data_mathematical_consistency():
    df = load_clean_sales(Path(__file__).resolve().parents[2] / "data/processed/sales_clean.csv")
    completed = df[df.status == "concluido"]
    total = round(float(completed.revenue.sum()), 2)
    assert metrics.total_revenue(df) == total
    assert metrics.total_orders(df) == len(completed)
    assert metrics.unique_customers(df) == completed.customer_id.nunique()
    assert metrics.average_ticket(df) == round(total / len(completed), 2)
    assert metrics.average_revenue_per_customer(df) == round(total / completed.customer_id.nunique(), 2)
    assert metrics.cancellation_rate(df) == round((df.status == "cancelado").sum() / len(df) * 100, 2)
    assert round(sum(item["revenue"] for item in metrics.monthly_revenue(df)), 2) == total


def test_breakdowns_and_city_ranking(sales):
    df = sales.copy()
    df["city"] = ["Recife", "Natal", "Recife", "Natal", "Recife"]
    assert metrics.revenue_by_category(df) == [
        {"category": "Eletrônicos", "revenue": 150.0, "share_pct": 83.33},
        {"category": "Moda", "revenue": 30.0, "share_pct": 16.67},
    ]
    assert metrics.top_cities_by_revenue(df) == [
        {"city": "Recife", "revenue": 130.0, "orders": 2},
        {"city": "Natal", "revenue": 50.0, "orders": 1},
    ]
    assert metrics.top_cities_by_revenue(df, "eletronicos", 1) == [{"city": "Recife", "revenue": 100.0, "orders": 1}]
    assert metrics.order_status_breakdown(df, "moda") == [
        {"status": "concluido", "orders": 1, "share_pct": 33.33},
        {"status": "cancelado", "orders": 1, "share_pct": 33.33},
        {"status": "pendente", "orders": 1, "share_pct": 33.33},
    ]
    assert metrics.revenue_by_category(df.iloc[0:0]) == []
    assert metrics.top_cities_by_revenue(df, "inexistente") == []
    assert metrics.order_status_breakdown(df, "inexistente") == []
    with pytest.raises(ValueError):
        metrics.top_cities_by_revenue(df, limit=0)
