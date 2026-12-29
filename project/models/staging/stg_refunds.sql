-- pqflow: materialized=incremental
-- pqflow: updated_at=created
SELECT
  id AS refund_id,
  invoice AS invoice_id,
  CAST(CAST(amount AS DECIMAL(14, 2)) / 100 AS DECIMAL(12, 2)) AS amount,
  reason,
  to_timestamp_seconds(created) AS created_at,
  created
FROM billing_refunds
