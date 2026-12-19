\pset pager off

SELECT 'stg.batch' AS relation, COUNT(*) AS rows FROM stg.batch
UNION ALL SELECT 'stg.reject', COUNT(*) FROM stg.reject
UNION ALL SELECT 'ods.store', COUNT(*) FROM ods.store
UNION ALL SELECT 'ods.product', COUNT(*) FROM ods.product
UNION ALL SELECT 'ods.purchase', COUNT(*) FROM ods.purchase
UNION ALL SELECT 'dm.sales_daily', COUNT(*) FROM dm.sales_daily
ORDER BY 1;

SELECT batch_id, source_file, row_count, rejected_count
FROM stg.batch
ORDER BY batch_id;

SELECT COUNT(*) AS purchases,
       COUNT(DISTINCT (product_id, purchased_at)) AS unique_keys,
       COALESCE(SUM(quantity), 0) AS qty,
       COALESCE(SUM(amount), 0) AS revenue
FROM ods.purchase;

SELECT COUNT(*) AS mart_rows,
       COUNT(DISTINCT (sale_date, store_id, product_id)) AS unique_keys,
       COALESCE(SUM(purchases), 0) AS purchases,
       COALESCE(SUM(qty), 0) AS qty,
       COALESCE(SUM(revenue), 0) AS revenue
FROM dm.sales_daily;

SELECT sale_date, store_name, product_name, purchases, qty, revenue
FROM dm.sales_daily
ORDER BY sale_date, store_name, product_name
LIMIT 20;
