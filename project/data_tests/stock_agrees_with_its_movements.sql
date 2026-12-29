-- What came in less what went out is what is there. An item that is out of stock has no row in stg_stock.
WITH moved AS (SELECT ean, sum(quantity) AS quantity FROM stg_stock_movements GROUP BY ean)
SELECT moved.ean, moved.quantity, stock.quantity AS counted
FROM moved
LEFT JOIN stg_stock AS stock ON stock.ean = moved.ean
WHERE moved.quantity <> coalesce(stock.quantity, 0)
