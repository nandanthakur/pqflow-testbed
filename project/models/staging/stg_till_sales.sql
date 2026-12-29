-- shop;day;receipt;line;time;article;name;quantity;amount;postcode. The other lines have no number as their receipt.
SELECT
  split_part(column_1, ';', 1) AS shop_id,
  CAST(split_part(column_1, ';', 3) AS BIGINT) AS receipt,
  CAST(split_part(column_1, ';', 4) AS INT) AS line,
  CAST(
    CAST(split_part(column_1, ';', 2) || ' ' || split_part(column_1, ';', 5) || ':00' AS TIMESTAMP)
    AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP
  ) AS sold_at,
  split_part(column_1, ';', 6) AS sku,
  split_part(column_1, ';', 7) AS name,
  CAST(split_part(column_1, ';', 8) AS INT) AS quantity,
  -- 1.234,56
  CAST(replace(replace(split_part(column_1, ';', 9), '.', ''), ',', '.') AS DECIMAL(12, 2)) AS amount,
  nullif(split_part(column_1, ';', 10), '') AS postcode
FROM till_lines
WHERE regexp_like(split_part(column_1, ';', 3), '^[0-9]+$')
