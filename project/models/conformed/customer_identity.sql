-- The same person has one person_id in all systems. Two records match by one of three rules, and matches are passed on:
-- when A is B and B is C, then A is C. person_id is the lowest record_id, so that of the store if it knows them.
WITH RECURSIVE matches AS (
  SELECT a.record_id AS a, b.record_id AS b
  FROM person_records a
  JOIN person_records b ON a.email = b.email AND a.record_id <> b.record_id
  UNION
  -- People who live together share a phone, so the names have to be nearly the same too.
  SELECT a.record_id, b.record_id
  FROM person_records a
  JOIN person_records b ON a.phone = b.phone AND a.record_id <> b.record_id
  WHERE levenshtein(a.name_key, b.name_key) <= 2
  UNION
  SELECT a.record_id, b.record_id
  FROM person_records a
  JOIN person_records b ON a.postcode = b.postcode AND a.name_key = b.name_key AND a.record_id <> b.record_id
), reach AS (
  SELECT record_id, record_id AS other FROM person_records
  UNION
  SELECT r.record_id, m.b FROM reach r JOIN matches m ON m.a = r.other
)
SELECT p.record_id, p.system, min(r.other) AS person_id
FROM reach r
JOIN person_records p ON p.record_id = r.record_id
GROUP BY p.record_id, p.system
