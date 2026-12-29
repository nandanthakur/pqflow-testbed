-- pqflow: materialized=incremental
-- pqflow: updated_at=moved_at
-- pqflow: unique_key=movement_id
-- pqflow: delete_missing=true
-- A movement never changes, but one that was noted by mistake is deleted, and nothing says so.
SELECT id AS movement_id, item AS ean, kind, quantity, order_id, moved_at FROM warehouse_movements
