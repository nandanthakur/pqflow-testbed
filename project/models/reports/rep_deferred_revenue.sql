-- What members paid, what of it was earned, and what the company still owes them in membership.
-- The names in the second part look useless, but pqflow stops without them: case E17.
WITH amounts AS (
  SELECT day, kind, euros, 0 AS earned FROM fct_payments WHERE system = 'billing'
  UNION ALL
  SELECT day, 'earned' AS kind, 0 AS euros, euros AS earned FROM fct_earned_revenue WHERE day <= (SELECT max(day) FROM fct_payments)
), days AS (
  SELECT
    day,
    CAST(coalesce(sum(euros) FILTER (WHERE kind = 'memberships'), 0) AS DECIMAL(14, 2)) AS billed,
    CAST(coalesce(sum(euros) FILTER (WHERE kind = 'membership refunds'), 0) AS DECIMAL(14, 2)) AS refunded,
    CAST(sum(earned) AS DECIMAL(14, 2)) AS earned
  FROM amounts
  GROUP BY day
)
SELECT
  day, billed, refunded, earned,
  CAST(sum(billed + refunded - earned) OVER (ORDER BY day) AS DECIMAL(14, 2)) AS deferred
FROM days
