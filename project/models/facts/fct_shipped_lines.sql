-- Each line of an order that left the warehouse, with what it brought and what it cost. The warehouse knows items, not lines: when an
-- order has an item twice, its first movement is the first line.
WITH lines AS (
  SELECT
    l.order_id, l.line, l.sku, l.quantity, l.amount, v.ean,
    row_number() OVER (PARTITION BY l.order_id, v.ean ORDER BY l.line) AS number
  FROM stg_store_order_lines l
  JOIN stg_product_variants v ON v.sku = l.sku
), moved AS (
  SELECT *, row_number() OVER (PARTITION BY order_id, ean, kind ORDER BY movement_id) AS number
  FROM fct_stock_movements
  WHERE order_id IS NOT NULL
), freight AS (
  SELECT s.order_id, sum(c.euros) AS euros
  FROM stg_freight_charges c
  JOIN stg_shipments s ON s.tracking = c.tracking
  GROUP BY s.order_id
), shipped AS (
  SELECT
    l.order_id, l.line, l.sku, l.quantity, o.day AS shipped_on, b.day AS returned_on, l.amount,
    -o.cost AS cost, b.cost AS returned_cost, f.euros AS freight,
    sum(l.amount) OVER (PARTITION BY l.order_id ORDER BY l.line) AS until,
    sum(l.amount) OVER (PARTITION BY l.order_id) AS total
  FROM lines l
  JOIN moved o ON o.order_id = l.order_id AND o.ean = l.ean AND o.number = l.number AND o.kind = 'ship'
  LEFT JOIN moved b ON b.order_id = l.order_id AND b.ean = l.ean AND b.number = l.number AND b.kind = 'return'
  LEFT JOIN freight f ON f.order_id = l.order_id
)
SELECT
  order_id, line, sku, quantity, shipped_on, returned_on, amount,
  CAST(cost AS DECIMAL(14, 2)) AS cost,
  returned_cost,
  -- By the amounts of the lines. Rounding the sum so far, and not each share, keeps every cent.
  CAST(round(freight * until / total, 2) - round(freight * (until - amount) / total, 2) AS DECIMAL(12, 2)) AS freight
FROM shipped
