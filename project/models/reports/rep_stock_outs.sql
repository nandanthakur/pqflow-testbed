-- pqflow: tags=without_billing
-- Days in a row without stock at the end of the day. In a row, the day less its number is always the same.
WITH empty AS (
  SELECT ean, day, day - CAST(row_number() OVER (PARTITION BY ean ORDER BY day) AS INT) AS run
  FROM fct_daily_stock
  WHERE quantity = 0
)
SELECT
  ean,
  min(day) AS first_day,
  max(day) AS last_day,
  count(*) AS days,
  max(day) = (SELECT max(day) FROM fct_daily_stock) AS is_still_out
FROM empty
GROUP BY ean, run
