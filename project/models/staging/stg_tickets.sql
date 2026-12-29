-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=ticket_id
SELECT
  id AS ticket_id,
  email,
  name,
  subject,
  status,
  CAST(created_at AS TIMESTAMP) AS created_at,
  CAST(updated_at AS TIMESTAMP) AS updated_at
FROM support_tickets
