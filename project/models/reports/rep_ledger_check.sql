-- The store and billing against the ledger, for each day and kind of money. A difference has a reason, or somebody has to look.
WITH amounts AS (
  SELECT day, kind, euros AS in_system, 0 AS expected, 0 AS in_francs, 0 AS in_ledger FROM fct_payments
  UNION ALL
  SELECT booked_on, kind, 0, booked_euros, CASE WHEN currency = 'EUR' THEN 0 ELSE 1 END, 0 FROM fct_payments
  UNION ALL
  SELECT
    booked_on,
    CASE split_part(document, '-', 1)
      WHEN 'SALES' THEN 'sales'
      WHEN 'CANCEL' THEN 'cancelled'
      WHEN 'RETURN' THEN 'returned'
      WHEN 'MEMBER' THEN 'memberships'
      WHEN 'MREFUND' THEN 'membership refunds'
    END,
    0, 0, 0, euros
  FROM fct_ledger
  WHERE account = '1200'
), days AS (
  SELECT
    day, kind,
    CAST(sum(in_system) AS DECIMAL(14, 2)) AS in_system,
    CAST(sum(expected) AS DECIMAL(14, 2)) AS expected,
    CAST(sum(in_ledger) AS DECIMAL(14, 2)) AS in_ledger,
    -- Finance rounds the francs of a day once, and we each payment: half a cent for each of them, and for the total. In half cents,
    -- as pqflow reads 0.005 as a DOUBLE, which is not exact (E16).
    CASE WHEN sum(in_francs) > 0 THEN sum(in_francs) + 1 ELSE 0 END AS half_cents
  FROM amounts
  WHERE day <= (SELECT max(booked_on) FROM fct_ledger)
  GROUP BY day, kind
)
SELECT
  day,
  kind,
  in_system,
  in_ledger,
  in_ledger - in_system AS difference,
  CASE
    WHEN in_ledger = in_system AND expected = in_system THEN 'agrees'
    WHEN 200 * abs(in_ledger - expected) <= half_cents THEN CASE WHEN expected = in_system THEN 'rounding' ELSE 'after 20:00' END
    WHEN in_ledger = 2 * expected THEN 'booked twice'
    -- Two digits that changed places always make a difference that 9 divides.
    WHEN in_ledger <> 0 AND CAST((in_ledger - expected) * 100 AS BIGINT) % 9 = 0 THEN 'digits swapped'
    ELSE 'unexplained'
  END AS reason
FROM days
