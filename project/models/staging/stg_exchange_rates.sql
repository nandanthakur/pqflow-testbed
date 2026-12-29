-- Units of the currency for one euro. There are none for weekends.
SELECT date AS day, currency, CAST(rate AS DECIMAL(10, 4)) AS per_euro
FROM exchange_rates
