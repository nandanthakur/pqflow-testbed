SELECT bill, tracking, kind, CAST(euros AS DECIMAL(10, 2)) AS euros
FROM carrier_charges
