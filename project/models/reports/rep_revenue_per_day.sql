WITH amounts AS (
  SELECT order_id, sum(amount) AS amount FROM stg_store_order_lines GROUP BY order_id
)
SELECT
  CAST(o.ordered_at AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
  CASE WHEN o.customer_id IS NULL THEN 'guest' ELSE coalesce(c.segment, 'unknown') END AS segment,
  count(*) AS orders,
  CAST(sum(a.amount) AS DECIMAL(14, 2)) AS revenue
FROM stg_store_orders o
JOIN amounts a ON a.order_id = o.order_id
LEFT JOIN dim_customer c ON c.customer_id = o.customer_id AND c.is_current AND NOT c.is_deleted
WHERE o.status <> 'cancelled'
GROUP BY 1, 2
