-- The steps lead from the opening to the closing, which is the opening of the next month.
SELECT month, opening, closing
FROM (SELECT *, lag(closing) OVER (ORDER BY month) AS before FROM rep_membership_bridge) b
WHERE opening + rates + new + expansion + contraction + churn <> closing OR opening <> coalesce(before, 0)
