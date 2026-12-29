SELECT
  order_id, line, sku, quantity,
  CAST(round(quantity * unit_price * (100 - discount_percent) / 100, 2) AS DECIMAL(12, 2)) AS amount
FROM store_order_lines
