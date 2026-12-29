-- Each euro that customers paid and kept paid is with a campaign or with `none`.
SELECT r.revenue, o.worth
FROM (SELECT sum(revenue) AS revenue FROM rep_marketing_return) r
CROSS JOIN (SELECT sum(paid - refunded) AS worth FROM fct_orders) o
WHERE r.revenue IS DISTINCT FROM o.worth
