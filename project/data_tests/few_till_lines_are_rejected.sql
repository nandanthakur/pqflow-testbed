-- A line or two is a mistake in a shop. More than one in twenty means that the format has changed (F03).
SELECT day, count(*) AS lines, count(wrong) AS rejected
FROM stg_till_lines
GROUP BY day
HAVING 20 * count(wrong) > count(*)
