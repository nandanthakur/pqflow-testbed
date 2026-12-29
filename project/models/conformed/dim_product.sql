-- One row for each time that an item had a category, a price and was on sale or not. valid_from is the time of the run that
-- saw it first, as nobody knows a better one. Its name, colour and size are those of today.
WITH compared AS (
  SELECT
    *,
    row_number() OVER by_time AS number,
    (category, price, is_discontinued) IS DISTINCT FROM lag((category, price, is_discontinued)) OVER by_time AS is_other
  FROM product_sightings
  WINDOW by_time AS (PARTITION BY sku ORDER BY seen_at)
), versions AS (
  SELECT
    sku, product_id, category, price, is_discontinued,
    CASE WHEN number = 1 THEN TIMESTAMP '1900-01-01' ELSE CAST(seen_at AS TIMESTAMP) END AS valid_from
  FROM compared
  WHERE number = 1 OR is_other
)
SELECT
  s.sku,
  s.product_id,
  v.ean,
  p.name_de AS name,
  v.colour,
  v.size,
  s.category,
  s.price,
  s.is_discontinued,
  s.valid_from,
  lead(s.valid_from) OVER (PARTITION BY s.sku ORDER BY s.valid_from) AS valid_to,
  lead(s.valid_from) OVER (PARTITION BY s.sku ORDER BY s.valid_from) IS NULL AS is_current
FROM versions s
JOIN stg_product_variants v ON v.sku = s.sku
JOIN stg_products p ON p.product_id = s.product_id
