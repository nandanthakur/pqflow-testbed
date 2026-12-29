-- One row per person, with the best value of each field: what people typed themselves in the store counts most, then
-- billing, the CRM and support. Within a system the lowest number counts, as it was there first.
SELECT DISTINCT
  i.person_id,
  first_value(r.name) IGNORE NULLS OVER best AS name,
  first_value(r.email) IGNORE NULLS OVER best AS email,
  first_value(r.phone) IGNORE NULLS OVER best AS phone,
  first_value(r.postcode) IGNORE NULLS OVER best AS postcode,
  count(*) FILTER (WHERE r.system = 'store') OVER best AS accounts,
  count(*) FILTER (WHERE r.system = 'billing') OVER best AS memberships,
  count(*) FILTER (WHERE r.system = 'crm') OVER best AS contacts,
  count(*) FILTER (WHERE r.system = 'support') OVER best AS tickets
FROM customer_identity i
JOIN person_records r ON r.record_id = i.record_id
WINDOW best AS (PARTITION BY i.person_id ORDER BY r.record_id ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)
