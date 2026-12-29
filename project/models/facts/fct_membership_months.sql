-- What a member pays per month, and how that changed since the end of the month before. A change of plan counts when it was
-- made, also when it is dated back, so no month that is over changes.
WITH versions AS (
  SELECT
    m.membership_id,
    coalesce(first_value(c.from_plan) OVER (PARTITION BY m.membership_id ORDER BY c.created_at), m.plan) AS plan,
    m.started_at AS valid_from
  FROM stg_memberships m
  LEFT JOIN stg_plan_changes c ON c.membership_id = m.membership_id
  QUALIFY row_number() OVER (PARTITION BY m.membership_id ORDER BY c.created_at) = 1
  UNION ALL
  SELECT membership_id, to_plan AS plan, created_at AS valid_from FROM stg_plan_changes
), plans_then AS (
  SELECT
    v.membership_id, v.plan, m.currency, v.valid_from,
    coalesce(lead(v.valid_from) OVER (PARTITION BY v.membership_id ORDER BY v.valid_from), m.ended_at) AS valid_to
  FROM versions v
  JOIN stg_memberships m ON m.membership_id = v.membership_id
), last_day AS (
  SELECT max(day) AS today FROM fct_payments
), months AS (
  SELECT
    CAST(date_trunc('month', d.day) AS DATE) AS month,
    max(d.day) AS last_day,
    CAST(max(d.day) + 1 AS TIMESTAMP) AT TIME ZONE 'Europe/Berlin' AS ends_at
  FROM dim_date d
  CROSS JOIN last_day l
  WHERE d.day <= l.today AND d.day >= (SELECT date_trunc('month', min(started_at)) FROM stg_memberships)
  GROUP BY 1
), members AS (
  SELECT m.month, p.membership_id, p.plan, p.currency
  FROM months m
  JOIN plans_then p ON p.valid_from < m.ends_at AND (p.valid_to IS NULL OR p.valid_to >= m.ends_at)
), pairs AS (
  SELECT
    coalesce(n.month, CAST(o.month + INTERVAL '1 month' AS DATE)) AS month,
    coalesce(n.membership_id, o.membership_id) AS membership_id,
    coalesce(n.currency, o.currency) AS currency,
    o.plan AS old_plan,
    n.plan AS new_plan
  FROM members n
  FULL JOIN members o ON o.membership_id = n.membership_id AND n.month = CAST(o.month + INTERVAL '1 month' AS DATE)
), priced AS (
  SELECT
    p.*,
    round(round(old.price / old.months, 2) / before.per_euro, 2) AS opening,
    round(round(old.price / old.months, 2) / now.per_euro, 2) AS old_now,
    round(round(new.price / new.months, 2) / now.per_euro, 2) AS closing
  FROM pairs p
  JOIN months m ON m.month = p.month
  LEFT JOIN months b ON b.month = CAST(p.month - INTERVAL '1 month' AS DATE)
  JOIN fx_daily now ON now.day = m.last_day AND now.currency = p.currency
  LEFT JOIN fx_daily before ON before.day = b.last_day AND before.currency = p.currency
  LEFT JOIN stg_plans old ON old.plan = p.old_plan
  LEFT JOIN stg_plans new ON new.plan = p.new_plan
)
SELECT
  month,
  membership_id,
  new_plan AS plan,
  CAST(coalesce(opening, 0) AS DECIMAL(12, 2)) AS opening,
  CAST(CASE WHEN closing IS NULL OR opening IS NULL THEN 0 ELSE old_now - opening END AS DECIMAL(12, 2)) AS rates,
  CAST(CASE WHEN opening IS NULL THEN closing ELSE 0 END AS DECIMAL(12, 2)) AS new,
  CAST(coalesce(greatest(closing - old_now, 0), 0) AS DECIMAL(12, 2)) AS expansion,
  CAST(coalesce(least(closing - old_now, 0), 0) AS DECIMAL(12, 2)) AS contraction,
  CAST(CASE WHEN closing IS NULL THEN -opening ELSE 0 END AS DECIMAL(12, 2)) AS churn,
  CAST(coalesce(closing, 0) AS DECIMAL(12, 2)) AS closing
FROM priced
