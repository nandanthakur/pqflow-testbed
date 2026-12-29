-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=order_id
-- The store writes the time in Berlin without a zone. updated_at stays as it is, so that Postgres can filter by it.
SELECT id AS order_id, customer_id, status, ordered_at AT TIME ZONE 'Europe/Berlin' AS ordered_at, updated_at
FROM store_orders
