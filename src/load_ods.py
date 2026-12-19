"""Загрузить пакеты sample_data в ODS.

Правила очистки те же, что в ДЗ2: пустые имена, плохая цена и количество,
битая дата и повтор покупки внутри пакета уходят в stg.reject.
Повтор уже загруженного batch_id не добавляет покупки.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd
from psycopg2.extras import execute_values

from src.db import ROOT, connect

SAMPLE_DIR = ROOT / "sample_data"
SOURCE_COLUMNS = [
    "store_name",
    "address",
    "product_name",
    "price",
    "quantity",
    "amount",
    "purchased_at",
]
BATCH_RE = re.compile(r"^batch_(\d{4}-\d{2}-\d{2})$")


def _text(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = str(value).strip()
    return text or None


def _add_reason(reasons: pd.Series, mask: pd.Series, text: str) -> None:
    mask = mask.fillna(False)
    empty = mask & reasons.eq("")
    filled = mask & ~reasons.eq("")
    reasons.loc[empty] = text
    reasons.loc[filled] = reasons.loc[filled].astype(str) + "; " + text


def clean_frame(df_raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df_raw.copy()
    df.columns = df.columns.str.strip()
    missing = [column for column in SOURCE_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"В CSV нет колонок: {', '.join(missing)}")

    df = df.reset_index(drop=True)
    df["line_no"] = range(1, len(df) + 1)
    for column in ("store_name", "address", "product_name"):
        df[column] = df[column].astype("string").str.strip()
        df.loc[df[column].eq(""), column] = pd.NA

    shown = df[SOURCE_COLUMNS].copy()
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["purchased_at"] = pd.to_datetime(df["purchased_at"], errors="coerce")

    reasons = pd.Series([""] * len(df), index=df.index, dtype="object")
    _add_reason(reasons, df["store_name"].isna(), "пустое название магазина")
    _add_reason(reasons, df["product_name"].isna(), "пустое название товара")
    _add_reason(reasons, df["price"].isna(), "некорректная цена")
    _add_reason(reasons, df["price"].notna() & df["price"].lt(0), "отрицательная цена")
    _add_reason(reasons, df["quantity"].isna(), "некорректное количество")
    whole = df["quantity"].notna() & df["quantity"].mod(1).eq(0)
    _add_reason(
        reasons,
        df["quantity"].notna() & ~df["quantity"].mod(1).eq(0),
        "количество не целое",
    )
    _add_reason(reasons, whole & df["quantity"].le(0), "количество должно быть больше 0")
    _add_reason(reasons, df["purchased_at"].isna(), "некорректная дата")

    passed = reasons.eq("")
    if passed.any():
        duplicated = df.loc[passed].duplicated(
            ["store_name", "product_name", "purchased_at"],
            keep="first",
        )
        duplicate_mask = pd.Series(False, index=df.index)
        duplicate_mask.loc[passed] = duplicated.to_numpy()
        _add_reason(reasons, duplicate_mask, "повтор той же покупки")

    clean = df.loc[reasons.eq("")].copy()
    if not clean.empty:
        clean["quantity"] = clean["quantity"].astype(int)
        clean["price"] = clean["price"].round(2)
        clean["amount"] = (clean["price"] * clean["quantity"]).round(2)
        clean["address"] = clean["address"].astype(object).where(clean["address"].notna(), None)
    clean = clean[["line_no", *SOURCE_COLUMNS]].reset_index(drop=True)

    rejected = shown.loc[reasons.ne("")].copy()
    rejected.insert(0, "line_no", df.loc[rejected.index, "line_no"].to_numpy())
    rejected["reason"] = reasons.loc[reasons.ne("")].to_numpy()
    return clean, rejected.reset_index(drop=True)


def list_batches(until: str | None = None, since: str | None = None) -> list[Path]:
    files = sorted(SAMPLE_DIR.glob("batch_*.csv"))
    selected = []
    for path in files:
        match = BATCH_RE.match(path.stem)
        if not match:
            continue
        day = match.group(1)
        if since and day < since:
            continue
        if until and day > until:
            continue
        selected.append(path)
    if not selected:
        raise SystemExit("Нет подходящих batch_*.csv в sample_data/")
    return selected


def _insert_ods(cur, clean: pd.DataFrame, batch_id: str) -> None:
    if clean.empty:
        return
    stores = clean[["store_name", "address"]].drop_duplicates("store_name")
    execute_values(
        cur,
        """
        INSERT INTO ods.store (name, address)
        VALUES %s
        ON CONFLICT (name) DO NOTHING
        """,
        [(str(row.store_name), _text(row.address)) for row in stores.itertuples(index=False)],
    )
    cur.execute("SELECT id, name FROM ods.store")
    store_ids = {name: store_id for store_id, name in cur.fetchall()}

    products = clean[["store_name", "product_name", "price"]].drop_duplicates(
        ["store_name", "product_name"]
    )
    execute_values(
        cur,
        """
        INSERT INTO ods.product (store_id, name, price)
        VALUES %s
        ON CONFLICT (store_id, name) DO NOTHING
        """,
        [
            (store_ids[str(row.store_name)], str(row.product_name), float(row.price))
            for row in products.itertuples(index=False)
        ],
    )
    cur.execute("SELECT id, store_id, name FROM ods.product")
    product_ids = {
        (store_id, name): product_id for product_id, store_id, name in cur.fetchall()
    }

    purchase_rows = []
    for row in clean.itertuples(index=False):
        purchased_at = row.purchased_at
        if hasattr(purchased_at, "to_pydatetime"):
            purchased_at = purchased_at.to_pydatetime()
        purchase_rows.append(
            (
                product_ids[(store_ids[str(row.store_name)], str(row.product_name))],
                int(row.quantity),
                float(row.amount),
                purchased_at,
                batch_id,
            )
        )
    execute_values(
        cur,
        """
        INSERT INTO ods.purchase (product_id, quantity, amount, purchased_at, batch_id)
        VALUES %s
        ON CONFLICT (product_id, purchased_at) DO NOTHING
        """,
        purchase_rows,
    )


def load_batch(path: Path) -> dict:
    batch_id = path.stem
    raw = pd.read_csv(path, dtype=str)
    clean, rejected = clean_frame(raw)
    conn = connect()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM ods.purchase")
                before = int(cur.fetchone()[0])
                cur.execute(
                    """
                    INSERT INTO stg.batch (batch_id, source_file, row_count, rejected_count)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (batch_id) DO UPDATE
                    SET source_file = EXCLUDED.source_file,
                        loaded_at = NOW(),
                        row_count = EXCLUDED.row_count,
                        rejected_count = EXCLUDED.rejected_count
                    """,
                    (batch_id, path.name, int(len(raw)), int(len(rejected))),
                )
                cur.execute("DELETE FROM stg.reject WHERE batch_id = %s", (batch_id,))
                if not rejected.empty:
                    execute_values(
                        cur,
                        """
                        INSERT INTO stg.reject (
                            batch_id, line_no, store_name, address, product_name,
                            price, quantity, amount, purchased_at, reason
                        ) VALUES %s
                        """,
                        [
                            (
                                batch_id,
                                int(row.line_no),
                                _text(row.store_name),
                                _text(row.address),
                                _text(row.product_name),
                                _text(row.price),
                                _text(row.quantity),
                                _text(row.amount),
                                _text(row.purchased_at),
                                str(row.reason),
                            )
                            for row in rejected.itertuples(index=False)
                        ],
                    )
                _insert_ods(cur, clean, batch_id)
                cur.execute("SELECT COUNT(*) FROM ods.purchase")
                after = int(cur.fetchone()[0])
    finally:
        conn.close()
    return {
        "batch_id": batch_id,
        "raw_rows": int(len(raw)),
        "clean_rows": int(len(clean)),
        "rejected_rows": int(len(rejected)),
        "purchases_before": before,
        "purchases_after": after,
    }


def load_batches(until: str | None = None, since: str | None = None) -> list[dict]:
    results = []
    for path in list_batches(until=until, since=since):
        summary = load_batch(path)
        results.append(summary)
        print(
            f"{summary['batch_id']}: сырых {summary['raw_rows']}, "
            f"очищено {summary['clean_rows']}, карантин {summary['rejected_rows']}, "
            f"покупок {summary['purchases_after']} "
            f"(дельта {summary['purchases_after'] - summary['purchases_before']})"
        )
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Загрузить CSV-пакеты в ODS")
    parser.add_argument("--since", help="брать пакеты с этой даты, YYYY-MM-DD")
    parser.add_argument("--until", help="брать пакеты по эту дату, YYYY-MM-DD")
    args = parser.parse_args()
    load_batches(until=args.until, since=args.since)


if __name__ == "__main__":
    main()
