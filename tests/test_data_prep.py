import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src.data_prep import (
    CLEAN_COLUMNS, clean_sales, load_clean_sales, load_raw_sales,
    prepare_sales_file, save_clean_sales,
)


@pytest.fixture
def raw_sales():
    # reúne formatos mistos e uma duplicata para exercitar a limpeza
    return pd.DataFrame([
        [" B ", "01/02/2024", " C1 ", " Moda ", " Recife ", "2", "10,126", " CONCLUÍDO "],
        ["A", "2024/02/01", "C2", "Livros", "Natal", "1", "3.50", "Cancelado"],
        ["C", "2024-01-31", "C3", "Esportes", "Fortaleza", "3", "0", "PENDENTE"],
        ["B", "2024-01-01", "C4", "Moda", "Natal", "9", "99", "pendente"],
    ], columns=CLEAN_COLUMNS[:-1])


def test_clean_sales_contract(raw_sales):
    result = clean_sales(raw_sales)
    assert result.columns.tolist() == CLEAN_COLUMNS
    assert result.order_id.tolist() == ["C", "A", "B"]
    assert result.order_date.dt.strftime("%Y-%m-%d").tolist() == ["2024-01-31", "2024-02-01", "2024-02-01"]
    assert result.status.tolist() == ["pendente", "cancelado", "concluido"]
    assert result.unit_price.tolist() == [0.0, 3.5, 10.13]
    assert result.revenue.tolist() == [0.0, 3.5, 20.26]
    assert result.loc[2, "customer_id"] == "C1"
    assert str(result.quantity.dtype) == "int64"
    assert str(result.unit_price.dtype) == str(result.revenue.dtype) == "float64"
    assert str(result.order_date.dtype) == "datetime64[ns]"
    assert raw_sales.loc[0, "order_id"] == " B "


def test_roundtrip_and_raw_file(tmp_path, raw_sales):
    # verifica a leitura e a gravação com separadores e tipos do contrato
    raw_path = tmp_path / "raw.csv"
    raw_sales.to_csv(raw_path, index=False, encoding="utf-8")
    loaded = load_raw_sales(raw_path)
    assert loaded.loc[0, "unit_price"] == "10,126"
    expected = clean_sales(loaded)
    clean_path = tmp_path / "nested" / "clean.csv"
    save_clean_sales(expected, clean_path)
    text = clean_path.read_text(encoding="utf-8")
    assert "order_id;order_date;customer_id" in text
    assert "10,13" in text and "20,26" in text
    assert_frame_equal(load_clean_sales(clean_path), expected)
    assert_frame_equal(prepare_sales_file(raw_path, clean_path), expected)


# cobre valores inválidos em cada campo obrigatório
@pytest.mark.parametrize("column,value", [
    ("order_id", " "), ("customer_id", None), ("city", ""),
    ("category", " "), ("order_date", "31/02/2024"),
    ("order_date", "02-01-2024"), ("status", "desconhecido"),
    ("quantity", "0"), ("quantity", "-1"), ("quantity", "1.5"),
    ("quantity", "inf"), ("unit_price", "-0.01"),
    ("unit_price", "inf"), ("unit_price", "abc"),
])
def test_invalid_rows_are_discarded(raw_sales, column, value):
    row = raw_sales.iloc[[0]].copy()
    row.loc[row.index[0], column] = value
    assert clean_sales(row).empty


def test_invalid_duplicate_does_not_displace_first_valid(raw_sales):
    invalid = raw_sales.iloc[[0]].copy()
    invalid.loc[invalid.index[0], "quantity"] = "0"
    result = clean_sales(pd.concat([invalid, raw_sales], ignore_index=True))
    assert result.loc[result.order_id == "B", "quantity"].item() == 2


def test_missing_columns(raw_sales):
    with pytest.raises(ValueError, match="customer_id"):
        clean_sales(raw_sales.drop(columns="customer_id"))
