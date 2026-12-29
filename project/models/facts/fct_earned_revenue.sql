-- Memberships are paid at the start and earned day by day. Every invoice and every refund is spread over the days that it is for,
-- in euros at the rate of the day it was made. What is for days before that counts on that day, so no day that is over changes.
WITH documents AS (
  SELECT invoice_id AS document, membership_id, period_start AS first_day, period_end FROM stg_membership_invoices
  UNION ALL
  -- A refund doesn't say from when it counts. After a downgrade that is in the change made at the same second.
  SELECT
    r.refund_id,
    i.membership_id,
    CAST(coalesce(c.effective_at, r.created_at) AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE),
    i.period_end
  FROM stg_refunds r
  JOIN stg_membership_invoices i ON i.invoice_id = r.invoice_id
  LEFT JOIN stg_plan_changes c
    ON r.reason = 'downgrade' AND c.membership_id = i.membership_id AND c.created_at = r.created_at
), priced AS (
  SELECT d.*, p.day AS made_on, p.euros, d.period_end - d.first_day AS days
  FROM documents d
  JOIN fct_payments p ON p.payment_id = d.document AND p.system = 'billing'
), spread AS (
  SELECT
    document, membership_id, first_day, days, euros,
    CAST(unnest(generate_series(
      greatest(first_day, made_on), greatest(period_end - 1, made_on), INTERVAL '1 day'
    )) AS DATE) AS day
  FROM priced
), earned AS (
  SELECT
    *,
    round(euros * least(day - first_day + 1, days) / days, 2) AS until
  FROM spread
)
SELECT
  document, membership_id, first_day, day,
  CAST(until - coalesce(lag(until) OVER (PARTITION BY document ORDER BY day), 0) AS DECIMAL(12, 2)) AS euros
FROM earned
