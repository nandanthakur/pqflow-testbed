-- pqflow: sort_by=["order_id"]
-- The orders of customers that were paid and not paid back, for the tax adviser of each country. The country is that of the customer when
-- they ordered. A guest has none.
SELECT l.order_id, l.day AS ordered_on, l.country, l.postcode, CAST(sum(l.amount) AS DECIMAL(14, 2)) AS amount
FROM fct_order_lines l
JOIN fct_orders o ON o.order_id = l.order_id
WHERE o.paid > o.refunded AND l.country IS NOT NULL
GROUP BY l.order_id, l.day, l.country, l.postcode
