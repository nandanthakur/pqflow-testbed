-- One row for each time that a customer lived somewhere. A version that differs only in something else, such as the phone,
-- is none of its own. What we know of the time before the first one is the first one.
WITH compared AS (
  SELECT
    *,
    row_number() OVER by_time AS number,
    (country, postcode, is_deleted) IS DISTINCT FROM lag((country, postcode, is_deleted)) OVER by_time AS is_other
  FROM customer_versions
  WINDOW by_time AS (PARTITION BY customer_id ORDER BY updated_at)
), versions AS (
  SELECT
    customer_id, country, postcode, is_deleted,
    CASE
      WHEN number = 1 THEN TIMESTAMP '1900-01-01'
      ELSE CAST(updated_at AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP)
    END AS valid_from
  FROM compared
  WHERE number = 1 OR is_other
), newest AS (
  -- The CRM has some people more than once: the contact that changed last counts.
  SELECT i.person_id, c.segment
  FROM stg_crm_contacts c
  JOIN customer_identity i ON i.record_id = 3000000000 + c.contact_id
  QUALIFY row_number() OVER (PARTITION BY i.person_id ORDER BY c.updated_at DESC, c.contact_id DESC) = 1
)
SELECT
  v.customer_id,
  i.person_id,
  v.country,
  v.postcode,
  v.is_deleted,
  coalesce(n.segment, 'unknown') AS segment,
  v.valid_from,
  lead(v.valid_from) OVER (PARTITION BY v.customer_id ORDER BY v.valid_from) AS valid_to,
  lead(v.valid_from) OVER (PARTITION BY v.customer_id ORDER BY v.valid_from) IS NULL AS is_current
FROM versions v
JOIN customer_identity i ON i.record_id = 1000000000 + v.customer_id
LEFT JOIN newest n ON n.person_id = i.person_id
