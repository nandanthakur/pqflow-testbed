-- The budget of 2026 against what happened. The ledger has the web store, memberships, freight and rent. The shops are only in the
-- tills, and advertising only in the platform.
WITH actuals AS (
  SELECT account, CAST(date_trunc('month', counts_on) AS DATE) AS month, sum(CASE WHEN root = '4' THEN -euros ELSE euros END) AS euros
  FROM fct_ledger
  GROUP BY 1, 2
  UNION ALL
  SELECT
    '4100' AS account,
    CAST(date_trunc('month', sold_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin') AS DATE) AS month,
    sum(amount) AS euros
  FROM stg_till_sales
  GROUP BY 2
  UNION ALL
  SELECT '6200' AS account, CAST(date_trunc('month', day) AS DATE) AS month, sum(euros) AS euros FROM stg_ad_costs GROUP BY 2
), planned AS (
  SELECT split_part(account, ' ', 1) AS account, substr(account, 6) AS name, month, euros FROM stg_budget
), last_day AS (
  SELECT max(day) AS today FROM fct_payments
), together AS (
  SELECT
    p.month, p.account, p.name,
    p.euros AS budget,
    CASE WHEN p.month <= l.today THEN CAST(round(coalesce(a.euros, 0), 2) AS DECIMAL(14, 2)) END AS actual,
    p.month + INTERVAL '1 month' <= l.today + 1 AS is_over
  FROM planned p
  CROSS JOIN last_day l
  LEFT JOIN actuals a ON a.account = p.account AND a.month = p.month
)
SELECT
  month, account, name, budget, actual,
  CAST(actual - budget AS DECIMAL(14, 2)) AS difference,
  CAST(round(100 * actual / budget, 1) AS DECIMAL(12, 1)) AS percent,
  CAST(sum(budget) OVER so_far AS DECIMAL(14, 2)) AS budget_so_far,
  CASE WHEN actual IS NOT NULL THEN CAST(sum(actual) OVER so_far AS DECIMAL(14, 2)) END AS actual_so_far,
  is_over
FROM together
WINDOW so_far AS (PARTITION BY account ORDER BY month)
