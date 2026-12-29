SELECT id AS customer_id, lower(trim(email)) AS email, country, deleted_at IS NOT NULL AS is_deleted
FROM store_customers
