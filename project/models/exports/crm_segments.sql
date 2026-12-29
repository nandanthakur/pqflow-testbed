-- pqflow: materialized=incremental
-- pqflow: updated_at=changed_at
-- Every change of a contact's segment. It only grows, and pqflow sends the CRM only what a run added.
WITH seen AS (
  SELECT contact_id, segment, seen_at, lag(segment) OVER (PARTITION BY contact_id ORDER BY seen_at) AS before
  FROM segment_sightings
)
SELECT contact_id, segment, seen_at AS changed_at
FROM seen
WHERE segment IS DISTINCT FROM before
