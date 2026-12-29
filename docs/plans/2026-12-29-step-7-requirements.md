# Step 7, part 1: a result for every requirement

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 26 of the 28 requirements that have no result get one, so that `gaps.md` covers 94 of 96. The other two, going on after a crash (G06) and two schedules at once (G07), are what day 10 is about.

**Architecture:** 22 requirements become small cases as before. For them a case can also have a SQLite file, a small web server and a failure that must name its reason. Four need the company's servers, so `./testbed run` checks them: `by` in `requirements.toml` names the models, and `gaps.md` says so. A small proxy between pqflow and S3 counts which files are read.

**Tech stack:** nothing new: no server, no Python package.

**Design:** [design.md](../design.md). Step 7 is too much for one plan, so it has three parts:

| Part | What | Done when |
|---|---|---|
| **1, this plan** | a result for the requirements that have none | 94 of 96 are measured |
| 2 | the events of days 2 to 9 in the company, such as a renamed column, bad till rows, a closed month and two people who are erased | every report is right after each day |
| 3 | day 10 with a killed run, billing down and two schedules at once; then everything built from scratch and compared | both are the same, and G06 and G07 have a result |

Then we go through `gaps.md` together, as agreed. Step 8 has the large size and CI.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository. 189 tests pass, and all 90 cases have the expected result. `./testbed run` is right for two days, and for six days with the seed 2. Copy the files as they are.

## What it finds

| Result | Before | After | New |
|---|---|---|---|
| `wrong` | 9 | 12 | A19, D08, F05 |
| `gap` | 11 | 19 | A05, A18, A21, B12, E14, G10, G11, G12 |
| `workaround` | 19 | 26 | B10, D10, F04, F06, G08, G09, G13 |
| `native` | 29 | 37 | A01, A02, A03, A15, A16, D04, D05, F01 |
| not measured | 28 | 2 | |

- **A late change in a log is lost without a word (A19).** An incremental model reads only what is newer than the newest row it has. Change number 3 comes a file after number 4, so Ben keeps his old city. The cause is that of C05, and so is the issue: nothing new to report. The order inside a file does no harm.
- **A person who is erased stays in the history (D08).** With `keep_history` and `delete_when`, the last version only gets an end, and the name stays in it. `--full-refresh` keeps it too. That is on purpose, and there is no other way to erase one person.
- **Bad data replaces the good file (F05).** `run --test` finds it and ends with an error, but the model's Parquet file is new by then. A destination does keep the old rows, so publishing to a file is a way around.
- **Seven have a way around, where we expected a gap or didn't know**: bad rows, past days, fewer rows than usual, the number of the run, one system that is down, a history of runs, and large joins. For the last one, four models each join a quarter of the keys within the same 64 MB.
- **pqflow reads every click file again when nothing is new (A21, [issue 331](https://github.com/nandanthakur/pqflow/issues/331)).** The proxy counts 546 of 546 on day 0 and 547 of 547 on day 1. When pqflow stops doing that, `./testbed run` fails and tells us.
- **The CRM sends only what is new (A03)**: 4,025 contacts on day 0, and 31 of 4,035 on day 1. Until now this was printed, and now it is checked.

## To review

| Decision | Choice | Why |
|---|---|---|
| A19 and D08 are `wrong`, though pqflow documents both | yes | The design's rule is what a user sees: no error, and the numbers aren't right |
| F05 is `wrong`, though pqflow ends with an error | yes, as we did for G03 | Whoever reads the file doesn't see the error |
| Settings that don't exist, such as `personal`, `description` and `after` | our guess of what a user would write first | The message then shows that pqflow has nothing for it. A new name for the same thing in pqflow needs a change of the case |
| E14, and hooks before or after a run (G11) | `gap` without a way around | A program between two runs does it, as `prepare.py` does here. A case can only run pqflow |
| The four that `./testbed run` checks | `gaps.md` takes their result from `requirements.toml` | `./testbed gaps` starts no servers. The run fails when one of them changes |
| What the run reads from S3 | goes through a proxy in Python | MinIO's own numbers are some seconds old. The proxy sends everything on as it is. Two days took 70 s with it and 73 s without |

No issue is opened here: which gaps become issues is for the review after part 3.

## Files

| File | Does |
|---|---|
| `gaps/` | 22 new cases |
| `check/case.py` | makes SQLite files, and compares the reason of a failure |
| `check/web.py` | the web server of a case |
| `check/gaps.py`, `requirements.toml` | `by`: what `./testbed run` checks |
| `world/traffic.py` | counts the files that pqflow reads from S3 |
| `check/play.py`, `world/files.py` | compare both counts |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: What a case can do

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-7-requirements.md && git commit -m "docs: add the plan for the requirements without a result"
```

- [ ] **Write the tests**

```diff
diff --git a/check/tests/test_case.py b/check/tests/test_case.py
index 3f1ef88..f9ad57d 100644
--- a/check/tests/test_case.py
+++ b/check/tests/test_case.py
@@ -28,6 +28,11 @@ class Content(unittest.TestCase):
             new, old = (Path(folder, name).stat().st_mtime for name in ("new", "old"))
         self.assertAlmostEqual((new - old) / 3600, 48, places=1)
 
+    def test_makes_a_database(self):
+        with tempfile.TemporaryDirectory() as folder:
+            case.write_files(Path(folder), {"data/a.db": {"sql": "CREATE TABLE t (id); INSERT INTO t VALUES (1)"}})
+            self.assertEqual(case.read_published(Path(folder), "SELECT id FROM t", "data/a.db"), [["1"]])
+
 
 class Published(unittest.TestCase):
     def test_reads_a_database_or_files(self):
@@ -75,6 +80,11 @@ class Results(unittest.TestCase):
         self.assertEqual(case.failed({"must_fail": True}, "Error", last=True).result, "native")
         self.assertEqual(case.failed({"must_fail": True}, "Error", last=False).result, "broken")
 
+    def test_the_error_must_be_the_one_that_the_case_names(self):
+        way = {"must_fail": "3 of 3 tests failed"}
+        self.assertEqual(case.failed(way, "Error: 3 of 3 tests failed", last=True).result, "native")
+        self.assertEqual(case.failed(way, "Error: 2 of 3 tests failed", last=True).result, "broken")
+
 
 class Detours(unittest.TestCase):
     def measured(self, *outcomes):
```

`check/tests/test_web.py`:

```python
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from check.web import serving

ANSWERS = [{"when": '"variables":{"after":"2"}', "json": '{"page": 2}'}, {"when": "/orders", "json": '{"page": 1}'}]


class Web(unittest.TestCase):
    def test_the_first_answer_that_fits_is_sent(self):
        with serving(ANSWERS) as address:
            self.assertEqual(urlopen(f"{address}/orders").read(), b'{"page": 1}')
            body = b'{ "variables": {"after": "2"}, "query": "" }'
            self.assertEqual(urlopen(f"{address}/orders", body).read(), b'{"page": 2}')

    def test_anything_else_is_not_found(self):
        with serving(ANSWERS) as address, self.assertRaises(HTTPError) as error:
            urlopen(f"{address}/customers")
        self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'check.web'`, `sqlite3.OperationalError: no such table: t`, and `AssertionError: 'native' != 'broken'`

- [ ] **Add the SQLite file, the web server and the reason of a failure**

`check/web.py`:

```python
"""A small web server for a case: it answers with the JSON that the case has for a request."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


def answer(answers: list[dict], request: str) -> str | None:
    """The first one whose `when` is a part of the request. One without `when` is for all others."""
    return next((each["json"] for each in answers if each.get("when", "") in request), None)


@contextmanager
def serving(answers: list[dict]) -> Iterator[str]:
    """Its address. A request is its path and its body, with the JSON written in one way only."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            sent = json.dumps(json.loads(body), separators=(",", ":"), sort_keys=True) if body else ""
            found = answer(answers, f"{self.path} {sent}")
            self.send_response(404 if found is None else 200)
            self.end_headers()
            self.wfile.write((found or "").encode())

        do_POST = do_GET

        def log_message(self, *_: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
```

```diff
diff --git a/check/case.py b/check/case.py
index c066b35..ec901b7 100644
--- a/check/case.py
+++ b/check/case.py
@@ -6,12 +6,15 @@ import subprocess
 import tempfile
 import time
 import tomllib
+from contextlib import closing
 from dataclasses import dataclass
 from datetime import datetime, timedelta, timezone
 from pathlib import Path
 
 import duckdb
 
+from check.web import serving
+
 TIMEOUT_SECONDS = 60
 
 
@@ -41,6 +44,10 @@ def write_files(project: Path, files: dict) -> None:
     for name, spec in files.items():
         path = project / name
         path.parent.mkdir(parents=True, exist_ok=True)
+        if isinstance(spec, dict) and "sql" in spec:
+            with closing(sqlite3.connect(path)) as database:
+                database.executescript(spec["sql"])
+            continue
         path.write_bytes(content(spec, now))
         if isinstance(spec, dict) and "hours_old" in spec:
             changed = (now - timedelta(hours=spec["hours_old"])).timestamp()
@@ -48,6 +55,7 @@ def write_files(project: Path, files: dict) -> None:
 
 
 def run_pqflow(project: Path, args: list[str]) -> tuple[bool, str]:
+    args = [arg.replace("{project}", str(project)) for arg in args]
     done = subprocess.run(
         ["pqflow", "-p", str(project), *args], capture_output=True, text=True, timeout=TIMEOUT_SECONDS
     )
@@ -76,7 +84,15 @@ def read_published(project: Path, query: str, database: str | None) -> list[list
 
 
 def attempt(way: dict, project: Path) -> Outcome:
-    """Run one way of doing it, day by day, and compare its last output."""
+    """Run one way of doing it. If it has a web server, `{web}` in its settings is the address."""
+    if "web" not in way:
+        return play(way, project)
+    with serving(way["web"]) as address:
+        return play(way | {"config": way["config"].replace("{web}", address)}, project)
+
+
+def play(way: dict, project: Path) -> Outcome:
+    """Run it day by day, and compare its last output."""
     write_files(project, {"pqflow.toml": way["config"], "models/report.sql": way["model"]})
     commands = [(day, args) for day in way.get("day", [{}]) for args in day.get("commands", [["run"]])]
     prepared = None
@@ -96,7 +112,8 @@ def attempt(way: dict, project: Path) -> Outcome:
 
 
 def failed(way: dict, output: str, last: bool) -> Outcome:
-    if way.get("must_fail") and last:
+    wanted = way.get("must_fail")
+    if last and (wanted is True or wanted and wanted in output):
         return Outcome("native", "an error, as it should be")
     if "error" in way and way["error"] in output:
         return Outcome("gap", way["error"])
```

- [ ] **See everything pass**

Run: `./testbed test && ./testbed gaps`
Expected: `Ran 184 tests`, `OK`, and `68 measured, 0 different from requirements.toml`

- [ ] **Commit**

```bash
git add check && git commit -m "feat: let a case have a database, a web server and a reason to fail"
```

### Task 2: Twelve cases that work, or don't

- [ ] **Write down the results of all three tasks**, as measured, also in the design

```diff
diff --git a/docs/design.md b/docs/design.md
index 2e20b37..5dd0905 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -124,11 +124,11 @@ nobody knows until it is built.
 
 | ID | Requirement | Expected | How we know |
 |---|---|---|---|
-| A01 | Join tables of several databases in one model | native | docs |
-| A02 | Web APIs with pages and OAuth | native | docs |
-| A03 | Only new rows of a web API | native; not where the time is inside a filter text | docs |
+| A01 | Join tables of several databases in one model | native | tried |
+| A02 | Web APIs with pages and OAuth | native | tried |
+| A03 | Only new rows of a web API | native; not where the time is inside a filter text | tried |
 | A04 | One request per parent row, such as the messages of each ticket | gap: a program has to fetch them | tried |
-| A05 | GraphQL with pages | gap | docs |
+| A05 | GraphQL with pages | gap: the page can only go to the top of the body, not into `variables` | tried |
 | A06 | Lists of objects from MongoDB as rows | gap: they arrive as JSON text, which SQL here can't take apart. `unnest` makes a row of each, still as JSON text. A view in MongoDB helps | docs, tried |
 | A07 | Declare the column types of a CSV file | **wrong**: `00123` becomes `123`, and money becomes `DOUBLE` | tried |
 | A08 | A text that first appears after row 1,000 of a number column | workaround: the model fails, unless the header is read as a row, which makes all columns text | tried |
@@ -138,11 +138,11 @@ nobody knows until it is built.
 | A12 | Fixed-width files with several record types | workaround: one text column, then `substr` | tried |
 | A13 | XML | gap; proposed not to do in issue 277 | docs, tried |
 | A14 | A JSON file that is one array, or a field with changing types | gap | tried |
-| A15 | Excel | native | docs |
-| A16 | Columns that come and go between files | native | docs |
+| A15 | Excel | native | tried |
+| A16 | Columns that come and go between files | native, once any file has the column | tried |
 | A17 | The file name as a column, to know the shop and the day | gap | tried |
-| A18 | Files from SFTP | gap | not in the docs |
-| A19 | A change log with several, unordered changes per key | open: changes older than the newest one may be lost | docs |
+| A18 | Files from SFTP | gap | tried |
+| A19 | A change log with several, unordered changes per key | **wrong**: a change older than the newest one already read is lost, as in C05. Read the whole log every time | tried |
 | A20 | Files in folders below the folder of a source | **wrong**: they are left out without a word, but read when the columns of the files above differ | tried |
 | A21 | Download only the new files of a folder in object storage | gap: each run downloads all of them, also one that then skips its models | tried |
 | A22 | Files that a source doesn't read, such as `.DS_Store`, change nothing | **wrong**: a new one makes `freshness` pass on old data. It also builds the models again, with the right rows | tried |
@@ -160,9 +160,9 @@ nobody knows until it is built.
 | B07 | Small lookup tables kept with the project | workaround: a CSV source | tried |
 | B08 | Local times to UTC, also in the hour that happens twice | native: `AT TIME ZONE`; of the hour that comes twice it takes the later one, as Postgres does | tried |
 | B09 | The last known rate for a weekend | native: `ASOF JOIN` | tried |
-| B10 | Bad rows aside, good rows on | gap: [issue 320](https://github.com/nandanthakur/pqflow/issues/320) | docs |
+| B10 | Bad rows aside, good rows on | workaround: `TRY_CAST`, and a second model for the bad rows. [Issue 320](https://github.com/nandanthakur/pqflow/issues/320) | tried |
 | B11 | Pseudonyms with a secret key | gap: `sha256` but no HMAC, and `--vars` are stored in the state file | tried, docs |
-| B12 | Mark and mask personal data | gap: "Later" in issue 277 | docs |
+| B12 | Mark and mask personal data | gap: "Later" in issue 277 | tried |
 | B13 | One rule used by many models | gap: no macros or functions | tried |
 | B14 | Keys made from a hash | native | tried |
 | B15 | Whole-number keys that stay the same | gap: a model can't read its own last output | tried |
@@ -187,13 +187,13 @@ nobody knows until it is built.
 | D01 | Facts with the dimension as it was then | native | tried |
 | D02 | A daily picture of stock, when the source has only today's | **wrong**: a changed variable rebuilds the model whole, and the earlier days are lost | tried |
 | D03 | One row per order that fills up (ordered, sent, delivered) | native | tried |
-| D04 | Late rows within some days | native: `lookback` | docs |
-| D05 | Late rows within weeks | native: `refresh` | docs |
+| D04 | Late rows within some days | native: `lookback` | tried |
+| D05 | Late rows within weeks | native: `refresh` | tried |
 | D06 | Late rows **and** merging by key | gap: `unique_key` excludes `lookback` and `refresh` | tried |
 | D07 | A closed month that never changes, corrections in the next | native: what is posted late counts on the day of posting | tried |
-| D08 | Erase a person everywhere, also in history, snapshots and published copies | gap: history is kept on purpose | docs |
+| D08 | Erase a person everywhere, also in history, snapshots and published copies | **wrong**: the version of a person who is deleted ends, but stays with the name. History is kept on purpose | tried |
 | D09 | Reports that depend on today's date | **wrong**: a model with `now()` is skipped as up to date | tried |
-| D10 | Run again for some past days only | open: a variable rebuilds the model whole | docs |
+| D10 | Run again for some past days only | workaround: a file that says which days each run is for | tried |
 
 ### E. Business rules
 
@@ -212,7 +212,7 @@ nobody knows until it is built.
 | E11 | The nearest shop | workaround: the formula by hand | tried |
 | E12 | Runs of days without stock | native | tried |
 | E13 | Matching with tolerances | native | tried |
-| E14 | A forecast or a score from a model in Python | gap; proposed not to do in issue 277 | docs |
+| E14 | A forecast or a score from a model in Python | gap; proposed not to do in issue 277 | tried |
 | E15 | An amount split over rows, with no cent lost | native: round the sum so far, not each share | tried |
 | E16 | Tax on an amount, exact to the cent | **wrong**: `1.19` is a `DOUBLE`, so 2.50 with 19% tax is 2.97 instead of 2.98 | tried |
 | E17 | Amounts of two models below each other, each in a column of its own | workaround: a `UNION ALL` fails when a 0 takes the name of a column beside it; name the columns of the second part too | tried |
@@ -223,12 +223,12 @@ nobody knows until it is built.
 
 | ID | Requirement | Expected | How we know |
 |---|---|---|---|
-| F01 | Checks of columns, relations and types | native | docs |
+| F01 | Checks of columns, relations and types | native | tried |
 | F02 | Systems have to agree, within a tolerance | native: tests in SQL | tried |
 | F03 | Fail only when more than 1% is bad | workaround: a test in SQL | tried |
-| F04 | Far fewer rows than on other days | gap: no history of runs | docs |
-| F05 | Bad data never replaces the output | gap: the Parquet file is replaced before it is tested | docs |
-| F06 | The run and the load time in each row | gap for the run; the time by `now()` | not in the docs |
+| F04 | Far fewer rows than on other days | workaround: a test in SQL, when the rows have their day | tried |
+| F05 | Bad data never replaces the output | **wrong**: the Parquet file is replaced before it is tested. Publish it, and read only the copy | tried |
+| F06 | The run and the load time in each row | workaround: a file with the number of the run, and `now()` | tried |
 | F07 | A misspelled part of `pqflow.toml` is an error | **wrong**: `[seeds]` and `[hooks]` are ignored without a message | tried |
 
 ### G. Load and operate
@@ -242,12 +242,12 @@ nobody knows until it is built.
 | G05 | Lists and structs to a database | workaround: `array_to_string` | tried |
 | G06 | Go on after a crash | native | docs |
 | G07 | Two schedules at the same time | gap: one run per output folder | docs |
-| G08 | Billing is down, and other reports still arrive | open: nothing new starts after a failure | docs |
-| G09 | Alerts and a history of runs | gap: "Later" in issue 277 | docs |
-| G10 | Descriptions and owners of tables | gap: "Later" in issue 277 | docs |
-| G11 | Something before or after a run, such as a grant | gap | not in the docs |
-| G12 | Undo a run in object storage | gap: snapshots are local | docs |
-| G13 | Joins larger than memory | gap: the build side has to fit | docs |
+| G08 | Billing is down, and other reports still arrive | workaround: a run for each report, as nothing new starts after a failure | tried |
+| G09 | Alerts and a history of runs | workaround for the history: keep the files of `--events`, and read them. The messages are up to the scheduler | tried |
+| G10 | Descriptions and owners of tables | gap: "Later" in issue 277 | tried |
+| G11 | Something before or after a run, such as a grant | gap | tried |
+| G12 | Undo a run in object storage | gap: snapshots are local | tried |
+| G13 | Joins larger than memory | workaround: join in parts, each in a model of its own | tried |
 | G14 | Publish to a web API that wants OAuth | gap: a source can log in with it, a destination can't | tried |
 | G15 | Only the changed rows of a computed report | workaround: keep all rows of each run, and publish a list of the changes with `only_new` | tried |
 
@@ -324,7 +324,7 @@ Each is one pull request, and useful even if the next never comes. Gaps come ear
 | 4 | **`conformed/`**, in two parts: identity; then history, trees, the calendar and rates | matches are compared with the true persons: how many were missed, how many wrong |
 | 5 | **Money**, in three parts: sales, and three systems that have to agree; goods, their cost and their suppliers; earned revenue | the three systems agree to the cent |
 | 6 | **Growth**, in three parts: visits, campaigns and the membership bridge; customers, service and budget; all destinations | all reports are right on day 0 |
-| 7 | **Days 1 to 10**, failures included, and the comparison with a build from scratch | every requirement has a measured result |
+| 7 | **Days 1 to 10**, in three parts: a result for every requirement that has none; the events of days 2 to 9; the failures of day 10, and the comparison with a build from scratch | every requirement has a measured result |
 | 8 | **`large`**, and the weekly run in CI | time and memory of each model are in `gaps.md` |
 
 After step 1, and again after step 7, we go through `gaps.md` together: which gaps become issues, in which order, and
diff --git a/requirements.toml b/requirements.toml
index b56ee64..e7b3707 100644
--- a/requirements.toml
+++ b/requirements.toml
@@ -5,10 +5,12 @@ expect = "native"
 [A02]
 title = "Web APIs with pages and OAuth"
 expect = "native"
+by = ["stg_crm_contacts"]
 
 [A03]
 title = "Only new rows of a web API"
 expect = "native"
+by = ["stg_crm_contacts"]
 
 [A04]
 title = "One request per parent row, such as the messages of each ticket"
@@ -59,6 +61,7 @@ expect = "gap"
 [A15]
 title = "Excel"
 expect = "native"
+by = ["stg_budget"]
 
 [A16]
 title = "Columns that come and go between files"
@@ -74,7 +77,8 @@ expect = "gap"
 
 [A19]
 title = "A change log with several, unordered changes per key"
-expect = "open"
+expect = "wrong"
+issue = "nandanthakur/pqflow#329"
 
 [A20]
 title = "Files in folders below the folder of a source"
@@ -84,6 +88,7 @@ issue = "nandanthakur/pqflow#330"
 [A21]
 title = "Download only the new files of a folder in object storage"
 expect = "gap"
+by = ["stg_clicks"]
 issue = "nandanthakur/pqflow#331"
 
 [A22]
@@ -129,7 +134,8 @@ expect = "native"
 
 [B10]
 title = "Bad rows aside, good rows on"
-expect = "gap"
+expect = "workaround"
+issue = "nandanthakur/pqflow#320"
 
 [B11]
 title = "Pseudonyms with a secret key"
@@ -215,7 +221,7 @@ expect = "native"
 
 [D08]
 title = "Erase a person everywhere, also in history, snapshots and published copies"
-expect = "gap"
+expect = "wrong"
 
 [D09]
 title = "Reports that depend on today's date"
@@ -224,7 +230,7 @@ issue = "nandanthakur/pqflow#328"
 
 [D10]
 title = "Run again for some past days only"
-expect = "open"
+expect = "workaround"
 
 [E01]
 title = "Sessions from clicks"
@@ -318,15 +324,15 @@ expect = "workaround"
 
 [F04]
 title = "Far fewer rows than on other days"
-expect = "gap"
+expect = "workaround"
 
 [F05]
 title = "Bad data never replaces the output"
-expect = "gap"
+expect = "wrong"
 
 [F06]
 title = "The run and the load time in each row"
-expect = "gap"
+expect = "workaround"
 
 [F07]
 title = "A misspelled part of `pqflow.toml` is an error"
@@ -363,11 +369,11 @@ expect = "gap"
 
 [G08]
 title = "Billing is down, and other reports still arrive"
-expect = "open"
+expect = "workaround"
 
 [G09]
 title = "Alerts and a history of runs"
-expect = "gap"
+expect = "workaround"
 
 [G10]
 title = "Descriptions and owners of tables"
@@ -383,7 +389,7 @@ expect = "gap"
 
 [G13]
 title = "Joins larger than memory"
-expect = "gap"
+expect = "workaround"
 
 [G14]
 title = "Publish to a web API that wants OAuth"
```

- [ ] **Write the cases**

`gaps/A01.toml`:

```toml
# The web store and the warehouse have a database each, and one model reads both.

[obvious]
config = '''
output_dir = "out"

[sources]
orders = { type = "sqlite", connection = "data/store.db", table = "orders" }
stock = { type = "sqlite", connection = "data/warehouse.db", table = "stock" }
'''
model = "SELECT o.id, o.sku, s.pieces FROM orders o LEFT JOIN stock s ON s.sku = o.sku"
right = [
  ["1", "tent", "7"],
  ["2", "stove", "NULL"],
]

[[obvious.day]]
[obvious.day.files]
"data/store.db" = { sql = "CREATE TABLE orders (id INTEGER, sku TEXT); INSERT INTO orders VALUES (1, 'tent'), (2, 'stove')" }
"data/warehouse.db" = { sql = "CREATE TABLE stock (sku TEXT, pieces INTEGER); INSERT INTO stock VALUES ('tent', 7)" }
```

`gaps/A05.toml`:

```toml
# GraphQL takes the page inside "variables". pqflow can only put it at the top of the body.

[obvious]
config = '''
output_dir = "out"

[sources.products]
type = "http_api"
url = "{web}/graphql"
method = "post"
rows = "/data/products/nodes"
paging = { type = "cursor", from = "/data/products/pageInfo/endCursor", parameter = "/variables/after" }
columns = { id = "text", name = "text" }

[sources.products.body]
query = "query ($after: String) { products(first: 100, after: $after) { nodes { id name } pageInfo { endCursor } } }"
variables = { after = "" }
'''
model = "SELECT id, name FROM products"
right = [["1", "tent"], ["2", "stove"]]
error = "the server sent the same page again"

[[obvious.web]]
when = '"variables":{"after":"2"}'
json = '{"data": {"products": {"nodes": [{"id": "2", "name": "stove"}], "pageInfo": {"endCursor": null}}}}'

[[obvious.web]]
json = '{"data": {"products": {"nodes": [{"id": "1", "name": "tent"}], "pageInfo": {"endCursor": "2"}}}}'
```

`gaps/A16.toml`:

```toml
# `channel` is new in the second file, and `name` is gone from the third.

[obvious]
config = '''
output_dir = "out"

[sources]
orders = { path = "data/orders", format = "csv" }
'''
model = "SELECT id, name, channel FROM orders"
right = [
  ["1", "Anna", "NULL"],
  ["2", "Ben", "web"],
  ["3", "NULL", "shop"],
]

[[obvious.day]]
[obvious.day.files]
"data/orders/1.csv" = '''
id,name
1,Anna
'''
"data/orders/2.csv" = '''
id,name,channel
2,Ben,web
'''

[[obvious.day]]
[obvious.day.files]
"data/orders/3.csv" = '''
channel,id
shop,3
'''
```

`gaps/A18.toml`:

```toml
# The carrier has only SFTP, so something else has to fetch the files before each run.

[obvious]
config = '''
output_dir = "out"

[sources]
bills = { path = "sftp://carrier.example/bills/", format = "csv" }
'''
model = "SELECT id, amount FROM bills"
right = [["1", "10"]]
error = "unsupported location 'sftp://"
```

`gaps/B12.toml`:

```toml
# Marked once, the address should be masked in this model and in every one that reads it. By hand, each model has to do it.

[obvious]
config = '''
output_dir = "out"

[sources]

[models.report]
personal = ["email"]
'''
model = "SELECT 1 AS id, 'anna@example.com' AS email"
right = [["1", "***"]]
error = "unknown field `personal`"
```

`gaps/D04.toml`:

```toml
# Click 3 is from 6 April, three days before the newest day so far, and comes on the 10th.

[obvious]
config = '''
output_dir = "out"

[sources]
clicks = "data/clicks.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=received
-- pqflow: partition_by=day
-- pqflow: lookback="3 days"
SELECT id, received, CAST(day AS DATE) AS day FROM clicks
'''
right = [
  ["1", "2026-03-01 10:00:00", "2026-03-01"],
  ["2", "2026-04-09 10:00:00", "2026-04-09"],
  ["3", "2026-04-10 05:00:00", "2026-04-06"],
  ["4", "2026-04-10 10:00:00", "2026-04-10"],
]

[[obvious.day]]
[obvious.day.files]
"data/clicks.csv" = '''
id,day,received
1,2026-03-01,2026-03-01T10:00:00
2,2026-04-09,2026-04-09T10:00:00
'''

[[obvious.day]]
[obvious.day.files]
"data/clicks.csv" = '''
id,day,received
1,2026-03-01,2026-03-01T10:00:00
2,2026-04-09,2026-04-09T10:00:00
3,2026-04-06,2026-04-10T05:00:00
4,2026-04-10,2026-04-10T10:00:00
'''
```

`gaps/D05.toml`:

```toml
# Click 3 is from 5 March and comes on 10 April. Here every run compares the last six weeks. With `every = "7 days"` it would do
# that once a week, and only the last three days every time.

[obvious]
config = '''
output_dir = "out"

[sources]
clicks = "data/clicks.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=received
-- pqflow: partition_by=day
-- pqflow: refresh=[{ within = "3 days", every = "run" }, { within = "42 days", every = "run" }]
SELECT id, received, CAST(day AS DATE) AS day FROM clicks
'''
right = [
  ["1", "2026-03-01 10:00:00", "2026-03-01"],
  ["2", "2026-04-09 10:00:00", "2026-04-09"],
  ["3", "2026-04-10 05:00:00", "2026-03-05"],
  ["4", "2026-04-10 10:00:00", "2026-04-10"],
]

[[obvious.day]]
[obvious.day.files]
"data/clicks.csv" = '''
id,day,received
1,2026-03-01,2026-03-01T10:00:00
2,2026-04-09,2026-04-09T10:00:00
'''

[[obvious.day]]
[obvious.day.files]
"data/clicks.csv" = '''
id,day,received
1,2026-03-01,2026-03-01T10:00:00
2,2026-04-09,2026-04-09T10:00:00
3,2026-03-05,2026-04-10T05:00:00
4,2026-04-10,2026-04-10T10:00:00
'''
```

`gaps/E14.toml`:

```toml
# A model in Python next to those in SQL, as in dbt. pqflow doesn't see the file, so the table is missing.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"
'''
model = "SELECT id, score FROM scores"
right = [["1", "0.5"]]
error = "table 'datafusion.public.scores' not found"

[[obvious.day]]
[obvious.day.files]
"models/scores.py" = '''
def model(tables):
    return [(id, 1 / (1 + visits)) for id, visits in tables["customers"]]
'''
"data/customers.csv" = '''
id,visits
1,1
'''
```

`gaps/F01.toml`:

```toml
# On the second day an order has no customer, another one a customer who doesn't exist, and an amount is a text.

[obvious]
config = '''
output_dir = "out"

[sources]
orders = "data/orders.csv"
customers = "data/customers.csv"

[tests.report]
columns = { id = "BIGINT", customer = "BIGINT", amount = "BIGINT" }
customer = ["not_null", { relationships = { table = "customers", column = "id" } }]
'''
model = "SELECT id, customer, amount FROM orders"
must_fail = "3 of 3 tests failed"

[[obvious.day]]
commands = [["run"], ["test"]]
[obvious.day.files]
"data/customers.csv" = '''
id
7
'''
"data/orders.csv" = '''
id,customer,amount
1,7,10
'''

[[obvious.day]]
commands = [["run"], ["test"]]
[obvious.day.files]
"data/orders.csv" = '''
id,customer,amount
1,,10
2,8,ten
'''
```

`gaps/G10.toml`:

```toml
# What a table is and who answers for it, so that `pqflow catalog` can say so.

[obvious]
config = '''
output_dir = "out"

[sources]

[models.report]
description = "One row per order"
owner = "finance"
'''
model = "SELECT 1 AS id"
right = [["1"]]
error = "unknown field `description`"

[[obvious.day]]
commands = [["run"], ["catalog"]]
```

`gaps/G11.toml`:

```toml
# A view for the people who read the database. Whoever starts pqflow has to make it after the first run.

[obvious]
config = '''
output_dir = "out"

[sources]

[models.report]
publish = { type = "sqlite", connection = "exports/bi.db", table = "report" }
after = "CREATE VIEW ids AS SELECT id FROM report"
'''
model = "SELECT 1 AS id"
database = "exports/bi.db"
query = "SELECT id FROM ids"
right = [["1"]]
error = "unknown field `after`"
```

`gaps/G12.toml`:

```toml
# With files on this machine, `pqflow rollback` brings back what a run replaced. In S3 only the versions of the bucket can.

[obvious]
config = '''
output_dir = "s3://halden/out"
keep_snapshots = 1

[sources]
'''
model = "SELECT 1 AS id"
right = [["1"]]
error = "snapshots are local only"
```

- [ ] **Measure**

Run: `./testbed gaps`
Expected: `80 measured, 0 different from requirements.toml`

- [ ] **Commit**

```bash
git add gaps gaps.md requirements.toml docs/design.md && git commit -m "feat: measure twelve requirements that work or are missing"
```

### Task 3: Ten cases that are wrong or need a detour

- [ ] **Write the cases**

`gaps/A19.toml`:

```toml
# A database's log as files, in which `n` counts up. The changes of a file are in no order, and the second file has one from
# before the first one's last: number 3, Ben's new city. Only what is newer than number 4 is read, so Ben stays in Rome.
# The cause is that of C05. The order inside a file does no harm: Anna is right.

[obvious]
config = '''
output_dir = "out"

[sources]
changes = { path = "data/changes", format = "csv" }
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=n
-- pqflow: unique_key=id
-- pqflow: delete_when="op = 'delete'"
SELECT id, city, op, n FROM changes
'''
right = [
  ["anna", "Oslo", "update", "4"],
  ["ben", "Bern", "update", "3"],
]
wrong = [
  ["anna", "Oslo", "update", "4"],
  ["ben", "Rome", "insert", "2"],
]

[[obvious.day]]
[obvious.day.files]
"data/changes/1.csv" = '''
n,op,id,city
4,update,anna,Oslo
1,insert,anna,Paris
2,insert,ben,Rome
'''

[[obvious.day]]
[obvious.day.files]
"data/changes/2.csv" = '''
n,op,id,city
6,delete,cem,Kyiv
3,update,ben,Bern
5,insert,cem,Kyiv
'''

# Read the whole log every time.
[detour]
config = '''
output_dir = "out"

[sources]
changes = { path = "data/changes", format = "csv" }
'''
model = '''
SELECT id, city, op, n FROM changes
QUALIFY row_number() OVER (PARTITION BY id ORDER BY n DESC) = 1 AND op <> 'delete'
'''
right = [
  ["anna", "Oslo", "update", "4"],
  ["ben", "Bern", "update", "3"],
]

[[detour.day]]
[detour.day.files]
"data/changes/1.csv" = '''
n,op,id,city
4,update,anna,Oslo
1,insert,anna,Paris
2,insert,ben,Rome
'''

[[detour.day]]
[detour.day.files]
"data/changes/2.csv" = '''
n,op,id,city
6,delete,cem,Kyiv
3,update,ben,Bern
5,insert,cem,Kyiv
'''
```

`gaps/B10.toml`:

```toml
# Somebody typed the letter O into the amount of row 2. The other rows should arrive, and row 2 be put aside with its text.

[obvious]
config = '''
output_dir = "out"

[sources]
till = "data/till.csv"
'''
model = "SELECT id, CAST(amount AS INT) AS amount FROM till"
right = [["1", "10"], ["3", "30"]]
error = "Cannot cast string '1O' to value of Int32 type"

[[obvious.day]]
[obvious.day.files]
"data/till.csv" = '''
id,amount
1,10
2,1O
3,30
'''

# Every cast that can fail is written twice, once in each model.
[detour]
config = '''
output_dir = "out"

[sources]
till = "data/till.csv"
'''
model = '''
SELECT 'good' AS kind, id, CAST(TRY_CAST(amount AS INT) AS VARCHAR) AS amount FROM till WHERE TRY_CAST(amount AS INT) IS NOT NULL
UNION ALL
SELECT 'bad' AS kind, id, amount FROM rejected
'''
right = [["good", "1", "10"], ["bad", "2", "1O"], ["good", "3", "30"]]

[[detour.day]]
[detour.day.files]
"models/rejected.sql" = "SELECT id, amount FROM till WHERE amount IS NOT NULL AND TRY_CAST(amount AS INT) IS NULL"
"data/till.csv" = '''
id,amount
1,10
2,1O
3,30
'''
```

`gaps/D08.toml`:

```toml
# Ben asks to be erased, and the store blanks his row and marks it. His old version, with his name, only gets an end.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed
-- pqflow: unique_key=id
-- pqflow: keep_history=true
-- pqflow: delete_when="is_erased"
SELECT id, name, is_erased, changed FROM customers
'''
right = [
  ["1", "Anna", "false", "1", "1", "NULL"],
]
wrong = [
  ["1", "Anna", "false", "1", "1", "NULL"],
  ["2", "Ben", "false", "1", "1", "2"],
]

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,name,is_erased,changed
1,Anna,false,1
2,Ben,false,1
'''

[[obvious.day]]
commands = [["run"], ["run", "--full-refresh"]]
[obvious.day.files]
"data/customers.csv" = '''
id,name,is_erased,changed
1,Anna,false,1
2,,true,2
'''
```

`gaps/D10.toml`:

```toml
# The amounts of 1 and 2 March were corrected. The 1st is signed, so only the 2nd may be run again.

[obvious]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=day
-- pqflow: partition_by=day
-- pqflow: lookback="1 day"
SELECT amount, CAST(day AS DATE) AS day FROM sales
'''
right = [["10", "2026-03-01"], ["21", "2026-03-02"], ["30", "2026-03-03"]]
error = "unexpected argument '--from'"

[[obvious.day]]
commands = [["run", "--from", "2026-03-02", "--to", "2026-03-02"]]
[obvious.day.files]
"data/sales.csv" = '''
day,amount
2026-03-01,11
2026-03-02,21
2026-03-03,30
'''

# A file says which days each run is for, and pqflow reads only the days of the last one. A row that is gone from the source stays.
[detour]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
runs = "data/runs.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=run
-- pqflow: unique_key=day
SELECT s.amount, s.day, r.run FROM sales s JOIN runs r ON s.day BETWEEN r.first AND r.last
WHERE r.run = (SELECT max(run) FROM runs)
'''
right = [["10", "2026-03-01", "1"], ["21", "2026-03-02", "2"], ["30", "2026-03-03", "1"]]

[[detour.day]]
[detour.day.files]
"data/runs.csv" = '''
run,first,last
1,2026-03-01,2026-03-03
'''
"data/sales.csv" = '''
day,amount
2026-03-01,10
2026-03-02,20
2026-03-03,30
'''

[[detour.day]]
[detour.day.files]
"data/runs.csv" = '''
run,first,last
1,2026-03-01,2026-03-03
2,2026-03-02,2026-03-02
'''
"data/sales.csv" = '''
day,amount
2026-03-01,11
2026-03-02,21
2026-03-03,30
'''
```

`gaps/F04.toml`:

```toml
# Two of the three tills sent nothing on 3 March.

[obvious]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"

[tests.report]
day = [{ rows_per_value = { at_least = 0.5 } }]
'''
model = "SELECT day, id FROM sales"
must_fail = true
error = "unknown variant `rows_per_value`"

[[obvious.day]]
commands = [["run"], ["test"]]
[obvious.day.files]
"data/sales.csv" = '''
day,id
2026-03-01,1
2026-03-01,2
2026-03-01,3
2026-03-02,4
2026-03-02,5
2026-03-02,6
2026-03-03,7
'''

[detour]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
'''
model = "SELECT day, id FROM sales"
must_fail = "1 of 1 tests failed"

[[detour.day]]
commands = [["run"], ["test"]]
[detour.day.files]
"data_tests/the_last_day_is_as_full_as_the_others.sql" = '''
WITH days AS (SELECT day, count(*) AS found FROM report GROUP BY day),
last AS (SELECT max(day) AS day FROM days)
SELECT d.day, d.found, (SELECT avg(found) FROM days WHERE day < (SELECT day FROM last)) AS usual
FROM days d JOIN last l ON l.day = d.day
WHERE d.found < 0.5 * (SELECT avg(found) FROM days WHERE day < (SELECT day FROM last))
'''
"data/sales.csv" = '''
day,id
2026-03-01,1
2026-03-01,2
2026-03-01,3
2026-03-02,4
2026-03-02,5
2026-03-02,6
2026-03-03,7
'''
```

`gaps/F05.toml`:

```toml
# On the second day the tent has two prices. pqflow does end with an error, but by then the bad file is in place, and whoever
# reads it doesn't see that.

[obvious]
config = '''
output_dir = "out"

[sources]
prices = "data/prices.csv"

[tests.report]
sku = ["unique"]
'''
model = "SELECT sku, cents FROM prices"
right = [["tent", "100"]]
wrong = [["tent", "100"], ["tent", "900"]]

[[obvious.day]]
commands = [["run", "--test"]]
[obvious.day.files]
"data/prices.csv" = '''
sku,cents
tent,100
'''

[[obvious.day]]
commands = [["run", "--test"]]
may_fail = true
[obvious.day.files]
"data/prices.csv" = '''
sku,cents
tent,100
tent,900
'''

# Publish it, and let everybody read only the copy.
[detour]
config = '''
output_dir = "out"

[sources]
prices = "data/prices.csv"

[tests.report]
sku = ["unique"]

[models.report]
publish = { type = "file", path = "exports/prices.csv" }
'''
model = "SELECT sku, cents FROM prices"
query = "SELECT * FROM 'exports/prices.csv'"
right = [["tent", "100"]]

[[detour.day]]
commands = [["run", "--test"]]
[detour.day.files]
"data/prices.csv" = '''
sku,cents
tent,100
'''

[[detour.day]]
commands = [["run", "--test"]]
may_fail = true
[detour.day.files]
"data/prices.csv" = '''
sku,cents
tent,100
tent,900
'''
```

`gaps/F06.toml`:

```toml
# Which run brought a row, and when.

[obvious]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=day
SELECT id, day, $run_id AS run, now() > TIMESTAMP '2026-01-01' AS has_time FROM sales
'''
right = [["1", "2026-03-01", "a", "true"], ["2", "2026-03-02", "b", "true"]]
error = "uses variable $run_id, which has no default"

[[obvious.day]]
[obvious.day.files]
"data/sales.csv" = '''
id,day
1,2026-03-01
'''

# The scheduler writes a file before each run. With `--vars`, each run would build the whole model again.
[detour]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
this_run = "data/run.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=day
SELECT s.id, s.day, r.run, now() > TIMESTAMP '2026-01-01' AS has_time FROM sales s CROSS JOIN this_run r
'''
right = [["1", "2026-03-01", "a", "true"], ["2", "2026-03-02", "b", "true"]]

[[detour.day]]
[detour.day.files]
"data/run.csv" = "run\na\n"
"data/sales.csv" = '''
id,day
1,2026-03-01
'''

[[detour.day]]
[detour.day.files]
"data/run.csv" = "run\nb\n"
"data/sales.csv" = '''
id,day
1,2026-03-01
2,2026-03-02
'''
```

`gaps/G08.toml`:

```toml
# Nothing answers at the address of the invoices, which the report doesn't need. After an error pqflow starts no other model.

[obvious]
config = '''
output_dir = "out"

[sources]
orders = "data/orders.csv"
invoices = { type = "http_api", url = "http://localhost:1/invoices", columns = { id = "text" } }
'''
model = "SELECT id FROM stg_orders"
right = [["1"], ["2"]]
error = "could not connect to the server"

[[obvious.day]]
commands = [["run", "-s", "+report"]]
[obvious.day.files]
"models/stg_orders.sql" = "SELECT id FROM orders"
"models/stg_invoices.sql" = "SELECT id FROM invoices"
"data/orders.csv" = "id\n1\n"

[[obvious.day]]
commands = [["run", "-j", "1"]]
[obvious.day.files]
"data/orders.csv" = "id\n1\n2\n"

# A run for each report, by the scheduler.
[detour]
config = '''
output_dir = "out"

[sources]
orders = "data/orders.csv"
invoices = { type = "http_api", url = "http://localhost:1/invoices", columns = { id = "text" } }
'''
model = "SELECT id FROM stg_orders"
right = [["1"], ["2"]]

[[detour.day]]
commands = [["run", "-s", "+report"]]
[detour.day.files]
"models/stg_orders.sql" = "SELECT id FROM orders"
"models/stg_invoices.sql" = "SELECT id FROM invoices"
"data/orders.csv" = "id\n1\n"

[[detour.day]]
commands = [["run", "-s", "+stg_invoices"], ["run", "-s", "+report"]]
may_fail = true
[detour.day.files]
"data/orders.csv" = "id\n1\n2\n"
```

`gaps/G09.toml`:

```toml
# A message when a run fails, and a table of all runs. pqflow has neither. What it has is the exit code, for a scheduler that
# sends messages, and a file about each run.

[obvious]
config = '''
output_dir = "out"

[sources]
'''
model = "SELECT 1 AS id"
right = [["false", "1"], ["true", "1"]]
error = "unexpected argument '--notify'"

[[obvious.day]]
commands = [["run", "--notify", "https://chat.example/hook"]]

# Keep the files, and read them as a source.
[detour]
config = '''
output_dir = "out"

[sources]
orders = "data/orders.csv"
runs = { path = "runs", format = "json" }
'''
model = "SELECT success, count(*) AS runs FROM runs WHERE event = 'finished' GROUP BY success"
right = [["false", "1"], ["true", "1"]]

[[detour.day]]
commands = [["run", "-s", "orders_in_cents", "--events", "{project}/runs/1.json"]]
[detour.day.files]
"runs/readme.txt" = "A folder for the files about the runs.\n"
"models/orders_in_cents.sql" = "SELECT CAST(amount AS INT) * 100 AS cents FROM orders"
"data/orders.csv" = "amount\n1\n"

[[detour.day]]
commands = [["run", "-s", "orders_in_cents", "--events", "{project}/runs/2.json"]]
may_fail = true
[detour.day.files]
"data/orders.csv" = "amount\nx\n"

[[detour.day]]
commands = [["run", "-s", "report"]]
```

`gaps/G13.toml`:

```toml
# A join keeps one side in memory. With a million keys of 32 characters that is more than 64 MB.

[obvious]
config = '''
output_dir = "out"
memory_limit = "64MB"

[sources]
'''
model = "SELECT count(*) AS pairs, sum(a.value) AS total FROM keys a JOIN keys b ON b.key = a.key"
right = [["1000000", "500000500000"]]
error = "exceeded the memory_limit"

[[obvious.day]]
commands = [["run", "-j", "1"]]
[obvious.day.files]
"models/keys.sql" = "SELECT value, md5(CAST(value AS VARCHAR)) AS key FROM generate_series(1, 1000000)"

# Join the keys in parts, by their first character, and each part in a model of its own.
[detour]
config = '''
output_dir = "out"
memory_limit = "64MB"

[sources]
'''
model = '''
SELECT CAST(sum(pairs) AS BIGINT) AS pairs, sum(total) AS total
FROM (SELECT * FROM part_1 UNION ALL SELECT * FROM part_2 UNION ALL SELECT * FROM part_3 UNION ALL SELECT * FROM part_4)
'''
right = [["1000000", "500000500000"]]

[[detour.day]]
commands = [["run", "-j", "1"]]
[detour.day.files]
"models/keys.sql" = "SELECT value, md5(CAST(value AS VARCHAR)) AS key FROM generate_series(1, 1000000)"
"models/part_1.sql" = '''
SELECT count(*) AS pairs, sum(a.value) AS total
FROM (SELECT * FROM keys WHERE key < '4') a JOIN (SELECT * FROM keys WHERE key < '4') b ON b.key = a.key
'''
"models/part_2.sql" = '''
SELECT count(*) AS pairs, sum(a.value) AS total
FROM (SELECT * FROM keys WHERE key >= '4' AND key < '8') a JOIN (SELECT * FROM keys WHERE key >= '4' AND key < '8') b ON b.key = a.key
'''
"models/part_3.sql" = '''
SELECT count(*) AS pairs, sum(a.value) AS total
FROM (SELECT * FROM keys WHERE key >= '8' AND key < 'c') a JOIN (SELECT * FROM keys WHERE key >= '8' AND key < 'c') b ON b.key = a.key
'''
"models/part_4.sql" = '''
SELECT count(*) AS pairs, sum(a.value) AS total
FROM (SELECT * FROM keys WHERE key >= 'c') a JOIN (SELECT * FROM keys WHERE key >= 'c') b ON b.key = a.key
'''
```

- [ ] **Measure**

Run: `./testbed gaps`
Expected: `90 measured, 0 different from requirements.toml`

- [ ] **Commit**

```bash
git add gaps gaps.md && git commit -m "feat: measure ten requirements that are wrong or need a detour"
```

### Task 4: Four that the company's run checks

- [ ] **Write the tests**

`check/tests/test_gaps.py`:

```python
import tomllib
import unittest

from check.case import Outcome
from check.gaps import ROOT, by_the_run


class Requirements(unittest.TestCase):
    def test_what_the_run_checks_has_no_case_and_names_models(self):
        requirements = tomllib.loads((ROOT / "requirements.toml").read_text(encoding="utf-8"))
        models = {path.stem for path in (ROOT / "project/models").rglob("*.sql")}
        for i in by_the_run(requirements):
            with self.subTest(i):
                self.assertFalse((ROOT / "gaps" / f"{i}.toml").exists())
                self.assertLessEqual(set(requirements[i]["by"]), models)

    def test_its_result_is_the_expected_one(self):
        found = by_the_run({"A02": {"expect": "native", "by": ["a", "b"]}, "A04": {"expect": "gap"}})
        self.assertEqual(found, {"A02": Outcome("native", "`./testbed run` checks it with a, b")})


if __name__ == "__main__":
    unittest.main()
```

```diff
diff --git a/check/tests/test_play.py b/check/tests/test_play.py
index 00bae37..03d8178 100644
--- a/check/tests/test_play.py
+++ b/check/tests/test_play.py
@@ -1,15 +1,17 @@
 import tempfile
 import unittest
-from datetime import date
+from datetime import date, datetime, timedelta
 from decimal import Decimal
 from pathlib import Path
+from types import SimpleNamespace
 from unittest.mock import patch
 
 import duckdb
 
-from check.play import differences, from_parquet
+from check.play import differences, from_parquet, new_contacts
 
 DAY = date(2026, 7, 1)
+START = datetime(2026, 7, 1)
 RIGHT = [(DAY, "club", 2, Decimal("5.00")), (DAY, "guest", 1, Decimal("1.00"))]
 
 
@@ -27,6 +29,16 @@ class Comparison(unittest.TestCase):
         self.assertEqual(differences(RIGHT, [*RIGHT, RIGHT[1]]), ["too many: 2026-07-01, guest, 1, 1.00"])
 
 
+class Contacts(unittest.TestCase):
+    def test_the_newest_ones_are_sent_again_with_the_changed_ones(self):
+        def state(*hours):
+            contacts = {n: SimpleNamespace(updated_at=START + timedelta(hours=hour)) for n, hour in enumerate(hours)}
+            return SimpleNamespace(contacts=contacts)
+
+        self.assertEqual(new_contacts(None, state(1, 2)), 2)
+        self.assertEqual(new_contacts(state(1, 2, 0), state(1, 2, 5)), 2)
+
+
 class Outputs(unittest.TestCase):
     def test_reads_a_model_that_is_one_file_and_one_that_is_a_folder_for_each_day(self):
         with tempfile.TemporaryDirectory() as name, patch("check.play.WORK", Path(name)):
```

`world/tests/test_traffic.py`:

```python
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen

from world.traffic import Traffic


class Bucket(BaseHTTPRequestHandler):
    """Answers with what was asked: the path, the host and the range."""

    def do_GET(self):
        body = f"{self.path} {self.headers['Host']} {self.headers['Range']}".encode()
        self.send_response(206)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *_):
        pass


class Counting(unittest.TestCase):
    def setUp(self):
        self.bucket = ThreadingHTTPServer(("127.0.0.1", 0), Bucket)
        Thread(target=self.bucket.serve_forever, daemon=True).start()
        self.addCleanup(self.bucket.server_close)
        self.addCleanup(self.bucket.shutdown)

    def test_a_request_goes_on_as_it_is(self):
        with Traffic(f"127.0.0.1:{self.bucket.server_port}") as traffic:
            answer = urlopen(Request(f"{traffic.url}/halden/clicks/a%3D1.gz?x=1", headers={"Range": "bytes=0-9"}))
            right = f"/halden/clicks/a%3D1.gz?x=1 {traffic.url.removeprefix('http://')} bytes=0-9"
            self.assertEqual((answer.status, answer.read().decode()), (206, right))

    def test_counts_each_file_once_and_no_lists_or_heads(self):
        with Traffic(f"127.0.0.1:{self.bucket.server_port}") as traffic:
            for path in ("clicks/a", "clicks/a", "clicks/b", "exports/c", "?prefix=clicks"):
                urlopen(f"{traffic.url}/halden/{path}").read()
            head = urlopen(Request(f"{traffic.url}/halden/clicks/d", method="HEAD"))
            self.assertGreater(int(head.headers["Content-Length"]), 0)
            self.assertEqual(traffic.files("halden/clicks"), 2)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ImportError: cannot import name 'by_the_run'`, `ImportError: cannot import name 'new_contacts'` and `ModuleNotFoundError: No module named 'world.traffic'`

- [ ] **Count what pqflow reads, and compare it**

`world/traffic.py`:

```python
"""Stands between pqflow and the bucket, and counts the files that pqflow reads."""

from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from typing import Self
from urllib.parse import unquote, urlsplit


class Traffic:
    """`read` has the path of every file that was asked for. The requests go on as they are, or their signature would be wrong."""

    def __init__(self, host: str, port: int = 0) -> None:
        self.read: set[str] = set()
        lock = Lock()
        traffic = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            # Without this the body of an answer waits until the other side has confirmed its head.
            disable_nagle_algorithm = True

            def forward(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                path = unquote(urlsplit(self.path).path)
                # The list of files is asked for at the bucket itself.
                if self.command == "GET" and path.count("/") > 1 and not path.endswith("/"):
                    with lock:
                        traffic.read.add(path)
                connection = HTTPConnection(host, timeout=60)
                try:
                    connection.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
                    for name, value in self.headers.items():
                        connection.putheader(name, value)
                    connection.endheaders(body or None)
                    answer = connection.getresponse()
                    data = answer.read()
                finally:
                    connection.close()
                self.send_response_only(answer.status)
                for name, value in answer.getheaders():
                    if name.lower() not in ("transfer-encoding", "connection", "content-length"):
                        self.send_header(name, value)
                # A HEAD has the length of what a GET would send.
                length = answer.getheader("Content-Length") if self.command == "HEAD" else None
                self.send_header("Content-Length", length or str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_HEAD = do_PUT = do_POST = do_DELETE = forward

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def files(self, folder: str) -> int:
        """How many files below a folder of the bucket were read since the last `read.clear()`."""
        return sum(path.startswith(f"/{folder}/") for path in self.read)

    def __enter__(self) -> Self:
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()
```

```diff
diff --git a/check/gaps.py b/check/gaps.py
index 4365475..935f9af 100644
--- a/check/gaps.py
+++ b/check/gaps.py
@@ -20,6 +20,15 @@ def measure_file(path: Path) -> Outcome:
         return Outcome("broken", f"{type(error).__name__}: {error}")
 
 
+def by_the_run(requirements: dict) -> dict[str, Outcome]:
+    """Those that need the company's servers. `./testbed run` fails when these models aren't as expected."""
+    return {
+        i: Outcome(wanted["expect"], f"`./testbed run` checks it with {', '.join(wanted['by'])}")
+        for i, wanted in requirements.items()
+        if "by" in wanted
+    }
+
+
 def main() -> int:
     parser = argparse.ArgumentParser(prog="./testbed gaps")
     parser.add_argument("ids", nargs="*", help="only these requirements, such as A07")
@@ -32,6 +41,8 @@ def main() -> int:
     unknown = sorted((set(options.ids) - set(paths)) | (set(paths) - set(requirements)))
     if unknown:
         parser.error(f"no case or no requirement: {', '.join(unknown)}")
+    if both := sorted(set(paths) & set(by_the_run(requirements))):
+        parser.error(f"a case and `by`: {', '.join(both)}")
     chosen = {i: path for i, path in paths.items() if not options.ids or i in options.ids}
 
     with ThreadPoolExecutor(PARALLEL) as pool:
@@ -49,7 +60,7 @@ def main() -> int:
 
     broken = any(outcome.result == "broken" for outcome in outcomes.values())
     if options.pinned and not options.ids and not broken:
-        (ROOT / "gaps.md").write_text(render(options.image, requirements, outcomes), encoding="utf-8")
+        (ROOT / "gaps.md").write_text(render(options.image, requirements, outcomes | by_the_run(requirements)), encoding="utf-8")
     return 1 if options.pinned and different else 0
 
 
diff --git a/check/play.py b/check/play.py
index c4c8633..456f3e7 100644
--- a/check/play.py
+++ b/check/play.py
@@ -30,6 +30,7 @@ from world.office import Rate
 from world.payments import Payments
 from world.s3 import REGION, Bucket
 from world.support import SupportApi
+from world.traffic import Traffic
 
 ROOT = Path(__file__).resolve().parent.parent
 WORK = ROOT / ".work"
@@ -157,6 +158,19 @@ def is_right(where: str, right: Rows, found: Rows) -> bool:
     return not wrong
 
 
+def is_count(what: str, right: int, found: int) -> bool:
+    print(f"  {'✓' if found == right else '✗'} {what}: {found:,}" + ("" if found == right else f", right is {right:,}"))
+    return found == right
+
+
+def new_contacts(before: company.State | None, now: company.State) -> int:
+    """How many the CRM has to send: on the first day all, and then those since the newest change that pqflow knows."""
+    if before is None:
+        return len(now.contacts)
+    newest = max(contact.updated_at for contact in before.contacts.values())
+    return sum(contact.updated_at >= newest for contact in now.contacts.values())
+
+
 def finds_the_persons(true: dict[int, int]) -> bool:
     """How well the rules do, also when the model follows them. The generator knows who everybody is."""
     score = identity.score(true, {record: person for record, _, person in from_parquet("customer_identity")})
@@ -176,7 +190,9 @@ def has_skipped(expected: set[str]) -> bool:
     return skipped == expected
 
 
-def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bucket, databases: Databases) -> bool:
+def play(
+    crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bucket, traffic: Traffic, databases: Databases
+) -> bool:
     environment = {
         "STORE_URL": f"{SERVER}/store?sslmode=disable",
         "REPORTS_URL": f"{SERVER}/reports?sslmode=disable",
@@ -193,7 +209,7 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
         "AWS_ACCESS_KEY_ID": bucket.key,
         "AWS_SECRET_ACCESS_KEY": bucket.secret,
         "AWS_REGION": REGION,
-        "AWS_ENDPOINT": f"http://{bucket.host}",
+        "AWS_ENDPOINT": traffic.url,
         "AWS_ALLOW_HTTP": "true",
     } | urls(os.environ["MSSQL_PASSWORD"])
     with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as server:
@@ -233,7 +249,8 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             print(f"    support was asked {desk.requests} times for {len(desk.tickets)} tickets")
             billing.requests = 0
             execute(environment, day, "pqflow", "run", "--test", "--results", "../.work/results.json")
-            print(f"    the CRM sent {crm.sent} of {len(now.contacts)} contacts, billing was asked {billing.requests} times")
+            print(f"    billing was asked {billing.requests} times")
+            good &= is_count("contacts that the CRM sent", new_contacts(before, now), crm.sent)
             # Every day somebody writes to support.
             good &= has_skipped(set() if day == 0 else READS_FILES - new - {"stg_ticket_messages"})
             execute(environment, day, "pqflow", "test")
@@ -261,11 +278,14 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             good &= is_right("published", report, from_postgres())
             good &= destinations_are_right(right, bucket, crm, segments, changed)
             crm.received = 0
+            traffic.read.clear()
             # A scheduler that runs twice must not count anything twice, or build again what hasn't changed.
             execute(environment, day, *PREPARE)
             execute(environment, day, *FETCH)
             execute(environment, day, "pqflow", "run", "--results", "../.work/results.json")
             good &= has_skipped(READS_FILES)
+            # A21, issue 331: nothing is new, and pqflow gets every file of the clicks all the same.
+            good &= is_count("files of clicks read again", files.clicks, traffic.files("halden/clicks"))
             good &= is_right("published, after a second run", report, from_postgres())
             good &= destinations_are_right(right, bucket, crm, segments, 0)
             before = now
@@ -286,9 +306,10 @@ def main() -> int:
             Bank(port=8081) as bank,
             BillingApi(Billing(SEED), port=8082) as billing,
             SupportApi(port=8083) as desk,
+            Traffic(S3_HOST, port=8084) as traffic,
             connected(SEED) as databases,
         ):
-            good = play(crm, bank, billing, desk, bucket, databases)
+            good = play(crm, bank, billing, desk, bucket, traffic, databases)
     except Failed as error:
         print(f"  ✗ {error}")
         good = False
diff --git a/world/files.py b/world/files.py
index 9115934..b96ee8a 100644
--- a/world/files.py
+++ b/world/files.py
@@ -19,6 +19,7 @@ class Files:
     orders: Iterable[Order] = ()  # all until the last day, for the visits that lead to them
     right: dict[str, list[tuple]] = field(default_factory=dict)
     rates: bytes = b""
+    clicks: int = 0  # files in the bucket, one for each day
 
     def arrive(self, days: list[date], state: State) -> set[str]:
         """Write the files of these days. Returns the models for which there is something new."""
@@ -38,6 +39,7 @@ class Files:
             "stg_clicks": clicks.deliver(self.put, self.seed, days, self.orders),
             "stg_exchange_rates": office.rates(self.seed, days),
         }
+        self.clicks += len(days)
         for model, rows in new.items():
             self.right.setdefault(model, []).extend(astuple(row) for row in rows)
         self.rates = office.rates_as_csv([office.Rate(*row) for row in self.right["stg_exchange_rates"]])
```

- [ ] **See everything pass**

Run: `./testbed test && ./testbed gaps`
Expected: `Ran 189 tests`, `OK`, and `90 measured, 0 different from requirements.toml`. It writes `gaps.md`, which after this task differs from the one before this plan by:

```diff
diff --git a/gaps.md b/gaps.md
index c29948d..4382481 100644
--- a/gaps.md
+++ b/gaps.md
@@ -2,19 +2,22 @@
 
 Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.
 
-68 of 96 requirements are measured: 9 wrong, 11 gap, 19 workaround, 29 native.
+94 of 96 requirements are measured: 12 wrong, 19 gap, 26 workaround, 37 native.
 
 ## Wrong, without an error
 
 | ID | Requirement | What happens | Detour | Issue |
 |---|---|---|---|---|
 | A07 | Declare the column types of a CSV file | [['123', '1.50'], ['4567', '2.25']] instead of [['00123', '1.50'], ['04567', '2.25']] | [yes](gaps/A07.toml) | nandanthakur/pqflow#326 |
+| A19 | A change log with several, unordered changes per key | [['anna', 'Oslo', 'update', '4'], ['ben', 'Rome', 'insert', '2']] instead of [['anna', 'Oslo', 'update', '4'], ['ben', 'Bern', 'update', '3']] | [yes](gaps/A19.toml) | nandanthakur/pqflow#329 |
 | A20 | Files in folders below the folder of a source | [['1', '10']] instead of [['1', '10'], ['2', '20']] | - | nandanthakur/pqflow#330 |
 | A22 | Files that a source doesn't read, such as `.DS_Store`, change nothing | no error | - | nandanthakur/pqflow#332 |
 | C05 | A change that arrives after a newer one | [['1', 'Berlin', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-03-01 00:00:00'], ['1', 'Hamburg', '2026-03-01 00:00:00', '2026-03-01 00:00:00', 'NULL']] instead of [['1', 'Berlin', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-02-01 00:00:00'], ['1', 'Hamburg', '2026-03-01 00:00:00', '2026-03-01 00:00:00', 'NULL'], ['1', 'Munich', '2026-02-01 00:00:00', '2026-02-01 00:00:00', '2026-03-01 00:00:00']] | [yes](gaps/C05.toml) | nandanthakur/pqflow#329 |
 | D02 | A daily picture of stock, when the source has only today's | [['2026-01-02', 'A', '3']] instead of [['2026-01-01', 'A', '5'], ['2026-01-02', 'A', '3']] | [yes](gaps/D02.toml) | nandanthakur/pqflow#325 |
+| D08 | Erase a person everywhere, also in history, snapshots and published copies | [['1', 'Anna', 'false', '1', '1', 'NULL'], ['2', 'Ben', 'false', '1', '1', '2']] instead of [['1', 'Anna', 'false', '1', '1', 'NULL']] | - | - |
 | D09 | Reports that depend on today's date | [['1', 'false']] instead of [['1', 'true']] | [yes](gaps/D09.toml) | nandanthakur/pqflow#328 |
 | E16 | Tax on an amount, exact to the cent | [['2.97']] instead of [['2.98']] | [yes](gaps/E16.toml) | nandanthakur/pqflow#334 |
+| F05 | Bad data never replaces the output | [['tent', '100'], ['tent', '900']] instead of [['tent', '100']] | [yes](gaps/F05.toml) | - |
 | F07 | A misspelled part of `pqflow.toml` is an error | no error | - | nandanthakur/pqflow#327 |
 | G03 | Several tables that change together | [['line', '1'], ['order', '1'], ['order', '2']] instead of [['line', '1'], ['order', '1']] | [yes](gaps/G03.toml) | - |
 
@@ -23,15 +26,23 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | ID | Requirement | What happens | Detour | Issue |
 |---|---|---|---|---|
 | A04 | One request per parent row, such as the messages of each ticket | "each" does not apply to a http_api source | - | - |
+| A05 | GraphQL with pages | the server sent the same page again | - | - |
 | A06 | Lists of objects from MongoDB as rows | Operator -> is not yet supported | - | - |
 | A10 | Files that aren't UTF-8 | invalid utf-8 | - | - |
 | A13 | XML | format "xml" is not supported | - | - |
 | A14 | A JSON file that is one array, or a field with changing types | Expected JSON record to be an object | - | - |
 | A17 | The file name as a column, to know the shop and the day | No field named filename | - | - |
+| A18 | Files from SFTP | unsupported location 'sftp:// | - | - |
+| A21 | Download only the new files of a folder in object storage | `./testbed run` checks it with stg_clicks | - | nandanthakur/pqflow#331 |
 | B11 | Pseudonyms with a secret key | Invalid function 'hmac' | - | - |
+| B12 | Mark and mask personal data | unknown field `personal` | - | - |
 | B13 | One rule used by many models | only supports a single SQL statement | - | - |
 | B15 | Whole-number keys that stay the same | cycle detected | - | - |
 | D06 | Late rows **and** merging by key | sets both lookback and unique_key | - | - |
+| E14 | A forecast or a score from a model in Python | table 'datafusion.public.scores' not found | - | - |
+| G10 | Descriptions and owners of tables | unknown field `description` | - | - |
+| G11 | Something before or after a run, such as a grant | unknown field `after` | - | - |
+| G12 | Undo a run in object storage | snapshots are local only | - | - |
 | G14 | Publish to a web API that wants OAuth | "oauth" does not apply to a http destination | - | - |
 
 ## Only with a detour
@@ -45,23 +56,35 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | B03 | Compare names without accents (`Müller`, `Muller`) | Invalid function 'unaccent' | [yes](gaps/B03.toml) | - |
 | B04 | Similar names | Invalid function 'jaro_winkler_similarity' | [yes](gaps/B04.toml) | - |
 | B07 | Small lookup tables kept with the project | table 'datafusion.public.statuses' not found | [yes](gaps/B07.toml) | - |
+| B10 | Bad rows aside, good rows on | Cannot cast string '1O' to value of Int32 type | [yes](gaps/B10.toml) | nandanthakur/pqflow#320 |
 | C02 | History when it has none, by comparing values | is incremental but sets no updated_at column | [yes](gaps/C02.toml) | - |
 | C03 | Some columns with history, others without | keep_history must be true or false | [yes](gaps/C03.toml) | - |
+| D10 | Run again for some past days only | unexpected argument '--from' | [yes](gaps/D10.toml) | - |
 | E07 | Months in columns to rows, and back | Unsupported ast node Pivot | [yes](gaps/E07.toml) | - |
 | E08 | A purchase path in order (view, cart, pay) | Unsupported ast node MatchRecognize | [yes](gaps/E08.toml) | - |
 | E09 | The latest three orders of each customer | OuterReferenceColumn | [yes](gaps/E09.toml) | - |
 | E11 | The nearest shop | Invalid function 'st_distance' | [yes](gaps/E11.toml) | - |
 | E17 | Amounts of two models below each other, each in a column of its own | Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous | [yes](gaps/E17.toml) | nandanthakur/pqflow#335 |
 | F03 | Fail only when more than 1% is bad | error_if | [yes](gaps/F03.toml) | - |
+| F04 | Far fewer rows than on other days | unknown variant `rows_per_value` | [yes](gaps/F04.toml) | - |
+| F06 | The run and the load time in each row | uses variable $run_id, which has no default | [yes](gaps/F06.toml) | - |
 | G02 | One model to two destinations | publish: must look like | [yes](gaps/G02.toml) | - |
 | G04 | One file per country, or an Excel file | "partition_by" does not apply to a file destination | [yes](gaps/G04.toml) | - |
 | G05 | Lists and structs to a database | column 'names' has the type List(Utf8), which has no SQLite counterpart | [yes](gaps/G05.toml) | - |
+| G08 | Billing is down, and other reports still arrive | could not connect to the server | [yes](gaps/G08.toml) | - |
+| G09 | Alerts and a history of runs | unexpected argument '--notify' | [yes](gaps/G09.toml) | - |
+| G13 | Joins larger than memory | exceeded the memory_limit | [yes](gaps/G13.toml) | - |
 | G15 | Only the changed rows of a computed report | is incremental but sets no updated_at column | [yes](gaps/G15.toml) | - |
 
 ## Works
 
 | ID | Requirement | What happens | Detour | Issue |
 |---|---|---|---|---|
+| A01 | Join tables of several databases in one model | the right rows | - | - |
+| A02 | Web APIs with pages and OAuth | `./testbed run` checks it with stg_crm_contacts | - | - |
+| A03 | Only new rows of a web API | `./testbed run` checks it with stg_crm_contacts | - | - |
+| A15 | Excel | `./testbed run` checks it with stg_budget | - | - |
+| A16 | Columns that come and go between files | the right rows | - | - |
 | B01 | Keep the newest of several copies | the right rows | - | - |
 | B02 | Normalise phone numbers and email addresses | the right rows | - | - |
 | B05 | Groups of matches (A = B, B = C) | the right rows | - | - |
@@ -76,6 +99,8 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | C08 | Calendar with 4-4-5 months and holidays | the right rows | - | - |
 | D01 | Facts with the dimension as it was then | the right rows | - | - |
 | D03 | One row per order that fills up (ordered, sent, delivered) | the right rows | - | - |
+| D04 | Late rows within some days | the right rows | - | - |
+| D05 | Late rows within weeks | the right rows | - | - |
 | D07 | A closed month that never changes, corrections in the next | the right rows | - | - |
 | E01 | Sessions from clicks | the right rows | - | - |
 | E02 | Credit shared over several campaigns | the right rows | - | - |
@@ -89,6 +114,7 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | E15 | An amount split over rows, with no cent lost | the right rows | - | - |
 | E18 | Working hours between two times | the right rows | - | - |
 | E19 | Items by their share of the revenue (ABC) | the right rows | - | - |
+| F01 | Checks of columns, relations and types | an error, as it should be | - | - |
 | F02 | Systems have to agree, within a tolerance | an error, as it should be | - | - |
 | G01 | Only changed and deleted rows to a database and an API | the right rows | - | - |
 
@@ -96,31 +122,5 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 
 | ID | Requirement | Expected |
 |---|---|---|
-| A01 | Join tables of several databases in one model | native |
-| A02 | Web APIs with pages and OAuth | native |
-| A03 | Only new rows of a web API | native |
-| A05 | GraphQL with pages | gap |
-| A15 | Excel | native |
-| A16 | Columns that come and go between files | native |
-| A18 | Files from SFTP | gap |
-| A19 | A change log with several, unordered changes per key | open |
-| A21 | Download only the new files of a folder in object storage | gap |
-| B10 | Bad rows aside, good rows on | gap |
-| B12 | Mark and mask personal data | gap |
-| D04 | Late rows within some days | native |
-| D05 | Late rows within weeks | native |
-| D08 | Erase a person everywhere, also in history, snapshots and published copies | gap |
-| D10 | Run again for some past days only | open |
-| E14 | A forecast or a score from a model in Python | gap |
-| F01 | Checks of columns, relations and types | native |
-| F04 | Far fewer rows than on other days | gap |
-| F05 | Bad data never replaces the output | gap |
-| F06 | The run and the load time in each row | gap |
 | G06 | Go on after a crash | native |
 | G07 | Two schedules at the same time | gap |
-| G08 | Billing is down, and other reports still arrive | open |
-| G09 | Alerts and a history of runs | gap |
-| G10 | Descriptions and owners of tables | gap |
-| G11 | Something before or after a run, such as a grant | gap |
-| G12 | Undo a run in object storage | gap |
-| G13 | Joins larger than memory | gap |
```

Run: `./testbed run`
Expected, with exit code 0 (the times differ, and by a few also the number of requests to support):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 18615 payments, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 15642 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.7s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  5.0s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  7.2s
    billing was asked 23 times
  ✓ contacts that the CRM sent: 4,025
  ✓ skipped: nothing
  ✓ pqflow test  1.7s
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
  ✓ pqflow run --results ../.work/results.json  2.9s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ files of clicks read again: 546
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
  ✓ pqflow run --test --results ../.work/results.json  6.9s
    billing was asked 11 times
  ✓ contacts that the CRM sent: 31
  ✓ skipped: dim_date, stg_budget, stg_plans
  ✓ pqflow test  1.7s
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
  ✓ pqflow run --results ../.work/results.json  3.3s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ files of clicks read again: 547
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
Everything is right, after 71s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 31 contacts sent on each of the days 1 to 5, and 551 of 551 click files read again on the last

- [ ] **Commit**

```bash
git add world check gaps.md && git commit -m "feat: let the company's run check four requirements"
```

### Task 5: Does it notice a mistake? And the documentation

Undo each with `git checkout .`. The first one needs only the cases, the second only the tests, and the third a run:

- [ ] **The window of late rows is too short.** In `gaps/D04.toml`, `lookback="2 days"` instead of `"3 days"`. Expected: `✗ D04  broken`, as click 3 is missing, and exit code 1
- [ ] **A requirement names a model that isn't there.** In `requirements.toml`, `by = ["stg_budgets"]` for A15. Expected: `FAIL: test_what_the_run_checks_has_no_case_and_names_models` with `[A15]`
- [ ] **pqflow asks the CRM for everything.** In `project/pqflow.toml`, take `incremental` out of `[sources.crm_contacts]`. Expected: `✗ contacts that the CRM sent: 4,035, right is 31` on day 1, and exit code 1. Every model is right, so only the counting sees it

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index f7630e6..b809775 100644
--- a/README.md
+++ b/README.md
@@ -57,6 +57,7 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/planning.py` | the right budget against what happened |
 | `world/shelves.py` | the right slow stock, and which items matter |
 | `world/exports.py` | the right files of orders, and which segments the CRM has to know |
+| `world/traffic.py` | counts the files that pqflow reads from S3 |
 | `world/clickhouse.py` | reads what pqflow published for the dashboards |
 | `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
@@ -75,7 +76,7 @@ way around it, if there is one. The model is always called `report`.
 | `right` | the rows it should have, as text, in any order. Work them out by hand, never with pqflow |
 | `error` | a part of the message with which pqflow refuses it today |
 | `wrong` | the rows that it has today, when it finishes without an error |
-| `must_fail` | `true` when an error of the last command is the right result |
+| `must_fail` | `true` when an error of the last command is the right result, or a part of that error |
 | `[[obvious.day]]` | `files` to write and `commands` to run (`run` if there are none), one day after another. `wait` is in seconds |
 
 A case that publishes has a `query` too, which reads the result instead of the model `report`: from files below `exports/`, or from
@@ -83,7 +84,11 @@ the SQLite database that `database` names. `may_fail = true` in a day goes on af
 
 A file is a text, or a table with `text`, `line` (repeated `times` times, with `{n}` as its number), `tail`, `encoding` and
 `hours_old`, which dates it back.
-`{in 2 seconds}` in a file becomes that time, in UTC.
+`{in 2 seconds}` in a file becomes that time, in UTC. With `sql` instead, the file is a SQLite database made by these statements.
+`{project}` in a command is the folder of the case.
+
+`[[obvious.web]]` is an answer of a web server, whose address is `{web}` in `config`: `json` for the requests that contain `when`,
+or for all others if there is none. The first one that fits is sent.
 
 | Result | When |
 |---|---|
@@ -93,6 +98,9 @@ A file is a text, or a table with `text`, `line` (repeated `times` times, with `
 | `wrong` | it has the rows of `wrong`, whether there is a detour or not |
 | `broken` | anything else: the case needs a look |
 
+A requirement that needs the company's servers has no case. `by` in `requirements.toml` names the models with which `./testbed run`
+checks it.
+
 ## A new pqflow
 
 Put its image into `pqflow-version`, run `./testbed gaps`, and change `expect` in `requirements.toml` where a result
```

- [ ] **Run everything once more**

Run: `git status --short gaps project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `gaps` and `project`; `Ran 189 tests`, `OK`; `90 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop.** Part 2, the events of days 2 to 9, gets a plan of its own

```bash
git add README.md && git commit -m "docs: describe what a case can have"
```
