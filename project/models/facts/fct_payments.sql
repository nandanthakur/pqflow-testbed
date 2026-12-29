-- What customers paid and got back, in the store and in billing, in euros. Finance takes what billing has at 20:00, so what
-- was made later is booked on the next day, at the rate of that day.
WITH billing AS (
  SELECT invoice_id AS payment_id, 'memberships' AS kind, amount, currency, created_at FROM stg_membership_invoices
  UNION ALL
  SELECT r.refund_id, 'membership refunds', -r.amount, i.currency, r.created_at
  FROM stg_refunds r
  JOIN stg_membership_invoices i ON i.invoice_id = r.invoice_id
), local AS (
  SELECT payment_id, kind, amount, currency, created_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS at FROM billing
), days AS (
  SELECT
    payment_id, kind, amount, currency,
    CAST(at AS DATE) AS day,
    CAST(at + INTERVAL '4 hours' AS DATE) AS booked_on
  FROM local
)
SELECT
  'store' AS system,
  CAST(payment_id AS VARCHAR) AS payment_id,
  kind,
  CAST(paid_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
  amount,
  'EUR' AS currency,
  amount AS euros,
  CAST(paid_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS booked_on,
  amount AS booked_euros
FROM stg_store_payments
UNION ALL
SELECT
  'billing', d.payment_id, d.kind, d.day, d.amount, d.currency,
  CAST(round(d.amount / r.per_euro, 2) AS DECIMAL(12, 2)),
  d.booked_on,
  CAST(round(d.amount / b.per_euro, 2) AS DECIMAL(12, 2))
FROM days d
LEFT JOIN fx_daily r ON r.day = d.day AND r.currency = d.currency
LEFT JOIN fx_daily b ON b.day = d.booked_on AND b.currency = d.currency
