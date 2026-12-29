-- Every movement with its cost in euros, below zero for what went out. First in, first out: number the pieces of an item as they
-- came in, and as they went out. What the first n pieces cost is known for every n, so a movement costs the difference between two of
-- these. Rounded that way, nothing is left over when the shelf is empty.
WITH ends AS (
  SELECT
    movement_id, ean, kind, quantity, order_id, moved_at,
    abs(sum(quantity) OVER (PARTITION BY ean, kind = 'ship' ORDER BY movement_id)) AS piece
  FROM stg_stock_movements
), summed AS (
  SELECT
    e.*,
    CAST(round(l.cost_before + (e.piece - l.pieces_before) * l.unit_cost, 2) AS DECIMAL(14, 2)) AS cost_until
  FROM ends e
  ASOF JOIN fct_stock_layers l MATCH_CONDITION (e.piece > l.pieces_before) ON e.ean = l.ean
), fifo AS (
  SELECT *, cost_until - coalesce(lag(cost_until) OVER (PARTITION BY ean, kind = 'ship' ORDER BY movement_id), 0) AS cost FROM summed
)
SELECT
  f.movement_id,
  f.ean,
  f.kind,
  f.quantity,
  f.order_id,
  CAST(f.moved_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
  CAST(CASE WHEN f.kind = 'ship' THEN -f.cost ELSE f.cost END AS DECIMAL(14, 2)) AS cost,
  a.cost AS average_cost
FROM fifo f
JOIN fct_average_cost a ON a.movement_id = f.movement_id
