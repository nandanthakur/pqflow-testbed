-- MongoDB's decimals are an object in JSON.
SELECT
  variant->>'sku' AS sku,
  product_id,
  variant->>'ean' AS ean,
  CAST(variant->'price'->>'$numberDecimal' AS DECIMAL(10, 2)) AS price,
  variant->'attributes'->>'colour' AS colour,
  variant->'attributes'->>'size' AS size
FROM (SELECT _id AS product_id, UNNEST(json_items(variants)) AS variant FROM catalogue_products)
