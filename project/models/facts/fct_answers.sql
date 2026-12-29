-- How long a customer waited for each answer, in minutes in which support works: Monday to Friday from 9 to 17 in Berlin, without
-- the holidays of the customer's country. Without an answer it is the time until the end of the last day.
WITH countries AS (
  -- A person can have several accounts: the oldest one counts.
  SELECT person_id, first_value(country ORDER BY customer_id) AS country
  FROM dim_customer
  WHERE is_current
  GROUP BY person_id
), messages AS (
  SELECT
    message_id, ticket_id, author, sent_at,
    min(CASE WHEN author = 'agent' THEN sent_at END) OVER (
      PARTITION BY ticket_id ORDER BY message_id ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING
    ) AS answered_at
  FROM stg_ticket_messages
), questions AS (
  SELECT
    m.message_id, m.ticket_id, c.country, m.sent_at AS asked_at, m.answered_at,
    CAST(m.sent_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS TIMESTAMP) AS asked,
    coalesce(
      CAST(m.answered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS TIMESTAMP),
      CAST((SELECT max(day) + 1 FROM fct_payments) AS TIMESTAMP)
    ) AS until
  FROM messages m
  JOIN customer_identity i ON i.record_id = 4000000000 + m.ticket_id
  LEFT JOIN countries c ON c.person_id = i.person_id
  WHERE m.author = 'customer'
), days AS (
  SELECT
    q.*,
    CASE q.country WHEN 'AT' THEN d.is_workday_at WHEN 'CH' THEN d.is_workday_ch ELSE d.is_workday_de END AS is_workday,
    greatest(q.asked, CAST(d.day AS TIMESTAMP) + INTERVAL '9 hours') AS from_then,
    least(q.until, CAST(d.day AS TIMESTAMP) + INTERVAL '17 hours') AS to_then
  FROM questions q
  JOIN dim_date d ON d.day BETWEEN CAST(q.asked AS DATE) AND CAST(q.until AS DATE)
), waited AS (
  SELECT
    message_id, ticket_id, country, asked_at, answered_at, CAST(asked AS DATE) AS day,
    CAST(sum(
      CASE WHEN is_workday AND to_then > from_then THEN date_part('epoch', to_then) - date_part('epoch', from_then) ELSE 0 END
    ) AS BIGINT) / 60 AS minutes
  FROM days
  GROUP BY message_id, ticket_id, country, asked_at, answered_at, CAST(asked AS DATE)
)
SELECT
  *,
  CASE WHEN minutes > 480 THEN 'late' WHEN answered_at IS NULL THEN 'waiting' ELSE 'in time' END AS result
FROM waited
