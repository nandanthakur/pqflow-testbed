-- pqflow: materialized=incremental
-- pqflow: updated_at=created
SELECT
  id AS invoice_id,
  membership AS membership_id,
  CAST(CAST(amount AS DECIMAL(14, 2)) / 100 AS DECIMAL(12, 2)) AS amount,
  upper(currency) AS currency,
  period_start,
  period_end,
  to_timestamp_seconds(created) AS created_at,
  created
FROM billing_invoices
