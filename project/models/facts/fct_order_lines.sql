-- Each line with the place where its customer lived when they ordered. A guest has none.
WITH orders AS (
  SELECT
    order_id,
    customer_id,
    CAST(ordered_at AT TIME ZONE 'UTC' AS TIMESTAMP) AS ordered_at,
    CAST(ordered_at AT TIME ZONE 'Europe/Berlin' AS DATE) AS day
  FROM stg_store_orders
)
SELECT l.order_id, l.line, o.day, o.customer_id, c.country, c.postcode, l.sku, l.quantity, l.amount, l.voucher
FROM stg_store_order_lines l
JOIN orders o ON o.order_id = l.order_id
LEFT JOIN dim_customer c
  ON c.customer_id = o.customer_id AND o.ordered_at >= c.valid_from AND (o.ordered_at < c.valid_to OR c.valid_to IS NULL)
