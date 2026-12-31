-- What a supplier sent as a file, and nobody types into finance any more.
SELECT
  invoice, purchase_order, quantity,
  CAST(total AS DECIMAL(14, 2)) AS total,
  currency,
  CAST(issued_on AS DATE) AS issued_on,
  CAST(due_on AS DATE) AS due_on
FROM electronic_invoices
