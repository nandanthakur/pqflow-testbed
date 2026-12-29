-- pqflow: sort_by=["order_id"]
-- G04: pqflow writes one file per model, so each country is a model. The test every_country_has_a_file finds a new one.
SELECT * FROM export_orders WHERE country = 'AT'
