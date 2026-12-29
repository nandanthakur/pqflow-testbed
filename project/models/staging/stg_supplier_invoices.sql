-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=invoice
SELECT number AS invoice, purchase_order, quantity, total, currency, due_on, status, updated_at
FROM finance_supplier_invoices
