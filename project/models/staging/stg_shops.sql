SELECT id AS shop_id, name, country, latitude, longitude, CAST(opened AS DATE) AS opened
FROM shops
