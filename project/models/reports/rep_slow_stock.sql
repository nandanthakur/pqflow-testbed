-- pqflow: tags=without_billing
-- How long the stock of each item lasts when it sells as in the last 90 days, and how much the item matters: those that bring 80% of
-- the revenue are A, the next 15% are B.
WITH last_day AS (
  SELECT max(day) AS today FROM fct_daily_stock
), stock AS (
  SELECT ean, quantity, value FROM fct_daily_stock WHERE day = (SELECT today FROM last_day)
), sold AS (
  SELECT
    v.ean,
    max(l.shipped_on) AS last_sold,
    coalesce(sum(l.quantity) FILTER (WHERE l.shipped_on > d.today - 90), 0) AS pieces,
    coalesce(sum(l.amount) FILTER (WHERE l.shipped_on > d.today - 90), 0) AS revenue
  FROM fct_shipped_lines l
  JOIN stg_product_variants v ON v.sku = l.sku
  CROSS JOIN last_day d
  GROUP BY v.ean
), ranked AS (
  SELECT
    s.ean, s.quantity, s.value, o.last_sold,
    coalesce(o.pieces, 0) AS pieces,
    coalesce(o.revenue, 0) AS revenue,
    sum(coalesce(o.revenue, 0)) OVER (ORDER BY coalesce(o.revenue, 0) DESC, s.ean ROWS UNBOUNDED PRECEDING) AS until,
    sum(coalesce(o.revenue, 0)) OVER () AS total
  FROM stock s
  LEFT JOIN sold o ON o.ean = s.ean
)
SELECT
  ean, quantity, value, last_sold,
  pieces AS sold,
  CAST(revenue AS DECIMAL(14, 2)) AS revenue,
  CASE WHEN (until - revenue) * 100 < total * 80 THEN 'A' WHEN (until - revenue) * 100 < total * 95 THEN 'B' ELSE 'C' END AS class,
  CASE WHEN pieces > 0 THEN quantity * 90 / pieces END AS lasts_days,
  CASE
    WHEN quantity = 0 THEN 'nothing there'
    WHEN pieces = 0 THEN 'does not sell'
    WHEN quantity * 90 / pieces > 120 THEN 'slow'
    WHEN quantity * 90 / pieces < 14 THEN 'order soon'
    ELSE 'fine'
  END AS result
FROM ranked
