# pqflow-testbed

A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://github.com/nandanthakur/pqflow), to find what
pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
the small cases for single requirements, and a part of the company: its store, its CRM,
its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
79 models, 14 of them reports, and it goes on to a Postgres and a ClickHouse database, files in S3 and the CRM.

You need Docker and nothing else:

```bash
./testbed gaps
```

```bash
./testbed run
```

`gaps` measures every case with the pqflow named in `pqflow-version` and writes `gaps.md`. It fails when a result differs from
`requirements.toml`.

To see what your own build of pqflow changes, build its image in a checkout of pqflow with
`docker build -t pqflow-dev-program:latest .`, and then:

```bash
./testbed gaps --pqflow pqflow-dev-program:latest
```

## The company

`./testbed run` starts the servers, plays fourteen days (`--days 2` stops after two), checks the reports after each, and removes the servers. This takes about nine minutes. Run one at a
time: a second one takes the servers away from the first. The first run builds MinIO from its source, which takes some
minutes and needs the internet: there are no images of it any more. It also starts SQL Server, for which you accept Microsoft's licence.

| | |
|---|---|
| `world/company.py` | what each system holds at the end of each day, made from a seed |
| `world/people.py` | who the people really are, and the many ways in which their names and numbers are typed |
| `world/store.py`, `world/crm.py` | bring it into the systems: a Postgres database, and a web API with OAuth |
| `world/tills.py`, `world/carrier.py`, `world/office.py`, `world/bank.py` | write the files of the shops, of the carrier and of the office, and serve the exchange rates |
| `world/clicks.py`, `world/s3.py` | write the click stream, with late and repeated events, and put it into S3 |
| `world/warehouse.py`, `world/finance.py`, `world/catalogue.py` | what happens in the warehouse (MySQL), in finance (SQL Server) and in the catalogue (MongoDB), and its right rows |
| `world/electronic.py` | writes the invoices that two suppliers send as XML since day 13 |
| `world/databases.py` | connects to these three, and changes them day by day |
| `world/billing.py`, `world/support.py` | two more web APIs on `world/web.py`: memberships like Stripe's, and tickets whose messages come one ticket at a time |
| `world/files.py` | lets them arrive day by day, and knows the right rows of their staging models |
| `world/answers.py` | the right answers for the report, by the rules in [docs/reports.md](docs/reports.md) |
| `world/erasure.py` | takes two people out of every system, and knows the words by which they could still be found |
| `world/identity.py` | which records are the same person, by those rules and in truth |
| `world/payments.py` | what customers paid the store, and what they got back |
| `world/money.py` | the right facts about orders, payments and the ledger, and the two reports on them |
| `world/earned.py` | the right earned and deferred revenue of the memberships, day by day |
| `world/goods.py` | the right costs, stock, margin and supplier invoices, piece by piece and day by day |
| `world/ads.py` | the costs that the ad platform exports, and corrects for three days |
| `world/visits.py` | the right visits, the credit of campaigns and the return on their costs |
| `world/members.py` | the right membership bridge, month by month |
| `world/customers.py` | the right row of each person from all systems, and their segment |
| `world/service.py` | the right working hours until an answer, hour by hour, and the service level |
| `world/planning.py` | the right budget against what happened |
| `world/shelves.py` | the right slow stock, and which items matter |
| `world/exports.py` | the right files of orders, and which segments the CRM has to know |
| `world/traffic.py` | counts the files that pqflow reads from S3 |
| `world/clickhouse.py` | reads what pqflow published for the dashboards |
| `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
| `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
| `check/play.py` | plays the days and compares |
| `check/special_days.py` | what goes wrong or changes on days 5 and 10 to 14, and the checks after the last day |
| `check/runs.py` | runs pqflow, and reads what it wrote and published |
| `check/changes/` | the models and settings that the company changes on days 5, 11 and 13 |

`.work/` has what pqflow wrote and printed, until the next run, `.project/` the copy of the project that it ran, and `.trial/` the one that was tried on day 11.

What is special about a day, after the 18 months before it:

| Day | |
|---|---|
| 1, a Wednesday | nothing. The till in Hamburg was offline, so its file lacks a receipt |
| 2 | The clicks of an evening come two days late. Two files of the tills come again, one as it was and one complete |
| 3 | A customer orders, moves to another country, and orders again |
| 4 | Somebody new orders, and the CRM hears of them on day 5 |
| 5 | The clicks have new fields. The store renames a column, the run fails, and two models are changed |
| 6 | Three lines of the tills can't be read. One of them comes again on day 7 |
| 7 | Finance books a rent into June, which is closed |
| 8 | An order is paid back after 45 days. The bank corrects a rate in June and one in July. The warehouse notes a box twice |
| 9 | Two people are erased. The warehouse deletes the second box |
| 10 | Two runs are killed. Then billing is down, and with `--keep-going` all that doesn't need it arrives, tested. A third run is killed while the CRM gets its segments, and at last two start at once |
| 11 | A release. A history gets another name, with `pqflow rename`. A report gets a column and another one a new rule: `--defer` builds only these two in a folder of their own, and `pqflow diff` compares them with production. Then the whole project is tried with `--sample` |
| 12 | Support renames a field, and the catalogue has a tenth of its products. Both runs fail, and say why |
| 13 | Two suppliers send their invoices as XML |
| 14 | A script in the store puts in the customers of three days in June, and leaves the time of change as it was. A normal run misses that. All orders are read again, and the first try is killed |

Each day `--dry-run` says first what the run will do, and the run has to do that.

After day 14 all outputs are built again from the sources and the four histories, and have to be the same.

## Size, and every week

`./testbed large` makes 50 million clicks, 1,000 models, 400 sources and 100,000 small files, and runs each three times: at first, with nothing new, and with one
day more. [large.md](large.md) has the time and the memory. It takes about three minutes, and needs 8 GB of memory and some GB of disk in Docker. Only wrong rows
are an error. With `--pqflow IMAGE` the pinned version runs first and then the other, and it shows both side by side.
The same program twice differed by up to 14% in time and 6% in memory, so less than that means nothing.

Every Monday `.github/workflows/weekly.yml` runs `gaps` and `run` with the newest pqflow. If something differs from what is expected, it opens an issue
here, or adds to the one that is open. A gap that pqflow has closed is such a difference too.

## A case

`gaps/<ID>.toml` is a small pqflow project in one file. `[obvious]` is what a user would write first
who has read pqflow's documentation, with the settings that it names, and `[detour]` a way around it, if there is one.
The model is always called `report`.

| Key | |
|---|---|
| `config`, `model` | `pqflow.toml` and `models/report.sql`. `output_dir` has to be `out` |
| `right` | the rows it should have, as text, in any order. Work them out by hand, never with pqflow |
| `error` | a part of the message with which pqflow refuses it today |
| `wrong` | the rows that it has today, when it finishes without an error |
| `must_fail` | `true` when an error of the last command is the right result, or a part of that error |
| `built` | the models that the last command has to build. If it builds more, the result is `costly` |
| `requests` | how many requests are needed, by a part of them, such as `{ "/topics" = 2 }`. If there are more, the result is `costly` |
| `small_disk` | `true` for a disk of 1 MB |
| `[[obvious.day]]` | `files` to write and `commands` to run (`run` if there are none), one day after another. `wait` is in seconds |

A case that publishes has a `query` too, which reads the result instead of the model `report`: from files below `exports/`, or from
the SQLite database that `database` names. `may_fail = true` in a day goes on after an error.

A day can also `copy` folders and `move` files or folders, as in `{ "models/old.sql" = "models/new.sql" }`, and `remove` a list of
them, in this order and before its `files` are written. A copy keeps the times of its files. With `within = 10` a command that is still running after 10 seconds has failed, with the message
`still running after 10 seconds`. A command that begins with `pqflow-v0.3.0`, `pqflow-v0.4.0` or `pqflow-v0.4.1` uses that release;
`check/Dockerfile` has the list.

A file is a text, or a table with `text`, `line` (repeated `times` times, with `{n}` as its number), `tail`, `encoding` and
`hours_old`, which dates it back.
`{in 2 seconds}` in a file becomes that time, in UTC. With `sql` instead, the file is a SQLite database made by these statements,
and with `parquet` a Parquet file with the rows of that query, which DuckDB runs.
`{project}` in a command is the folder of the case.

`[[obvious.web]]` is an answer of a web server, whose address is `{web}` in `config`: `json` for the requests that contain `when`,
or for all others if there is none. The first one that fits is sent, with its `status` if it isn't 200. With `never = true` nothing
is sent, and the connection stays open. `{host}` is the address without `http://`, for a database that never answers.
A request is its path, its JSON and its `Authorization` header, with a space between them.

| Result | When |
|---|---|
| `native` | the obvious way has the right rows |
| `workaround` | it is refused, and the detour has them |
| `gap` | it is refused with `error`, and there is no detour |
| `costly` | it has the right rows, but took more builds or requests than the case needs |
| `wrong` | it has the rows of `wrong`, whether there is a detour or not |
| `broken` | anything else: the case needs a look |

A requirement that needs the company's servers has no case. `by` in `requirements.toml` names the models with which `./testbed run`
checks it.

## A new pqflow

Put its image into `pqflow-version`, run `./testbed gaps`, and change `expect` in `requirements.toml` where a result
is different. A release has a name such as `v0.5.0`. Other images are named after commits of pqflow's `main`; a commit that changed only
documents has none. [The report on v0.5.0](docs/report-v0.5.0.md) has what was found in the last one.
