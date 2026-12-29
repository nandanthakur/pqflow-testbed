-- What the ledger has on an account of the budget is in the report, also in a month without a budget.
WITH reported AS (
  SELECT account, sum(actual) AS euros FROM rep_budget GROUP BY account
), booked AS (
  SELECT account, sum(CASE WHEN root = '4' THEN -euros ELSE euros END) AS euros
  FROM fct_ledger
  WHERE date_part('year', counts_on) = 2026
  GROUP BY account
)
SELECT r.account, r.euros AS reported, b.euros AS booked
FROM reported r
JOIN booked b ON b.account = r.account
WHERE r.euros <> b.euros
