#!/usr/bin/env python3
"""Gera o arquivo bruto de vendas, incluindo anomalias intencionais."""

import argparse
import calendar
import csv
import random
from datetime import date
from pathlib import Path

DEFAULT_SEED = 42
DEFAULT_OUTPUT = Path("data/raw/sales.csv")
COLUMNS = ("order_id", "order_date", "customer_id", "category", "city", "quantity", "unit_price", "status")
PRICES = {
    "Eletrônicos": (100, 5000),
    "Moda": (30, 600),
    "Casa & Decoração": (25, 1500),
    "Esportes": (40, 2000),
    "Livros": (15, 250),
}
CITIES = ("São Paulo", "Rio de Janeiro", "Belo Horizonte", "Brasília", "Salvador", "Fortaleza", "Recife", "Curitiba", "Porto Alegre", "Manaus")
STATUS_VARIANTS = (
    ("Concluído", "concluido", " CONCLUÍDO "),
    ("Cancelado", "cancelado", "CANCELADO"),
    ("Pendente", "pendente"),
)


def generate(output: Path, seed: int = DEFAULT_SEED) -> None:
    # isola o sorteio para reproduzir a saída pela seed
    rng = random.Random(seed)
    customers = [f"CLI-{i:03d}" for i in range(1, 321)]
    rng.shuffle(customers)
    rows = []
    # distribui pedidos pelos meses e introduz variações nos campos brutos
    for index in range(1500):
        month = index % 12 + 1
        day = rng.randint(1, calendar.monthrange(2025, month)[1])
        order_date = date(2025, month, day).strftime(rng.choice(("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d")))
        if rng.random() < 0.1:
            order_date = f" {order_date} "
        category = rng.choice(tuple(PRICES))
        low, high = PRICES[category]
        price = f"{rng.randint(low * 100, high * 100) / 100:.2f}"
        if rng.random() < 0.5:
            price = price.replace(".", ",")
        raw_category = f" {category} " if rng.random() < 0.1 else category
        status_group = rng.choices(STATUS_VARIANTS, weights=(78, 14, 8), k=1)[0]
        rows.append((f"PED-{index + 1:04d}", order_date, customers[index % len(customers)], raw_category,
                     rng.choice(CITIES), rng.randint(1, 5), price, rng.choice(status_group)))
    # repete pedidos existentes e usa o escritor csv para escapar vírgulas
    rows.extend(rng.sample(rows, 50))
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    generate(args.output, args.seed)


if __name__ == "__main__":
    main()
