-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=contact_id
-- pqflow: delete_when="is_deleted"
-- Of a contact that was deleted the CRM sends the number and when, and nothing else.
SELECT id AS contact_id, lower(trim(email)) AS email, segment, updated_at, name, phone, coalesce(deleted, false) AS is_deleted
FROM crm_contacts
