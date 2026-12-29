-- The years 2025 and 2026 of the company, which begin on the Monday of the first week with a Thursday in the new year. A quarter
-- has months of 4, 4 and 5 weeks. 2026 has 53 weeks: the last month takes the one that is left.
WITH days AS (
  SELECT CAST(unnest(generate_series(DATE '2024-12-30', DATE '2027-01-03', INTERVAL '1 day')) AS DATE) AS day
), thursdays AS (
  SELECT day, CAST(date_trunc('week', day) AS DATE) AS week_start, date_trunc('week', day) + INTERVAL '3 days' AS thursday
  FROM days
), weeks AS (
  SELECT
    day, week_start,
    CAST(date_part('year', thursday) AS INT) AS fiscal_year,
    CAST((date_part('doy', thursday) - 1) / 7 AS INT) + 1 AS week
  FROM thursdays
), quarters AS (
  SELECT *, least((week - 1) / 13, 3) + 1 AS quarter, week - least((week - 1) / 13, 3) * 13 AS week_of_quarter FROM weeks
), closed AS (
  SELECT
    day,
    bool_or(country = 'DE') AS de, bool_or(country = 'AT') AS at, bool_or(country = 'CH') AS ch
  FROM holidays
  GROUP BY day
)
SELECT
  q.day,
  q.fiscal_year,
  q.quarter AS fiscal_quarter,
  (q.quarter - 1) * 3 + CASE WHEN q.week_of_quarter <= 4 THEN 1 WHEN q.week_of_quarter <= 8 THEN 2 ELSE 3 END AS fiscal_month,
  q.week AS fiscal_week,
  q.week_start,
  date_part('dow', q.day) NOT IN (0, 6) AND NOT coalesce(c.de, false) AS is_workday_de,
  date_part('dow', q.day) NOT IN (0, 6) AND NOT coalesce(c.at, false) AS is_workday_at,
  date_part('dow', q.day) NOT IN (0, 6) AND NOT coalesce(c.ch, false) AS is_workday_ch
FROM quarters q
LEFT JOIN closed c ON c.day = q.day
