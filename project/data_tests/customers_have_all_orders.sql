-- What customers paid and kept paid is with a person. Guests have no person.
SELECT p.revenue, o.worth
FROM (SELECT sum(revenue) AS revenue FROM rep_customers) p
CROSS JOIN (SELECT sum(paid - refunded) AS worth FROM fct_orders WHERE customer_id IS NOT NULL) o
WHERE p.revenue IS DISTINCT FROM o.worth
