-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=ticket_id
-- pqflow: replace=after_tests
-- Tested before it replaces the old output: rows with a field missing would stay, as the next run only asks for newer ones.
SELECT
  id AS ticket_id,
  email,
  name,
  subject,
  status,
  CAST(created_at AS TIMESTAMP) AS created_at,
  CAST(updated_at AS TIMESTAMP) AS updated_at
FROM support_tickets
