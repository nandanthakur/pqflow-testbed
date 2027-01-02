SELECT
  day,
  coalesce(sum(euros) FILTER (WHERE kind = 'sales'), 0) AS sales,
  coalesce(sum(euros) FILTER (WHERE kind = 'cancelled'), 0) AS cancelled,
  coalesce(sum(euros) FILTER (WHERE kind = 'returned'), 0) AS returned,
  coalesce(sum(euros) FILTER (WHERE kind = 'memberships'), 0) AS memberships,
  coalesce(sum(euros) FILTER (WHERE kind = 'membership refunds'), 0) AS membership_refunds,
  sum(euros) AS net,
  coalesce(sum(euros) FILTER (WHERE kind IN ('cancelled', 'returned', 'membership refunds')), 0) AS refunds
FROM fct_payments
GROUP BY day
