-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=customer_id
-- pqflow: keep_history=true
-- The store has only what is true now, so this is the only copy of what was: it must never be deleted. updated_at stays as
-- the store writes it, in Berlin and without a zone, so that Postgres can filter by it.
SELECT id AS customer_id, country, postal_code AS postcode, deleted_at IS NOT NULL AS is_deleted, updated_at
FROM store_customers
