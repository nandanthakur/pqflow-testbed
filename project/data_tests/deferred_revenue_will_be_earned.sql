-- What is deferred at the end of the last day is what the months to come have.
SELECT *
FROM (SELECT deferred FROM rep_deferred_revenue ORDER BY day DESC LIMIT 1) d
CROSS JOIN (SELECT sum(euros) AS to_come FROM rep_revenue_to_come) c
WHERE d.deferred IS DISTINCT FROM c.to_come
