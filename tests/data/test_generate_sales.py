import csv
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/generate_sales.py"
CSV = ROOT / "data/raw/sales.csv"
COLUMNS = ["order_id", "order_date", "customer_id", "category", "city", "quantity", "unit_price", "status"]
CATEGORIES = {"Eletrônicos", "Moda", "Casa & Decoração", "Esportes", "Livros"}
STATUSES = {"Concluído", "concluido", " CONCLUÍDO ", "Cancelado", "cancelado", "CANCELADO", "Pendente", "pendente"}


def run_generator(output, seed=42):
    subprocess.run([sys.executable, str(SCRIPT), "--seed", str(seed), "--output", str(output)], check=True, cwd=ROOT)


def read_sales(path):
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == COLUMNS
        rows = list(reader)
    assert all(None not in row and all(value is not None for value in row.values()) for row in rows)
    return rows


def test_deterministic_cli(tmp_path):
    # compara seeds iguais e diferentes com o arquivo bruto versionado
    first, second, other = (tmp_path / name for name in ("first.csv", "second.csv", "other.csv"))
    run_generator(first)
    run_generator(second)
    run_generator(other, 43)
    assert first.read_bytes() == second.read_bytes()
    assert first.read_bytes() != other.read_bytes()
    assert first.read_bytes() == CSV.read_bytes()


def test_generated_data_contract():
    rows = read_sales(CSV)
    assert len(rows) == 1550
    # confere o perfil dos pedidos e as anomalias de campos
    counts = Counter(row["order_id"].strip() for row in rows)
    assert len(counts) == 1500
    assert sum(count - 1 for count in counts.values()) == 50
    assert {row["customer_id"] for row in rows} == {f"CLI-{i:03d}" for i in range(1, 321)}
    assert {row["category"].strip() for row in rows} == CATEGORIES
    assert len({row["city"] for row in rows}) == 10
    assert {row["status"] for row in rows} == STATUSES
    assert all(int(row["quantity"]) >= 1 for row in rows)
    assert all(re.fullmatch(r"\d+[.,]\d{2}", row["unit_price"]) for row in rows)
    assert all(float(row["unit_price"].replace(",", ".")) > 0 for row in rows)
    assert {"." if "." in row["unit_price"] else "," for row in rows} == {".", ","}
    assert any(row["category"] != row["category"].strip() for row in rows)
    assert any(row["order_date"] != row["order_date"].strip() for row in rows)
    # valida os três formatos de data e a cobertura dos meses
    formats = {r"\d{4}-\d{2}-\d{2}": "%Y-%m-%d", r"\d{2}/\d{2}/\d{4}": "%d/%m/%Y", r"\d{4}/\d{2}/\d{2}": "%Y/%m/%d"}
    seen, months = set(), set()
    for row in rows:
        value = row["order_date"].strip()
        matching = [(pattern, fmt) for pattern, fmt in formats.items() if re.fullmatch(pattern, value)]
        assert len(matching) == 1
        pattern, fmt = matching[0]
        parsed = datetime.strptime(value, fmt)
        assert parsed.year == 2025
        seen.add(pattern)
        months.add(parsed.month)
    assert seen == set(formats)
    assert months == set(range(1, 13))
