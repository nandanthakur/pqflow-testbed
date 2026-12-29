-- Each version begins when the one before ends, so that an order finds exactly one.
SELECT customer_id, valid_from, valid_to
FROM (
  SELECT *, lead(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) AS next_from FROM dim_customer
) versions
WHERE valid_to IS DISTINCT FROM next_from OR valid_to <= valid_from
UNION ALL
SELECT customer_id, NULL, NULL FROM dim_customer GROUP BY customer_id HAVING count(*) FILTER (WHERE is_current) <> 1
