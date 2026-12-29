SELECT number AS purchase_order, supplier, item AS ean, quantity, unit_cost, currency, ordered_on
FROM finance_purchase_orders
