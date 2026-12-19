"""Собрать учебные пакеты sample_data/batch_YYYY-MM-DD.csv.

Первые два файла совпадают с ДЗ2. Дальше — ещё 12 дней, три магазина
и шесть товаров, чтобы на дашборде была динамика, а не пять строк.
Генератор детерминированный: повтор даёт те же CSV.
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sample_data"

STORES = {
    "Store A": "Main St 1",
    "Store B": "Side St 2",
    "Store C": "Park Ave 3",
}
PRODUCTS = {
    "Milk": 1.50,
    "Bread": 2.00,
    "Eggs": 3.20,
    "Butter": 4.50,
    "Cheese": 6.00,
    "Juice": 2.80,
}

# Как в ДЗ2: эти строки должны остаться один в один.
HW2_BATCHES = {
    "batch_2026-01-01": [
        ["Store A", "Main St 1", "Milk", "1.50", "2", "3.00", "2026-01-01 10:00:00"],
        ["Store A", "Main St 1", "Bread", "2.00", "1", "2.00", "2026-01-01 11:00:00"],
    ],
    "batch_2026-01-02": [
        ["Store B", "Side St 2", "Milk", "1.50", "3", "4.50", "2026-01-02 09:00:00"],
        ["Store A", "Main St 1", "Milk", "1.50", "1", "1.50", "2026-01-02 12:00:00"],
        ["Store A", "Main St 1", "Bread", "2.00", "2", "4.00", "2026-01-01 18:00:00"],
        ["Store B", "Side St 2", "Bread", "-1", "0", "0", "not-a-date"],
    ],
}

HEADER = [
    "store_name",
    "address",
    "product_name",
    "price",
    "quantity",
    "amount",
    "purchased_at",
]


def write_batch(batch_id: str, rows: list[list[str]]) -> None:
    path = OUT / f"{batch_id}.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        writer.writerows(rows)
    print(f"{path.name}: {len(rows)} строк")


def extra_rows(day: date, rng: random.Random) -> list[list[str]]:
    rows: list[list[str]] = []
    used: set[tuple[str, str, str]] = set()
    # 9–14 покупок в день, без повтора ключа магазин+товар+время.
    target = 9 + (day.day % 6)
    attempts = 0
    while len(rows) < target and attempts < 200:
        attempts += 1
        store = rng.choice(list(STORES))
        product = rng.choice(list(PRODUCTS))
        hour = rng.randint(8, 20)
        minute = rng.choice([0, 10, 15, 20, 30, 40, 45, 50])
        purchased = datetime(day.year, day.month, day.day, hour, minute, 0)
        stamp = purchased.strftime("%Y-%m-%d %H:%M:%S")
        key = (store, product, stamp)
        if key in used:
            continue
        used.add(key)
        qty = rng.randint(1, 5)
        price = PRODUCTS[product]
        amount = round(price * qty, 2)
        rows.append(
            [
                store,
                STORES[store],
                product,
                f"{price:.2f}",
                str(qty),
                f"{amount:.2f}",
                stamp,
            ]
        )
    rows.sort(key=lambda row: (row[6], row[0], row[2]))
    # Одна битая строка на 5 января: витрина её брать не должна.
    if day == date(2026, 1, 5):
        rows.append(["Store C", "Park Ave 3", "Milk", "abc", "2", "3.00", "2026-01-05 19:00:00"])
    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20260103)
    for batch_id, rows in HW2_BATCHES.items():
        write_batch(batch_id, rows)
    day = date(2026, 1, 3)
    last = date(2026, 1, 14)
    while day <= last:
        batch_id = f"batch_{day.isoformat()}"
        write_batch(batch_id, extra_rows(day, rng))
        day += timedelta(days=1)


if __name__ == "__main__":
    main()
