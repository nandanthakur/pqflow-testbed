# What pqflow can and can't do for Halden Outdoor

Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:v0.5.0`. Don't edit it.

128 of 128 requirements are measured: 1 wrong, 12 gap, 22 workaround, 0 costly, 93 native.

## Wrong, without an error

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| D11 | A row with the same time as the newest one | [['1', '2026-03-01 10:00:00'], ['3', '2026-03-02 10:00:00']] instead of [['1', '2026-03-01 10:00:00'], ['2', '2026-03-01 10:00:00'], ['3', '2026-03-02 10:00:00']] | [yes](gaps/D11.toml) | nandanthakur/pqflow#424 |

## Gaps

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A05 | GraphQL with pages | the server sent the same page again | - | nandanthakur/pqflow#426 |
| A13 | XML | format "xml" is not supported | - | - |
| A18 | Files from SFTP | unsupported location 'sftp:// | - | - |
| A24 | An Iceberg table as a source | type "iceberg" is not supported | - | nandanthakur/pqflow#243 |
| B11 | Pseudonyms with a secret key | Invalid function 'hmac' | - | nandanthakur/pqflow#430 |
| B12 | Mark and mask personal data | unknown field `personal` | - | - |
| B13 | One rule used by many models | only supports a single SQL statement | - | - |
| B15 | Whole-number keys that stay the same | cycle detected | - | - |
| E14 | A forecast or a score from a model in Python | table 'datafusion.public.scores' not found | - | - |
| G07 | Two schedules at the same time | `./testbed run` checks it with rep_revenue_per_day | - | nandanthakur/pqflow#427 |
| G10 | Descriptions and owners of tables | unknown field `description` | - | - |
| G11 | Something before or after a run, such as a grant | unknown field `after` | - | - |

## Only with a detour

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A09 | Numbers and dates as `1.234,56` and `31.12.2026` | Cannot cast string '31.12.2026' to value of Date32 type | [yes](gaps/A09.toml) | - |
| A11 | Lines before the header, totals at the end, rows of uneven length | unequal lengths | [yes](gaps/A11.toml) | - |
| A12 | Fixed-width files with several record types | format "fixed" is not supported | [yes](gaps/A12.toml) | - |
| A19 | A change log with several, unordered changes per key | sets late, but its updated_at is bigint | [yes](gaps/A19.toml) | nandanthakur/pqflow#425 |
| A23 | A Delta table, without the rows that were replaced or deleted | is a Delta table | [yes](gaps/A23.toml) | nandanthakur/pqflow#367 |
| B03 | Compare names without accents (`Müller`, `Muller`) | Invalid function 'unaccent' | [yes](gaps/B03.toml) | nandanthakur/pqflow#428 |
| B04 | Similar names | Invalid function 'jaro_winkler_similarity' | [yes](gaps/B04.toml) | nandanthakur/pqflow#429 |
| B07 | Small lookup tables kept with the project | unknown key 'seeds' | [yes](gaps/B07.toml) | - |
| C02 | History when it has none, by comparing values | is incremental but sets no updated_at column | [yes](gaps/C02.toml) | - |
| C03 | Some columns with history, others without | keep_history must be true or false | [yes](gaps/C03.toml) | - |
| E07 | Months in columns to rows, and back | Unsupported ast node Pivot | [yes](gaps/E07.toml) | - |
| E08 | A purchase path in order (view, cart, pay) | Unsupported ast node MatchRecognize | [yes](gaps/E08.toml) | - |
| E09 | The latest three orders of each customer | OuterReferenceColumn | [yes](gaps/E09.toml) | - |
| E11 | The nearest shop | Invalid function 'st_distance' | [yes](gaps/E11.toml) | - |
| E17 | Amounts of two models below each other, each in a column of its own | Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous | [yes](gaps/E17.toml) | nandanthakur/pqflow#335 |
| F04 | Far fewer rows than on other days | unknown variant `rows_per_value` | [yes](gaps/F04.toml) | - |
| G02 | One model to two destinations | publish: must look like | [yes](gaps/G02.toml) | nandanthakur/pqflow#431 |
| G04 | One file per country, or an Excel file | "partition_by" does not apply to a file destination | [yes](gaps/G04.toml) | - |
| G05 | Lists and structs to a database | column 'names' has the type List(Utf8), which has no SQLite counterpart | [yes](gaps/G05.toml) | nandanthakur/pqflow#432 |
| G09 | Alerts and a history of runs | unexpected argument '--notify' | [yes](gaps/G09.toml) | - |
| G13 | Joins larger than memory | exceeded the memory_limit | [yes](gaps/G13.toml) | - |
| G15 | Only the changed rows of a computed report | is incremental but sets no updated_at column | [yes](gaps/G15.toml) | - |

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
| A25 | A source that renames or drops a field stops the run | an error, as it should be | - | nandanthakur/pqflow#368 |
| A26 | The change log of a database, as Debezium writes it | the right rows | - | - |
| A27 | A source that accepts a connection and never answers | an error, as it should be | - | nandanthakur/pqflow#373 |
| A28 | Long numbers and amounts in JSON, to the last digit | the right rows | - | nandanthakur/pqflow#369 |
| A29 | One request per new row, such as asking a language model for the topic of a ticket | the right rows | - | nandanthakur/pqflow#381 |
| A30 | A decimal that first appears after row 1,000 of a JSON file | the right rows | - | nandanthakur/pqflow#386 |
| A31 | A field that first appears after row 1,000 of a JSON file | the right rows | - | nandanthakur/pqflow#386 |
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
| D10 | Run again for some past days only | the right rows | - | - |
| D12 | Rows without a time of change are noticed | the right rows | - | nandanthakur/pqflow#365 |
| D13 | A model that `--full-refresh` must not empty | the right rows | - | nandanthakur/pqflow#372 |
| D14 | A column that grows, from whole numbers to decimals | the right rows | - | nandanthakur/pqflow#375 |
| D15 | A report as it was known on an earlier day | the right rows | - | - |
| D16 | Half a delivery doesn't delete the other half | the right rows | - | nandanthakur/pqflow#364 |
| D17 | A backfill that fails on one of its days, and is run again, has no hole | the right rows | - | - |
| D18 | A row without an end is valid until 9999-12-31 | the right rows | - | nandanthakur/pqflow#388 |
| D19 | An empty delivery doesn't delete the last days | the right rows | - | nandanthakur/pqflow#364 |
| D20 | An erased person is not in the bytes of a published file either | the right rows | - | nandanthakur/pqflow#387 |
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
| E20 | A metric from two tables, such as orders per visit | the right rows | - | nandanthakur/pqflow#382 |
| F01 | Checks of columns, relations and types | an error, as it should be | - | - |
| F02 | Systems have to agree, within a tolerance | an error, as it should be | - | - |
| F03 | Fail only when more than 1% is bad | an error, as it should be | - | - |
| F05 | Bad data never replaces the output | the right rows | - | nandanthakur/pqflow#337 |
| F06 | The run and the load time in each row | the right rows | - | - |
| F07 | A misspelled part of `pqflow.toml` is an error | an error, as it should be | - | nandanthakur/pqflow#327 |
| G01 | Only changed and deleted rows to a database and an API | the right rows | - | - |
| G03 | Several tables that change together | the right rows | - | - |
| G06 | Go on after a crash | `./testbed run` checks it with stg_clicks, crm_segments | - | - |
| G08 | Billing is down, and other reports still arrive | the right rows | - | - |
| G12 | Undo a run in object storage | `./testbed run` checks it with stg_plans | - | - |
| G14 | Publish to a web API that wants OAuth | the right rows | - | - |
| G16 | A web API that refuses some of the rows | an error, as it should be | - | nandanthakur/pqflow#370 |
| G17 | Tell a catalogue which run made which table (OpenLineage) | the right rows | - | nandanthakur/pqflow#383 |
| G18 | A full disk leaves the old output | the right rows | - | - |
| H01 | Try a change without building everything | the right rows | - | nandanthakur/pqflow#378 |
| H02 | See which rows a change alters, before it is live | the right rows | - | nandanthakur/pqflow#379 |
| H03 | See what a run would build, and why | the right rows | - | nandanthakur/pqflow#376 |
| H04 | A new comment builds nothing | the right rows | - | nandanthakur/pqflow#377 |
| H05 | A new column builds only the models that use it | the right rows | - | nandanthakur/pqflow#377 |
| H06 | A renamed model keeps its history | the right rows | - | nandanthakur/pqflow#371 |
| H07 | A removed model leaves nothing behind | the right rows | - | nandanthakur/pqflow#374 |
| H08 | Develop with a few days of data | the right rows | - | nandanthakur/pqflow#380 |
| H09 | Outputs of the last three releases go on with a new pqflow | the right rows | - | - |
