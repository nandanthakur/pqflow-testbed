-- Each file ends with the sum of its lines. One with a rejected line can't agree.
WITH totals AS (
  SELECT
    split_part(file, '/', 1) AS shop_id,
    replace(split_part(file, '/', 2), '.csv', '') AS day,
    CAST(replace(replace(split_part(column_1, ';', 7), '.', ''), ',', '.') AS DECIMAL(12, 2)) AS amount
  FROM till_lines
  WHERE split_part(column_1, ';', 1) = 'Summe'
), sums AS (
  SELECT shop_id, CAST(CAST(sold_at AS DATE) AS VARCHAR) AS day, sum(amount) AS amount
  FROM stg_till_sales
  GROUP BY 1, 2
)
SELECT t.shop_id, t.day, t.amount AS in_file, s.amount AS in_model
FROM totals t
FULL JOIN sums s ON s.shop_id = t.shop_id AND s.day = t.day
WHERE t.amount IS DISTINCT FROM s.amount
  AND NOT EXISTS (SELECT 1 FROM rejected_till_sales r WHERE r.shop_id = t.shop_id AND CAST(r.day AS VARCHAR) = t.day)
