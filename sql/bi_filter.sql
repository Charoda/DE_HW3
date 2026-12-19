-- Сверка с дашбордом. Фильтр тот же: магазин и период.
-- Подставьте свои даты и магазин, если на скриншоте другие.

\pset pager off

SELECT
    COALESCE(SUM(revenue), 0) AS revenue,
    COALESCE(SUM(purchases), 0) AS purchases,
    COALESCE(SUM(qty), 0) AS qty,
    CASE
        WHEN COALESCE(SUM(purchases), 0) = 0 THEN NULL
        ELSE ROUND(SUM(revenue) / SUM(purchases), 2)
    END AS avg_check
FROM dm.sales_daily
WHERE sale_date BETWEEN DATE '2026-01-01' AND DATE '2026-01-07'
  AND store_name = 'Store A';

SELECT sale_date, SUM(revenue) AS revenue, SUM(purchases) AS purchases
FROM dm.sales_daily
WHERE sale_date BETWEEN DATE '2026-01-01' AND DATE '2026-01-07'
  AND store_name = 'Store A'
GROUP BY sale_date
ORDER BY sale_date;

SELECT product_name,
       SUM(purchases) AS purchases,
       SUM(qty) AS qty,
       SUM(revenue) AS revenue
FROM dm.sales_daily
WHERE sale_date BETWEEN DATE '2026-01-01' AND DATE '2026-01-07'
  AND store_name = 'Store A'
GROUP BY product_name
ORDER BY revenue DESC, product_name;
