-- pqflow: materialized=incremental
-- pqflow: updated_at=seen_at
-- pqflow: unique_key=sku
-- pqflow: keep_history=true
-- C02: the catalogue doesn't say when a product changed, and pqflow can't compare with what it had. So each run adds the
-- whole catalogue, and dim_product looks for the changes. This is the only copy of what was. Without keep_history,
-- --full-refresh would replace it by what is there today.
SELECT now() AS seen_at, v.sku, v.product_id, p.category, v.price, p.is_discontinued
FROM stg_product_variants v
JOIN stg_products p ON p.product_id = v.product_id
