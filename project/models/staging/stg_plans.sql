-- The price list. A plan costs the same number of euros and of francs.
SELECT plan, CAST(price AS DECIMAL(10, 2)) AS price, CAST(months AS BIGINT) AS months FROM plans
