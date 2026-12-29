-- The last line of each file has the number of its records.
SELECT *
FROM (SELECT sum(CAST(substr(column_1, 2, 8) AS BIGINT)) AS records FROM carrier_lines WHERE substr(column_1, 1, 1) = 'T') t
CROSS JOIN (SELECT count(*) AS records FROM stg_shipments) s
CROSS JOIN (SELECT count(*) AS records FROM stg_shipment_events) e
WHERE t.records <> s.records + e.records
