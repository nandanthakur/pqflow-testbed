-- From what members paid per month at the end of the last month to what they pay at the end of this one, and why.
SELECT
  month,
  count(*) FILTER (WHERE opening > 0) AS members_opening,
  count(*) FILTER (WHERE opening = 0) AS members_new,
  count(*) FILTER (WHERE closing = 0) AS members_lost,
  count(*) FILTER (WHERE closing > 0) AS members_closing,
  sum(opening) AS opening,
  sum(rates) AS rates,
  sum(new) AS new,
  sum(expansion) AS expansion,
  sum(contraction) AS contraction,
  sum(churn) AS churn,
  sum(closing) AS closing
FROM fct_membership_months
GROUP BY month
