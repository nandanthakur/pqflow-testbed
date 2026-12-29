-- Everybody that a system knows, as often as it knows them. Names, addresses and numbers are brought into one form, so
-- that they can be compared. record_id has the system in front: 1 is the store, 2 billing, 3 the CRM and 4 support.
WITH typed AS (
  SELECT 1000000000 + customer_id AS record_id, 'store' AS system, name, email, phone, postcode FROM stg_store_customers
  UNION ALL
  SELECT 2000000000 + CAST(substr(membership_id, 5) AS BIGINT), 'billing', name, email, NULL, postcode FROM stg_memberships
  UNION ALL
  SELECT 3000000000 + contact_id, 'crm', name, email, phone, NULL FROM stg_crm_contacts
  UNION ALL
  SELECT 4000000000 + ticket_id, 'support', name, email, NULL, NULL FROM stg_tickets
), cleaned AS (
  SELECT
    record_id,
    system,
    name,
    -- "Müller, Anna" is "Anna Müller", and ü is u, whether it was typed as ü, ue or u.
    replace(replace(replace(replace(translate(
      lower(trim(regexp_replace(regexp_replace(name, '^(.*), (.*)$', '\2 \1'), ' +', ' ', 'g'))),
      'äöüéèëáàóò', 'aoueeeaaoo'
    ), 'ß', 'ss'), 'ae', 'a'), 'oe', 'o'), 'ue', 'u') AS name_key,
    lower(trim(email)) AS email,
    -- With and without the code of the country, the last nine digits are the same.
    nullif(right(regexp_replace(phone, '[^0-9]', '', 'g'), 9), '') AS phone,
    postcode
  FROM typed
)
SELECT
  record_id,
  system,
  name,
  name_key,
  -- What more than ten records have, such as unknown@example.com, says nothing about who it is.
  CASE WHEN count(*) OVER (PARTITION BY email) <= 10 THEN email END AS email,
  CASE WHEN count(*) OVER (PARTITION BY phone) <= 10 THEN phone END AS phone,
  postcode
FROM cleaned
