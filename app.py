"""Дашборд по витрине dm.sales_daily.

Читает только витрину, не ODS. Фильтры: период и магазин.
Средний чек считается как сумма выручки / сумма покупок, не среднее средних.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd
import streamlit as st

from src.db import check_postgres, connect

st.set_page_config(page_title="Продажи магазинов", layout="wide")
st.markdown(
    """
    <style>
        .block-container {padding-top: 1.2rem; max-width: 1180px;}
        div[data-testid="stMetricValue"] {font-variant-numeric: tabular-nums;}
    </style>
    """,
    unsafe_allow_html=True,
)


def _parse_date(value: str | None, fallback: date) -> date:
    if not value:
        return fallback
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return fallback


@st.cache_data(ttl=30)
def load_mart() -> pd.DataFrame:
    conn = connect()
    try:
        frame = pd.read_sql(
            """
            SELECT sale_date, store_id, store_name, product_id, product_name,
                   purchases, qty, revenue
            FROM dm.sales_daily
            ORDER BY sale_date, store_name, product_name
            """,
            conn,
        )
    finally:
        conn.close()
    if not frame.empty:
        frame["sale_date"] = pd.to_datetime(frame["sale_date"]).dt.date
        frame["revenue"] = frame["revenue"].astype(float)
    return frame


def kpi(frame: pd.DataFrame) -> dict[str, float]:
    revenue = float(frame["revenue"].sum()) if not frame.empty else 0.0
    purchases = int(frame["purchases"].sum()) if not frame.empty else 0
    qty = int(frame["qty"].sum()) if not frame.empty else 0
    avg_check = round(revenue / purchases, 2) if purchases else 0.0
    return {
        "revenue": revenue,
        "purchases": purchases,
        "qty": qty,
        "avg_check": avg_check,
    }


st.title("Продажи магазинов")
st.caption(
    "Источник — витрина `dm.sales_daily`. Одна строка: магазин, товар и день. "
    "Выручка в рублях, покупки в штуках чеков."
)

pg_ok, pg_text = check_postgres()
if not pg_ok:
    st.error(pg_text)
    st.stop()

try:
    mart = load_mart()
except Exception as exc:
    st.error(f"Не удалось прочитать витрину: {exc}")
    st.stop()

if mart.empty:
    st.warning("Витрина пустая. Сначала выполните make load && make mart.")
    st.stop()

min_day = min(mart["sale_date"])
max_day = max(mart["sale_date"])
stores = ["все"] + sorted(mart["store_name"].unique())

params = st.query_params
default_store = params.get("store", "все")
if default_store not in stores:
    default_store = "все"
default_from = _parse_date(params.get("date_from"), min_day)
default_to = _parse_date(params.get("date_to"), max_day)

with st.sidebar:
    st.header("Фильтр")
    st.write(pg_text)
    store = st.selectbox("Магазин", stores, index=stores.index(default_store))
    date_from = st.date_input("С даты", value=default_from, min_value=min_day, max_value=max_day)
    date_to = st.date_input("По дату", value=default_to, min_value=min_day, max_value=max_day)
    st.caption("Фильтр меняет KPI, график по дням, сравнение магазинов и таблицу товаров.")

if date_from > date_to:
    st.error("Дата начала позже даты конца.")
    st.stop()

filtered = mart[(mart["sale_date"] >= date_from) & (mart["sale_date"] <= date_to)]
if store != "все":
    filtered = filtered[filtered["store_name"] == store]

totals = kpi(filtered)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Выручка, руб", f"{totals['revenue']:.2f}")
c2.metric("Покупки, шт", f"{totals['purchases']}")
c3.metric("Количество, шт", f"{totals['qty']}")
c4.metric("Средний чек, руб", f"{totals['avg_check']:.2f}")
st.caption(
    "Средний чек = выручка / число покупок на выбранном фильтре. "
    "Это не среднее дневных средних."
)

left, right = st.columns(2)
with left:
    st.subheader("Выручка по дням, руб")
    if filtered.empty:
        st.caption("Нет строк на этом фильтре.")
    else:
        daily = (
            filtered.groupby("sale_date", as_index=False)["revenue"]
            .sum()
            .sort_values("sale_date")
        )
        daily["sale_date"] = pd.to_datetime(daily["sale_date"])
        st.line_chart(daily.set_index("sale_date")["revenue"])

with right:
    st.subheader("Выручка по магазинам, руб")
    if filtered.empty:
        st.caption("Нет строк на этом фильтре.")
    else:
        by_store = (
            filtered.groupby("store_name", as_index=False)["revenue"]
            .sum()
            .sort_values("revenue", ascending=False)
        )
        st.bar_chart(by_store.set_index("store_name")["revenue"])

st.subheader("Товары на выбранном фильтре")
if filtered.empty:
    st.caption("Нет строк на этом фильтре.")
else:
    by_product = (
        filtered.groupby("product_name", as_index=False)
        .agg(purchases=("purchases", "sum"), qty=("qty", "sum"), revenue=("revenue", "sum"))
        .sort_values(["revenue", "product_name"], ascending=[False, True])
    )
    by_product["avg_price"] = (by_product["revenue"] / by_product["qty"]).round(2)
    by_product = by_product.rename(
        columns={
            "product_name": "товар",
            "purchases": "покупки, шт",
            "qty": "количество, шт",
            "revenue": "выручка, руб",
            "avg_price": "цена за шт, руб",
        }
    )
    st.dataframe(by_product, hide_index=True, use_container_width=True)
    st.caption("Цена за штуку = выручка товара / количество. Считается после суммирования, не как среднее цен строк.")

st.caption(
    f"Строк витрины на фильтре: {len(filtered)}. "
    f"Период {date_from.isoformat()} — {date_to.isoformat()}, магазин: {store}."
)
