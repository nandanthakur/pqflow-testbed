-- The shares of the lines are the voucher, to the cent.
SELECT o.id, o.voucher, l.voucher AS shared
FROM store_orders o
JOIN (SELECT order_id, sum(voucher) AS voucher FROM stg_store_order_lines GROUP BY order_id) l ON l.order_id = o.id
WHERE l.voucher <> o.voucher
