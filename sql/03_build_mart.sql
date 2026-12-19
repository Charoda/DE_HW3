-- Полный пересчёт витрины из ods.purchase.
-- Повтор на том же ODS даёт те же строки: таблица сначала очищается.

TRUNCATE dm.sales_daily;

INSERT INTO dm.sales_daily (
    sale_date, store_id, store_name, product_id, product_name,
    purchases, qty, revenue, built_at
)
SELECT
    p.purchased_at::date AS sale_date,
    s.id AS store_id,
    s.name AS store_name,
    pr.id AS product_id,
    pr.name AS product_name,
    COUNT(*)::integer AS purchases,
    SUM(p.quantity)::integer AS qty,
    SUM(p.amount) AS revenue,
    NOW()
FROM ods.purchase p
JOIN ods.product pr ON pr.id = p.product_id
JOIN ods.store s ON s.id = pr.store_id
GROUP BY p.purchased_at::date, s.id, s.name, pr.id, pr.name;
