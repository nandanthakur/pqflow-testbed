-- The branches of the tree differ in depth.
WITH RECURSIVE tree AS (
  SELECT account, name, parent, 1 AS level, account AS root, name AS path FROM stg_accounts WHERE parent IS NULL
  UNION ALL
  SELECT a.account, a.name, a.parent, t.level + 1, t.root, t.path || ' > ' || a.name
  FROM stg_accounts a
  JOIN tree t ON a.parent = t.account
)
SELECT
  account, name, parent, level, root, path,
  account NOT IN (SELECT parent FROM stg_accounts WHERE parent IS NOT NULL) AS is_leaf
FROM tree
