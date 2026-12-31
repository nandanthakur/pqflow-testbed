# What the testbed doesn't test yet

Status on 31 December 2026: all four steps are built. Only the run of an upgrade is **open**, see step 3. This page is the plan as it was made, measured with
pqflow `20c8c84`. [The report on v0.4.2](report-v0.4.2.md) has what came of it, five more cases, the causes and the new order.

## The short answer

The first 96 requirements ask whether pqflow computes the right numbers from difficult data. That part is well covered. What recent
tools compete on, and what teams complain about, is mostly something else:

1. **Changing a project safely.** The company's models change on one day out of ten, and nobody asks what a change will do before it is live.
2. **Deliveries that look fine and aren't.** Half a list, a renamed field, a row without a time: the run is green, the data is gone.
3. **Tables of other engines** (Delta, Iceberg), and **a new version of pqflow** on old outputs.
4. **Size.** Step 8 of [the design](design.md#steps), the large data set and the weekly run, was never built.

27 requirements were added, each with a case: **8 give wrong results without an error**, the seven of the first table and A25.

## What others do, and what goes wrong

| What was found | What it means here |
|---|---|
| [Monte Carlo](https://montecarlo.ai/blog-data-quality-statistics) sorted its customers' incidents: 26% failed or missed runs, 20% real changes in the business, 17% sources that were down, 15% platform, 14% intended changes and backfills, 8% changed schemas | Day 10 covers failed runs. Sources that hang, and intended changes, aren't covered |
| [dbt's survey](https://www.getdbt.com/resources/state-of-analytics-engineering-2026) of 363 people: bad data is the most frequent problem, 41% name unclear ownership. 72% put AI for writing code first, 24% AI for looking after pipelines | More changes, written faster, and checked less. Section H |
| dbt and [SQLMesh](https://sqlmesh.readthedocs.io/en/stable/concepts/plans/) build only what a change touches, read the rest from production, and show a plan first. SQLMesh refuses a change that destroys rows unless it is allowed | H01 to H06, D13 |
| [dbt 2](https://docs.getdbt.com/docs/dbt-versions/core-upgrade/upgrading-to-fusion?version=1.11) makes a misspelled key an error, and brings lineage by column | pqflow has the lineage. The first is F07, which is open |
| [dlt](https://dlthub.com/docs/general-usage/schema-contracts) lets a source say what happens to a new table, a new column and a new type. Its users [ask for types that grow](https://github.com/dlt-hub/dlt/issues/3916) | A25, D14 |
| [A bug of dbt 2](https://github.com/dbt-labs/dbt/issues/17061): after a backfill that failed halfway, the second try is green and a day is still missing | D17 |
| [Databricks](https://docs.databricks.com/aws/en/data-engineering/what-is-cdc) sorts late changes into a history, and can also keep what was believed before | A26, D15 |
| [dbt's advice for AI functions](https://docs.getdbt.com/blog/ai-function-guardrails): pay for each row once, use a sample in development, protect the model from a full refresh | A29, H08, D13 |
| Iceberg: 9% of dbt's survey use it in production, 18% try or plan it, 68% have no plans | Test it, but not first |
| Invoices between companies are XML by law [in Belgium, and step by step in France and, from 1 January 2027, in Germany](https://www.sealdoc.eu/blog/e-invoicing-mandates-by-country) | A13, XML, was put aside "until somebody needs it". Halden has shops in Germany and suppliers, so it does now |

Most of these sources sell something, and the shares of Monte Carlo are from its own customers. No independent survey for 2026 was
found. The page about invoices is by a vendor too. The order below therefore rests on what was measured here, and on whether a
mistake is silent, not on these percentages.

## The new requirements

[gaps.md](../gaps.md) has what the cases measured, and is right where this page differs.

**tried**: run on `20c8c84`.

### Wrong today, without an error

| ID | Requirement | What happens | How we know |
|---|---|---|---|
| D16 | Half a delivery doesn't delete the other half | with `delete_missing`, a source that sends 3 of 1,000 rows leaves 3, also in the published table. Only a source with no rows is refused. Detour: `replace=after_tests` and a test for the least number of rows | tried, detour too |
| H06 | A renamed model keeps its history | the new name starts empty, and the past is lost to its readers. Detour: rename the folder of the output too | tried, detour too |
| D12 | Rows without a time of change are noticed | an incremental model leaves out a row whose `updated_at` is NULL, with or without `unique_key`, and says nothing. Detour: a `not_null` test of the source, before the run | tried, detour too |
| D11 | A row with the same time as the newest one | a model that only appends never reads it. This is documented. Detour: `unique_key` | tried, detour too |
| A23 | A Delta table | read as a folder of Parquet, it also has the rows that were replaced or deleted. Iceberg folders have the same trap, says [243](https://github.com/nandanthakur/pqflow/issues/243). Detour: read Delta's log as JSON and choose the files, until its first checkpoint | tried, detour too |
| A28 | Long numbers and amounts in JSON, to the last digit | a number of 20 digits is a `DOUBLE`, and so is every amount: 0.1 + 0.2 isn't 0.3. In a web API and a CSV file the types can be declared. Detour: read the lines as text and take the numbers out | tried, detour too |
| G16 | A web API that refuses some of the rows | it answers `207` with a list of errors, and pqflow says that all rows were published | tried |

### Refused, or only with a detour

| ID | Requirement | What happens | How we know |
|---|---|---|---|
| A24 | An Iceberg table as a source | `type "iceberg" is not supported`; [243](https://github.com/nandanthakur/pqflow/issues/243) | tried |
| A25 | A source that renames or drops a field stops the run | the rows have NULL, without an error. `pqflow test` finds it, but `run --test` doesn't check sources and builds the reports. Detour: a check on the first model | tried, detour too. It counts as wrong |
| A27 | A source that accepts a connection and never answers | with Postgres the run was still waiting after 70 seconds, and no timeout was found in the code. A web API has one of 5 minutes | tried |
| A29 | One request per **new** row, such as asking a language model for the topic of a ticket | `each` asks again for all rows on every run, and can't put the value into the body. The rows are right, so it is `costly` | tried |
| D13 | A model that `--full-refresh` must not empty | `unknown setting 'full_refresh'`. The rows that the source has forgotten are lost. Detour: `keep_history`, which is never emptied, but needs a key | tried, detour too |
| D14 | A column that grows, from whole numbers to decimals | `changed type from Int64 to Float64`; `--full-refresh` loses rows as in D13. Detour: put the old output aside, and read it as a source with the new type | tried, detour too |
| H01 | Try a change without building everything | no `--defer`. Detour: copy the outputs with their times, and only what changed is built | tried, detour too |
| H02 | See which rows a change alters, before it is live | no command. Detour: a small project that compares both outputs with `EXCEPT` | tried, detour too |
| H03 | See what a run would build, and why | no `--dry-run` | tried |
| H04 | A new comment builds nothing | the model and all that read it are built again. Right, but for nothing | tried |
| H05 | A new column builds only the models that use it | all that read the model are built again. pqflow already knows the lineage by column | tried |
| H07 | A removed model leaves nothing behind | its output and its published table stay, and no command lists or removes them | tried |
| H08 | Develop with a few days of data | no `--sample`. Detour: a variable in each staging model | tried, detour too |
| E20 | A metric from two tables, such as orders per visit | one table only. Ratios within a table and running totals work. Detour: a model that joins both, and a metric of it | tried, detour too |
| G17 | Tell a catalogue which run made which table (OpenLineage) | not there. Detour: read `--events` as a source, for the runs and their tables, but not for what a table was made from | tried, detour too |

### Expected to work, and worth keeping so

| ID | Requirement | How we know |
|---|---|---|
| A26 | The change log of a database, as Debezium writes it: old and new row nested, deletes, not in order | tried. An older change after the delete does nothing, as long as the file with the delete is there. **Without that file the deleted row comes back, and no error says so** |
| D15 | A report as it was known on an earlier day | tried |
| D17 | A backfill of 30 days that fails on one of them, and is run again, has no hole | tried, with six days and `late` |
| G18 | A full disk leaves the old output | tried |
| H09 | Outputs of the last three releases go on with a new pqflow | tried with 0.3.0, 0.4.0 and 0.4.1: merging by key, and `keep_history`, which only 0.4.1 has |

1,000 models took 1.3 seconds to build and 0.2 to skip, and a folder with 10,000 small JSON files 0.3 seconds. Both go into `large` below.

### Left out

| | Why |
|---|---|
| streaming, a scheduler, a web interface, Python models | pqflow has decided against them in [277](https://github.com/nandanthakur/pqflow/issues/277), and nothing found here changes that |
| Avro, ORC, DuckLake, vectors | the first three are refused with a clear message, and nobody has asked. Distances between vectors work |
| functions of other databases (`iff`, `datediff`, `listagg`, `max_by`, `count_if`) | an error with a simple replacement. This belongs in a page of pqflow's documentation |
| a comparison with dbt or SQLMesh | it would measure the tools, not find gaps |

## How to build it

Three ways were possible:

| | For | Against |
|---|---|---|
| only small cases | cheap, fast, exact | can't show a release, an upgrade or size |
| only new days of the company | realistic | slow, and one failure hides the next |
| **cases first, then what only the company can show** | each gap is measured within days; the company gets four days, not twenty | two places to look at, as today |

The third is proposed. It is also how the first 96 were done.

### Step 1: what the cases need first (done)

| Change | In | For |
|---|---|---|
| a day can `copy`, `move` and `remove` files | `check/case.py` | H01, H06, H07 |
| a file can be Parquet, made by a query of DuckDB | `check/case.py` | A23 |
| an answer can have a `status`, or never come, and a command can have a time limit | `check/web.py`, `check/case.py` | A27, D17, G16 |
| the number of requests can be a part of the result: too many are `costly` | `check/web.py`, `check/case.py` | A29 |
| a command can use an older pqflow, from a list of releases in the `Dockerfile` | `check/Dockerfile`, `check/case.py` | H09 |
| a case can ask for a disk of 1 MB | `check/case.py`, `testbed` | G18 |
| a new result, **`costly`**: the rows are right, but more was built than needed. It reads which models were built from `--results` | `check/case.py`, `check/report.py` | H04, H05 |

Each with tests in `check/tests/`. No new dependency.

### Step 2: the cases

A `gaps/<ID>.toml` and an entry in `requirements.toml` for each ID above, in three parts: the 7 wrong ones, then H, then the rest. All are done.
**Done when** `./testbed gaps` measures all of them and `gaps.md` shows the result. It should stay below a minute.

A24 only shows the refusal. A real Iceberg catalogue needs another server, and comes when pqflow starts 243.

### Step 3: four more days of the company

| Day | What happens | What has to be right |
|---|---|---|
| 11, a release | A report gets a column, a model with history gets another name, and a rule changes. The change is first tried beside production | the difference is exactly the planned one; the history is still there; reports that aren't touched are the same |
| 12, half a delivery | The catalogue sends a tenth of its products, and support renames a field | nothing is deleted in the published tables, and the run says why |
| 13, invoices by law | Two suppliers send XML (UBL). `prepare.py` converts it, as it does for the carrier | the report on supplier invoices has them, to the cent |
| 14, backfill | Three days of June are corrected in the store, and the run for them is killed once | only these days change, none is missing |

After day 14 the comparison with a build from scratch runs, as it did after day 10. **The four days are done**, and everything is right. They showed:

- **A renamed field stays empty after the repair**, unless the model has `replace=after_tests`. The run fails, but the rows without the field are
  in the output already, and the next run asks only for newer ones. `stg_tickets` has the setting now.
- **Trying a release takes three things by hand**: a copy of the outputs, a project without its `publish` lines (there is no switch for that), and a
  comparison of each model. And a renamed history has to be moved, as H06 says.
- **A correction without a new time of change** is missed, and nothing says so. `--full-refresh` of the one model repairs it, also after a kill.

**Open:** the upgrade needs a run of its own, `./testbed run --from v0.4.1`: days 1 and 2 with the old release, the others with the pinned one. The old
release can't read everything that the project uses today, so it starts with the models that it can. Which these are is **open**.

### Step 4: size, and every week

This is step 8 of the design, with what was learned since. **It is built**, and [large.md](../large.md) has the numbers:

- `./testbed large`: 50 million clicks, 1,000 models and 100,000 small files. It records time and memory of each run in `large.md`, and also
  of a second run where nothing changed, and of one where one day did.
- It fails only for wrong rows. Times depend on the machine, so they are compared with the pinned version **on the same machine**, one after the other.
- A weekly run in CI with pqflow's `latest`: `gaps` and `run`, and an issue here when a result differs.

## What it could tell pqflow

A first guess at the order, to be decided again after step 2, as with the [first review](review.md):

Each has an issue in pqflow since 31 December 2026: 364 to 383, linked in [gaps.md](../gaps.md). The order over all of them is now in
[the report on v0.4.2](report-v0.4.2.md#the-order).

| | Requirement | Size | Why |
|---|---|---|---|
| 1 | D16: a limit for how much `delete_missing` may delete, such as 20% | S | the most damage from a small fault, and it reaches published tables |
| 2 | D12, A23: a warning with the number of rows left out; an error for a folder with `_delta_log` or Iceberg's `metadata` | S | silent today, and only a check each |
| 3 | D13: a setting that protects a model from `--full-refresh`, also one without a key | S | lost rows don't come back |
| 4 | H06: say that a model with history is new while an output without a model is there | S | finds a rename, and H07 too |
| 5 | A25: `run --test` checks the sources first | S to M | the checks are written already, and run too late |
| 6 | A27: a time limit for databases | S | a run that hangs also blocks the next one |
| 7 | H03, then H04 and H05: a plan of the run, then build less | M | what every newer tool has. The lineage is there |
| 8 | H01, H02: read unchanged models from production, and compare | M | the largest gap for a team, but the detours work |
| 9 | A28, D14, G16 | S to M each | wrong or lost, but rarer |

Sizes are as in [the review](review.md), and as much a guess.

## To decide

1. **The order**: cases first, then days, then size. Or size first, if pqflow's next users have much data.
2. **`costly` as a result.** Built, as H04, H05 and A29 would count as working without it.
3. **XML**: whether day 13 is worth it while pqflow doesn't plan to read XML. It would show how much code each project needs beside it.
