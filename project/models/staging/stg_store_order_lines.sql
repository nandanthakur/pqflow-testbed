-- What the customer pays for a line: less its own discount, and less its share of the voucher for the whole order. Rounding the
-- sum so far, and not each share, uses up the voucher to the cent.
WITH lines AS (
  SELECT
    order_id, line, sku, quantity,
    CAST(round(quantity * unit_price * (100 - discount_percent) / 100, 2) AS DECIMAL(12, 2)) AS cost
  FROM store_order_lines
), summed AS (
  SELECT
    l.*, o.voucher,
    sum(l.cost) OVER (PARTITION BY l.order_id ORDER BY l.line) AS until,
    sum(l.cost) OVER (PARTITION BY l.order_id) AS total
  FROM lines l
  JOIN store_orders o ON o.id = l.order_id
), shared AS (
  SELECT
    *,
    CAST(round(voucher * until / total, 2) - round(voucher * (until - cost) / total, 2) AS DECIMAL(12, 2)) AS share
  FROM summed
)
SELECT order_id, line, sku, quantity, CAST(cost - share AS DECIMAL(12, 2)) AS amount, share AS voucher FROM shared
