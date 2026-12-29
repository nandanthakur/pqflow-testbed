-- pqflow: materialized=incremental
-- pqflow: updated_at=posted_at
-- booked_on can be in a month that is over; posted_at never is, so it finds what is new.
SELECT id AS posting_id, document, posted_at, booked_on, account, cost_centre, amount, currency FROM finance_postings
