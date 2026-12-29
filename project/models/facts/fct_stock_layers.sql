-- What came in, and what each piece of it cost in euros. The warehouse doesn't say to which order a box belongs, but it notes the
-- box and the movement together, so the first movement of an item is its first box. What a customer sent back has the cost of the
-- newest box before it.
WITH boxes AS (
  SELECT
    r.ean,
    row_number() OVER (PARTITION BY r.ean ORDER BY r.receipt_id) AS number,
    CAST(round(p.unit_cost / f.per_euro, 4) AS DECIMAL(12, 4)) AS unit_cost
  FROM stg_receipts r
  JOIN stg_purchase_orders p ON p.purchase_order = r.purchase_order
  LEFT JOIN fx_daily f
    ON f.day = CAST(r.received_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AND f.currency = p.currency
), movements AS (
  SELECT
    movement_id, ean, kind, quantity,
    sum(CASE WHEN kind = 'receive' THEN 1 ELSE 0 END) OVER (PARTITION BY ean ORDER BY movement_id) AS number
  FROM stg_stock_movements
  WHERE kind <> 'ship'
), priced AS (
  SELECT m.movement_id, m.ean, m.kind, m.quantity, b.unit_cost
  FROM movements m
  LEFT JOIN boxes b ON b.ean = m.ean AND b.number = m.number
)
SELECT
  movement_id, ean, kind, quantity, unit_cost,
  -- How many pieces of the item came before these, and what all of them cost.
  CAST(sum(quantity) OVER before - quantity AS BIGINT) AS pieces_before,
  CAST(sum(quantity * unit_cost) OVER before - quantity * unit_cost AS DECIMAL(18, 4)) AS cost_before
FROM priced
WINDOW before AS (PARTITION BY ean ORDER BY movement_id)
