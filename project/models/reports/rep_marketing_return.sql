-- pqflow: tags=without_billing
-- What each campaign brought and what it cost, by month. `none` has the visits without a campaign, and the orders that no
-- campaign led to, so that the revenue is complete.
WITH worth AS (
  SELECT
    order_id, paid - refunded AS euros,
    CAST(ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day
  FROM fct_orders
  WHERE paid > refunded
), parts AS (
  SELECT day, coalesce(source, 'none') AS source, coalesce(campaign, 'none') AS campaign, session_id, NULL AS order_id, 0 AS revenue, 0 AS cost
  FROM fct_sessions
  UNION ALL
  SELECT day, source, campaign, NULL AS session_id, order_id, euros AS revenue, 0 AS cost FROM fct_campaign_credit
  UNION ALL
  SELECT day, 'none' AS source, 'none' AS campaign, NULL AS session_id, order_id, euros AS revenue, 0 AS cost
  FROM worth WHERE order_id NOT IN (SELECT order_id FROM fct_campaign_credit)
  UNION ALL
  SELECT day, source, campaign, NULL AS session_id, NULL AS order_id, 0 AS revenue, euros AS cost FROM stg_ad_costs
), months AS (
  SELECT
    CAST(date_trunc('month', day) AS DATE) AS month, source, campaign,
    count(session_id) AS visits,
    count(DISTINCT order_id) AS orders,
    CAST(sum(revenue) AS DECIMAL(14, 2)) AS revenue,
    CAST(round(sum(cost), 2) AS DECIMAL(14, 2)) AS cost
  FROM parts
  GROUP BY 1, 2, 3
)
SELECT *, CAST(round(revenue / nullif(cost, 0), 2) AS DECIMAL(14, 2)) AS per_euro FROM months
