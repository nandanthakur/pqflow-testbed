-- Every line of a receipt, with what is wrong with it. What can't be read is NULL here, so that one bad line doesn't stop the others.
-- receipt;line;time;article;name;quantity;amount;postcode. The other lines have no number as their receipt.
WITH lines AS (
  SELECT split_part(file, '/', 1) AS shop_id, replace(split_part(file, '/', 2), '.csv', '') AS day, column_1 AS text
  FROM till_lines
), cells AS (
  SELECT
    shop_id,
    CAST(day AS DATE) AS day,
    CAST(split_part(text, ';', 1) AS BIGINT) AS receipt,
    CAST(split_part(text, ';', 2) AS INT) AS line,
    TRY_CAST(day || ' ' || split_part(text, ';', 3) || ':00' AS TIMESTAMP) AS local_time,
    split_part(text, ';', 4) AS sku,
    split_part(text, ';', 5) AS name,
    TRY_CAST(split_part(text, ';', 6) AS INT) AS quantity,
    -- 1.234,56
    TRY_CAST(replace(replace(split_part(text, ';', 7), '.', ''), ',', '.') AS DECIMAL(12, 2)) AS amount,
    nullif(split_part(text, ';', 8), '') AS postcode,
    text
  FROM lines
  WHERE regexp_like(split_part(text, ';', 1), '^[0-9]+$')
)
SELECT
  *,
  CASE
    WHEN local_time IS NULL THEN 'time'
    WHEN quantity IS NULL THEN 'quantity'
    WHEN amount IS NULL THEN 'amount'
  END AS wrong
FROM cells
