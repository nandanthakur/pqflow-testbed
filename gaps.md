# What pqflow can and can't do for Halden Outdoor

Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:v0.4.2`. Don't edit it.

128 of 128 requirements are measured: 13 wrong, 15 gap, 32 workaround, 3 costly, 65 native.

## Wrong, without an error

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A23 | A Delta table, without the rows that were replaced or deleted | [['1', '5'], ['1', '8'], ['2', '3']] instead of [['1', '8']] | [yes](gaps/A23.toml) | nandanthakur/pqflow#367 |
| A25 | A source that renames or drops a field stops the run | no error | [yes](gaps/A25.toml) | nandanthakur/pqflow#368 |
| A28 | Long numbers and amounts in JSON, to the last digit | [['1.2345678901234567e+19', 'false']] instead of [['12345678901234567891', 'true']] | [yes](gaps/A28.toml) | nandanthakur/pqflow#369 |
| A30 | A decimal that first appears after row 1,000 of a JSON file | [['1001', '2'], ['1002', '-2']] instead of [['1001', '2.75'], ['1002', '-2.75']] | [yes](gaps/A30.toml) | nandanthakur/pqflow#386 |
| A31 | A field that first appears after row 1,000 of a JSON file | [['1001']] instead of [['1001', 'SPRING']] | [yes](gaps/A31.toml) | nandanthakur/pqflow#386 |
| D11 | A row with the same time as the newest one | [['1', '2026-03-01 10:00:00'], ['3', '2026-03-02 10:00:00']] instead of [['1', '2026-03-01 10:00:00'], ['2', '2026-03-01 10:00:00'], ['3', '2026-03-02 10:00:00']] | [yes](gaps/D11.toml) | nandanthakur/pqflow#366 |
| D12 | Rows without a time of change are noticed | [['a row left out, no warning']] instead of [['noticed']] | [yes](gaps/D12.toml) | nandanthakur/pqflow#365 |
| D16 | Half a delivery doesn't delete the other half | [['3']] instead of [['1000']] | [yes](gaps/D16.toml) | nandanthakur/pqflow#364 |
| D19 | An empty delivery doesn't delete the last days | [['5', '2026-01-01']] instead of [['10', '2026-03-01'], ['20', '2026-03-02'], ['5', '2026-01-01']] | [yes](gaps/D19.toml) | nandanthakur/pqflow#364 |
| D20 | An erased person is not in the bytes of a published file either | [['True']] instead of [['False']] | - | nandanthakur/pqflow#387 |
| F07 | A misspelled part of `pqflow.toml` is an error | no error | - | nandanthakur/pqflow#327 |
| G16 | A web API that refuses some of the rows | no error | - | nandanthakur/pqflow#370 |
| H06 | A renamed model keeps its history | [['1', 'Hamburg', '2026-03-01 00:00:00', '2026-03-01 00:00:00', 'NULL']] instead of [['1', 'Berlin', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-03-01 00:00:00'], ['1', 'Hamburg', '2026-03-01 00:00:00', '2026-03-01 00:00:00', 'NULL']] | [yes](gaps/H06.toml) | nandanthakur/pqflow#371 |

## Gaps

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A05 | GraphQL with pages | the server sent the same page again | - | - |
| A13 | XML | format "xml" is not supported | - | - |
| A18 | Files from SFTP | unsupported location 'sftp:// | - | - |
| A24 | An Iceberg table as a source | type "iceberg" is not supported | - | nandanthakur/pqflow#243 |
| A27 | A source that accepts a connection and never answers | still running after 10 seconds | - | nandanthakur/pqflow#373 |
| B11 | Pseudonyms with a secret key | Invalid function 'hmac' | - | - |
| B12 | Mark and mask personal data | unknown field `personal` | - | - |
| B13 | One rule used by many models | only supports a single SQL statement | - | - |
| B15 | Whole-number keys that stay the same | cycle detected | - | - |
| E14 | A forecast or a score from a model in Python | table 'datafusion.public.scores' not found | - | - |
| G07 | Two schedules at the same time | `./testbed run` checks it with rep_revenue_per_day | - | - |
| G10 | Descriptions and owners of tables | unknown field `description` | - | - |
| G11 | Something before or after a run, such as a grant | unknown field `after` | - | - |
| H03 | See what a run would build, and why | unexpected argument '--dry-run' | - | nandanthakur/pqflow#376 |
| H07 | A removed model leaves nothing behind | unrecognized subcommand 'clean' | - | nandanthakur/pqflow#374 |

## Only with a detour

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A09 | Numbers and dates as `1.234,56` and `31.12.2026` | Cannot cast string '31.12.2026' to value of Date32 type | [yes](gaps/A09.toml) | - |
| A11 | Lines before the header, totals at the end, rows of uneven length | unequal lengths | [yes](gaps/A11.toml) | - |
| A12 | Fixed-width files with several record types | format "fixed" is not supported | [yes](gaps/A12.toml) | - |
| A19 | A change log with several, unordered changes per key | sets late, but its updated_at is bigint | [yes](gaps/A19.toml) | nandanthakur/pqflow#329 |
| B03 | Compare names without accents (`Müller`, `Muller`) | Invalid function 'unaccent' | [yes](gaps/B03.toml) | - |
| B04 | Similar names | Invalid function 'jaro_winkler_similarity' | [yes](gaps/B04.toml) | - |
| B07 | Small lookup tables kept with the project | table 'datafusion.public.statuses' not found | [yes](gaps/B07.toml) | - |
| C02 | History when it has none, by comparing values | is incremental but sets no updated_at column | [yes](gaps/C02.toml) | - |
| C03 | Some columns with history, others without | keep_history must be true or false | [yes](gaps/C03.toml) | - |
| D10 | Run again for some past days only | unexpected argument '--from' | [yes](gaps/D10.toml) | - |
| D13 | A model that `--full-refresh` must not empty | unknown setting 'full_refresh' | [yes](gaps/D13.toml) | nandanthakur/pqflow#372 |
| D14 | A column that grows, from whole numbers to decimals | changed type from Int64 to Float64 | [yes](gaps/D14.toml) | nandanthakur/pqflow#375 |
| D18 | A row without an end is valid until 9999-12-31 | 9999-12-31 | [yes](gaps/D18.toml) | nandanthakur/pqflow#388 |
| E07 | Months in columns to rows, and back | Unsupported ast node Pivot | [yes](gaps/E07.toml) | - |
| E08 | A purchase path in order (view, cart, pay) | Unsupported ast node MatchRecognize | [yes](gaps/E08.toml) | - |
| E09 | The latest three orders of each customer | OuterReferenceColumn | [yes](gaps/E09.toml) | - |
| E11 | The nearest shop | Invalid function 'st_distance' | [yes](gaps/E11.toml) | - |
| E17 | Amounts of two models below each other, each in a column of its own | Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous | [yes](gaps/E17.toml) | nandanthakur/pqflow#335 |
| E20 | A metric from two tables, such as orders per visit | expected one of `table`, `expression`, `dimensions` | [yes](gaps/E20.toml) | nandanthakur/pqflow#382 |
| F03 | Fail only when more than 1% is bad | error_if | [yes](gaps/F03.toml) | - |
| F04 | Far fewer rows than on other days | unknown variant `rows_per_value` | [yes](gaps/F04.toml) | - |
| F06 | The run and the load time in each row | uses variable $run_id, which has no default | [yes](gaps/F06.toml) | - |
| G02 | One model to two destinations | publish: must look like | [yes](gaps/G02.toml) | - |
| G04 | One file per country, or an Excel file | "partition_by" does not apply to a file destination | [yes](gaps/G04.toml) | - |
| G05 | Lists and structs to a database | column 'names' has the type List(Utf8), which has no SQLite counterpart | [yes](gaps/G05.toml) | - |
| G09 | Alerts and a history of runs | unexpected argument '--notify' | [yes](gaps/G09.toml) | - |
| G13 | Joins larger than memory | exceeded the memory_limit | [yes](gaps/G13.toml) | - |
| G15 | Only the changed rows of a computed report | is incremental but sets no updated_at column | [yes](gaps/G15.toml) | - |
| G17 | Tell a catalogue which run made which table (OpenLineage) | unexpected argument '--openlineage' | [yes](gaps/G17.toml) | nandanthakur/pqflow#383 |
| H01 | Try a change without building everything | unexpected argument '--defer' | [yes](gaps/H01.toml) | nandanthakur/pqflow#378 |
| H02 | See which rows a change alters, before it is live | unrecognized subcommand 'diff' | [yes](gaps/H02.toml) | nandanthakur/pqflow#379 |
| H08 | Develop with a few days of data | unexpected argument '--sample' | [yes](gaps/H08.toml) | nandanthakur/pqflow#380 |

## Right, but with more work than needed

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A29 | One request per new row, such as asking a language model for the topic of a ticket | needlessly asked for /topics 2 times | - | nandanthakur/pqflow#381 |
| H04 | A new comment builds nothing | needlessly built lines, built report | - | nandanthakur/pqflow#377 |
| H05 | A new column builds only the models that use it | needlessly built report | - | nandanthakur/pqflow#377 |

## Works

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A01 | Join tables of several databases in one model | the right rows | - | - |
| A02 | Web APIs with pages and OAuth | `./testbed run` checks it with stg_crm_contacts | - | - |
| A03 | Only new rows of a web API | `./testbed run` checks it with stg_crm_contacts | - | - |
| A04 | One request per parent row, such as the messages of each ticket | the right rows | - | - |
| A06 | Lists of objects from MongoDB as rows | the right rows | - | - |
| A07 | Declare the column types of a CSV file | the right rows | - | nandanthakur/pqflow#326 |
| A08 | A text that first appears after row 1,000 of a number column | the right rows | - | nandanthakur/pqflow#326 |
| A10 | Files that aren't UTF-8 | the right rows | - | - |
| A14 | A JSON file that is one array, or a field with changing types | the right rows | - | - |
| A15 | Excel | `./testbed run` checks it with stg_budget | - | - |
| A16 | Columns that come and go between files | the right rows | - | - |
| A17 | The file name as a column, to know the shop and the day | the right rows | - | - |
| A20 | Files in folders below the folder of a source | the right rows | - | nandanthakur/pqflow#330 |
| A21 | Download only the new files of a folder in object storage | `./testbed run` checks it with stg_clicks | - | nandanthakur/pqflow#331 |
| A22 | Files that a source doesn't read, such as `.DS_Store`, change nothing | an error, as it should be | - | nandanthakur/pqflow#332 |
| A26 | The change log of a database, as Debezium writes it | the right rows | - | - |
| B01 | Keep the newest of several copies | the right rows | - | - |
| B02 | Normalise phone numbers and email addresses | the right rows | - | - |
| B05 | Groups of matches (A = B, B = C) | the right rows | - | - |
| B06 | The best value of each field, by trust in the system | the right rows | - | - |
| B08 | Local times to UTC, also in the hour that happens twice | the right rows | - | - |
| B09 | The last known rate for a weekend | the right rows | - | - |
| B10 | Bad rows aside, good rows on | the right rows | - | nandanthakur/pqflow#320 |
| B14 | Keys made from a hash | the right rows | - | - |
| C01 | History when the source has a change time | the right rows | - | - |
| C04 | A placeholder for a customer that comes later | the right rows | - | - |
| C05 | A change that arrives after a newer one | the right rows | - | nandanthakur/pqflow#329 |
| C06 | Trees of uneven depth | the right rows | - | - |
| C07 | Several categories per product, with weights | the right rows | - | - |
| C08 | Calendar with 4-4-5 months and holidays | the right rows | - | - |
| D01 | Facts with the dimension as it was then | the right rows | - | - |
| D02 | A daily picture of stock, when the source has only today's | the right rows | - | nandanthakur/pqflow#325 |
| D03 | One row per order that fills up (ordered, sent, delivered) | the right rows | - | - |
| D04 | Late rows within some days | the right rows | - | - |
| D05 | Late rows within weeks | the right rows | - | - |
| D06 | Late rows **and** merging by key | the right rows | - | - |
| D07 | A closed month that never changes, corrections in the next | the right rows | - | - |
| D08 | Erase a person everywhere, also in history, snapshots and published copies | the right rows | - | nandanthakur/pqflow#336 |
| D09 | Reports that depend on today's date | the right rows | - | nandanthakur/pqflow#328 |
| D15 | A report as it was known on an earlier day | the right rows | - | - |
| D17 | A backfill that fails on one of its days, and is run again, has no hole | the right rows | - | - |
| E01 | Sessions from clicks | the right rows | - | - |
| E02 | Credit shared over several campaigns | the right rows | - | - |
| E03 | Membership revenue bridge | the right rows | - | - |
| E04 | Revenue earned per day, exact to the cent | the right rows | - | - |
| E05 | Cost first in, first out | the right rows | - | - |
| E06 | Moving average cost, where each row needs the one before | the right rows | - | - |
| E10 | Medians and percentiles, cohorts, segments | the right rows | - | - |
| E12 | Runs of days without stock | the right rows | - | - |
| E13 | Matching with tolerances | the right rows | - | - |
| E15 | An amount split over rows, with no cent lost | the right rows | - | - |
| E16 | Tax on an amount, exact to the cent | the right rows | - | nandanthakur/pqflow#334 |
| E18 | Working hours between two times | the right rows | - | - |
| E19 | Items by their share of the revenue (ABC) | the right rows | - | - |
| F01 | Checks of columns, relations and types | an error, as it should be | - | - |
| F02 | Systems have to agree, within a tolerance | an error, as it should be | - | - |
| F05 | Bad data never replaces the output | the right rows | - | nandanthakur/pqflow#337 |
| G01 | Only changed and deleted rows to a database and an API | the right rows | - | - |
| G03 | Several tables that change together | the right rows | - | - |
| G06 | Go on after a crash | `./testbed run` checks it with stg_clicks, crm_segments | - | - |
| G08 | Billing is down, and other reports still arrive | the right rows | - | - |
| G12 | Undo a run in object storage | `./testbed run` checks it with stg_plans | - | - |
| G14 | Publish to a web API that wants OAuth | the right rows | - | - |
| G18 | A full disk leaves the old output | the right rows | - | - |
| H09 | Outputs of the last three releases go on with a new pqflow | the right rows | - | - |
