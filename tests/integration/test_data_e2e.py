import csv
import re
from pathlib import Path

import pandas as pd
from pandas.testing import assert_frame_equal, assert_series_equal

from src.data_prep import clean_sales, load_clean_sales, load_raw_sales


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data/raw/sales.csv"
CLEAN = ROOT / "data/processed/sales_clean.csv"


def test_real_data_pipeline():
    # compara o arquivo persistido com a limpeza direta dos dados reais
    raw = load_raw_sales(RAW)
    expected = clean_sales(raw)
    actual = load_clean_sales(CLEAN)

    # verifica deduplicação, integridade, faturamento e ordenação
    assert len(raw) == 1550
    assert len(actual) == 1500
    assert_frame_equal(actual, expected)
    assert actual["order_id"].is_unique
    assert not actual.isna().any().any()
    assert set(actual["status"]) == {"concluido", "cancelado", "pendente"}
    assert_series_equal(
        actual["revenue"],
        (actual["quantity"] * actual["unit_price"]).round(2).rename("revenue"),
    )
    assert_frame_equal(
        actual, actual.sort_values(["order_date", "order_id"]).reset_index(drop=True)
    )


def test_clean_csv_text_format():
    # inspeciona o texto para confirmar separadores e decimais do csv
    with CLEAN.open(encoding="utf-8", newline="") as file:
        header = file.readline().rstrip("\r\n")
        assert header == "order_id;order_date;customer_id;category;city;quantity;unit_price;status;revenue"
        rows = list(csv.DictReader(file, fieldnames=header.split(";"), delimiter=";"))
    assert len(rows) == 1500
    assert all(None not in row and None not in row.values() for row in rows)
    for column in ("unit_price", "revenue"):
        assert all(re.fullmatch(r"\d+,\d{1,2}", row[column]) for row in rows)
