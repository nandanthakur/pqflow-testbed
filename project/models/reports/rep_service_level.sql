-- How many questions support answered within 8 working hours, by the month and the country in which they were asked.
SELECT
  CAST(date_trunc('month', day) AS DATE) AS month,
  coalesce(country, 'unknown') AS country,
  count(*) AS questions,
  count(*) FILTER (WHERE result = 'in time') AS in_time,
  count(*) FILTER (WHERE result = 'late') AS late,
  count(*) FILTER (WHERE result = 'waiting') AS waiting,
  CAST(round(
    CAST(100 * count(*) FILTER (WHERE result = 'in time') AS DECIMAL(12, 2)) / nullif(count(*) FILTER (WHERE result <> 'waiting'), 0), 1
  ) AS DECIMAL(4, 1)) AS percent_in_time,
  CAST(round(percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes) FILTER (WHERE answered_at IS NOT NULL), 1) AS DECIMAL(10, 1))
    AS median_minutes,
  CAST(round(percentile_cont(0.9) WITHIN GROUP (ORDER BY minutes) FILTER (WHERE answered_at IS NOT NULL), 1) AS DECIMAL(10, 1))
    AS slowest_tenth_minutes
FROM fct_answers
GROUP BY 1, 2
