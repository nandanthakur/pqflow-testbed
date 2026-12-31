-- What somebody has to look at (B10). It goes away when the shop sends the file again.
SELECT shop_id, day, wrong AS reason, text
FROM stg_till_lines
WHERE wrong IS NOT NULL
