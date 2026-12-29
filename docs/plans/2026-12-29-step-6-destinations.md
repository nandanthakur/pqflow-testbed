# Step 6, part 3: the destinations

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** What pqflow builds reaches the people who need it: four tables in ClickHouse for the dashboards, a file of orders per country in S3, and the segments in the CRM, which gets only what changed. `./testbed run` reads each destination itself and compares it after every run. G01 to G05 and two new requirements, G14 and G15, get a measured result.

**Architecture:** ClickHouse is a new server, read over HTTP as Parquet, so DuckDB compares it like pqflow's own files. The CRM of step 2 learns to take segments and counts them. As a segment is computed, nothing says when it changed: a model keeps those of every run, a second one lists the changes, and pqflow sends what a run added to that list. The small cases publish to SQLite files, so they still need no server.

**Tech stack:** one new server, `clickhouse/clickhouse-server:26.12`, the version that pqflow is tested with. The image takes 555 MB, and the server gets at most 1 GB of memory. No new Python package.

**Design:** [design.md](../design.md). This is the last of the three parts of step 6. Step 7 has the days 1 to 10 and the failures, step 8 the large size and CI.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 180 tests pass, and `./testbed run` takes about
70 seconds, 5 more than before. Everything is right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| Destination | What | Rows on day 0 | On day 1 |
|---|---|---|---|
| ClickHouse | `net_revenue_per_day` | 546 | 547 |
| | `budget` | 69 | 69 |
| | `customers` | 5,229 | 5,238 |
| | `tickets`, of which pqflow sends only the changed ones | 1,092 | 1,094 |
| S3 | `exports/orders_AT.csv` | 2,631 | 2,634 |
| | `exports/orders_CH.csv` | 2,664 | 2,665 |
| | `exports/orders_DE.csv` | 7,195 | 7,198 |
| | `exports/orders_NL.csv` | 2,459 | 2,456 |
| CRM | segments it has | 4,025 | 4,035 |
| | segments it was **sent** | 4,025 | 53 |

A second run on the same day sends the CRM nothing. The Netherlands have fewer orders on day 1, as some were paid back. There are 7 new models, 76 in all.

## What the prototype found

- **pqflow can't tell what changed in a computed report (G15).** `unique_key` needs a column with the time of change, and a report has none. With `now()` as that time, every row looks new. Listing the changes by hand works, but takes two models, one of which grows by a row per contact with each run.
- **The obvious way sends far too much.** Even with a true time of change, pqflow sends the rows of the newest time again on every run, as its documentation says. Tried here with `unique_key`: on day 1 the CRM got all 4,035 segments, when 53 had changed, and 4,025 on a second run on day 0, when none had.
- **A destination can't log in with OAuth (G14).** A source can, and pqflow reads the same CRM that way. Here the CRM also takes a token that doesn't run out, as many do. One that doesn't has no way around it but a program.
- **Tables that belong together can disagree (G03).** When the second model fails, the first table has already changed. pqflow ends with an error, but whoever reads the database doesn't see that. So it is `wrong`, where we expected `gap`.
- **G04 and G05 have a way around**, where we expected none: a model per country, and lists as text. An Excel file can't be written.
- **The rest just worked**: ClickHouse with its decimals, dates and NULLs, files in S3 replaced in one step, and a CRM that says 429 on the first request of each day.

## To review

| Decision | Choice | Why |
|---|---|---|
| The CRM's own segment | stays, and ours is a second one next to it | People set theirs by hand, and `rep_revenue_per_day` goes by it. Writing over it would change our own source |
| What happens to a contact that is deleted | nothing | The CRM of the testbed never deletes one. G01 tests deleted rows |
| `segment_sightings` | grows by about 4,000 rows with each run, also a second one on a day | It is how G15 works today, and the same as `product_sightings`. What it costs after many days is a question for step 8 |
| Files of orders | paid and not paid back, without guests | A guest has no country. An order leaves its file when it is paid back |
| A fifth country | a test fails | Otherwise its orders would be in no file and nobody would know |
| Three reports and the tickets for the dashboards | enough to have every type, and one table that gets only changes | More would test nothing new |
| Failures of a destination | not here, but for the 429 | They belong to step 7: a server that is down, a run that dies half way |

If you want, G14 and G15 can become issues for pqflow. We agreed to go through `gaps.md` after step 7, so this plan opens none.

## Files

| File | Does |
|---|---|
| `gaps/G01.toml` to `G05`, `G14`, `G15` | the small cases |
| `check/case.py` | reads what a case published |
| `compose.yml`, `world/clickhouse.py` | the dashboards' database |
| `world/s3.py` | gets files too |
| `world/crm.py` | takes segments |
| `world/exports.py` | the right files, and the right changes for the CRM |
| `project/models/exports/` | 7 models |
| `project/data_tests/` | 1 test in SQL |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: Seven small cases

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-6-destinations.md && git commit -m "docs: add the plan for the destinations"
```

- [ ] **Write the tests**

```diff
diff --git a/check/tests/test_case.py b/check/tests/test_case.py
index 6e84c9f..3f1ef88 100644
--- a/check/tests/test_case.py
+++ b/check/tests/test_case.py
@@ -1,3 +1,4 @@
+import sqlite3
 import tempfile
 import unittest
 from datetime import datetime, timezone
@@ -28,6 +29,34 @@ class Content(unittest.TestCase):
         self.assertAlmostEqual((new - old) / 3600, 48, places=1)
 
 
+class Published(unittest.TestCase):
+    def test_reads_a_database_or_files(self):
+        with tempfile.TemporaryDirectory() as folder:
+            case.write_files(Path(folder), {"exports/a.csv": "id,name\n1,Anna\n2,\n"})
+            found = case.read_published(Path(folder), "SELECT * FROM 'exports/a.csv'", None)
+            self.assertEqual(found, [["1", "Anna"], ["2", "NULL"]])
+            connection = sqlite3.connect(Path(folder, "exports/bi.db"))
+            connection.executescript("CREATE TABLE report (id); INSERT INTO report VALUES (2), (1)")
+            connection.close()
+            self.assertEqual(case.read_published(Path(folder), "SELECT id FROM report", "exports/bi.db"), [["1"], ["2"]])
+
+
+class Days(unittest.TestCase):
+    def outcome(self, **day) -> str:
+        """Of a way whose command fails, and whose report is right."""
+        way = {"config": "", "model": "", "right": [["1"]], "day": [day]}
+        with (
+            tempfile.TemporaryDirectory() as folder,
+            patch.object(case, "run_pqflow", return_value=(False, "Error")),
+            patch.object(case, "read_report", return_value=[["1"]]),
+        ):
+            return case.attempt(way, Path(folder)).result
+
+    def test_a_day_may_fail_when_the_case_says_so(self):
+        self.assertEqual(self.outcome(), "broken")
+        self.assertEqual(self.outcome(may_fail=True), "native")
+
+
 class Results(unittest.TestCase):
     def test_right_rows_in_any_order_are_native(self):
         self.assertEqual(case.compare({"right": [["b"], ["a"]]}, [["a"], ["b"]]).result, "native")
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `AttributeError: module 'check.case' has no attribute 'read_published'`, and `AssertionError: 'broken' != 'native'`

- [ ] **Read what a case published**

```diff
diff --git a/check/case.py b/check/case.py
index 2d760ea..c066b35 100644
--- a/check/case.py
+++ b/check/case.py
@@ -1,6 +1,7 @@
 """One case: a tiny pqflow project in a TOML file, run the obvious way and, if there is one, by a detour."""
 
 import os
+import sqlite3
 import subprocess
 import tempfile
 import time
@@ -63,6 +64,17 @@ def read_report(project: Path) -> list[list[str]]:
     return sorted([["NULL" if value is None else value for value in row] for row in rows.fetchall()])
 
 
+def read_published(project: Path, query: str, database: str | None) -> list[list[str]]:
+    """What a query finds in a SQLite database that pqflow published to or, without one, in files below exports/."""
+    if database:
+        connection = sqlite3.connect(project / database)
+        rows = connection.execute(query).fetchall()
+        connection.close()
+    else:
+        rows = duckdb.connect().execute(query.replace("exports/", f"{project}/exports/")).fetchall()
+    return sorted([["NULL" if value is None else str(value) for value in row] for row in rows])
+
+
 def attempt(way: dict, project: Path) -> Outcome:
     """Run one way of doing it, day by day, and compare its last output."""
     write_files(project, {"pqflow.toml": way["config"], "models/report.sql": way["model"]})
@@ -74,10 +86,12 @@ def attempt(way: dict, project: Path) -> Outcome:
             write_files(project, day.get("files", {}))
             prepared = day
         succeeded, output = run_pqflow(project, args)
-        if not succeeded:
+        if not succeeded and not day.get("may_fail"):
             return failed(way, output, last=number == len(commands))
     if way.get("must_fail"):
         return Outcome("wrong", "no error")
+    if "query" in way:
+        return compare(way, read_published(project, way["query"], way.get("database")))
     return compare(way, read_report(project))
 
 
```

- [ ] **Write the cases**

`gaps/G01.toml`:

```toml
# Anna stays, Ben is deleted, Cem gets another name and Dora is new. SQLite numbers the rows of a table as they come, here
# by `id`. So Anna and Cem keep the numbers 1 and 3 only if nobody deleted all rows and wrote them again. For a web API, `./testbed run` counts what it gets.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "sqlite", connection = "exports/bi.db", table = "report" }
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed
-- pqflow: unique_key=id
-- pqflow: delete_missing=true
-- pqflow: sort_by=["id"]
SELECT id, name, changed FROM customers
'''
database = "exports/bi.db"
query = "SELECT rowid, id, name FROM report"
right = [["1", "a", "Anna"], ["3", "c", "Cemil"], ["4", "d", "Dora"]]

[[obvious.day]]
[obvious.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"data/customers.csv" = '''
id,name,changed
a,Anna,1
b,Ben,1
c,Cem,1
'''

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,name,changed
a,Anna,1
c,Cemil,2
d,Dora,2
'''
```

`gaps/G02.toml`:

```toml
# The same rows in two files.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = [{ type = "file", path = "exports/a.csv" }, { type = "file", path = "exports/b.csv" }]
'''
model = "SELECT * FROM customers"
query = "SELECT 'a', name FROM 'exports/a.csv' UNION ALL SELECT 'b', name FROM 'exports/b.csv'"
error = "publish: must look like"
right = [["a", "Anna"], ["b", "Anna"]]

[[obvious.day]]
files = { "data/customers.csv" = "id,name\n1,Anna\n" }

# A second model that only reads the first.
[detour]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "file", path = "exports/a.csv" }

[models.copy]
publish = { type = "file", path = "exports/b.csv" }
'''
model = "SELECT * FROM customers"
query = "SELECT 'a', name FROM 'exports/a.csv' UNION ALL SELECT 'b', name FROM 'exports/b.csv'"
right = [["a", "Anna"], ["b", "Anna"]]

[[detour.day]]
files = { "data/customers.csv" = "id,name\n1,Anna\n", "models/copy.sql" = "SELECT * FROM report" }
```

`gaps/G03.toml`:

```toml
# Orders and their lines go to one database. On the second day a line is broken, so its model fails. Then order 2 must not be there
# either: an order without lines looks like one that costs nothing. pqflow does end with an error, but the first table has changed.

[obvious]
config = '''
output_dir = "out"

[sources]
lines = "data/lines.csv"

[models.orders]
publish = { type = "sqlite", connection = "exports/bi.db", table = "orders" }

[models.report]
publish = { type = "sqlite", connection = "exports/bi.db", table = "lines" }
'''
model = "SELECT l.id, CAST(l.pieces AS BIGINT) AS pieces FROM lines l JOIN orders o ON o.id = l.id"
database = "exports/bi.db"
query = "SELECT 'order', id FROM orders UNION ALL SELECT 'line', id FROM lines"
right = [["order", "1"], ["line", "1"]]
wrong = [["order", "1"], ["order", "2"], ["line", "1"]]

[[obvious.day]]
[obvious.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"models/orders.sql" = "SELECT DISTINCT id FROM lines\n"
"data/lines.csv" = "id,pieces\n1,5\n"

[[obvious.day]]
may_fail = true
files = { "data/lines.csv" = "id,pieces\n1,5\n2,five\n" }

# Both in one table, with a column that says which. In the database a view for each makes two tables of it.
[detour]
config = '''
output_dir = "out"

[sources]
lines = "data/lines.csv"

[models.report]
publish = { type = "sqlite", connection = "exports/bi.db", table = "report" }
'''
model = '''
SELECT DISTINCT 'order' AS kind, id, CAST(NULL AS BIGINT) AS pieces FROM lines
UNION ALL
SELECT 'line' AS kind, id, CAST(pieces AS BIGINT) AS pieces FROM lines
'''
database = "exports/bi.db"
query = "SELECT kind, id FROM report"
right = [["order", "1"], ["line", "1"]]

[[detour.day]]
[detour.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"data/lines.csv" = "id,pieces\n1,5\n"

[[detour.day]]
may_fail = true
files = { "data/lines.csv" = "id,pieces\n1,5\n2,five\n" }
```

`gaps/G04.toml`:

```toml
# A file for Austria and one for Germany.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "file", path = "exports/customers.csv", partition_by = ["country"] }
'''
model = "SELECT * FROM customers"
query = "SELECT 'AT', name FROM 'exports/AT.csv' UNION ALL SELECT 'DE', name FROM 'exports/DE.csv'"
error = '"partition_by" does not apply to a file destination'
right = [["AT", "Anna"], ["DE", "Ben"]]

[[obvious.day]]
files = { "data/customers.csv" = "country,name\nAT,Anna\nDE,Ben\n" }

# A model for each country. Somebody has to add one for a new country. An Excel file can't be written at all.
[detour]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.at]
publish = { type = "file", path = "exports/AT.csv" }

[models.de]
publish = { type = "file", path = "exports/DE.csv" }
'''
model = "SELECT * FROM customers"
query = "SELECT 'AT', name FROM 'exports/AT.csv' UNION ALL SELECT 'DE', name FROM 'exports/DE.csv'"
right = [["AT", "Anna"], ["DE", "Ben"]]

[[detour.day]]
[detour.day.files]
"models/at.sql" = "SELECT * FROM report WHERE country = 'AT'\n"
"models/de.sql" = "SELECT * FROM report WHERE country = 'DE'\n"
"data/customers.csv" = "country,name\nAT,Anna\nDE,Ben\n"
```

`gaps/G05.toml`:

```toml
# The names of a country in one column.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "sqlite", connection = "exports/bi.db", table = "report" }
'''
model = "SELECT country, array_agg(name ORDER BY name) AS names FROM customers GROUP BY country"
database = "exports/bi.db"
query = "SELECT country, names FROM report"
error = "column 'names' has the type List(Utf8), which has no SQLite counterpart"
right = [["AT", "Anna"], ["DE", "Ben, Cem"]]

[[obvious.day]]
[obvious.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"data/customers.csv" = "country,name\nAT,Anna\nDE,Cem\nDE,Ben\n"

# As text. It is a list no more: a name with a comma in it looks like two.
[detour]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "sqlite", connection = "exports/bi.db", table = "report" }
'''
model = "SELECT country, array_to_string(array_agg(name ORDER BY name), ', ') AS names FROM customers GROUP BY country"
database = "exports/bi.db"
query = "SELECT country, names FROM report"
right = [["AT", "Anna"], ["DE", "Ben, Cem"]]

[[detour.day]]
[detour.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"data/customers.csv" = "country,name\nAT,Anna\nDE,Cem\nDE,Ben\n"
```

`gaps/G14.toml`:

```toml
# A source can log in with OAuth, and a destination can't. It takes a token, but one that runs out within the hour helps only a run that
# starts right after somebody fetched it. No server is needed to see this: pqflow refuses the setting.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report.publish]
type = "http"
url = "http://127.0.0.1:9/customers"
method = "post"
oauth = { token_url = "http://127.0.0.1:9/token", client_id = "etl", client_secret = "made up" }
'''
model = "SELECT * FROM customers"
error = '"oauth" does not apply to a http destination'
right = [["1", "Anna"]]

[[obvious.day]]
files = { "data/customers.csv" = "id,name\n1,Anna\n" }
```

`gaps/G15.toml`:

```toml
# Who bought for 100 or more is `gold`. The report is computed, so nothing says when a row changed. The CRM wants only what did: on the
# first day two rows, and on the second Ben, who has become gold.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "sqlite", connection = "exports/crm.db", table = "sent" }
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: unique_key=id
SELECT id, CASE WHEN euros >= 100 THEN 'gold' ELSE 'basic' END AS segment FROM customers
'''
database = "exports/crm.db"
query = "SELECT rowid, id, segment FROM sent"
error = "is incremental but sets no updated_at column"
right = [["1", "1", "gold"], ["2", "2", "basic"], ["3", "2", "gold"]]

[[obvious.day]]
[obvious.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"data/customers.csv" = "id,euros\n1,150\n2,50\n"

[[obvious.day]]
files = { "data/customers.csv" = "id,euros\n1,170\n2,120\n" }

# Each run adds all rows to a model, and a second one keeps the changes. That one only grows, and pqflow sends what a run added. A web
# API needs `only_new = true` for it.
[detour]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"

[models.report]
publish = { type = "sqlite", connection = "exports/crm.db", table = "sent" }
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed_at
-- pqflow: sort_by=["id"]
SELECT id, segment, seen_at AS changed_at
FROM (SELECT *, lag(segment) OVER (PARTITION BY id ORDER BY seen_at) AS before FROM seen) s
WHERE segment IS DISTINCT FROM before
'''
database = "exports/crm.db"
query = "SELECT rowid, id, segment FROM sent"
right = [["1", "1", "gold"], ["2", "2", "basic"], ["3", "2", "gold"]]

[[detour.day]]
[detour.day.files]
"exports/readme.txt" = "pqflow creates the database here, but not the folder.\n"
"models/seen.sql" = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=seen_at
SELECT id, CASE WHEN euros >= 100 THEN 'gold' ELSE 'basic' END AS segment, now() AS seen_at FROM customers
'''
"data/customers.csv" = "id,euros\n1,150\n2,50\n"

[[detour.day]]
files = { "data/customers.csv" = "id,euros\n1,170\n2,120\n" }
```

```diff
diff --git a/docs/design.md b/docs/design.md
index aa6cec9..2e20b37 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -235,11 +235,11 @@ nobody knows until it is built.
 
 | ID | Requirement | Expected | How we know |
 |---|---|---|---|
-| G01 | Only changed and deleted rows to a database and an API | native | docs |
-| G02 | One model to two destinations | workaround: a second model | docs |
-| G03 | Several tables that change together | gap | docs |
-| G04 | One file per country, or an Excel file | gap | docs |
-| G05 | Lists and structs to a database | gap: cast them first | docs |
+| G01 | Only changed and deleted rows to a database and an API | native, when the rows have a time of change. Those of the newest time are sent once more | tried |
+| G02 | One model to two destinations | workaround: a second model | tried |
+| G03 | Several tables that change together | **wrong**: when the second model fails, the first table has already changed. Put both into one table, and make a view of each part | tried |
+| G04 | One file per country, or an Excel file | workaround: a model for each country; no Excel | tried |
+| G05 | Lists and structs to a database | workaround: `array_to_string` | tried |
 | G06 | Go on after a crash | native | docs |
 | G07 | Two schedules at the same time | gap: one run per output folder | docs |
 | G08 | Billing is down, and other reports still arrive | open: nothing new starts after a failure | docs |
@@ -248,6 +248,8 @@ nobody knows until it is built.
 | G11 | Something before or after a run, such as a grant | gap | not in the docs |
 | G12 | Undo a run in object storage | gap: snapshots are local | docs |
 | G13 | Joins larger than memory | gap: the build side has to fit | docs |
+| G14 | Publish to a web API that wants OAuth | gap: a source can log in with it, a destination can't | tried |
+| G15 | Only the changed rows of a computed report | workaround: keep all rows of each run, and publish a list of the changes with `only_new` | tried |
 
 Change capture from a database log and streaming are out: issue 277 proposes not to do them. A19 tests a change log
 that something else has written to files.
diff --git a/requirements.toml b/requirements.toml
index d5fb218..b56ee64 100644
--- a/requirements.toml
+++ b/requirements.toml
@@ -343,15 +343,15 @@ expect = "workaround"
 
 [G03]
 title = "Several tables that change together"
-expect = "gap"
+expect = "wrong"
 
 [G04]
 title = "One file per country, or an Excel file"
-expect = "gap"
+expect = "workaround"
 
 [G05]
 title = "Lists and structs to a database"
-expect = "gap"
+expect = "workaround"
 
 [G06]
 title = "Go on after a crash"
@@ -385,3 +385,10 @@ expect = "gap"
 title = "Joins larger than memory"
 expect = "gap"
 
+[G14]
+title = "Publish to a web API that wants OAuth"
+expect = "gap"
+
+[G15]
+title = "Only the changed rows of a computed report"
+expect = "workaround"
```

- [ ] **Measure**

Run: `./testbed test && ./testbed gaps`
Expected: `Ran 174 tests`, `OK`, and `68 measured, 0 different from requirements.toml`. It writes `gaps.md` again:

```diff
diff --git a/gaps.md b/gaps.md
index 72181a5..c29948d 100644
--- a/gaps.md
+++ b/gaps.md
@@ -2,7 +2,7 @@
 
 Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.
 
-61 of 94 requirements are measured: 8 wrong, 10 gap, 15 workaround, 28 native.
+68 of 96 requirements are measured: 9 wrong, 11 gap, 19 workaround, 29 native.
 
 ## Wrong, without an error
 
@@ -16,6 +16,7 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | D09 | Reports that depend on today's date | [['1', 'false']] instead of [['1', 'true']] | [yes](gaps/D09.toml) | nandanthakur/pqflow#328 |
 | E16 | Tax on an amount, exact to the cent | [['2.97']] instead of [['2.98']] | [yes](gaps/E16.toml) | nandanthakur/pqflow#334 |
 | F07 | A misspelled part of `pqflow.toml` is an error | no error | - | nandanthakur/pqflow#327 |
+| G03 | Several tables that change together | [['line', '1'], ['order', '1'], ['order', '2']] instead of [['line', '1'], ['order', '1']] | [yes](gaps/G03.toml) | - |
 
 ## Gaps
 
@@ -31,6 +32,7 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | B13 | One rule used by many models | only supports a single SQL statement | - | - |
 | B15 | Whole-number keys that stay the same | cycle detected | - | - |
 | D06 | Late rows **and** merging by key | sets both lookback and unique_key | - | - |
+| G14 | Publish to a web API that wants OAuth | "oauth" does not apply to a http destination | - | - |
 
 ## Only with a detour
 
@@ -51,6 +53,10 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | E11 | The nearest shop | Invalid function 'st_distance' | [yes](gaps/E11.toml) | - |
 | E17 | Amounts of two models below each other, each in a column of its own | Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous | [yes](gaps/E17.toml) | nandanthakur/pqflow#335 |
 | F03 | Fail only when more than 1% is bad | error_if | [yes](gaps/F03.toml) | - |
+| G02 | One model to two destinations | publish: must look like | [yes](gaps/G02.toml) | - |
+| G04 | One file per country, or an Excel file | "partition_by" does not apply to a file destination | [yes](gaps/G04.toml) | - |
+| G05 | Lists and structs to a database | column 'names' has the type List(Utf8), which has no SQLite counterpart | [yes](gaps/G05.toml) | - |
+| G15 | Only the changed rows of a computed report | is incremental but sets no updated_at column | [yes](gaps/G15.toml) | - |
 
 ## Works
 
@@ -84,6 +90,7 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | E18 | Working hours between two times | the right rows | - | - |
 | E19 | Items by their share of the revenue (ABC) | the right rows | - | - |
 | F02 | Systems have to agree, within a tolerance | an error, as it should be | - | - |
+| G01 | Only changed and deleted rows to a database and an API | the right rows | - | - |
 
 ## Not measured yet
 
@@ -109,11 +116,6 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | F04 | Far fewer rows than on other days | gap |
 | F05 | Bad data never replaces the output | gap |
 | F06 | The run and the load time in each row | gap |
-| G01 | Only changed and deleted rows to a database and an API | native |
-| G02 | One model to two destinations | workaround |
-| G03 | Several tables that change together | gap |
-| G04 | One file per country, or an Excel file | gap |
-| G05 | Lists and structs to a database | gap |
 | G06 | Go on after a crash | native |
 | G07 | Two schedules at the same time | gap |
 | G08 | Billing is down, and other reports still arrive | open |
```

- [ ] **Commit**

```bash
git add check gaps gaps.md requirements.toml docs/design.md && git commit -m "feat: measure what reaches databases, files and web APIs"
```

### Task 2: ClickHouse, and a CRM that takes segments

- [ ] **Write the rules**, also those for the next tasks

```diff
diff --git a/docs/reports.md b/docs/reports.md
index 4e37da4..d7fe329 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -237,6 +237,27 @@ and `slowest_tenth_minutes` (the 90th percentile) are of the questions with an a
 
 The tills don't say a currency. The amounts of Zürich count as euros, as they do in `stg_till_sales`.
 
+## What leaves the company
+
+Everything here has the same rows as its model, after each run.
+
+**The dashboards** read ClickHouse: `net_revenue_per_day`, `budget`, `customers` and `tickets`, from `rep_net_revenue_per_day`, `rep_budget`,
+`rep_customers` and `stg_tickets`.
+
+**`export_orders`**: a file for the tax adviser of each country, `exports/orders_AT.csv` in S3 and the same for `CH`, `DE` and `NL`, with semicolons. One
+row per order that was paid and not paid back, by `order_id`. The country is that of the customer when they ordered, and `amount` is what the lines cost. An order
+of a guest has no country and is in no file.
+
+**The CRM** is told the `segment` of each contact, that of their person in `rep_customers`. It keeps it apart from its own `segment`, which people
+set by hand and which `rep_revenue_per_day` goes by.
+
+| Model | A row is | Rules |
+|---|---|---|
+| `segment_sightings` | a contact in a run | the only copy of what the segments were |
+| `crm_segments` | a change of a contact's segment, the first one included | `changed_at` is the time of the run that saw it. It only grows, and the CRM gets only what is new |
+
+The CRM may get a change twice, after a run that failed, and then goes by `changed_at`.
+
 ## Goods
 
 **What a piece costs.** What the order to the supplier says, in euros at the rate of the day on which the box came, rounded to four decimals. A higher
```

- [ ] **Write the tests**

```diff
diff --git a/world/tests/test_crm.py b/world/tests/test_crm.py
index e7b0c83..6cc6836 100644
--- a/world/tests/test_crm.py
+++ b/world/tests/test_crm.py
@@ -47,6 +47,26 @@ class Api(unittest.TestCase):
         self.assertIsNone(second["paging"]["after"])
         self.assertEqual(self.crm.sent, PAGE + 10)
 
+    def tell(self, *rows: tuple, token: str | None = None) -> None:
+        body = json.dumps([dict(zip(("contact_id", "segment", "changed_at"), row)) for row in rows]).encode()
+        headers = {"Authorization": f"Bearer {token or self.crm.write_token}"}
+        urlopen(Request(f"{self.crm.url}/segments", body, headers)).close()
+
+    def test_keeps_the_newest_segment_in_whatever_order_they_come(self):
+        self.tell((1, "loyal", "2026-07-02"), (1, "new", "2026-07-01"), (2, "best", "2026-07-01"))
+        self.assertEqual({key: segment for key, (segment, _) in self.crm.segments.items()}, {1: "loyal", 2: "best"})
+        self.assertEqual(self.crm.received, 3)
+
+    def test_takes_nothing_with_the_token_for_reading_or_when_it_is_busy(self):
+        self.assert_refused(lambda: self.tell((1, "new", ""), token=self.token()))
+        self.crm.is_busy = True
+        with self.assertRaises(HTTPError) as caught:
+            self.tell((1, "new", ""))
+        caught.exception.close()
+        self.assertEqual((caught.exception.code, self.crm.received), (429, 0))
+        self.tell((1, "new", ""))
+        self.assertEqual(self.crm.received, 1)
+
     def test_sends_only_what_changed_since_a_time(self):
         since = (START + timedelta(minutes=PAGE + 9)).strftime("%Y-%m-%dT%H:%M:%SZ")
         rows = self.get(self.token(), updated_since=since)["data"]
diff --git a/world/tests/test_s3.py b/world/tests/test_s3.py
index 0de5789..4d8e03a 100644
--- a/world/tests/test_s3.py
+++ b/world/tests/test_s3.py
@@ -18,6 +18,11 @@ class Buckets(unittest.TestCase):
                 self.send_response(403 if b"refuse" in body else 200)
                 self.end_headers()
 
+            def do_GET(self):
+                self.send_response(200 if self.path.endswith("/a") else 404)
+                self.end_headers()
+                self.wfile.write(b"content")
+
             def log_message(self, *_):
                 pass
 
@@ -36,6 +41,11 @@ class Buckets(unittest.TestCase):
         self.assertIn("Credential=key/", authorization)
         self.assertNotIn("never sent", authorization)
 
+    def test_gets_a_file(self):
+        self.assertEqual(self.bucket.get("exports/a"), b"content")
+        with self.assertRaisesRegex(RuntimeError, "GET /halden/exports/b: 404"):
+            self.bucket.get("exports/b")
+
     def test_a_refusal_is_an_error(self):
         with self.assertRaisesRegex(RuntimeError, "403"):
             self.bucket.put("a", b"refuse")
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `AttributeError: 'Crm' object has no attribute 'write_token'` and `AttributeError: 'Bucket' object has no attribute 'get'`

- [ ] **Take segments, get files, and start ClickHouse**

```diff
diff --git a/world/crm.py b/world/crm.py
index ddd3fcb..5d0f96b 100644
--- a/world/crm.py
+++ b/world/crm.py
@@ -12,27 +12,42 @@ from world.company import Contact
 PAGE = 500
 # So few that a token runs out while the contacts are read.
 REQUESTS_PER_TOKEN = 3
+MOST_SEGMENTS = 1000  # in one request
 
 
 class Crm:
-    """`contacts` is what it holds; `sent` counts the contacts that it gave out."""
+    """`contacts` is what it holds; `sent` counts the contacts that it gave out.
+
+    `segments` is what it was told about them, and `received` counts how often. It is busy once when `is_busy` is set.
+    Writing needs a token that doesn't run out.
+    """
 
     def __init__(self, port: int = 0) -> None:
         self.contacts: dict[int, Contact] = {}
         self.sent = 0
         self.client_id, self.client_secret = "halden-etl", secrets.token_hex(16)
         self.tokens: dict[str, int] = {}
+        self.write_token = secrets.token_hex(16)
+        self.segments: dict[int, tuple[str, str]] = {}  # with the time of the change
+        self.received, self.is_busy = 0, False
         crm = self
 
         class Handler(BaseHTTPRequestHandler):
             def do_POST(self) -> None:
-                form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
+                body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
+                if self.path == "/segments":
+                    self.answer(*crm.take(self.token, json.loads(body)))
+                    return
+                form = parse_qs(body)
                 self.answer(*crm.log_in({name: values[0] for name, values in form.items()}))
 
+            @property
+            def token(self) -> str:
+                return self.headers.get("Authorization", "").removeprefix("Bearer ")
+
             def do_GET(self) -> None:
-                token = self.headers.get("Authorization", "").removeprefix("Bearer ")
                 query = {name: values[0] for name, values in parse_qs(urlsplit(self.path).query).items()}
-                self.answer(*crm.page(token, query))
+                self.answer(*crm.page(self.token, query))
 
             def answer(self, status: int, body: dict) -> None:
                 data = json.dumps(body).encode()
@@ -64,6 +79,22 @@ class Crm:
         self.tokens[token] = REQUESTS_PER_TOKEN
         return 200, {"access_token": token, "token_type": "Bearer", "expires_in": 3600}
 
+    def take(self, token: str, rows: list[dict]) -> tuple[int, dict]:
+        """The newest change of a contact counts, in whatever order they come."""
+        if token != self.write_token:
+            return 401, {"error": "invalid_token"}
+        if len(rows) > MOST_SEGMENTS:
+            return 413, {"error": "too many rows"}
+        if self.is_busy:
+            self.is_busy = False
+            return 429, {"error": "too many requests"}
+        self.received += len(rows)
+        for row in rows:
+            _, known = self.segments.get(row["contact_id"], ("", ""))
+            if row["changed_at"] >= known:
+                self.segments[row["contact_id"]] = row["segment"], row["changed_at"]
+        return 200, {}
+
     def page(self, token: str, query: dict[str, str]) -> tuple[int, dict]:
         if self.tokens.get(token, 0) == 0:
             return 401, {"error": "invalid_token"}
diff --git a/world/s3.py b/world/s3.py
index 0b50584..7fcff5c 100644
--- a/world/s3.py
+++ b/world/s3.py
@@ -1,4 +1,4 @@
-"""A bucket in an S3 server: enough of the protocol to create it and to put files into it."""
+"""A bucket in an S3 server: enough of the protocol to create it, to put files into it and to get them."""
 
 import hashlib
 import hmac
@@ -19,31 +19,35 @@ class Bucket:
     secret: str
 
     def create(self) -> None:
-        self._put(f"/{self.name}", b"")
+        self._request("PUT", f"/{self.name}")
 
     def put(self, path: str, body: bytes) -> None:
-        self._put(f"/{self.name}/{path}", body)
+        self._request("PUT", f"/{self.name}/{path}", body)
 
-    def _put(self, path: str, body: bytes) -> None:
+    def get(self, path: str) -> bytes:
+        return self._request("GET", f"/{self.name}/{path}")
+
+    def _request(self, method: str, path: str, body: bytes = b"") -> bytes:
         path = quote(path)
-        headers = signed(self.host, path, body, self.key, self.secret, datetime.now(timezone.utc))
+        headers = signed(method, self.host, path, body, self.key, self.secret, datetime.now(timezone.utc))
         connection = HTTPConnection(self.host, timeout=30)
         try:
-            connection.request("PUT", path, body, headers)
+            connection.request(method, path, body, headers)
             response = connection.getresponse()
-            answer = response.read().decode()
+            answer = response.read()
         finally:
             connection.close()
         if response.status != 200:
-            raise RuntimeError(f"PUT {path}: {response.status} {answer}")
+            raise RuntimeError(f"{method} {path}: {response.status} {answer.decode()}")
+        return answer
 
 
-def signed(host: str, path: str, body: bytes, key: str, secret: str, now: datetime) -> dict[str, str]:
-    """The headers of a PUT, with version 4 of Amazon's signature."""
+def signed(method: str, host: str, path: str, body: bytes, key: str, secret: str, now: datetime) -> dict[str, str]:
+    """The headers of a request, with version 4 of Amazon's signature."""
     content = hashlib.sha256(body).hexdigest()
     headers = {"host": host, "x-amz-content-sha256": content, "x-amz-date": f"{now:%Y%m%dT%H%M%SZ}"}
     names = ";".join(headers)
-    request = "\n".join(["PUT", path, "", *(f"{name}:{value}" for name, value in headers.items()), "", names, content])
+    request = "\n".join([method, path, "", *(f"{name}:{value}" for name, value in headers.items()), "", names, content])
     scope = f"{now:%Y%m%d}/{REGION}/s3/aws4_request"
     to_sign = "\n".join([ALGORITHM, headers["x-amz-date"], scope, hashlib.sha256(request.encode()).hexdigest()])
     signing_key = f"AWS4{secret}".encode()
```

`world/clickhouse.py`:

```python
"""The dashboards' database, over its HTTP interface. It answers in Parquet, so DuckDB reads it like what pqflow wrote."""

from http.client import HTTPConnection
from urllib.parse import urlencode

HOST = "clickhouse:8123"
DATABASE = "reports"
# The network has no way in or out, so there is no password.
URL = f"clickhouse://default:@{HOST}/{DATABASE}?sslmode=disable"


def execute(query: str, database: str = DATABASE) -> bytes:
    connection = HTTPConnection(HOST, timeout=30)
    try:
        connection.request("POST", "/?" + urlencode({"database": database}), query.encode())
        response = connection.getresponse()
        answer = response.read()
    finally:
        connection.close()
    if response.status != 200:
        raise RuntimeError(f"{query}: {answer.decode()}")
    return answer


def create() -> None:
    execute(f"CREATE DATABASE {DATABASE}", database="default")


def table(name: str) -> bytes:
    return execute(f"SELECT * FROM {name} FORMAT Parquet")
```

```diff
diff --git a/compose.yml b/compose.yml
index 820a174..fbb9f16 100644
--- a/compose.yml
+++ b/compose.yml
@@ -80,6 +80,20 @@ services:
       interval: 1s
       retries: 60
 
+  # The dashboards read from here.
+  clickhouse:
+    image: clickhouse/clickhouse-server:26.12
+    environment:
+      # No password, as for Postgres. Otherwise the image lets nobody in from outside.
+      CLICKHOUSE_SKIP_USER_SETUP: "1"
+    tmpfs: /var/lib/clickhouse
+    mem_limit: 1g
+    healthcheck:
+      # Over the network: while the image sets itself up, the server only listens on localhost.
+      test: ["CMD", "clickhouse", "client", "--host", "clickhouse", "--query", "SELECT 1"]
+      interval: 1s
+      retries: 60
+
 networks:
   default:
     internal: true
```

- [ ] **See everything pass**

Run: `./testbed test && ./testbed run`
Expected: `Ran 177 tests`, `OK`, and `Everything is right`. The first run gets the image of ClickHouse

- [ ] **Commit**

```bash
git add docs/reports.md world compose.yml && git commit -m "feat: add ClickHouse, and a CRM that takes segments"
```

### Task 3: The right answers

- [ ] **Write the tests**

`world/tests/test_exports.py`:

```python
import unittest
from datetime import date
from decimal import Decimal

from world.company import State
from world.exports import Segments, as_text, from_csv, right
from world.identity import CRM

DAY = date(2026, 7, 1)


def line(order: int, number: int, country: str | None, euros: str) -> tuple:
    return (order, number, DAY, 1, country, None, "HO-0001", 1, Decimal(euros), Decimal(0))


def order(number: int, paid: int, refunded: int = 0) -> tuple:
    return (number, 1, "paid", Decimal(paid), Decimal(refunded))


class Files(unittest.TestCase):
    def test_a_country_has_its_orders_that_were_paid_and_kept(self):
        found = right({
            "fct_orders": [order(1, 5), order(2, 5), order(3, 5, 5), order(4, 0), order(5, 5)],
            "fct_order_lines": [
                line(2, 1, "AT", "1.10"), line(2, 2, "AT", "2.20"), line(1, 1, "AT", "5.00"),
                line(3, 1, "AT", "5"), line(4, 1, "AT", "5"), line(5, 1, None, "5"),
            ],
        })
        self.assertEqual([(row[0], str(row[-1])) for row in found["export_orders_at"]], [(1, "5.00"), (2, "3.30")])
        self.assertEqual((found["export_orders_ch"], len(found["export_orders"])), ([], 2))

    def test_the_text_of_a_file(self):
        body = b"order_id;ordered_on;country;postcode;amount\n1;2026-07-01;AT;;5.00\n"
        self.assertEqual(from_csv(body), as_text([(1, DAY, "AT", None, Decimal("5.00"))]))
        with self.assertRaisesRegex(RuntimeError, "header"):
            from_csv(b"id\n1\n")


class TheCrm(unittest.TestCase):
    def test_has_to_know_only_what_changed(self):
        state = State({}, {}, {}, {1: None, 2: None})
        persons, segments = {CRM + 1: 10, CRM + 2: 20}, Segments()
        days = [[(10, "new"), (20, "best")], [(10, "loyal"), (20, "best")], [(10, "loyal"), (20, "best")]]
        self.assertEqual([segments.see(day, state, persons, rows) for day, rows in enumerate(days)], [2, 1, 0])
        self.assertEqual(segments.now, {1: "loyal", 2: "best"})
        self.assertEqual(segments.changes, [(1, "new", 0), (2, "best", 0), (1, "loyal", 1)])
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.exports'`

- [ ] **Follow the rules in Python**

`world/exports.py`:

```python
"""What leaves the company, by the rules in docs/reports.md: a file of orders for each country, and the segments for the CRM."""

import csv
import io
from dataclasses import dataclass, field

from world.company import State
from world.identity import CRM

COUNTRIES = ("AT", "CH", "DE", "NL")
HEADER = ["order_id", "ordered_on", "country", "postcode", "amount"]
Models = dict[str, list[tuple]]


def right(models: Models) -> Models:
    """`models` has the right rows of the models below these."""
    kept = {row[0] for row in models["fct_orders"] if row[-2] > row[-1]}
    found = {}
    for order, _, day, _, country, postcode, _, _, amount, _ in models["fct_order_lines"]:
        if order in kept and country:
            *_, so_far = found.get(order, (0,))
            found[order] = (order, day, country, postcode, so_far + amount)
    rows = [found[order] for order in sorted(found)]
    of_country = {country: [row for row in rows if row[2] == country] for country in COUNTRIES}
    return {"export_orders": rows} | {f"export_orders_{name.lower()}": found for name, found in of_country.items()}


def path(country: str) -> str:
    return f"exports/orders_{country}.csv"


def from_csv(body: bytes) -> list[tuple]:
    """The rows as text, without the header, which has to be right too."""
    header, *rows = csv.reader(io.StringIO(body.decode("utf-8")), delimiter=";")
    if header != HEADER:
        raise RuntimeError(f"the header is {header}")
    return [tuple(row) for row in rows]


def as_text(rows: list[tuple]) -> list[tuple]:
    return [tuple("" if value is None else str(value) for value in row) for row in rows]


@dataclass
class Segments:
    """What the CRM has to know of each contact, and every change of it with the number of its day."""

    now: dict[int, str] = field(default_factory=dict)
    changes: list[tuple] = field(default_factory=list)

    def see(self, day: int, state: State, persons: dict[int, int], customers: list[tuple]) -> int:
        """`customers` has the right rows of rep_customers. Returns how many contacts have another segment than before."""
        of_person = {row[0]: row[-1] for row in customers}
        now = {contact: of_person[persons[CRM + contact]] for contact in state.contacts}
        changed = [(contact, segment, day) for contact, segment in now.items() if self.now.get(contact) != segment]
        self.now = now
        self.changes += changed
        return len(changed)
```

- [ ] **See them pass**

Run: `./testbed test`
Expected: `Ran 180 tests`, `OK`

- [ ] **Commit**

```bash
git add world && git commit -m "feat: work out the right files and the right changes for the CRM"
```

### Task 4: Publish, and compare every destination

- [ ] **Compare them first**

```diff
diff --git a/check/play.py b/check/play.py
index 5938b39..c4c8633 100644
--- a/check/play.py
+++ b/check/play.py
@@ -15,7 +15,10 @@ from pathlib import Path
 import duckdb
 import psycopg
 
-from world import company, customers, earned, goods, identity, members, money, planning, service, shelves, store, support, visits
+from world import (
+    clickhouse, company, customers, earned, exports, goods, identity, members, money, planning,
+    service, shelves, store, support, visits,
+)
 from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.billing import Billing, BillingApi
@@ -34,6 +37,13 @@ SERVER = "postgres://postgres@postgres:5432"
 S3_HOST = "s3:9000"
 SEED, LAST_DAY = 1, 1
 SHOWN = 5
+# The models that are copied to the dashboards, and their tables.
+DASHBOARDS = {
+    "rep_net_revenue_per_day": "net_revenue_per_day",
+    "rep_budget": "budget",
+    "rep_customers": "customers",
+    "stg_tickets": "tickets",
+}
 # Of all pairs of records of the same person, and of all pairs that the model found.
 MOST_MISSED, MOST_WRONG = 0.10, 0.03
 CREATE_VIEWS = ["python", "create_views.py"]
@@ -93,6 +103,34 @@ def from_postgres() -> Rows:
         return connection.execute("SELECT day, segment, orders, revenue FROM revenue_per_day").fetchall()
 
 
+def from_clickhouse(table: str) -> Rows:
+    path = WORK / f"dashboards-{table}.parquet"
+    path.write_bytes(clickhouse.table(table))
+    # It says that its times are in UTC, and the models don't.
+    query = "SELECT * FROM read_parquet(?)"
+    connection = duckdb.connect()
+    connection.execute("SET TimeZone = 'UTC'")
+    zoned = [name for name, kind, *_ in connection.execute(f"DESCRIBE {query}", [str(path)]).fetchall() if "ZONE" in kind]
+    if zoned:
+        query = f"SELECT * REPLACE ({', '.join(f'CAST({name} AS TIMESTAMP) AS {name}' for name in zoned)}) FROM read_parquet(?)"
+    return connection.execute(query, [str(path)]).fetchall()
+
+
+def destinations_are_right(right: dict[str, Rows], bucket: Bucket, crm: Crm, segments: exports.Segments, changed: int) -> bool:
+    """What pqflow published, read where it is, and that the CRM got only what changed."""
+    good = True
+    for model, table in DASHBOARDS.items():
+        good &= is_right(f"dashboards: {table}", right[model], from_clickhouse(table))
+    for country in exports.COUNTRIES:
+        path = exports.path(country)
+        found = exports.from_csv(bucket.get(path))
+        good &= is_right(path, exports.as_text(right[f"export_orders_{country.lower()}"]), found)
+    there = [(contact, segment) for contact, (segment, _) in crm.segments.items()]
+    good &= is_right("CRM: segments", list(segments.now.items()), there)
+    print(f"  {'✓' if crm.received == changed else '✗'} CRM: {crm.received:,} segments received, {changed:,} have changed")
+    return good and crm.received == changed
+
+
 def with_days(rows: Rows, starts: list[datetime]) -> Rows:
     """The history of the products has the times of runs. Instead of each, the number of the day whose run it was."""
 
@@ -145,6 +183,8 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
         "CRM_URL": crm.url,
         "CRM_CLIENT_ID": crm.client_id,
         "CRM_CLIENT_SECRET": crm.client_secret,
+        "CRM_WRITE_TOKEN": crm.write_token,
+        "DASHBOARDS_URL": clickhouse.URL,
         "RATES_URL": bank.url,
         "BILLING_URL": billing.url,
         "BILLING_TOKEN": billing.token,
@@ -160,7 +200,8 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
         server.execute("CREATE DATABASE store")
         server.execute("CREATE DATABASE reports")
     bucket.create()
-    dimensions, starts = Dimensions(), []
+    clickhouse.create()
+    dimensions, segments, starts = Dimensions(), exports.Segments(), []
     states, payments = company.days(SEED, LAST_DAY), Payments(SEED)
     files = Files(WORK / "incoming", bucket.put, SEED, list(states[-1].orders.values()))
     good = True
@@ -173,7 +214,7 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             billing.billing.work(company.dates(day), now)
             changed = store.load(connection, before, now, paid)
             changed |= databases.work(day, company.dates(day), before, now, paid, billing.billing)
-            crm.contacts, crm.sent = now.contacts, 0
+            crm.contacts, crm.sent, crm.received, crm.is_busy = now.contacts, 0, 0, True
             desk.tickets, desk.requests = support.tickets(SEED, day), 0
             # The carrier has what was paid by the evening before.
             new = files.arrive(company.dates(day), before or now)
@@ -209,18 +250,24 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             right |= members.right(today, billing.billing)
             right |= service.right(today, now, desk.tickets, persons)
             right |= customers.right(today, persons, right) | planning.right(today, right) | shelves.right(right)
+            right |= exports.right(right)
+            changed = segments.see(day, now, persons, right["rep_customers"])
+            right["crm_segments"] = segments.changes
             for model, rows in right.items():
                 found = from_parquet(model)
-                good &= is_right(model, rows, with_days(found, starts) if model == "dim_product" else found)
+                good &= is_right(model, rows, with_days(found, starts) if model in ("dim_product", "crm_segments") else found)
             good &= finds_the_persons(identity.truth(SEED, now, billing.billing, desk.tickets))
             good &= is_right("rep_revenue_per_day", report, from_parquet("rep_revenue_per_day"))
             good &= is_right("published", report, from_postgres())
+            good &= destinations_are_right(right, bucket, crm, segments, changed)
+            crm.received = 0
             # A scheduler that runs twice must not count anything twice, or build again what hasn't changed.
             execute(environment, day, *PREPARE)
             execute(environment, day, *FETCH)
             execute(environment, day, "pqflow", "run", "--results", "../.work/results.json")
             good &= has_skipped(READS_FILES)
             good &= is_right("published, after a second run", report, from_postgres())
+            good &= destinations_are_right(right, bucket, crm, segments, 0)
             before = now
     return good
 
```

- [ ] **See it fail**

Run: `./testbed run`
Expected: it stops on day 0, as there is no `export_orders.parquet`

- [ ] **Add the models, and publish**

`project/models/exports/export_orders.sql`:

```sql
-- pqflow: sort_by=["order_id"]
-- The orders of customers that were paid and not paid back, for the tax adviser of each country. The country is that of the customer when
-- they ordered. A guest has none.
SELECT l.order_id, l.day AS ordered_on, l.country, l.postcode, CAST(sum(l.amount) AS DECIMAL(14, 2)) AS amount
FROM fct_order_lines l
JOIN fct_orders o ON o.order_id = l.order_id
WHERE o.paid > o.refunded AND l.country IS NOT NULL
GROUP BY l.order_id, l.day, l.country, l.postcode
```

`project/models/exports/export_orders_at.sql`:

```sql
-- pqflow: sort_by=["order_id"]
-- G04: pqflow writes one file per model, so each country is a model. The test every_country_has_a_file finds a new one.
SELECT * FROM export_orders WHERE country = 'AT'
```

`project/models/exports/export_orders_ch.sql`:

```sql
-- pqflow: sort_by=["order_id"]
-- G04: see export_orders_at.sql.
SELECT * FROM export_orders WHERE country = 'CH'
```

`project/models/exports/export_orders_de.sql`:

```sql
-- pqflow: sort_by=["order_id"]
-- G04: see export_orders_at.sql.
SELECT * FROM export_orders WHERE country = 'DE'
```

`project/models/exports/export_orders_nl.sql`:

```sql
-- pqflow: sort_by=["order_id"]
-- G04: see export_orders_at.sql.
SELECT * FROM export_orders WHERE country = 'NL'
```

`project/models/exports/segment_sightings.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=seen_at
-- pqflow: unique_key=contact_id
-- pqflow: keep_history=true
-- G15: a segment is computed, so nothing says when it changed. Each run adds those of all contacts, and crm_segments looks for the
-- changes, as with product_sightings.
SELECT now() AS seen_at, i.record_id - 3000000000 AS contact_id, c.segment
FROM customer_identity i
JOIN rep_customers c ON c.person_id = i.person_id
WHERE i.system = 'crm'
```

`project/models/exports/crm_segments.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed_at
-- Every change of a contact's segment. It only grows, and pqflow sends the CRM only what a run added.
WITH seen AS (
  SELECT contact_id, segment, seen_at, lag(segment) OVER (PARTITION BY contact_id ORDER BY seen_at) AS before
  FROM segment_sightings
)
SELECT contact_id, segment, seen_at AS changed_at
FROM seen
WHERE segment IS DISTINCT FROM before
```

`project/data_tests/every_country_has_a_file.sql`:

```sql
-- An order from a country without a model of its own would be in no file.
SELECT country, count(*) AS orders
FROM export_orders
WHERE country NOT IN ('AT', 'CH', 'DE', 'NL')
GROUP BY country
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 2c713af..3f4213a 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -6,6 +6,7 @@ reports = { type = "postgres", connection = "${REPORTS_URL}" }
 warehouse = { type = "mysql", connection = "${WAREHOUSE_URL}" }
 finance = { type = "mssql", connection = "${FINANCE_URL}" }
 catalogue = { type = "mongodb", connection = "${CATALOGUE_URL}" }
+dashboards = { type = "clickhouse", connection = "${DASHBOARDS_URL}" }
 
 [sources]
 store_customers = { connection = "store", table = "customers" }
@@ -154,6 +155,36 @@ updated_at = "timestamp"
 [models.rep_revenue_per_day]
 publish = { connection = "reports", table = "revenue_per_day" }
 
+# All rows are sent, but for the tickets: those have a key and a time, so only the changed ones are.
+[models.rep_net_revenue_per_day]
+publish = { connection = "dashboards", table = "net_revenue_per_day" }
+
+[models.rep_budget]
+publish = { connection = "dashboards", table = "budget" }
+
+[models.rep_customers]
+publish = { connection = "dashboards", table = "customers" }
+
+[models.stg_tickets]
+publish = { connection = "dashboards", table = "tickets" }
+
+# With semicolons, as Excel wants them in these countries.
+[models.export_orders_at]
+publish = { type = "file", path = "s3://halden/exports/orders_AT.csv", delimiter = ";" }
+
+[models.export_orders_ch]
+publish = { type = "file", path = "s3://halden/exports/orders_CH.csv", delimiter = ";" }
+
+[models.export_orders_de]
+publish = { type = "file", path = "s3://halden/exports/orders_DE.csv", delimiter = ";" }
+
+[models.export_orders_nl]
+publish = { type = "file", path = "s3://halden/exports/orders_NL.csv", delimiter = ";" }
+
+# G14: the CRM's own login is OAuth, which publishing doesn't have. It also takes a token that doesn't run out.
+[models.crm_segments]
+publish = { type = "http", url = "${CRM_URL}/segments", method = "post", only_new = true, token = "${CRM_WRITE_TOKEN}" }
+
 [tests.stg_store_customers]
 customer_id = ["not_null", "unique"]
 
@@ -252,6 +283,13 @@ minutes = ["not_null", { range = { min = 0 } }]
 person_id = ["not_null", "unique"]
 segment = ["not_null", { accepted_values = ["no order", "best", "new", "at risk", "asleep", "loyal", "occasional"] }]
 
+[tests.export_orders]
+order_id = ["not_null", "unique"]
+
+[tests.crm_segments]
+contact_id = ["not_null", { relationships = { table = "stg_crm_contacts", column = "contact_id" } }]
+segment = ["not_null"]
+
 [tests.rep_budget]
 budget = ["not_null"]
 
```

- [ ] **See everything pass**

Run: `./testbed run`
Expected, with exit code 0 (the times differ, and by a few also the number of requests to support):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 18615 payments, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 15642 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.6s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.1s
  ✓ python fetch_messages.py ../.work/prepared/messages  4.9s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  6.4s
    the CRM sent 4025 of 4025 contacts, billing was asked 23 times
  ✓ skipped: nothing
  ✓ pqflow test  1.8s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,418 rows, 0 different
  ✓ stg_shipments: 18,005 rows, 0 different
  ✓ stg_shipment_events: 35,918 rows, 0 different
  ✓ stg_freight_charges: 25,620 rows, 0 different
  ✓ stg_clicks: 201,554 rows, 0 different
  ✓ stg_exchange_rates: 780 rows, 0 different
  ✓ stg_ad_costs: 1,638 rows, 0 different
  ✓ stg_stock: 397 rows, 0 different
  ✓ stg_stock_movements: 49,944 rows, 0 different
  ✓ stg_receipts: 3,386 rows, 0 different
  ✓ stg_accounts: 14 rows, 0 different
  ✓ stg_cost_centres: 7 rows, 0 different
  ✓ stg_postings: 15,642 rows, 0 different
  ✓ stg_purchase_orders: 3,434 rows, 0 different
  ✓ stg_supplier_invoices: 3,386 rows, 0 different
  ✓ stg_products: 167 rows, 0 different
  ✓ stg_product_variants: 400 rows, 0 different
  ✓ stg_memberships: 728 rows, 0 different
  ✓ stg_plan_changes: 180 rows, 0 different
  ✓ stg_membership_invoices: 1,058 rows, 0 different
  ✓ stg_refunds: 174 rows, 0 different
  ✓ stg_tickets: 1,092 rows, 0 different
  ✓ stg_ticket_messages: 4,362 rows, 0 different
  ✓ stg_store_payments: 18,615 rows, 0 different
  ✓ person_records: 10,845 rows, 0 different
  ✓ customer_identity: 10,845 rows, 0 different
  ✓ dim_person: 5,229 rows, 0 different
  ✓ dim_customer: 5,000 rows, 0 different
  ✓ dim_product: 400 rows, 0 different
  ✓ dim_account: 14 rows, 0 different
  ✓ dim_date: 735 rows, 0 different
  ✓ fx_daily: 1,647 rows, 0 different
  ✓ fct_order_lines: 50,130 rows, 0 different
  ✓ fct_orders: 20,000 rows, 0 different
  ✓ fct_payments: 19,847 rows, 0 different
  ✓ fct_ledger: 15,642 rows, 0 different
  ✓ rep_net_revenue_per_day: 546 rows, 0 different
  ✓ rep_ledger_check: 1,086 rows, 0 different
  ✓ fct_stock_layers: 4,815 rows, 0 different
  ✓ fct_average_cost: 49,944 rows, 0 different
  ✓ fct_stock_movements: 49,944 rows, 0 different
  ✓ fct_daily_stock: 218,400 rows, 0 different
  ✓ fct_shipped_lines: 45,129 rows, 0 different
  ✓ rep_stock_outs: 432 rows, 0 different
  ✓ rep_gross_margin: 72 rows, 0 different
  ✓ rep_supplier_invoices: 3,386 rows, 0 different
  ✓ fct_earned_revenue: 218,712 rows, 0 different
  ✓ rep_deferred_revenue: 91 rows, 0 different
  ✓ rep_revenue_to_come: 12 rows, 0 different
  ✓ fct_sessions: 57,649 rows, 0 different
  ✓ fct_campaign_credit: 10,638 rows, 0 different
  ✓ rep_marketing_return: 90 rows, 0 different
  ✓ fct_membership_months: 1,181 rows, 0 different
  ✓ rep_membership_bridge: 3 rows, 0 different
  ✓ fct_answers: 2,183 rows, 0 different
  ✓ rep_service_level: 90 rows, 0 different
  ✓ rep_customers: 5,229 rows, 0 different
  ✓ rep_budget: 69 rows, 0 different
  ✓ rep_slow_stock: 400 rows, 0 different
  ✓ export_orders: 14,949 rows, 0 different
  ✓ export_orders_at: 2,631 rows, 0 different
  ✓ export_orders_ch: 2,664 rows, 0 different
  ✓ export_orders_de: 7,195 rows, 0 different
  ✓ export_orders_nl: 2,459 rows, 0 different
  ✓ crm_segments: 4,025 rows, 0 different
  ✓ customer_identity: 8,952 pairs of the same person, 775 missed, 136 wrong
  ✓ rep_revenue_per_day: 2,701 rows, 0 different
  ✓ published: 2,701 rows, 0 different
  ✓ dashboards: net_revenue_per_day: 546 rows, 0 different
  ✓ dashboards: budget: 69 rows, 0 different
  ✓ dashboards: customers: 5,229 rows, 0 different
  ✓ dashboards: tickets: 1,092 rows, 0 different
  ✓ exports/orders_AT.csv: 2,631 rows, 0 different
  ✓ exports/orders_CH.csv: 2,664 rows, 0 different
  ✓ exports/orders_DE.csv: 7,195 rows, 0 different
  ✓ exports/orders_NL.csv: 2,459 rows, 0 different
  ✓ CRM: segments: 4,025 rows, 0 different
  ✓ CRM: 4,025 segments received, 4,025 have changed
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  2.7s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,701 rows, 0 different
  ✓ dashboards: net_revenue_per_day: 546 rows, 0 different
  ✓ dashboards: budget: 69 rows, 0 different
  ✓ dashboards: customers: 5,229 rows, 0 different
  ✓ dashboards: tickets: 1,092 rows, 0 different
  ✓ exports/orders_AT.csv: 2,631 rows, 0 different
  ✓ exports/orders_CH.csv: 2,664 rows, 0 different
  ✓ exports/orders_DE.csv: 7,195 rows, 0 different
  ✓ exports/orders_NL.csv: 2,459 rows, 0 different
  ✓ CRM: segments: 4,025 rows, 0 different
  ✓ CRM: 0 segments received, 0 have changed
Day 1: 35 customers, 65 orders, 84 order_lines, 56 payments, 7 products, 73 movements, 5 receipts, 1 items out of stock, 46 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
    support was asked 9 times for 1094 tickets
  ✓ pqflow run --test --results ../.work/results.json  6.4s
    the CRM sent 31 of 4035 contacts, billing was asked 11 times
  ✓ skipped: dim_date, stg_budget, stg_plans
  ✓ pqflow test  1.8s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,520 rows, 0 different
  ✓ stg_shipments: 18,034 rows, 0 different
  ✓ stg_shipment_events: 35,983 rows, 0 different
  ✓ stg_freight_charges: 27,108 rows, 0 different
  ✓ stg_clicks: 201,820 rows, 0 different
  ✓ stg_exchange_rates: 782 rows, 0 different
  ✓ stg_ad_costs: 1,641 rows, 0 different
  ✓ stg_stock: 398 rows, 0 different
  ✓ stg_stock_movements: 50,017 rows, 0 different
  ✓ stg_receipts: 3,391 rows, 0 different
  ✓ stg_accounts: 14 rows, 0 different
  ✓ stg_cost_centres: 7 rows, 0 different
  ✓ stg_postings: 15,688 rows, 0 different
  ✓ stg_purchase_orders: 3,437 rows, 0 different
  ✓ stg_supplier_invoices: 3,391 rows, 0 different
  ✓ stg_products: 167 rows, 0 different
  ✓ stg_product_variants: 400 rows, 0 different
  ✓ stg_memberships: 736 rows, 0 different
  ✓ stg_plan_changes: 182 rows, 0 different
  ✓ stg_membership_invoices: 1,076 rows, 0 different
  ✓ stg_refunds: 175 rows, 0 different
  ✓ stg_tickets: 1,094 rows, 0 different
  ✓ stg_ticket_messages: 4,369 rows, 0 different
  ✓ stg_store_payments: 18,671 rows, 0 different
  ✓ person_records: 10,875 rows, 0 different
  ✓ customer_identity: 10,875 rows, 0 different
  ✓ dim_person: 5,238 rows, 0 different
  ✓ dim_customer: 5,025 rows, 0 different
  ✓ dim_product: 410 rows, 0 different
  ✓ dim_account: 14 rows, 0 different
  ✓ dim_date: 735 rows, 0 different
  ✓ fx_daily: 1,650 rows, 0 different
  ✓ fct_order_lines: 50,214 rows, 0 different
  ✓ fct_orders: 20,040 rows, 0 different
  ✓ fct_payments: 19,922 rows, 0 different
  ✓ fct_ledger: 15,688 rows, 0 different
  ✓ rep_net_revenue_per_day: 547 rows, 0 different
  ✓ rep_ledger_check: 1,091 rows, 0 different
  ✓ fct_stock_layers: 4,827 rows, 0 different
  ✓ fct_average_cost: 50,017 rows, 0 different
  ✓ fct_stock_movements: 50,017 rows, 0 different
  ✓ fct_daily_stock: 218,800 rows, 0 different
  ✓ fct_shipped_lines: 45,190 rows, 0 different
  ✓ rep_stock_outs: 433 rows, 0 different
  ✓ rep_gross_margin: 76 rows, 0 different
  ✓ rep_supplier_invoices: 3,391 rows, 0 different
  ✓ fct_earned_revenue: 220,900 rows, 0 different
  ✓ rep_deferred_revenue: 92 rows, 0 different
  ✓ rep_revenue_to_come: 12 rows, 0 different
  ✓ fct_sessions: 57,721 rows, 0 different
  ✓ fct_campaign_credit: 10,634 rows, 0 different
  ✓ rep_marketing_return: 95 rows, 0 different
  ✓ fct_membership_months: 1,737 rows, 0 different
  ✓ rep_membership_bridge: 4 rows, 0 different
  ✓ fct_answers: 2,187 rows, 0 different
  ✓ rep_service_level: 92 rows, 0 different
  ✓ rep_customers: 5,238 rows, 0 different
  ✓ rep_budget: 69 rows, 0 different
  ✓ rep_slow_stock: 400 rows, 0 different
  ✓ export_orders: 14,953 rows, 0 different
  ✓ export_orders_at: 2,634 rows, 0 different
  ✓ export_orders_ch: 2,665 rows, 0 different
  ✓ export_orders_de: 7,198 rows, 0 different
  ✓ export_orders_nl: 2,456 rows, 0 different
  ✓ crm_segments: 4,078 rows, 0 different
  ✓ customer_identity: 8,999 pairs of the same person, 777 missed, 138 wrong
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ dashboards: net_revenue_per_day: 547 rows, 0 different
  ✓ dashboards: budget: 69 rows, 0 different
  ✓ dashboards: customers: 5,238 rows, 0 different
  ✓ dashboards: tickets: 1,094 rows, 0 different
  ✓ exports/orders_AT.csv: 2,634 rows, 0 different
  ✓ exports/orders_CH.csv: 2,665 rows, 0 different
  ✓ exports/orders_DE.csv: 7,198 rows, 0 different
  ✓ exports/orders_NL.csv: 2,456 rows, 0 different
  ✓ CRM: segments: 4,035 rows, 0 different
  ✓ CRM: 53 segments received, 53 have changed
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  2.7s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
  ✓ dashboards: net_revenue_per_day: 547 rows, 0 different
  ✓ dashboards: budget: 69 rows, 0 different
  ✓ dashboards: customers: 5,238 rows, 0 different
  ✓ dashboards: tickets: 1,094 rows, 0 different
  ✓ exports/orders_AT.csv: 2,634 rows, 0 different
  ✓ exports/orders_CH.csv: 2,665 rows, 0 different
  ✓ exports/orders_DE.csv: 7,198 rows, 0 different
  ✓ exports/orders_NL.csv: 2,456 rows, 0 different
  ✓ CRM: segments: 4,035 rows, 0 different
  ✓ CRM: 0 segments received, 0 have changed
Everything is right, after 68s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with the CRM getting 4,025 segments on day 0 and then 58, 54, 64, 52 and 71

- [ ] **Commit**

```bash
git add project check/play.py && git commit -m "feat: publish to ClickHouse, S3 and the CRM"
```

### Task 5: Does it notice a mistake? And the documentation

The first two don't depend on each other, so one run shows both. Run `./testbed run` after them, expect exit code 1, and undo them with `git checkout project`.

- [ ] **Orders that were paid back stay in the files.** In `export_orders.sql`, `WHERE o.paid > 0` instead of `WHERE o.paid > o.refunded`. Expected: `export_orders: 14,949 rows, 502 different`, and `exports/orders_DE.csv: 7,195 rows, 250 different`: the file itself is wrong too
- [ ] **The CRM gets the whole list each time.** In `pqflow.toml`, take `only_new = true` out of `[models.crm_segments]`. Expected: `CRM: 4,078 segments received, 53 have changed` on day 1. What the CRM has at the end is right, so only the counting sees it

Then the third, alone, with exit code 1 again:

- [ ] **A country gets the file of another.** In `pqflow.toml`, `orders_AT.csv` and `orders_CH.csv` change places. All models are right, so only reading the files sees it. Expected: `exports/orders_AT.csv: 2,631 rows, 5295 different` and `exports/orders_CH.csv: 2,664 rows, 5295 different`

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index 42862da..f7630e6 100644
--- a/README.md
+++ b/README.md
@@ -4,7 +4,7 @@ A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://gith
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
 its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
-69 models, 14 of them reports.
+76 models, 14 of them reports, and it goes on to a Postgres and a ClickHouse database, files in S3 and the CRM.
 
 You need Docker and nothing else:
 
@@ -56,6 +56,8 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/service.py` | the right working hours until an answer, hour by hour, and the service level |
 | `world/planning.py` | the right budget against what happened |
 | `world/shelves.py` | the right slow stock, and which items matter |
+| `world/exports.py` | the right files of orders, and which segments the CRM has to know |
+| `world/clickhouse.py` | reads what pqflow published for the dashboards |
 | `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
 | `check/play.py` | plays the days and compares |
@@ -76,6 +78,9 @@ way around it, if there is one. The model is always called `report`.
 | `must_fail` | `true` when an error of the last command is the right result |
 | `[[obvious.day]]` | `files` to write and `commands` to run (`run` if there are none), one day after another. `wait` is in seconds |
 
+A case that publishes has a `query` too, which reads the result instead of the model `report`: from files below `exports/`, or from
+the SQLite database that `database` names. `may_fail = true` in a day goes on after an error.
+
 A file is a text, or a table with `text`, `line` (repeated `times` times, with `{n}` as its number), `tail`, `encoding` and
 `hours_old`, which dates it back.
 `{in 2 seconds}` in a file becomes that time, in UTC.
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 180 tests`, `OK`; `68 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop.** Step 6 is complete. Step 7 gets a plan of its own

```bash
git add README.md && git commit -m "docs: describe the destinations"
```
