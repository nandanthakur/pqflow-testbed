# Test report: pqflow v0.5.0

1 January 2027, image `ghcr.io/nandanthakur/pqflow:v0.5.0` (`sha256:ed4d99aa28e9…`). It also covers v0.4.3 and v0.4.4, which came out since
[the report on v0.4.2](report-v0.4.2.md).

## The short answer

- **Most of what was reported is solved.** 25 of 128 requirements went to "works": 11 that were wrong without an error, 3 gaps, 8 that needed a detour,
  and all 3 that did needless work. Nothing got worse.
- **One is still wrong, D11, and it is no longer silent**: a model that only appends leaves out a row with the time of its newest one, and now warns of it.
- **Seven of the fixes are settings or commands that somebody has to use.** Without them the old result stays, see [below](#what-has-to-be-set).

| | Wrong | Gap | Detour | Costly | Works |
|---|--:|--:|--:|--:|--:|
| v0.4.2 | 13 | 15 | 32 | 3 | 65 |
| v0.5.0 | 1 | 12 | 25 | 0 | 90 |

## What was run

| | Result |
|---|---|
| `./testbed gaps` | 128 of 128 requirements, 0 different from what is expected |
| `./testbed run` | 14 days, 1,596 checks, 0 failed, 13 minutes |
| `./testbed test` | 255 tests, 0 failed |
| `./testbed large` | all rows right, 12 of 12 runs, with both versions |

**Runs with nothing to do are much faster**, 9.0 s became 0.2 s with 400 sources ([391](https://github.com/nandanthakur/pqflow/issues/391)). Both versions ran one after the other on the same laptop in low power mode, v0.4.2 first:

| Part | First | Nothing new | One day more |
|---|--:|--:|--:|
| 50 million clicks | 126.5 → 90.7 s | 0.1 → 0.0 s | 56.5 → 47.4 s |
| 1,000 models, 100 sources | 7.7 → 2.7 s | 5.8 → 0.4 s | 6.0 → 0.7 s |
| 400 models, 400 sources | 10.0 → 0.5 s | 9.0 → 0.2 s | 9.1 → 0.2 s |
| 100,000 files | 11.2 → 10.8 s | 7.9 → 0.5 s | 10.4 → 10.9 s |

The clicks say little: v0.4.2 needed 101.0 s for the first run a day before. Memory is about the same, at most 12% more with 1,000 models. Reading 100,000
files when 200 are new takes as long as before.

## What is solved

| | What happens now | Issue |
|---|---|---|
| A30, A31 | JSON columns come from all rows, also nested fields, arrays and folders | [386](https://github.com/nandanthakur/pqflow/issues/386) |
| A25 | `run --test` checks the columns of a source before a model reads it | [368](https://github.com/nandanthakur/pqflow/issues/368) |
| A27 | a silent database fails after 30 seconds, measured with Postgres and MySQL | [373](https://github.com/nandanthakur/pqflow/issues/373) |
| D12 | the run warns of rows without a time | [365](https://github.com/nandanthakur/pqflow/issues/365) |
| D18 | `TIMESTAMP '9999-12-31'` works | [388](https://github.com/nandanthakur/pqflow/issues/388) |
| D19 | `lookback` refuses a source without any rows | [364](https://github.com/nandanthakur/pqflow/issues/364) |
| D20 | erased people are gone from the bytes of a SQLite file | [387](https://github.com/nandanthakur/pqflow/issues/387) |
| F07 | a misspelled table is an error, and names the right one | [327](https://github.com/nandanthakur/pqflow/issues/327) |
| G16 | an answer 207 fails the run | [370](https://github.com/nandanthakur/pqflow/issues/370) |
| H04, H05 | a comment builds nothing, a new column only what reads it | [377](https://github.com/nandanthakur/pqflow/issues/377) |
| E20, G17, H01, H02, H03, H08 | ratio metrics, OpenLineage, `--defer`, `diff`, `--dry-run`, `--sample` | [382](https://github.com/nandanthakur/pqflow/issues/382), [383](https://github.com/nandanthakur/pqflow/issues/383), [378](https://github.com/nandanthakur/pqflow/issues/378), [379](https://github.com/nandanthakur/pqflow/issues/379), [376](https://github.com/nandanthakur/pqflow/issues/376), [380](https://github.com/nandanthakur/pqflow/issues/380) |

A23 is half solved: a Delta table is refused instead of read wrong ([367](https://github.com/nandanthakur/pqflow/issues/367)). Reading one still needs a detour, now with `all_files = true`.

## What has to be set

These cases use the new setting now, as the README says: a case is what somebody writes who has read the documentation.

| | Setting | Without it |
|---|---|---|
| A28 | `columns` of a JSON source | long numbers and amounts lose digits. The run warns of the numbers, **not of the amounts** |
| A29 | `keep = true` in `each` | every run asks for every row again |
| D13 | `full_refresh = false` | `--full-refresh` empties the model |
| D14 | `on_schema_change = "widen"` | the run fails |
| D16 | `max_deleted` | **half a delivery still deletes the other half, and the run is green.** So does `lookback` when a whole day is missing |
| H06 | `pqflow rename` | the history starts empty, with a warning that names the command |
| H07 | `pqflow clean --yes --tables` | the output and the table stay |

## Tried by hand

- **Skipping the readers of a changed model**, where a mistake would leave old numbers: 11 changes, such as other duplicates, another type, NULL against an empty
  text, through a view and through a skipped model, each compared with a build from nothing. Ten are the same. The eleventh is a reader with `LIMIT 1` and no
  `ORDER BY`, which keeps its row when only the order changes. pqflow's documentation says that the order doesn't count.
- A failure between a changed model and its reader, and a change that is taken back: the reader is right after the next run.
- Outputs of v0.4.1 are not built again by v0.5.0.
- `widen` refuses whole numbers above 2^53, as documented. The message only says that the type changed and proposes `--full-refresh`, which would lose those digits.

## The new commands in the company

Since 2 January `./testbed run` uses them instead of steps of its own:

- **Each day** `run --dry-run` says what the run will do, and the run has to keep to it, model by model.
- **The release on day 11**: `pqflow rename` moves the history and `clean` finds nothing left. `--defer --no-publish` builds only the two changed reports,
  and `diff` has to find as many rows as DuckDB does. `--sample "3 days"` then builds the whole project.

The order matters. **Trying a renamed history with `--defer` before `pqflow rename` starts it empty, and without the warning that a normal run gives**, so the
trial shows wrong rows ([416](https://github.com/nandanthakur/pqflow/issues/416)). Rename first, then try.

**`--sample` needs to know which sources must stay whole.** It cuts every source that has one column of times. Here that were the movements of the stock and the
exchange rates too: payments vanished without a word, and then a model divided by zero. With `sample_by = false` on seven sources all 79 models are
built in about 5 seconds.

## What is left

- **Open in pqflow:** [335](https://github.com/nandanthakur/pqflow/issues/335) (E17, waits for DataFusion), [243](https://github.com/nandanthakur/pqflow/issues/243) (A24, Iceberg),
  and [416](https://github.com/nandanthakur/pqflow/issues/416), the missing warning with `--defer`.
- **D11**, as above. A `unique_key` avoids it.
- The other gaps and detours in [gaps.md](../gaps.md) have no open issue, such as XML (A13), SFTP (A18) and grants after a run (G11).

## What isn't tested

- Erasing from a published DuckDB file, the last part of [387](https://github.com/nandanthakur/pqflow/issues/387): the image is built without DuckDB.
- `timeout` for rows that stop coming in the middle, and with ClickHouse, SQL Server and Oracle.
- OpenLineage with a real catalogue, and in the company.
