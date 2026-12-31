"""Métricas puras sobre os dados limpos de vendas."""

import unicodedata

import pandas as pd


REQUIRED_COLUMNS = ("order_date", "customer_id", "category", "status", "revenue")


def _validate(df: pd.DataFrame) -> None:
    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Colunas obrigatórias ausentes: {', '.join(missing)}")


def _normalize(value: str) -> str:
    return "".join(
        character for character in unicodedata.normalize("NFKD", value.strip().lower())
        if not unicodedata.combining(character)
    )


def list_categories(df: pd.DataFrame) -> list[str]:
    """Retorna os rótulos de categorias não vazios em ordem alfabética."""
    _validate(df)
    return sorted({value for value in df["category"] if isinstance(value, str) and value.strip()})


def resolve_category(df: pd.DataFrame, category: str | None) -> str | None:
    """Resolve uma categoria informada para o primeiro rótulo correspondente."""
    categories = list_categories(df)
    if category is None or not category.strip():
        return None
    normalized = _normalize(category)
    return next((value for value in categories if _normalize(value) == normalized), None)


def filter_by_category(df: pd.DataFrame, category: str | None = None) -> pd.DataFrame:
    """Seleciona uma categoria ignorando espaços externos, caixa e acentos."""
    _validate(df)
    if category is None or not category.strip():
        return df.copy()
    normalized = _normalize(category)
    mask = df["category"].map(lambda value: isinstance(value, str) and _normalize(value) == normalized)
    return df.loc[mask].copy()


def _completed(df: pd.DataFrame, category: str | None) -> pd.DataFrame:
    selected = filter_by_category(df, category)
    return selected.loc[selected["status"] == "concluido"]


def total_revenue(df: pd.DataFrame, category: str | None = None) -> float:
    return round(float(_completed(df, category)["revenue"].sum()), 2)


def total_orders(df: pd.DataFrame, category: str | None = None) -> int:
    return len(_completed(df, category))


def average_ticket(df: pd.DataFrame, category: str | None = None) -> float:
    orders = total_orders(df, category)
    return round(total_revenue(df, category) / orders, 2) if orders else 0.0


def unique_customers(df: pd.DataFrame, category: str | None = None) -> int:
    return int(_completed(df, category)["customer_id"].nunique())


def cancellation_rate(df: pd.DataFrame, category: str | None = None) -> float:
    selected = filter_by_category(df, category)
    return round(float((selected["status"] == "cancelado").sum()) / len(selected) * 100, 2) if len(selected) else 0.0


def monthly_revenue(df: pd.DataFrame, category: str | None = None) -> list[dict[str, object]]:
    completed = _completed(df, category)
    if completed.empty:
        return []
    # agrupa os meses presentes após interpretar datas como texto ou datetime
    months = pd.to_datetime(completed["order_date"], format="mixed").dt.strftime("%Y-%m")
    totals = completed.groupby(months, sort=True)["revenue"].sum()
    return [{"month": month, "revenue": round(float(revenue), 2)} for month, revenue in totals.items()]


def average_revenue_per_customer(df: pd.DataFrame, category: str | None = None) -> float:
    customers = unique_customers(df, category)
    return round(total_revenue(df, category) / customers, 2) if customers else 0.0
