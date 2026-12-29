-- pqflow: materialized=incremental
-- pqflow: updated_at=payment_id
-- A payment never changes, and its number only grows. The store writes the time in Berlin without a zone.
SELECT
  id AS payment_id,
  order_id,
  kind,
  amount,
  CAST(paid_at AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP) AS paid_at
FROM store_payments
