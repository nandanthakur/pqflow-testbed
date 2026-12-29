-- A rate for every day: at a weekend that of the Friday before. It goes on for three days after the newest rate, so that a
-- weekend has one before the Monday comes. The euro is in it too, so that nobody has to treat it as something else.
WITH rates AS (
  SELECT day, currency, per_euro FROM booking_rates WHERE valid_to IS NULL
), days AS (
  SELECT CAST(unnest(generate_series(first_day, last_day + INTERVAL '3 days', INTERVAL '1 day')) AS DATE) AS day
  FROM (SELECT min(day) AS first_day, max(day) AS last_day FROM rates)
), wanted AS (
  SELECT d.day, c.currency FROM days d CROSS JOIN (SELECT DISTINCT currency FROM rates) c
)
SELECT w.day, w.currency, r.per_euro, r.day AS rate_day
FROM wanted w
ASOF JOIN rates r MATCH_CONDITION (w.day >= r.day) ON w.currency = r.currency
UNION ALL
SELECT day, 'EUR', CAST(1 AS DECIMAL(10, 4)), day AS rate_day FROM days
