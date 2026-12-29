-- pqflow: materialized=incremental
-- pqflow: updated_at=received_at
-- pqflow: partition_by=day
-- pqflow: lookback="3 days"
-- The tracker sends some events up to three days late, and some twice: the first copy counts. Until March 2026 the tags of
-- a campaign were only in the address.
WITH copies AS (
  SELECT *, row_number() OVER (PARTITION BY event_id ORDER BY received_at) AS copy
  FROM clicks
)
SELECT
  event_id,
  visitor_id,
  customer_id,
  CAST(occurred_at AS TIMESTAMP) AS occurred_at,
  CAST(received_at AS TIMESTAMP) AS received_at,
  regexp_match(page['url'], '^https://[^/]+([^?]*)')[1] AS path,
  coalesce(campaign['source'], regexp_match(page['url'], '[?&]utm_source=([^&]*)')[1]) AS campaign_source,
  coalesce(campaign['name'], regexp_match(page['url'], '[?&]utm_campaign=([^&]*)')[1]) AS campaign_name,
  device,
  CAST(CAST(occurred_at AS TIMESTAMP) AS DATE) AS day
FROM copies
WHERE copy = 1
