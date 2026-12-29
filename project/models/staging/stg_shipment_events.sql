-- E, 10 characters of tracking, 12 of the time in Berlin, 3 of what happened
SELECT
  substr(column_1, 2, 10) AS tracking,
  CAST(
    to_timestamp(substr(column_1, 12, 12), '%Y%m%d%H%M') AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP
  ) AS happened_at,
  substr(column_1, 24, 3) AS code
FROM carrier_lines
WHERE substr(column_1, 1, 1) = 'E'
