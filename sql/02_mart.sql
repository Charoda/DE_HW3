-- Витрина продаж. Одна строка — магазин, товар и календарный день.
-- Таблица, а не view: дашборд читает уже посчитанные агрегаты,
-- полный пересчёт на учебной выборке короткий.

CREATE SCHEMA IF NOT EXISTS dm;

CREATE TABLE dm.sales_daily (
    sale_date     DATE NOT NULL,
    store_id      INTEGER NOT NULL REFERENCES ods.store (id),
    store_name    TEXT NOT NULL,
    product_id    INTEGER NOT NULL REFERENCES ods.product (id),
    product_name  TEXT NOT NULL,
    purchases     INTEGER NOT NULL CHECK (purchases > 0),
    qty           INTEGER NOT NULL CHECK (qty > 0),
    revenue       NUMERIC(14, 2) NOT NULL CHECK (revenue >= 0),
    built_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (sale_date, store_id, product_id)
);

CREATE INDEX idx_sales_daily_date ON dm.sales_daily (sale_date);
CREATE INDEX idx_sales_daily_store ON dm.sales_daily (store_name);

-- Какие дни уже пересчитаны. Нужна инкременту: повтор того же входа
-- не должен второй раз прибавлять выручку.
CREATE TABLE dm.build_log (
    id            SERIAL PRIMARY KEY,
    mode          TEXT NOT NULL,
    sale_dates    TEXT,
    rows_before   INTEGER NOT NULL,
    rows_after    INTEGER NOT NULL,
    revenue_after NUMERIC(14, 2) NOT NULL,
    built_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
