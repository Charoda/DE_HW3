"""Построить dm.sales_daily из ods.purchase.

Полный режим чистит витрину и считает все дни заново.
Инкремент пересчитывает только дни, где в ODS появились новые покупки
после прошлой сборки. Повтор без новых покупок строки не добавляет.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from src.db import ROOT, connect

FULL_SQL = (ROOT / "sql" / "03_build_mart.sql").read_text(encoding="utf-8")


def _mart_totals(cur) -> tuple[int, float]:
    cur.execute(
        "SELECT COUNT(*), COALESCE(SUM(revenue), 0) FROM dm.sales_daily"
    )
    rows, revenue = cur.fetchone()
    return int(rows), float(revenue)


def _last_built_at(cur):
    cur.execute("SELECT MAX(built_at) FROM dm.build_log")
    value = cur.fetchone()[0]
    return value


def build_full() -> dict:
    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                before, _ = _mart_totals(cur)
                cur.execute(FULL_SQL)
                after, revenue = _mart_totals(cur)
                cur.execute(
                    """
                    INSERT INTO dm.build_log (mode, sale_dates, rows_before, rows_after, revenue_after)
                    VALUES ('full', 'all', %s, %s, %s)
                    """,
                    (before, after, revenue),
                )
    finally:
        conn.close()
    return {"mode": "full", "rows_before": before, "rows_after": after, "revenue": revenue}


def build_incremental() -> dict:
    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                before, _ = _mart_totals(cur)
                last_built = _last_built_at(cur)
                if last_built is None:
                    # Витрины ещё не было — инкремент совпадает с полным пересчётом.
                    cur.execute(FULL_SQL)
                    dates = ["all"]
                else:
                    cur.execute(
                        """
                        SELECT DISTINCT purchased_at::date
                        FROM ods.purchase
                        WHERE created_at > %s
                        ORDER BY 1
                        """,
                        (last_built,),
                    )
                    dates = [row[0].isoformat() for row in cur.fetchall()]
                    if dates:
                        cur.execute(
                            "DELETE FROM dm.sales_daily WHERE sale_date = ANY(%s::date[])",
                            (dates,),
                        )
                        cur.execute(
                            """
                            INSERT INTO dm.sales_daily (
                                sale_date, store_id, store_name, product_id, product_name,
                                purchases, qty, revenue, built_at
                            )
                            SELECT
                                p.purchased_at::date,
                                s.id,
                                s.name,
                                pr.id,
                                pr.name,
                                COUNT(*)::integer,
                                SUM(p.quantity)::integer,
                                SUM(p.amount),
                                NOW()
                            FROM ods.purchase p
                            JOIN ods.product pr ON pr.id = p.product_id
                            JOIN ods.store s ON s.id = pr.store_id
                            WHERE p.purchased_at::date = ANY(%s::date[])
                            GROUP BY p.purchased_at::date, s.id, s.name, pr.id, pr.name
                            """,
                            (dates,),
                        )
                after, revenue = _mart_totals(cur)
                cur.execute(
                    """
                    INSERT INTO dm.build_log (mode, sale_dates, rows_before, rows_after, revenue_after)
                    VALUES ('incremental', %s, %s, %s, %s)
                    """,
                    (",".join(dates) if dates else "", before, after, revenue),
                )
    finally:
        conn.close()
    return {
        "mode": "incremental",
        "dates": dates,
        "rows_before": before,
        "rows_after": after,
        "revenue": revenue,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Построить витрину dm.sales_daily")
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="пересчитать только дни с новыми покупками",
    )
    args = parser.parse_args()
    result = build_incremental() if args.incremental else build_full()
    extra = ""
    if result["mode"] == "incremental":
        extra = f", дни: {', '.join(result['dates']) if result['dates'] else 'нет новых'}"
    print(
        f"витрина {result['mode']}: строк {result['rows_after']} "
        f"(было {result['rows_before']}), выручка {result['revenue']:.2f}{extra}"
    )


if __name__ == "__main__":
    main()
