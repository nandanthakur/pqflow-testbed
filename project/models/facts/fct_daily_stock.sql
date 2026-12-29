-- The stock of every item at the end of every day, from its movements. The warehouse itself knows only today's.
WITH changes AS (
  SELECT ean, day, sum(quantity) AS quantity, sum(cost) AS cost FROM fct_stock_movements GROUP BY ean, day
), days AS (
  SELECT ean, CAST(unnest(generate_series(first_day, last_day, INTERVAL '1 day')) AS DATE) AS day
  FROM (SELECT ean, min(day) AS first_day FROM changes GROUP BY ean) i
  CROSS JOIN (SELECT max(day) AS last_day FROM changes) l
)
SELECT
  d.day,
  d.ean,
  CAST(sum(coalesce(c.quantity, 0)) OVER by_day AS BIGINT) AS quantity,
  CAST(sum(coalesce(c.cost, 0)) OVER by_day AS DECIMAL(14, 2)) AS value
FROM days d
LEFT JOIN changes c ON c.ean = d.ean AND c.day = d.day
WINDOW by_day AS (PARTITION BY d.ean ORDER BY d.day)
