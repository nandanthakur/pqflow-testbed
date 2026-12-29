-- pqflow: materialized=incremental
-- pqflow: updated_at=moved_at
SELECT id AS movement_id, item AS ean, kind, quantity, order_id, moved_at FROM warehouse_movements
