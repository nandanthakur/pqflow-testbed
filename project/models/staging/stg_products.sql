-- A weight is a number in kilograms, or a text such as "300 g".
SELECT
  _id AS product_id,
  name->>'de' AS name_de,
  name->>'en' AS name_en,
  array_to_string(category, ' > ') AS category,
  CASE
    WHEN weight LIKE '% g' THEN CAST(replace(weight, ' g', '') AS BIGINT)
    ELSE CAST(CAST(weight AS DECIMAL(12, 3)) * 1000 AS BIGINT)
  END AS grams,
  coalesce(discontinued, false) AS is_discontinued
FROM catalogue_products
