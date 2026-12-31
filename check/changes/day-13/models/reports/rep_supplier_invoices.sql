-- What was ordered, what came and what the supplier wants. Small differences are let go: looking into them costs more.
-- "50 times" is 2% without a point: pqflow reads 0.02 as a DOUBLE, which is not exact (E16).
WITH received AS (
  SELECT purchase_order, sum(quantity) AS quantity FROM stg_receipts GROUP BY purchase_order
), invoices AS (
  SELECT invoice, purchase_order, quantity, total, currency, status FROM stg_supplier_invoices
  UNION ALL
  -- Finance doesn't say yet which of these it has paid: none is due before August.
  SELECT invoice, purchase_order, quantity, total, currency, 'open' AS status FROM stg_electronic_invoices
), compared AS (
  SELECT
    i.invoice, p.supplier, i.status, i.currency, i.total,
    p.quantity AS ordered,
    CAST(coalesce(r.quantity, 0) AS BIGINT) AS received,
    i.quantity AS invoiced,
    CAST(round(greatest(i.quantity - coalesce(r.quantity, 0), 0) * p.unit_cost, 2) AS DECIMAL(14, 2)) AS missing,
    CAST(i.total - round(i.quantity * p.unit_cost, 2) AS DECIMAL(14, 2)) AS overcharged
  FROM invoices i
  JOIN stg_purchase_orders p ON p.purchase_order = i.purchase_order
  LEFT JOIN received r ON r.purchase_order = i.purchase_order
), judged AS (
  SELECT *, missing > 50 AS is_short, 50 * overcharged > total - overcharged AND overcharged > 5 AS is_dear FROM compared
)
SELECT
  invoice, supplier, status, currency, total, ordered, received, invoiced, missing, overcharged,
  CASE
    WHEN is_short AND is_dear THEN 'both'
    WHEN is_short THEN 'pieces missing'
    WHEN is_dear THEN 'price too high'
    ELSE 'fine'
  END AS result
FROM judged
