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

`./testbed run` starts the servers, plays ten days (`--days 2` stops after two), checks the reports after each, and removes the servers. This takes about six minutes. Run one at a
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
| `check/changes/` | the models that the company has to change on a day, as on day 5 |

`.work/` has what pqflow wrote and printed, until the next run, and `.project/` the copy of the project that it ran.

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

After day 10 all outputs are built again from the sources and the four histories, and have to be the same.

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
| `[[obvious.day]]` | `files` to write and `commands` to run (`run` if there are none), one day after another. `wait` is in seconds |

A case that publishes has a `query` too, which reads the result instead of the model `report`: from files below `exports/`, or from
the SQLite database that `database` names. `may_fail = true` in a day goes on after an error.

A file is a text, or a table with `text`, `line` (repeated `times` times, with `{n}` as its number), `tail`, `encoding` and
`hours_old`, which dates it back.
`{in 2 seconds}` in a file becomes that time, in UTC. With `sql` instead, the file is a SQLite database made by these statements.
`{project}` in a command is the folder of the case.

`[[obvious.web]]` is an answer of a web server, whose address is `{web}` in `config`: `json` for the requests that contain `when`,
or for all others if there is none. The first one that fits is sent.
A request is its path, its JSON and its `Authorization` header, with a space between them.

| Result | When |
|---|---|
| `native` | the obvious way has the right rows |
| `workaround` | it is refused, and the detour has them |
| `gap` | it is refused with `error`, and there is no detour |
| `wrong` | it has the rows of `wrong`, whether there is a detour or not |
| `broken` | anything else: the case needs a look |

A requirement that needs the company's servers has no case. `by` in `requirements.toml` names the models with which `./testbed run`
checks it.

## A new pqflow

Put its image into `pqflow-version`, run `./testbed gaps`, and change `expect` in `requirements.toml` where a result
is different. Images are named after commits of pqflow's `main`; a commit that changed only documents has none.
