-- The postings of a document add up to zero.
SELECT document, sum(amount) AS difference
FROM stg_postings
GROUP BY document
HAVING sum(amount) <> 0
