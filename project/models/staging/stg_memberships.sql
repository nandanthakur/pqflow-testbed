SELECT
  id AS membership_id,
  email,
  name,
  postcode,
  plan,
  status,
  upper(currency) AS currency,
  to_timestamp_seconds(created) AS started_at,
  to_timestamp_seconds(ended) AS ended_at
FROM billing_memberships
