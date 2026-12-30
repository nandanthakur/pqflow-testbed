# What pqflow can and can't do for Halden Outdoor

Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.

96 of 96 requirements are measured: 12 wrong, 20 gap, 26 workaround, 38 native.

## Wrong, without an error

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A07 | Declare the column types of a CSV file | [['123', '1.50'], ['4567', '2.25']] instead of [['00123', '1.50'], ['04567', '2.25']] | [yes](gaps/A07.toml) | nandanthakur/pqflow#326 |
| A19 | A change log with several, unordered changes per key | [['anna', 'Oslo', 'update', '4'], ['ben', 'Rome', 'insert', '2']] instead of [['anna', 'Oslo', 'update', '4'], ['ben', 'Bern', 'update', '3']] | [yes](gaps/A19.toml) | nandanthakur/pqflow#329 |
| A20 | Files in folders below the folder of a source | [['1', '10']] instead of [['1', '10'], ['2', '20']] | - | nandanthakur/pqflow#330 |
| A22 | Files that a source doesn't read, such as `.DS_Store`, change nothing | no error | - | nandanthakur/pqflow#332 |
| C05 | A change that arrives after a newer one | [['1', 'Berlin', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-03-01 00:00:00'], ['1', 'Hamburg', '2026-03-01 00:00:00', '2026-03-01 00:00:00', 'NULL']] instead of [['1', 'Berlin', '2026-01-01 00:00:00', '2026-01-01 00:00:00', '2026-02-01 00:00:00'], ['1', 'Hamburg', '2026-03-01 00:00:00', '2026-03-01 00:00:00', 'NULL'], ['1', 'Munich', '2026-02-01 00:00:00', '2026-02-01 00:00:00', '2026-03-01 00:00:00']] | [yes](gaps/C05.toml) | nandanthakur/pqflow#329 |
| D02 | A daily picture of stock, when the source has only today's | [['2026-01-02', 'A', '3']] instead of [['2026-01-01', 'A', '5'], ['2026-01-02', 'A', '3']] | [yes](gaps/D02.toml) | nandanthakur/pqflow#325 |
| D08 | Erase a person everywhere, also in history, snapshots and published copies | [['1', 'Anna', 'false', '1', '1', 'NULL'], ['2', 'Ben', 'false', '1', '1', '2']] instead of [['1', 'Anna', 'false', '1', '1', 'NULL']] | - | nandanthakur/pqflow#336 |
| D09 | Reports that depend on today's date | [['1', 'false']] instead of [['1', 'true']] | [yes](gaps/D09.toml) | nandanthakur/pqflow#328 |
| E16 | Tax on an amount, exact to the cent | [['2.97']] instead of [['2.98']] | [yes](gaps/E16.toml) | nandanthakur/pqflow#334 |
| F05 | Bad data never replaces the output | [['tent', '100'], ['tent', '900']] instead of [['tent', '100']] | [yes](gaps/F05.toml) | nandanthakur/pqflow#337 |
| F07 | A misspelled part of `pqflow.toml` is an error | no error | - | nandanthakur/pqflow#327 |
| G03 | Several tables that change together | [['line', '1'], ['order', '1'], ['order', '2']] instead of [['line', '1'], ['order', '1']] | [yes](gaps/G03.toml) | - |

## Gaps

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A04 | One request per parent row, such as the messages of each ticket | "each" does not apply to a http_api source | - | - |
| A05 | GraphQL with pages | the server sent the same page again | - | - |
| A06 | Lists of objects from MongoDB as rows | Operator -> is not yet supported | - | - |
| A10 | Files that aren't UTF-8 | invalid utf-8 | - | - |
| A13 | XML | format "xml" is not supported | - | - |
| A14 | A JSON file that is one array, or a field with changing types | Expected JSON record to be an object | - | - |
| A17 | The file name as a column, to know the shop and the day | No field named filename | - | - |
| A18 | Files from SFTP | unsupported location 'sftp:// | - | - |
| A21 | Download only the new files of a folder in object storage | `./testbed run` checks it with stg_clicks | - | nandanthakur/pqflow#331 |
| B11 | Pseudonyms with a secret key | Invalid function 'hmac' | - | - |
| B12 | Mark and mask personal data | unknown field `personal` | - | - |
| B13 | One rule used by many models | only supports a single SQL statement | - | - |
| B15 | Whole-number keys that stay the same | cycle detected | - | - |
| D06 | Late rows **and** merging by key | sets both lookback and unique_key | - | - |
| E14 | A forecast or a score from a model in Python | table 'datafusion.public.scores' not found | - | - |
| G07 | Two schedules at the same time | `./testbed run` checks it with rep_revenue_per_day | - | - |
| G10 | Descriptions and owners of tables | unknown field `description` | - | - |
| G11 | Something before or after a run, such as a grant | unknown field `after` | - | - |
| G12 | Undo a run in object storage | snapshots are local only | - | - |
| G14 | Publish to a web API that wants OAuth | "oauth" does not apply to a http destination | - | - |

## Only with a detour

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A08 | A text that first appears after row 1,000 of a number column | Error while parsing value 'N/A' | [yes](gaps/A08.toml) | nandanthakur/pqflow#326 |
| A09 | Numbers and dates as `1.234,56` and `31.12.2026` | Cannot cast string '31.12.2026' to value of Date32 type | [yes](gaps/A09.toml) | - |
| A11 | Lines before the header, totals at the end, rows of uneven length | unequal lengths | [yes](gaps/A11.toml) | - |
| A12 | Fixed-width files with several record types | format "fixed" is not supported | [yes](gaps/A12.toml) | - |
| B03 | Compare names without accents (`Müller`, `Muller`) | Invalid function 'unaccent' | [yes](gaps/B03.toml) | - |
| B04 | Similar names | Invalid function 'jaro_winkler_similarity' | [yes](gaps/B04.toml) | - |
| B07 | Small lookup tables kept with the project | table 'datafusion.public.statuses' not found | [yes](gaps/B07.toml) | - |
| B10 | Bad rows aside, good rows on | Cannot cast string '1O' to value of Int32 type | [yes](gaps/B10.toml) | nandanthakur/pqflow#320 |
| C02 | History when it has none, by comparing values | is incremental but sets no updated_at column | [yes](gaps/C02.toml) | - |
| C03 | Some columns with history, others without | keep_history must be true or false | [yes](gaps/C03.toml) | - |
| D10 | Run again for some past days only | unexpected argument '--from' | [yes](gaps/D10.toml) | - |
| E07 | Months in columns to rows, and back | Unsupported ast node Pivot | [yes](gaps/E07.toml) | - |
| E08 | A purchase path in order (view, cart, pay) | Unsupported ast node MatchRecognize | [yes](gaps/E08.toml) | - |
| E09 | The latest three orders of each customer | OuterReferenceColumn | [yes](gaps/E09.toml) | - |
| E11 | The nearest shop | Invalid function 'st_distance' | [yes](gaps/E11.toml) | - |
| E17 | Amounts of two models below each other, each in a column of its own | Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous | [yes](gaps/E17.toml) | nandanthakur/pqflow#335 |
| F03 | Fail only when more than 1% is bad | error_if | [yes](gaps/F03.toml) | - |
| F04 | Far fewer rows than on other days | unknown variant `rows_per_value` | [yes](gaps/F04.toml) | - |
| F06 | The run and the load time in each row | uses variable $run_id, which has no default | [yes](gaps/F06.toml) | - |
| G02 | One model to two destinations | publish: must look like | [yes](gaps/G02.toml) | - |
| G04 | One file per country, or an Excel file | "partition_by" does not apply to a file destination | [yes](gaps/G04.toml) | - |
| G05 | Lists and structs to a database | column 'names' has the type List(Utf8), which has no SQLite counterpart | [yes](gaps/G05.toml) | - |
| G08 | Billing is down, and other reports still arrive | could not connect to the server | [yes](gaps/G08.toml) | - |
| G09 | Alerts and a history of runs | unexpected argument '--notify' | [yes](gaps/G09.toml) | - |
| G13 | Joins larger than memory | exceeded the memory_limit | [yes](gaps/G13.toml) | - |
| G15 | Only the changed rows of a computed report | is incremental but sets no updated_at column | [yes](gaps/G15.toml) | - |

## Works

| ID | Requirement | What happens | Detour | Issue |
|---|---|---|---|---|
| A01 | Join tables of several databases in one model | the right rows | - | - |
| A02 | Web APIs with pages and OAuth | `./testbed run` checks it with stg_crm_contacts | - | - |
| A03 | Only new rows of a web API | `./testbed run` checks it with stg_crm_contacts | - | - |
| A15 | Excel | `./testbed run` checks it with stg_budget | - | - |
| A16 | Columns that come and go between files | the right rows | - | - |
| B01 | Keep the newest of several copies | the right rows | - | - |
| B02 | Normalise phone numbers and email addresses | the right rows | - | - |
| B05 | Groups of matches (A = B, B = C) | the right rows | - | - |
| B06 | The best value of each field, by trust in the system | the right rows | - | - |
| B08 | Local times to UTC, also in the hour that happens twice | the right rows | - | - |
| B09 | The last known rate for a weekend | the right rows | - | - |
| B14 | Keys made from a hash | the right rows | - | - |
| C01 | History when the source has a change time | the right rows | - | - |
| C04 | A placeholder for a customer that comes later | the right rows | - | - |
| C06 | Trees of uneven depth | the right rows | - | - |
| C07 | Several categories per product, with weights | the right rows | - | - |
| C08 | Calendar with 4-4-5 months and holidays | the right rows | - | - |
| D01 | Facts with the dimension as it was then | the right rows | - | - |
| D03 | One row per order that fills up (ordered, sent, delivered) | the right rows | - | - |
| D04 | Late rows within some days | the right rows | - | - |
| D05 | Late rows within weeks | the right rows | - | - |
| D07 | A closed month that never changes, corrections in the next | the right rows | - | - |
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
| E18 | Working hours between two times | the right rows | - | - |
| E19 | Items by their share of the revenue (ABC) | the right rows | - | - |
| F01 | Checks of columns, relations and types | an error, as it should be | - | - |
| F02 | Systems have to agree, within a tolerance | an error, as it should be | - | - |
| G01 | Only changed and deleted rows to a database and an API | the right rows | - | - |
| G06 | Go on after a crash | `./testbed run` checks it with stg_clicks, crm_segments | - | - |
