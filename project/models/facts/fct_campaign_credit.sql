-- What an order brought, shared over the visits by a campaign in the 30 days before it: 40% for the first, 40% for the last and
-- 20% for all between them. The shares are in whole numbers, and the sum so far is rounded, so no cent gets lost.
WITH touches AS (
  SELECT
    o.order_id, s.session_id, o.paid - o.refunded AS worth, s.source, s.campaign,
    CAST(o.ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
    row_number() OVER (PARTITION BY o.order_id ORDER BY s.started_at, s.session_id) AS touch,
    count(*) OVER (PARTITION BY o.order_id) AS touches
  FROM fct_orders o
  JOIN fct_sessions s ON s.customer_id = o.customer_id
  WHERE s.source IS NOT NULL AND o.paid > o.refunded
    AND s.started_at <= o.ordered_at AND s.started_at > o.ordered_at - INTERVAL '30 days'
), weighted AS (
  SELECT
    *,
    CASE
      WHEN touches <= 2 THEN 1
      WHEN touch IN (1, touches) THEN 2 * (touches - 2)
      ELSE 1
    END AS weight
  FROM touches
), summed AS (
  SELECT
    *,
    sum(weight) OVER (PARTITION BY order_id ORDER BY touch) AS until,
    sum(weight) OVER (PARTITION BY order_id) AS whole
  FROM weighted
)
SELECT
  order_id, session_id, day, source, campaign, touch, touches,
  CAST(round(worth * until / whole, 2) - round(worth * (until - weight) / whole, 2) AS DECIMAL(12, 2)) AS euros
FROM summed
