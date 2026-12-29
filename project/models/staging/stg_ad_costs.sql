-- What the platform counts in millionths of a euro. It writes `Summer Sale` where our links say `summer_sale`: only letters and
-- digits are compared.
SELECT
  CAST(day AS DATE) AS day,
  lower(channel) AS source,
  regexp_replace(lower(campaign), '[^a-z0-9]', '', 'g') AS campaign,
  CAST(CAST(cost_micros AS DECIMAL(20, 6)) / 1000000 AS DECIMAL(14, 6)) AS euros
FROM ad_costs
