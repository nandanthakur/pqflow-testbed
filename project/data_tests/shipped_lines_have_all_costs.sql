-- What the warehouse sent, brought back and paid the carrier for is on the lines, to the cent.
SELECT *
FROM (
  SELECT sum(cost) AS sent, sum(returned_cost) AS returned, sum(freight) AS freight FROM fct_shipped_lines
) l
CROSS JOIN (
  SELECT -sum(cost) FILTER (WHERE kind = 'ship') AS sent, sum(cost) FILTER (WHERE kind = 'return') AS returned
  FROM fct_stock_movements
) m
CROSS JOIN (SELECT sum(euros) AS freight FROM stg_freight_charges) f
WHERE (l.sent, l.returned, l.freight) IS DISTINCT FROM (m.sent, m.returned, f.freight)
