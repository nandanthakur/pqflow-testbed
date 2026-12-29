-- Each invoice and refund is spread whole, over all its days.
SELECT p.payment_id, p.euros, e.euros AS earned
FROM fct_payments p
LEFT JOIN (SELECT document, sum(euros) AS euros FROM fct_earned_revenue GROUP BY document) e ON e.document = p.payment_id
WHERE p.system = 'billing' AND e.euros IS DISTINCT FROM p.euros
