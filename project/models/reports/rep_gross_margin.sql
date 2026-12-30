-- pqflow: tags=without_billing
-- By month and category of today. A line counts when it is sent. Money paid back and goods that came back count when that happens.
WITH refunds AS (
  SELECT order_id, CAST(paid_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day
  FROM stg_store_payments
  WHERE kind <> 'sales'
), events AS (
  SELECT shipped_on AS day, sku, amount AS revenue, cost, coalesce(freight, 0) AS freight FROM fct_shipped_lines
  UNION ALL
  SELECT r.day, l.sku, -l.amount, 0, 0 FROM fct_shipped_lines l JOIN refunds r ON r.order_id = l.order_id
  UNION ALL
  SELECT returned_on, sku, 0, -returned_cost, 0 FROM fct_shipped_lines WHERE returned_on IS NOT NULL
), summed AS (
  SELECT
    CAST(date_trunc('month', e.day) AS DATE) AS month,
    p.category,
    CAST(sum(e.revenue) AS DECIMAL(14, 2)) AS revenue,
    CAST(sum(e.cost) AS DECIMAL(14, 2)) AS cost,
    CAST(sum(e.freight) AS DECIMAL(14, 2)) AS freight
  FROM events e
  JOIN dim_product p ON p.sku = e.sku AND p.is_current
  GROUP BY 1, 2
), billed AS (
  SELECT DISTINCT substr(bill, 4) AS month FROM stg_freight_charges
)
SELECT
  s.month, s.category, s.revenue, s.cost, s.freight,
  s.revenue - s.cost - s.freight AS margin,
  b.month IS NOT NULL AS has_freight
FROM summed s
LEFT JOIN billed b ON b.month = to_char(s.month, '%Y-%m')
