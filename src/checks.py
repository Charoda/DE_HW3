"""Проверки витрины: ключ, обязательные поля и сверка с ODS."""

from __future__ import annotations

import sys

from src.db import connect


class CheckError(RuntimeError):
    pass


def run_checks() -> dict:
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dm.sales_daily")
            mart_rows = int(cur.fetchone()[0])
            if mart_rows == 0:
                raise CheckError("Витрина пустая: сначала make mart")

            cur.execute(
                """
                SELECT sale_date, store_id, product_id, COUNT(*)
                FROM dm.sales_daily
                GROUP BY sale_date, store_id, product_id
                HAVING COUNT(*) > 1
                """
            )
            duplicates = cur.fetchall()

            cur.execute(
                """
                SELECT COUNT(*)
                FROM dm.sales_daily
                WHERE sale_date IS NULL
                   OR store_id IS NULL
                   OR store_name IS NULL
                   OR product_id IS NULL
                   OR product_name IS NULL
                   OR purchases IS NULL
                   OR qty IS NULL
                   OR revenue IS NULL
                """
            )
            null_rows = int(cur.fetchone()[0])

            cur.execute(
                """
                SELECT COUNT(*) AS purchases,
                       COALESCE(SUM(quantity), 0) AS qty,
                       COALESCE(SUM(amount), 0) AS revenue
                FROM ods.purchase
                """
            )
            ods_purchases, ods_qty, ods_revenue = cur.fetchone()

            cur.execute(
                """
                SELECT COALESCE(SUM(purchases), 0),
                       COALESCE(SUM(qty), 0),
                       COALESCE(SUM(revenue), 0)
                FROM dm.sales_daily
                """
            )
            mart_purchases, mart_qty, mart_revenue = cur.fetchone()

            # Независимый пересчёт зерна: магазин + товар + день.
            cur.execute(
                """
                SELECT COUNT(*) FROM (
                    SELECT s.id, pr.id, p.purchased_at::date
                    FROM ods.purchase p
                    JOIN ods.product pr ON pr.id = p.product_id
                    JOIN ods.store s ON s.id = pr.store_id
                    GROUP BY s.id, pr.id, p.purchased_at::date
                ) t
                """
            )
            expected_rows = int(cur.fetchone()[0])
    finally:
        conn.close()

    problems = []
    if duplicates:
        problems.append(f"дублей ключа витрины: {len(duplicates)}")
    if null_rows:
        problems.append(f"строк с NULL: {null_rows}")
    if int(mart_purchases) != int(ods_purchases):
        problems.append(
            f"покупки витрины {mart_purchases} != ODS {ods_purchases}"
        )
    if int(mart_qty) != int(ods_qty):
        problems.append(f"количество витрины {mart_qty} != ODS {ods_qty}")
    if float(mart_revenue) != float(ods_revenue):
        problems.append(
            f"выручка витрины {mart_revenue} != ODS {ods_revenue}"
        )
    if mart_rows != expected_rows:
        problems.append(
            f"строк витрины {mart_rows} != групп ODS {expected_rows}"
        )
    if problems:
        raise CheckError("; ".join(problems))

    result = {
        "mart_rows": mart_rows,
        "duplicate_keys": 0,
        "null_rows": 0,
        "purchases": int(mart_purchases),
        "qty": int(mart_qty),
        "revenue": float(mart_revenue),
    }
    print(
        "проверки пройдены: "
        f"строк {result['mart_rows']}, дублей 0, NULL 0, "
        f"покупки {result['purchases']}, qty {result['qty']}, "
        f"выручка {result['revenue']:.2f}"
    )
    return result


def main() -> None:
    try:
        run_checks()
    except CheckError as exc:
        print(f"проверка не пройдена: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
