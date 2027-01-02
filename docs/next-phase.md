# The next phase of pqflow: why the gaps are there, and how to close them

Written on 2 January 2027 for pqflow v0.5.0. There were 38 open requirements: 1 wrong, 12 gaps and 25 detours. Step 0 left 35.
Each cause below was looked up in pqflow's code, and the doubtful ones were tried.

## Where it stands

All steps are in pqflow's `main` since 2 January 2027 ([433](https://github.com/nandanthakur/pqflow/pull/433)), but not in a release yet. With its commit 45a31e1, which
`pqflow-version` names now: **109 of 123 cases work, 7 need a detour and 7 are gaps.** The company run also checks G07 now.

| Step | Closed | Not as planned |
|---|---|---|
| 1 to 3 | A05, A09, A11, A12, A13, A19, B03, B04, B11, C02, C03, D11, G02, G05, G07, G15 | |
| 4 | B13, E07 | the functions are put into the SQL when a project loads, so "parse once" was not needed |
| 5 | B12, F04, G09, G10 | `newest_rows` compares the days in the table and needs no history. Messages about a failed run stay with the scheduler: **G20** |
| 6 | G04 | no Excel file: **G19** |
| 6 | G13 in part | a join that is too large is tried again by sorting. 4 million rows fit in 256 MB, but the case with 64 MB still fails |

The cases use the new settings, so with v0.5.0 they fail.

The rest of this page is the plan as it was written.

## The short answer

- **Most gaps have one of five causes in pqflow.** The largest: pqflow knows that a row changed only by a column with a time.
- **27 of the 38 can be closed**, 3 of them in the testbed alone. Then 3 wait for other projects or a new dependency, and 8 are better left as they are.
- **First the small ones** (9 requirements, about a pull request each), then **changes by value**, then **files that aren't clean tables**, with XML.

## Why it happens

Paths are in pqflow's `src/`, at v0.5.0.

### 1. A change is only known by a time

| Where | What it does | So |
|---|---|---|
| `project/settings.rs:98` | `incremental` needs an `updated_at` | no history and no "only what changed" for a list without one: **C02, G15** |
| `project/config/models.rs:149` | `keep_history` is yes or no for the whole row | a new phone number is a new version of the customer: **C03** |
| `engine/publish.rs:351` | a destination gets what is newer than that time | the same for what is published: **G15** |
| `engine/runner/write.rs:248` | an append reads only what is later than its newest row | a row of the same second is left out: **D11** |
| `engine/runner/late.rs:55` | `late` counts in days | no late rows in a log with a counter: **A19** |
| `project/dag.rs:533` | a model can't read its own last output | no numbers that go on from the last one: **B15** |

### 2. A file goes to a ready-made reader as it is

`inputs/sources.rs:419` gives DataFusion's CSV reader a header, a delimiter and types. Nothing of pqflow's own looks at the lines first.

- Lines before the header, totals and uneven lines fail (**A11**). DataFusion has an option for short lines, `truncated_rows`, that pqflow doesn't pass on.
- There is no place to say where a fixed-width field starts (**A12**), or how a date or a number is written (**A09**).
- A folder gives only the files that end like their format (`project/config/sources.rs:146`), so `.txt` files have to be renamed.
- XML is no format (**A13**).

### 3. The SQL is DataFusion's, and little is added

- pqflow adds the JSON functions in one place, `project/json_text.rs:33`. No others: **B03, B04, B11, E11**. The crates for the first
  three are in the lock file already, through other dependencies.
- There is no place to define a function of the project (**B13**). One would have to be seen everywhere, and the SQL is parsed anew in four modules of `project/`
  and `util/`: `dag`, `json_text`, `clock` and `sql`.
- `PIVOT` and `MATCH_RECOGNIZE` (**E07, E08**) are parsed, but not planned. DataFusion 56 has a hook for this, `RelationPlanner`, which pqflow doesn't use.
- **E09, E17, G13** are limits of DataFusion itself.

### 4. A model is one table with one destination

- `project/config/publish.rs:22` reads one table, not a list (**G02**). A file destination writes one file (`connectors/file_destination.rs:35`), and no Excel (**G04**).
- A type without a counterpart in the database is refused (`connectors/databases/shared/replace.rs:440`): **G05**.
- The settings say how a model is built, and nothing about what it means, who owns it or what is personal: **G10, B12**. Nothing runs after a publish: **G11**.

### 5. A run knows nothing of the other runs

- The results file is replaced each time. So there is no history (**G09**), and a check can't compare with other days (**F04**).
- A second run tries for 250 ms and gives up (`storage/lock.rs:27`), with the same exit code 1 as any failure (`main.rs:329`): **G07**.

### The rest

| | Cause |
|---|---|
| A05 | the page is put at the top of the body (`connectors/http_api/pages.rs:215`), and GraphQL wants it in `variables` |
| A18, A23, A24, E14 | each needs another system: an SSH client, a reader for Delta or Iceberg, Python |
| B07 | no gap: a CSV file in the project is a source. Only dbt's word for it, `seeds`, is missing |
| **D10, F03, F06** | **the testbed was wrong, not pqflow.** See step 0 |

## What was tried

| | Result |
|---|---|
| D10, F06 | `on_vars_change = "append"` does both: one past day is replaced, and each row has the ID of its run |
| F03 | `severity = "quarantine"` with `max_quarantined = "1%"`: 1 bad row of 200 is put aside, 3 stop the run |
| G13 | a patched pqflow that uses a sort-merge join. **512 MB and 10 million rows: the hash join fails, this one takes 2.7 s.** So do 20 million rows with 1 GB, in 3.3 s. **With 64 to 256 MB it fails too.** Where both fit it takes 0.37 s instead of 0.14 s, so it is no good default |
| `.txt` files | a folder of them is "No files found", and `data/*.txt` is not found either |

## The order

S is about one pull request, M two or three. The sizes are guesses from reading the code.

| Step | What | Closes | Size |
|---|---|---|---|
| **0. Testbed**, done on 2 January | the settings above are used, and the company runs without `create_views.py`, as pqflow reads JSON text now | D10, F03, F06 | S |
| **1. Small ones** | the list below | A05, A19, B03, B04, B11, D11, G02, G05, G07 | 7 × S, D11 and G02 S to M |
| **2. Changes by value** | compare each row with the last output | C02, C03, G15 | M + S |
| **3. Files as lines** | lines to skip, fixed widths, formats of numbers and dates, names of files; then XML | A09, A11, A12, A13 | M + M |
| **4. Shared SQL** | parse once, then functions of the project ([417](https://github.com/nandanthakur/pqflow/issues/417)), then `PIVOT` | B13, E07 | S + M + S |
| **5. Meaning and history** | descriptions, then personal data ([421](https://github.com/nandanthakur/pqflow/issues/421)); a history of runs and a check that uses it ([418](https://github.com/nandanthakur/pqflow/issues/418)) | B12, F04, G09, G10 | 2 × M |
| **6. When there is time** | a file per value, and the join | G04, G13 | S + S |

Why this order: step 1 has the only wrong result and costs little. Step 2 repairs the cause with the most gaps. Step 3 removes `prepare.py`, the largest program that
Halden needs beside pqflow. If a German customer is near, XML comes first, because of e-invoices ([next.md](next.md)).

### Step 1: the small ones

| | Change | Issue |
|---|---|---|
| D11 | append the rows of the newest time that the output doesn't have. **Not when the SELECT has `now()` or a variable:** then no row is like its copy, and each run would add all of them again. Keep the warning there. Publishing has the same filter, and has to send these rows too | [424](https://github.com/nandanthakur/pqflow/issues/424) |
| A19 | `late = 1000` for a whole-number `updated_at` | [425](https://github.com/nandanthakur/pqflow/issues/425) |
| A05 | `parameter` may be a path, such as `/variables/after` | [426](https://github.com/nandanthakur/pqflow/issues/426) |
| G07 | `run --wait "10 minutes"`, and an exit code of its own for a held lock | [427](https://github.com/nandanthakur/pqflow/issues/427) |
| B03, B04, G05 | the functions `unaccent`, `jaro_winkler_similarity` and `to_json` | [428](https://github.com/nandanthakur/pqflow/issues/428), [429](https://github.com/nandanthakur/pqflow/issues/429), [432](https://github.com/nandanthakur/pqflow/issues/432) |
| B11 | `hmac(text, 'name')`, with the key under that name in `pqflow.toml` as `${...}`. Not as a variable: those are written to the state file | [430](https://github.com/nandanthakur/pqflow/issues/430) |
| G02 | `publish` takes a list. The state has to remember each destination, so that one that fails is tried again alone | [431](https://github.com/nandanthakur/pqflow/issues/431) |

[416](https://github.com/nandanthakur/pqflow/issues/416), the missing warning with `--defer`, belongs here too.

### Step 2: changes by value

An incremental model with a `unique_key` and without `updated_at` reads its whole SELECT, compares it with its last output, and gives the rows that differ the time of the
run. History and publishing then work as they do today, because they get the time they need.

- C03 is the same comparison over some columns: `keep_history = ["city"]`. The others are updated in all versions.
- Columns made by `now()` must not count as a difference, as in D11.
- It can't know when something changed, only when a run saw it. The documentation has to say so.
- After it, `each` can ask again for tickets that changed. With that, `fetch_messages.py` can go.

### Step 3: files as lines

One step before the CSV reader, for `skip_lines`, lines to leave out, `columns` with a start and a width, and a pattern for the names of files. `columns` gets a format for dates
and numbers. XML is a reader of its own: the path of the rows, and a path for each column. pqflow has `quick-xml` already, through Excel.

### Step 4: shared SQL

Put the body of a function into the parsed SQL before it is planned. Then lineage, `--dry-run` and the fingerprint work without changes of their own. This needs one place that
parses a model's SQL, which is the first pull request. `PIVOT` then becomes the `SUM(...) FILTER` that people write by hand today.

## What waits

| | For |
|---|---|
| E17 | a DataFusion release with its fix. 56.1.0 doesn't have it ([335](https://github.com/nandanthakur/pqflow/issues/335)) |
| A24 | `iceberg-datafusion` 0.12 ([243](https://github.com/nandanthakur/pqflow/issues/243)). The newest is 0.11.0 |
| A23 | your decision about a large dependency, below |
| G13 under 512 MB | [the spilling hash join](https://github.com/apache/datafusion/issues/24768) of DataFusion, which is planned and not built. In step 6 pqflow only tries a failed join again as a sort-merge join |

## What I would not build

| | Instead |
|---|---|
| A18 SFTP | a tool that copies files, such as rclone, before the run |
| E14 Python | the script runs between two runs, and its file is a source. pqflow promises to need no Python |
| G11 after a run | the scheduler. Create the view once: in most databases a publish keeps the table |
| B07, E09 | a source, and `QUALIFY`. Both are the normal way |
| B15 | keys from a hash, which work (B14) |
| E08 | SQL with window functions. There is a [crate](https://github.com/datafusion-contrib/datafusion-match-recognize), still an early preview |
| E11 | the distance as a formula, which a function of step 4 can hold |

## New dependencies, to approve

| Crate | For | |
|---|---|---|
| `hmac`, `unicode-normalization`, `strsim` | step 1 | small, widely used, and in the lock file already |
| `quick-xml` | step 3 | there already through `calamine` |
| `rust_xlsxwriter` | G04, only for Excel | 1.1 MB of source, one dependency. A file per country needs nothing |
| `deltalake-core` | A23 | **45 direct dependencies.** It uses the same Arrow and `object_store` as pqflow. As an optional feature, if at all |

## When it is done

- Each pull request in pqflow closes its requirement here: the obvious way in `gaps/<ID>.toml` gives the right rows, and its detour is deleted.
- The cases of G05, B11 and G09 first get the syntax that is decided on. Alerts of G09 stay with the scheduler, so that case is split.
- `prepare.py` and `fetch_messages.py` are gone too, and `./testbed run` still has all checks green.
- A project that uses none of the new settings builds nothing again after the upgrade (H09).

Then 117 of the 128 requirements work, and the other 11 are in the two tables above.
