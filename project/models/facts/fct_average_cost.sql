-- The moving average: each row needs the stock and the value that the one before left. What goes out takes its share of the value.
WITH RECURSIVE numbered AS (
  SELECT
    m.movement_id, m.ean, m.quantity,
    CAST(round(m.quantity * l.unit_cost, 2) AS DECIMAL(14, 2)) AS cost_in,
    row_number() OVER (PARTITION BY m.ean ORDER BY m.movement_id) AS number
  FROM stg_stock_movements m
  LEFT JOIN fct_stock_layers l ON l.movement_id = m.movement_id
), steps AS (
  SELECT movement_id, ean, number, CAST(quantity AS BIGINT) AS stock, cost_in AS cost, cost_in AS value
  FROM numbered
  WHERE number = 1
  UNION ALL
  SELECT
    movement_id, ean, number, stock,
    cost,
    CAST(value + cost AS DECIMAL(14, 2)) AS value
  FROM (
    SELECT
      n.movement_id, n.ean, n.number,
      s.stock + n.quantity AS stock,
      s.value,
      CASE WHEN n.quantity > 0 THEN n.cost_in ELSE CAST(round(s.value * n.quantity / s.stock, 2) AS DECIMAL(14, 2)) END AS cost
    FROM steps s
    JOIN numbered n ON n.ean = s.ean AND n.number = s.number + 1
  ) moved
)
SELECT movement_id, ean, stock, cost, value FROM steps
