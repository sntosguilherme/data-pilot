"""Preparação e persistência dos dados de vendas."""

import argparse
from pathlib import Path
import unicodedata

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RAW_PATH = PROJECT_ROOT / "data/raw/sales.csv"
DEFAULT_CLEAN_PATH = PROJECT_ROOT / "data/processed/sales_clean.csv"

RAW_COLUMNS = [
    "order_id", "order_date", "customer_id", "category", "city",
    "quantity", "unit_price", "status",
]
CLEAN_COLUMNS = RAW_COLUMNS + ["revenue"]


def load_raw_sales(path):
    """Carrega o CSV bruto preservando seus valores como strings."""
    # preserva como texto os formatos e as sujeiras do arquivo bruto
    return pd.read_csv(path, sep=",", dtype=str, encoding="utf-8")


def _normalize_status(value):
    if not isinstance(value, str):
        return value
    return "".join(
        char for char in unicodedata.normalize("NFKD", value.strip().lower())
        if not unicodedata.combining(char)
    )


def clean_sales(df):
    """Valida, normaliza e ordena os registros de vendas."""
    missing = [column for column in RAW_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Colunas obrigatórias ausentes: {', '.join(missing)}")

    # remove espaços externos e trata campos vazios como ausentes
    clean = df.loc[:, RAW_COLUMNS].copy()
    for column in RAW_COLUMNS:
        clean[column] = clean[column].map(
            lambda value: value.strip() if isinstance(value, str) else value
        )
    clean = clean.mask(clean.eq(""))

    # interpreta cada formato de data explicitamente antes de normalizar o status
    dates = pd.Series(pd.NaT, index=clean.index, dtype="datetime64[ns]")
    date_text = clean["order_date"].astype("string")
    for pattern, date_format in (
        (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
        (r"\d{2}/\d{2}/\d{4}", "%d/%m/%Y"),
        (r"\d{4}/\d{2}/\d{2}", "%Y/%m/%d"),
    ):
        mask = date_text.str.fullmatch(pattern, na=False)
        dates.loc[mask] = pd.to_datetime(date_text.loc[mask], format=date_format, errors="coerce")
    clean["order_date"] = dates
    clean["status"] = clean["status"].map(_normalize_status)

    # converte os números e descarta linhas incompletas ou inválidas
    quantity = pd.to_numeric(clean["quantity"], errors="coerce")
    price = pd.to_numeric(clean["unit_price"].astype("string").str.replace(",", ".", regex=False), errors="coerce")
    valid = (
        clean.notna().all(axis=1)
        & clean["status"].isin({"concluido", "cancelado", "pendente"})
        & quantity.notna() & np.isfinite(quantity) & (quantity > 0)
        & (quantity % 1 == 0) & (quantity < 2**63)
        & price.notna() & np.isfinite(price) & (price >= 0)
    )
    clean = clean.loc[valid].copy()
    clean["quantity"] = quantity.loc[valid].astype("int64")
    clean["unit_price"] = price.loc[valid].astype("float64").round(2)
    # mantém o primeiro pedido válido e calcula o faturamento antes de ordenar
    clean = clean.drop_duplicates(subset="order_id", keep="first")
    clean["revenue"] = (clean["quantity"] * clean["unit_price"]).round(2).astype("float64")
    return clean.loc[:, CLEAN_COLUMNS].sort_values(["order_date", "order_id"]).reset_index(drop=True)


def save_clean_sales(df, path):
    """Salva o CSV limpo com separador ponto e vírgula e decimal vírgula."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # grava os valores no formato compartilhado pelo contrato
    df.to_csv(path, sep=";", decimal=",", index=False, date_format="%Y-%m-%d", encoding="utf-8")


def load_clean_sales(path):
    """Carrega o CSV limpo com os tipos numéricos do contrato."""
    return pd.read_csv(
        path, sep=";", decimal=",", parse_dates=["order_date"], encoding="utf-8",
        dtype={"quantity": "int64", "unit_price": "float64", "revenue": "float64"},
    )


def prepare_sales_file(raw_path, clean_path):
    """Lê, limpa e salva um arquivo de vendas."""
    clean = clean_sales(load_raw_sales(raw_path))
    save_clean_sales(clean, clean_path)
    return clean


def main():
    parser = argparse.ArgumentParser(description="Prepara os dados de vendas.")
    parser.add_argument("--input", default=DEFAULT_RAW_PATH, help="CSV bruto")
    parser.add_argument("--output", default=DEFAULT_CLEAN_PATH, help="CSV limpo")
    args = parser.parse_args()
    prepare_sales_file(args.input, args.output)


if __name__ == "__main__":
    main()
