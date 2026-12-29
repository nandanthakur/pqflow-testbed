-- The life of an order. The store, the carrier and the payments each know a part of it, and the row fills up.
WITH amounts AS (
  SELECT order_id, sum(amount) AS amount FROM stg_store_order_lines GROUP BY order_id
), parcels AS (
  SELECT
    s.order_id,
    max(e.happened_at) FILTER (WHERE e.code = 'PUP') AS sent_at,
    max(e.happened_at) FILTER (WHERE e.code = 'DLV') AS delivered_at,
    max(e.happened_at) FILTER (WHERE e.code = 'RET') AS returned_at
  FROM stg_shipments s
  JOIN stg_shipment_events e ON e.tracking = s.tracking
  GROUP BY s.order_id
), payments AS (
  SELECT
    order_id,
    max(paid_at) FILTER (WHERE kind = 'sales') AS paid_at,
    sum(amount) FILTER (WHERE kind = 'sales') AS paid,
    -sum(amount) FILTER (WHERE kind <> 'sales') AS refunded
  FROM stg_store_payments
  GROUP BY order_id
), together AS (
  SELECT
    o.order_id,
    o.customer_id,
    CAST(o.ordered_at AT TIME ZONE 'UTC' AS TIMESTAMP) AS ordered_at,
    y.paid_at,
    p.sent_at,
    p.delivered_at,
    p.returned_at,
    CASE WHEN o.status = 'cancelled'
      THEN CAST(o.updated_at AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP)
    END AS cancelled_at,
    CAST(a.amount AS DECIMAL(12, 2)) AS amount,
    CAST(coalesce(y.paid, 0) AS DECIMAL(12, 2)) AS paid,
    CAST(coalesce(y.refunded, 0) AS DECIMAL(12, 2)) AS refunded
  FROM stg_store_orders o
  JOIN amounts a ON a.order_id = o.order_id
  LEFT JOIN parcels p ON p.order_id = o.order_id
  LEFT JOIN payments y ON y.order_id = o.order_id
)
SELECT
  order_id,
  customer_id,
  CASE
    WHEN cancelled_at IS NOT NULL THEN 'cancelled'
    WHEN returned_at IS NOT NULL THEN 'returned'
    WHEN delivered_at IS NOT NULL THEN 'delivered'
    WHEN sent_at IS NOT NULL THEN 'sent'
    WHEN paid_at IS NOT NULL THEN 'paid'
    ELSE 'open'
  END AS stage,
  ordered_at, paid_at, sent_at, delivered_at, returned_at, cancelled_at, amount, paid, refunded
FROM together
