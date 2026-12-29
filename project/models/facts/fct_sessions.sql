-- A visit: the clicks of a visitor without a break of more than 30 minutes. Who comes by a campaign begins a new one. Clicks
-- that arrive late can join two visits, so the model is built whole.
WITH marked AS (
  SELECT
    *,
    CASE
      WHEN campaign_source IS NULL AND occurred_at <= lag(occurred_at) OVER clicks + INTERVAL '30 minutes' THEN 0
      ELSE 1
    END AS begins
  FROM stg_clicks
  WINDOW clicks AS (PARTITION BY visitor_id ORDER BY occurred_at, event_id)
), numbered AS (
  SELECT *, sum(begins) OVER (PARTITION BY visitor_id ORDER BY occurred_at, event_id) AS visit FROM marked
), visits AS (
  SELECT
    visitor_id, visit,
    first_value(event_id ORDER BY occurred_at, event_id) AS session_id,
    first_value(customer_id ORDER BY occurred_at, event_id) FILTER (WHERE customer_id IS NOT NULL) AS signed_in,
    min(occurred_at) AS started_at,
    max(occurred_at) AS ended_at,
    count(*) AS pages,
    max(campaign_source) AS source,
    regexp_replace(lower(max(campaign_name)), '[^a-z0-9]', '', 'g') AS campaign,
    first_value(device ORDER BY occurred_at, event_id) AS device
  FROM numbered
  GROUP BY visitor_id, visit
)
SELECT
  session_id,
  visitor_id,
  -- Nobody signed in: the next one who does on this device.
  first_value(signed_in) IGNORE NULLS OVER (
    PARTITION BY visitor_id ORDER BY visit ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
  ) AS customer_id,
  signed_in IS NOT NULL AS is_signed_in,
  started_at,
  ended_at,
  CAST(started_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
  pages, source, campaign, device
FROM visits
