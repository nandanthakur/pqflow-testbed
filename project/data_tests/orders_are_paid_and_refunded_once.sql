-- Who paid, paid what the lines cost, and never gets back more than that.
SELECT order_id, stage, amount, paid, refunded
FROM fct_orders
WHERE paid NOT IN (0, amount) OR refunded NOT IN (0, paid)
