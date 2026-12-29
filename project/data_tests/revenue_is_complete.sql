-- The report has the money of every order that wasn't cancelled.
SELECT *
FROM (SELECT sum(revenue) AS total FROM rep_revenue_per_day) r
CROSS JOIN (
  SELECT sum(l.amount) AS total
  FROM stg_store_order_lines l
  JOIN stg_store_orders o ON o.order_id = l.order_id
  WHERE o.status <> 'cancelled'
) l
WHERE r.total IS DISTINCT FROM l.total
