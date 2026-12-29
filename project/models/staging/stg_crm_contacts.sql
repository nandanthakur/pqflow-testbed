-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=contact_id
SELECT id AS contact_id, lower(trim(email)) AS email, segment, updated_at, name, phone
FROM crm_contacts
