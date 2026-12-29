-- Everything about a person in one row, from all systems, with the segment that marketing writes to.
WITH today AS (
  SELECT max(day) AS today FROM fct_payments
), bought AS (
  SELECT
    i.person_id,
    count(*) AS orders,
    sum(o.paid - o.refunded) AS revenue,
    min(CAST(o.ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE)) AS first_order,
    max(CAST(o.ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE)) AS last_order
  FROM fct_orders o
  JOIN customer_identity i ON i.record_id = 1000000000 + o.customer_id
  WHERE o.paid > o.refunded
  GROUP BY i.person_id
), scored AS (
  SELECT
    *,
    ntile(5) OVER (ORDER BY last_order, person_id) AS recency,
    ntile(5) OVER (ORDER BY orders, person_id) AS frequency,
    ntile(5) OVER (ORDER BY revenue, person_id) AS value
  FROM bought
), visited AS (
  SELECT i.person_id, count(*) AS visits, max(s.day) AS last_visit
  FROM fct_sessions s
  JOIN customer_identity i ON i.record_id = 1000000000 + s.customer_id
  GROUP BY i.person_id
), pays AS (
  SELECT i.person_id, sum(m.closing) AS per_month
  FROM fct_membership_months m
  JOIN customer_identity i ON i.record_id = 2000000000 + CAST(substr(m.membership_id, 5) AS BIGINT)
  WHERE m.month = (SELECT date_trunc('month', today) FROM today)
  GROUP BY i.person_id
), asks AS (
  SELECT i.person_id, count(*) FILTER (WHERE t.status = 'open') AS open_tickets
  FROM stg_tickets t
  JOIN customer_identity i ON i.record_id = 4000000000 + t.ticket_id
  GROUP BY i.person_id
)
SELECT
  p.person_id, p.name, p.email, p.postcode,
  coalesce(s.orders, 0) AS orders,
  CAST(coalesce(s.revenue, 0) AS DECIMAL(14, 2)) AS revenue,
  s.first_order, s.last_order,
  coalesce(v.visits, 0) AS visits,
  v.last_visit,
  CAST(coalesce(y.per_month, 0) AS DECIMAL(12, 2)) AS pays_per_month,
  p.tickets,
  coalesce(a.open_tickets, 0) AS open_tickets,
  s.recency, s.frequency, s.value,
  CASE
    WHEN s.orders IS NULL THEN 'no order'
    WHEN s.recency >= 4 AND s.frequency >= 4 THEN 'best'
    WHEN s.orders = 1 AND s.last_order > t.today - 90 THEN 'new'
    WHEN s.recency <= 2 AND s.frequency >= 4 THEN 'at risk'
    WHEN s.recency <= 2 THEN 'asleep'
    WHEN s.frequency >= 3 THEN 'loyal'
    ELSE 'occasional'
  END AS segment
FROM dim_person p
CROSS JOIN today t
LEFT JOIN scored s ON s.person_id = p.person_id
LEFT JOIN visited v ON v.person_id = p.person_id
LEFT JOIN pays y ON y.person_id = p.person_id
LEFT JOIN asks a ON a.person_id = p.person_id
