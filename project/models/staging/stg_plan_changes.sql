-- pqflow: materialized=incremental
-- pqflow: updated_at=created
-- A change can be dated back, so effective_at can't tell what is new. created stays as billing has it, to ask by it.
SELECT
  id AS plan_change_id,
  membership AS membership_id,
  from_plan,
  to_plan,
  to_timestamp_seconds(effective) AS effective_at,
  to_timestamp_seconds(created) AS created_at,
  created
FROM billing_plan_changes
