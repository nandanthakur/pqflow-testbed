-- For a membership as a whole: an upgrade has an invoice of its own, and a refund names only the one of the period.
WITH paid AS (SELECT membership_id, sum(amount) AS amount FROM stg_membership_invoices GROUP BY membership_id),
refunded AS (
  SELECT invoice.membership_id, sum(refund.amount) AS amount
  FROM stg_refunds AS refund
  JOIN stg_membership_invoices AS invoice ON invoice.invoice_id = refund.invoice_id
  GROUP BY invoice.membership_id
)
SELECT refunded.membership_id, refunded.amount AS refunded, paid.amount AS paid
FROM refunded
JOIN paid ON paid.membership_id = refunded.membership_id
WHERE refunded.amount > paid.amount
