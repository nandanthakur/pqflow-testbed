-- One whose parent is missing, or is below itself, would be left out without a word.
SELECT account FROM stg_accounts WHERE account NOT IN (SELECT account FROM dim_account)
