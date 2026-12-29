-- The CRM has some people more than once: the contact that changed last counts.
WITH newest AS (
  SELECT email, segment
  FROM stg_crm_contacts
  QUALIFY row_number() OVER (PARTITION BY email ORDER BY updated_at DESC, contact_id DESC) = 1
)
SELECT c.customer_id, c.country, coalesce(n.segment, 'unknown') AS segment
FROM stg_store_customers c
LEFT JOIN newest n ON n.email = c.email
WHERE NOT c.is_deleted
