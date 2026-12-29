-- Every line of a receipt, with what is wrong with it. What can't be read is NULL here, so that one bad line doesn't stop the others.
-- shop;day;receipt;line;time;article;name;quantity;amount;postcode. The other lines have no number as their receipt.
WITH cells AS (
  SELECT
    split_part(column_1, ';', 1) AS shop_id,
    CAST(split_part(column_1, ';', 2) AS DATE) AS day,
    CAST(split_part(column_1, ';', 3) AS BIGINT) AS receipt,
    CAST(split_part(column_1, ';', 4) AS INT) AS line,
    TRY_CAST(split_part(column_1, ';', 2) || ' ' || split_part(column_1, ';', 5) || ':00' AS TIMESTAMP) AS local_time,
    split_part(column_1, ';', 6) AS sku,
    split_part(column_1, ';', 7) AS name,
    TRY_CAST(split_part(column_1, ';', 8) AS INT) AS quantity,
    -- 1.234,56
    TRY_CAST(replace(replace(split_part(column_1, ';', 9), '.', ''), ',', '.') AS DECIMAL(12, 2)) AS amount,
    nullif(split_part(column_1, ';', 10), '') AS postcode,
    column_1 AS text
  FROM till_lines
  WHERE regexp_like(split_part(column_1, ';', 3), '^[0-9]+$')
)
SELECT
  *,
  CASE
    WHEN local_time IS NULL THEN 'time'
    WHEN quantity IS NULL THEN 'quantity'
    WHEN amount IS NULL THEN 'amount'
  END AS wrong
FROM cells
