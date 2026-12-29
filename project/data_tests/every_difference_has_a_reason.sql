-- The store, billing and the ledger agree to the cent, or we know why not.
SELECT * FROM rep_ledger_check WHERE reason = 'unexplained'
