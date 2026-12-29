-- A column per month becomes a row per month. An empty cell is a month without a budget.
WITH months AS (
  SELECT "Konto" AS account, DATE '2026-01-01' AS month, "Jan" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-02-01' AS month, "Feb" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-03-01' AS month, "Mrz" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-04-01' AS month, "Apr" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-05-01' AS month, "Mai" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-06-01' AS month, "Jun" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-07-01' AS month, "Jul" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-08-01' AS month, "Aug" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-09-01' AS month, "Sep" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-10-01' AS month, "Okt" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-11-01' AS month, "Nov" AS euros FROM budget
  UNION ALL
  SELECT "Konto" AS account, DATE '2026-12-01' AS month, "Dez" AS euros FROM budget
)
SELECT account, month, CAST(euros AS DECIMAL(14, 2)) AS euros
FROM months
WHERE euros IS NOT NULL
