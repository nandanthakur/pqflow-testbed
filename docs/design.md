# Testbed: a whole company's ETL, to find pqflow's gaps

Status: approved on 29 December 2026. The plans of the steps are in [plans/](plans/).

## Problem

The tests of pqflow each check one feature on a few rows. No test asks whether a company could run all its reporting
on it. The gaps we know come from reading the documentation ([issue 277](https://github.com/nandanthakur/pqflow/issues/277)),
not from trying to do the work.

## Goal

A made-up company with real problems: several systems that disagree, messy files, changes that arrive late, and
reports that finance has to sign. The project does what the company needs, **also where pqflow can't do it**, and
reports for each requirement which of these is true:

| Result | Meaning |
|---|---|
| `native` | the obvious way works, and the numbers are right |
| `workaround` | the numbers are right, but only with a detour, which is written down |
| `costly` | the numbers are right, but more was built or asked for than needed |
| `gap` | pqflow can't do it, and says so with an error |
| `wrong` | pqflow finishes without an error, and the numbers are wrong. **The most important finding** |

**Done when** one command builds the company, plays fourteen days of business, checks every number against an answer that
pqflow had no part in, and writes `gaps.md`.

## Decisions to review

| Decision | Choice | Why, and what else was possible |
|---|---|---|
| Where | a repository of its own, `pqflow-testbed` | It uses pqflow as any other company would: the published image and the documentation, nothing internal. pqflow's CI and rules stay as they are. The price: a pull request that closes a gap can't change its entry here at the same time |
| Who sees it | public, as pqflow is | Users can see what pqflow can't do yet, and how it was measured |
| Which pqflow | a container image, pinned in one file | See [Which pqflow is tested](#which-pqflow-is-tested) |
| Company | Halden Outdoor, a shop with a web store, shops, a warehouse and a paid membership | One company that needs stock, money, marketing and subscriptions. TPC-DI, the known benchmark, is a broker with files only: no database, API or publishing |
| Data | generated from a seed, with planted faults | Public data sets have no known right answers, and don't change from day to day |
| Right answers | computed by the generator in plain Python from its own list of events, and compared with DuckDB | Checking pqflow with pqflow would hide its mistakes |
| Unsupported needs | each is a tiny project of its own in `gaps/` | One model that can't be planned would stop the main project |
| Language of the tools | Python, only inside a container of the testbed | It has clients for all the servers. pqflow itself gets no dependency |

## The company's systems

| System | Kind | Holds | Planted problems |
|---|---|---|---|
| Web store | Postgres | customers, orders, lines, payments | soft deletes, updates in place, guest orders, local times without a zone |
| Warehouse | MySQL | stock, movements, shipments, purchase receipts | rows deleted for real, only today's stock, other product codes |
| Finance (ERP) | SQL Server | ledger, supplier invoices, accounts, cost centres | an account tree of uneven depth, late postings into a closed month |
| Catalogue | MongoDB | products with variants, attributes, categories | nested lists of objects, fields that come and go, no reliable change time |
| CRM | web API with OAuth | contacts, companies, consent | the same person three times, merges, erasure requests |
| Billing | web API, cursor pages | memberships, invoices, refunds | amounts in cents, plan changes dated back |
| Support | web API | tickets, and messages per ticket | one request per ticket, rate limits |
| Click stream | JSON files in S3 | page views and campaign tags | events up to three days late, delivered twice, new fields |
| Tills | CSV files per shop and day | sales | postcodes with leading zeros, `1.234,56`, Latin-1, a totals row at the end |
| Carriers | fixed-width and XML files | tracking, freight bills | several record types in a file |
| Planning | Excel | budget and targets by month | one column per month |
| Exchange rates | CSV over HTTP | daily rates | none at weekends, one corrected later |
| Shop register | SQLite | shops, opening hours, position | - |

Results go to Postgres (reports), ClickHouse (product analytics), files in S3 (auditors) and the CRM's API (segments).

Oracle, Cassandra, Flight SQL, ODBC, ADBC, Google Cloud and Azure are left out: their suites cover them, and Docker here
has 8 GB for everything. Google Sheets needs a real account, so Excel stands in for it.

## Fourteen days of business

Day 0 is 18 months of history. Then each day changes the sources, and pqflow runs again.

| Day | What happens | What it tests |
|---|---|---|
| 1 | a normal day | incremental runs, and models that should be skipped |
| 2 | clicks two days late; yesterday's till file comes again | late and repeated data |
| 3 | customers move; a product changes category | history (SCD type 2) |
| 4 | an order for a customer that the CRM sends only on day 5 | a dimension that arrives late |
| 5 | clicks have new fields; a column of the store is renamed | changing schemas |
| 6 | 2% of the till rows are bad | whether the other 98% arrive |
| 7 | the month closes; then a posting for the closed month | adjustments instead of rewriting |
| 8 | a refund for an order 45 days old; a corrected exchange rate | late facts, restated numbers |
| 9 | two people ask to be erased; the warehouse deletes rows | deletes everywhere, also in copies |
| 10 | the run is killed halfway, the billing API is down, two schedules overlap | recovery |
| 11 | a report gets a column, another a new rule, a history another name; all tried beside production first | a release: only what was planned changes, and no history is lost |
| 12 | a tenth of the catalogue; support renames a field | half a delivery: the run says why, and the published tables stay whole |
| 13 | two suppliers send XML | a new source while everything runs, and what pqflow can't read |
| 14 | three days of June are corrected, and nothing says so; the run for them is killed | a backfill |

Much of this happens a little every day: customers move, old orders are paid back, clicks come late. On its day it is made
sure of, where it is hardest.

After each day:

1. `pqflow run --test`, then `pqflow test`.
2. Every report is compared with the right answers.
3. Untouched models must have been skipped. This is for models that read only files: pqflow can't see whether a database or
   an API has changed, so it builds what reads them on every run.

After day 14 a second, empty output is built from scratch. **It must equal the one that grew day by day**, except for
history that the sources no longer have. This one check finds most mistakes of incremental models.

## The models

About 70 models in four folders, with 5 to 8 steps between a source and a report.

| Folder | About | Examples |
|---|---|---|
| `staging/` | 28 | one per table or file: names, types, UTC, no duplicates |
| `conformed/` | 14 | `customer_identity` (the same person in four systems), `dim_customer` and `dim_product` with history, `dim_account` (tree), `dim_date` (4-4-5 calendar), `fx_daily` |
| `facts/` | 14 | order lines, payments, stock movements, daily stock, the life of an order, sessions, ledger, membership changes |
| `reports/` | 14 | see below |

| Report | The hard part |
|---|---|
| Net revenue per day, in euros | returns, discounts split over lines to the cent, rates of the day |
| Ledger against store against billing | three systems have to agree, and each difference needs a reason |
| Gross margin | cost of goods first in, first out, with freight |
| Recognised and deferred revenue | a yearly membership is earned per day; upgrades and refunds |
| Membership revenue bridge | opening + new + expansion - contraction - churn = closing |
| Marketing return | sessions, then credit shared over several campaigns |
| Supplier invoices to block | order, receipt and invoice compared, with tolerances |
| Stock-outs and slow stock | runs of days without stock |
| Service level | working hours per country, holidays |
| Customer 360 and segments | recency, frequency, value; sent back to the CRM |
| Budget against actuals | a sheet with a column per month against daily facts |

## Requirements

What a real project needs, with what we expected on 29 December 2026. `requirements.toml` was made from these tables and is
the list that counts from then on; `gaps.md` has the measured results.

How we know it: **tried** on the released image 0.4.1 on 29 December 2026; **docs** of `main` at `5f49c35`; **open**:
nobody knows until it is built.

### A. Extract

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| A01 | Join tables of several databases in one model | native | tried |
| A02 | Web APIs with pages and OAuth | native | tried |
| A03 | Only new rows of a web API | native; not where the time is inside a filter text | tried |
| A04 | One request per parent row, such as the messages of each ticket | gap: a program has to fetch them | tried |
| A05 | GraphQL with pages | gap: the page can only go to the top of the body, not into `variables` | tried |
| A06 | Lists of objects from MongoDB as rows | gap: they arrive as JSON text, which SQL here can't take apart. `unnest` makes a row of each, still as JSON text. A view in MongoDB helps | docs, tried |
| A07 | Declare the column types of a CSV file | **wrong**: `00123` becomes `123`, and money becomes `DOUBLE` | tried |
| A08 | A text that first appears after row 1,000 of a number column | workaround: the model fails, unless the header is read as a row, which makes all columns text | tried |
| A09 | Numbers and dates as `1.234,56` and `31.12.2026` | workaround: read as text, convert in SQL | tried |
| A10 | Files that aren't UTF-8 | gap | tried |
| A11 | Lines before the header, totals at the end, rows of uneven length | workaround: each line as one text column, split in SQL | tried |
| A12 | Fixed-width files with several record types | workaround: one text column, then `substr` | tried |
| A13 | XML | gap; proposed not to do in issue 277 | docs, tried |
| A14 | A JSON file that is one array, or a field with changing types | gap | tried |
| A15 | Excel | native | tried |
| A16 | Columns that come and go between files | native, once any file has the column | tried |
| A17 | The file name as a column, to know the shop and the day | gap | tried |
| A18 | Files from SFTP | gap | tried |
| A19 | A change log with several, unordered changes per key | **wrong**: a change older than the newest one already read is lost, as in C05. Read the whole log every time | tried |
| A20 | Files in folders below the folder of a source | **wrong**: they are left out without a word, but read when the columns of the files above differ | tried |
| A21 | Download only the new files of a folder in object storage | gap: each run downloads all of them, also one that then skips its models | tried |
| A22 | Files that a source doesn't read, such as `.DS_Store`, change nothing | **wrong**: a new one makes `freshness` pass on old data. It also builds the models again, with the right rows | tried |

### B. Clean and match

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| B01 | Keep the newest of several copies | native: `QUALIFY` | tried |
| B02 | Normalise phone numbers and email addresses | native | tried |
| B03 | Compare names without accents (`Müller`, `Muller`) | workaround: `translate` with a list of accents; no `unaccent` or `normalize` | tried |
| B04 | Similar names | workaround: `levenshtein` is there; `soundex` and Jaro-Winkler aren't | tried |
| B05 | Groups of matches (A = B, B = C) | native: `WITH RECURSIVE`; a million records in groups of two take 1.4 seconds and 1.2 GB | tried |
| B06 | The best value of each field, by trust in the system | native | tried |
| B07 | Small lookup tables kept with the project | workaround: a CSV source | tried |
| B08 | Local times to UTC, also in the hour that happens twice | native: `AT TIME ZONE`; of the hour that comes twice it takes the later one, as Postgres does | tried |
| B09 | The last known rate for a weekend | native: `ASOF JOIN` | tried |
| B10 | Bad rows aside, good rows on | workaround: `TRY_CAST`, and a second model for the bad rows. [Issue 320](https://github.com/nandanthakur/pqflow/issues/320) | tried |
| B11 | Pseudonyms with a secret key | gap: `sha256` but no HMAC, and `--vars` are stored in the state file | tried, docs |
| B12 | Mark and mask personal data | gap: "Later" in issue 277 | tried |
| B13 | One rule used by many models | gap: no macros or functions | tried |
| B14 | Keys made from a hash | native | tried |
| B15 | Whole-number keys that stay the same | gap: a model can't read its own last output | tried |

### C. Dimensions

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| C01 | History when the source has a change time | native: `keep_history` | tried |
| C02 | History when it has none, by comparing values | workaround: keep all of the source at each run, and compare in a second model. The time is that of the run | tried |
| C03 | Some columns with history, others without | workaround: two models | tried |
| C04 | A placeholder for a customer that comes later | native, in a model that is built whole | tried |
| C05 | A change that arrives after a newer one | **wrong**: rows older than the newest are not read | tried |
| C06 | Trees of uneven depth | native: `WITH RECURSIVE` | tried |
| C07 | Several categories per product, with weights | native | tried |
| C08 | Calendar with 4-4-5 months and holidays | native | tried |

### D. Facts over time

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| D01 | Facts with the dimension as it was then | native | tried |
| D02 | A daily picture of stock, when the source has only today's | **wrong**: a changed variable rebuilds the model whole, and the earlier days are lost | tried |
| D03 | One row per order that fills up (ordered, sent, delivered) | native | tried |
| D04 | Late rows within some days | native: `lookback` | tried |
| D05 | Late rows within weeks | native: `refresh` | tried |
| D06 | Late rows **and** merging by key | gap: `unique_key` excludes `lookback` and `refresh` | tried |
| D07 | A closed month that never changes, corrections in the next | native: what is posted late counts on the day of posting | tried |
| D08 | Erase a person everywhere, also in history, snapshots and published copies | **wrong**: the version of a person who is deleted ends, but stays with the name. History is kept on purpose | tried |
| D09 | Reports that depend on today's date | **wrong**: a model with `now()` is skipped as up to date | tried |
| D10 | Run again for some past days only | workaround: a file that says which days each run is for | tried |

### E. Business rules

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| E01 | Sessions from clicks | native: mark where a visit begins, and add up the marks | tried |
| E02 | Credit shared over several campaigns | native: weights in whole numbers, and round the sum so far | tried |
| E03 | Membership revenue bridge | native: a full join of each month with the one before | tried |
| E04 | Revenue earned per day, exact to the cent | native: a row per day with `generate_series`, and round the sum so far | tried |
| E05 | Cost first in, first out | native: number the pieces as they came and as they went | tried |
| E06 | Moving average cost, where each row needs the one before | native: `WITH RECURSIVE`; 50,000 movements of 400 items take about a second | tried |
| E07 | Months in columns to rows, and back | workaround: `UNION ALL` and `FILTER`; `PIVOT` and `UNPIVOT` aren't there | tried |
| E08 | A purchase path in order (view, cart, pay) | workaround: windows; `MATCH_RECOGNIZE` isn't there | tried |
| E09 | The latest three orders of each customer | workaround: `ROW_NUMBER`; a joined subquery with `LIMIT` fails | tried |
| E10 | Medians and percentiles, cohorts, segments | native | tried |
| E11 | The nearest shop | workaround: the formula by hand | tried |
| E12 | Runs of days without stock | native | tried |
| E13 | Matching with tolerances | native | tried |
| E14 | A forecast or a score from a model in Python | gap; proposed not to do in issue 277 | tried |
| E15 | An amount split over rows, with no cent lost | native: round the sum so far, not each share | tried |
| E16 | Tax on an amount, exact to the cent | **wrong**: `1.19` is a `DOUBLE`, so 2.50 with 19% tax is 2.97 instead of 2.98 | tried |
| E17 | Amounts of two models below each other, each in a column of its own | workaround: a `UNION ALL` fails when a 0 takes the name of a column beside it; name the columns of the second part too | tried |
| E18 | Working hours between two times | native: a row per day, and add up its overlaps with the opening hours | tried |
| E19 | Items by their share of the revenue (ABC) | native: the sum so far as a window | tried |

### F. Quality

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| F01 | Checks of columns, relations and types | native | tried |
| F02 | Systems have to agree, within a tolerance | native: tests in SQL | tried |
| F03 | Fail only when more than 1% is bad | workaround: a test in SQL | tried |
| F04 | Far fewer rows than on other days | workaround: a test in SQL, when the rows have their day | tried |
| F05 | Bad data never replaces the output | **wrong**: the Parquet file is replaced before it is tested. Publish it, and read only the copy | tried |
| F06 | The run and the load time in each row | workaround: a file with the number of the run, and `now()` | tried |
| F07 | A misspelled part of `pqflow.toml` is an error | **wrong**: `[seeds]` and `[hooks]` are ignored without a message | tried |

### G. Load and operate

| ID | Requirement | Expected | How we know |
|---|---|---|---|
| G01 | Only changed and deleted rows to a database and an API | native, when the rows have a time of change. Those of the newest time are sent once more | tried |
| G02 | One model to two destinations | workaround: a second model | tried |
| G03 | Several tables that change together | **wrong**: when the second model fails, the first table has already changed. Put both into one table, and make a view of each part | tried |
| G04 | One file per country, or an Excel file | workaround: a model for each country; no Excel | tried |
| G05 | Lists and structs to a database | workaround: `array_to_string` | tried |
| G06 | Go on after a crash | native. After a publish to a web API that was cut off, all rows are sent again, not only the new ones | tried |
| G07 | Two schedules at the same time | gap: the second is refused at once and changes nothing. It can't wait for the first: that is up to the scheduler | tried |
| G08 | Billing is down, and other reports still arrive | workaround: a run for each report, or one for all that have a tag, as nothing new starts after a failure. Without `--test`, which would also run tests that compare them with models of yesterday | tried |
| G09 | Alerts and a history of runs | workaround for the history: keep the files of `--events`, and read them. The messages are up to the scheduler | tried |
| G10 | Descriptions and owners of tables | gap: "Later" in issue 277 | tried |
| G11 | Something before or after a run, such as a grant | gap | tried |
| G12 | Undo a run in object storage | gap: snapshots are local | tried |
| G13 | Joins larger than memory | workaround: join in parts, each in a model of its own | tried |
| G14 | Publish to a web API that wants OAuth | gap: a source can log in with it, a destination can't | tried |
| G15 | Only the changed rows of a computed report | workaround: keep all rows of each run, and publish a list of the changes with `only_new` | tried |

Change capture from a database log and streaming are out: issue 277 proposes not to do them. A19 tests a change log
that something else has written to files.

## How a requirement is measured

`requirements.toml` is the only list:

```toml
[D09]
title = "Reports that depend on today's date"
expect = "wrong"
issue = ""                      # such as nandanthakur/pqflow#320
```

- **`native` and `workaround`** are proven by such a case too, or by the main project: the report equals the right answer.
- **`gap` and `wrong`** have a case in `gaps/<ID>.toml`, a small project in one file, written the way a user would write it first, with the right
  answer and the message or the wrong value that is expected.
- **With the pinned pqflow, a result that differs from `expect` fails the command**, in both directions. So a gap that was
  closed is noticed, and so is something that stopped working.
- `gaps.md` is made from this: the wrong ones first, then gaps by the number of reports that need them, then detours by
  the lines of SQL they cost.

## Which pqflow is tested

The testbed never builds pqflow. It runs an image, which has all the connectors that the company needs:

| Image | For |
|---|---|
| `ghcr.io/nandanthakur/pqflow:<commit>` | the default, pinned in `pqflow-version`. pqflow publishes one when a change of its program reaches `main` |
| `ghcr.io/nandanthakur/pqflow:v0.4.1` | a release |
| `pqflow-dev-program:latest` | work that isn't merged: `docker build -t pqflow-dev-program:latest .` in a checkout of pqflow |

- `./testbed run --pqflow <image>` takes another image than the pinned one. It then **reports** what differs from
  `requirements.toml`, and doesn't fail for it. That answers "does my branch close D06, and does it break anything?".
- **Raising the pin is a pull request of its own**, with the entries that changed. Its diff says what a new pqflow
  brought.
- A weekly run in CI tries `latest` and shows the difference.

## Layout

```
pqflow-testbed/
  README.md             how to run it, and how to add a requirement
  testbed               the one command, a shell script that needs only Docker
  compose.yml           the servers, with a memory limit for each
  pqflow-version        the pinned image
  requirements.toml
  world/                generator, right answers, loader for the servers, the three web APIs. They run next to
                        pqflow, which takes http:// only on its own machine
  project/              pqflow.toml, models/, data_tests/, and prepare.py for what pqflow can't read yet
  gaps/<ID>.toml        one small project per gap
  check/                plays the days, compares
  gaps.md               the result, committed, so that its history shows the progress
  docs/                 this plan, and the rules of each report in words
```

`./testbed run` starts the servers, plays the days and removes everything; `./testbed gaps` runs only the small
projects, most of which need no server. Generated data is never committed.

Two sizes: `small`, some 300,000 rows, for every run, and `large`, some 50 million clicks, by hand, for memory and time.

## Steps

Each is one pull request, and useful even if the next never comes. Gaps come early, as they are cheap and tell the most.

| | Builds | Done when |
|---|---|---|
| 1 | **The repository** with `./testbed gaps`, the pinned image, and **the small projects** for all gaps that need only files, `requirements.toml`, the comparison, a first `gaps.md` | every "tried" row above is measured with an image of `main` |
| 2 | **One thin line through everything**: store and CRM, 6 models, one report, published to Postgres; right answers; days 0 and 1; `./testbed run` | the report equals the right answer on both days |
| 3 | **All systems** with their planted problems, and `staging/`, in four parts: files, the click stream in S3, the three databases, the two other APIs | every source is read, or its gap is measured |
| 4 | **`conformed/`**, in two parts: identity; then history, trees, the calendar and rates | matches are compared with the true persons: how many were missed, how many wrong |
| 5 | **Money**, in three parts: sales, and three systems that have to agree; goods, their cost and their suppliers; earned revenue | the three systems agree to the cent |
| 6 | **Growth**, in three parts: visits, campaigns and the membership bridge; customers, service and budget; all destinations | all reports are right on day 0 |
| 7 | **Days 1 to 10**, in three parts: a result for every requirement that has none; the events of days 2 to 9; the failures of day 10, and the comparison with a build from scratch | every requirement has a measured result |
| 8 | **`large`**, and the weekly run in CI | time and memory of each run are in `large.md`, and a weekly run has passed |

After step 1, and again after step 7, we go through `gaps.md` together: which gaps become issues, in which order, and
which stay as they are. Issues go to pqflow's repository, and none is opened before that.

## Risks

- **Memory.** Postgres, MySQL, SQL Server, MongoDB, ClickHouse and MinIO run together in 8 GB. Each gets a limit. If that
  isn't enough, ClickHouse starts only for its publish.
- **Time can't be moved.** `freshness` and the `every` of `refresh` go by the real clock, so fourteen days in ten minutes can't
  test them. They get small projects of their own, and what stays untested is listed in `gaps.md`.
- **The right answers can be wrong too.** Each rule is written down in words before it is written twice, and a difference
  is a question, not yet a bug of pqflow.
- **The two repositories can drift apart.** A change of pqflow is only seen here once the pin is raised. The weekly run
  shows it within days, but nothing here can stop a merge there.
- **A gap is a regression test only here.** When pqflow closes one, its own tests need a case too.
- **Size.** Steps 3 to 6 are most of the work. Each can be cut to fewer reports without changing the rest.

## Not part of this

- Closing any gap. That is work of its own, after the review.
- A dashboard, a scheduler, or a comparison with dbt or other tools.

## Where the requirements come from

- [Kimball Group, "Subsystems of ETL Revisited"](https://www.kimballgroup.com/2007/10/subsystems-of-etl-revisited/): the
  34 parts of an ETL system. Sections B to G follow it: error events, deduplication, trees, bridge tables, late data.
- [TPC-DI, the paper of its authors](http://www.vldb.org/pvldb/vol7/p1367-poess.pdf): XML, files with several record types,
  one historical load and then daily ones.
- [A warehouse design for a SaaS company](https://datadank.com/data-engineering/system-design/cloud-data-warehouse-platform/):
  the revenue bridge, billing to the cent, closed months, waiting only for the source that is late.
- [An example of matching CRM and ERP customers](https://github.com/Hakian14/crm-erp-etl-pipeline): groups of matches, the best
  value per field, quarantine.
- [Erasure in data pipelines](https://thedatagovernor.com/gdpr-right-to-erasure/): copies and backups count too.
- [Issue 277](https://github.com/nandanthakur/pqflow/issues/277), pqflow's own list.

The company's reports, the planted faults and the requirements without a source here are Claude's general knowledge of such
projects, not a survey. If you know a real one, its list is worth more than this one.
