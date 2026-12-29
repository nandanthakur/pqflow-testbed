-- When the deferred revenue will be earned, if nobody changes or leaves.
SELECT CAST(date_trunc('month', day) AS DATE) AS month, CAST(sum(euros) AS DECIMAL(14, 2)) AS euros
FROM fct_earned_revenue
WHERE day > (SELECT max(day) FROM fct_payments)
GROUP BY 1
