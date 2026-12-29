-- First in, first out and rounded to the cent, but no cent may be left over.
SELECT * FROM fct_daily_stock WHERE (quantity = 0) <> (value = 0)
