-- pqflow: materialized=incremental
-- pqflow: updated_at=known_on
-- pqflow: unique_key=["day", "currency"]
-- pqflow: keep_history=true
-- The rates that we go by. The bank corrects one now and then, which counts as long as the month of its day isn't over. known_on
-- stops at the end of that month, and a run reads only what is as new as the newest that it has: so a closed month keeps the rates
-- that it was closed with. This is the only copy of them. --full-refresh would write the corrected ones over them.
SELECT
  day, currency, per_euro,
  least(max(day) OVER (), CAST(date_trunc('month', day) + INTERVAL '1 month' - INTERVAL '1 day' AS DATE)) AS known_on
FROM stg_exchange_rates
