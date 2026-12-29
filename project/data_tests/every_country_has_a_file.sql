-- An order from a country without a model of its own would be in no file.
SELECT country, count(*) AS orders
FROM export_orders
WHERE country NOT IN ('AT', 'CH', 'DE', 'NL')
GROUP BY country
