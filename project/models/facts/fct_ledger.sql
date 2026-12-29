-- Every posting in euros, at the rate of the day it belongs to. A month is closed once it is over: what is posted into it later
-- counts on the day it was posted, so no posting changes a closed month. Euros need no rate: the first posting is older
-- than the first rate. Another currency without one has NULL, which a check finds.
WITH local AS (
  SELECT *, CAST(posted_at AT TIME ZONE 'Europe/Berlin' AS DATE) AS posted_on FROM stg_postings
)
SELECT
  p.posting_id,
  p.document,
  p.account,
  a.root,
  p.cost_centre,
  p.booked_on,
  CASE WHEN date_trunc('month', p.posted_on) > date_trunc('month', p.booked_on) THEN p.posted_on ELSE p.booked_on END
    AS counts_on,
  p.amount,
  p.currency,
  CASE WHEN p.currency = 'EUR' THEN p.amount ELSE CAST(round(p.amount / r.per_euro, 2) AS DECIMAL(15, 2)) END AS euros
FROM local p
JOIN dim_account a ON a.account = p.account
LEFT JOIN fx_daily r ON r.day = p.booked_on AND r.currency = p.currency
