-- S, 10 characters of tracking, 10 of the order, 8 of grams
SELECT
  substr(column_1, 2, 10) AS tracking,
  CAST(substr(column_1, 12, 10) AS BIGINT) AS order_id,
  CAST(substr(column_1, 22, 8) AS INT) AS grams
FROM carrier_lines
WHERE substr(column_1, 1, 1) = 'S'
