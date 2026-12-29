-- pqflow: materialized=incremental
-- pqflow: updated_at=seen_at
-- pqflow: unique_key=contact_id
-- pqflow: keep_history=true
-- G15: a segment is computed, so nothing says when it changed. Each run adds those of all contacts, and crm_segments looks for the
-- changes, as with product_sightings.
SELECT now() AS seen_at, i.record_id - 3000000000 AS contact_id, c.segment
FROM customer_identity i
JOIN rep_customers c ON c.person_id = i.person_id
WHERE i.system = 'crm'
