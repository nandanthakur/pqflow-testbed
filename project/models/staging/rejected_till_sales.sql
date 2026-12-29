-- What somebody has to look at (B10). It goes away when the shop sends the file again.
SELECT
  shop_id, day, wrong AS reason,
  -- As it is in the file, without the shop and the day that prepare.py puts in front.
  substr(text, length(shop_id) + 13) AS text
FROM stg_till_lines
WHERE wrong IS NOT NULL
