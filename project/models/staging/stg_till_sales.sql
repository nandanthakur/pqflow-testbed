SELECT
  shop_id, receipt, line,
  CAST(local_time AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP) AS sold_at,
  sku, name, quantity, amount, postcode
FROM stg_till_lines
WHERE wrong IS NULL
