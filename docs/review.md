# Review after step 7: which gaps to close, and in which order

Agreed on 2026-12-30, with pqflow `0f788e2`: 12 wrong, 20 gaps, 26 detours, 38 that work.

**On 2026-12-31, with pqflow `3a198d9`: 1 wrong, 11 gaps, 24 detours, 60 that work.** [gaps.md](../gaps.md) has the measurements.
Of the 24 points below, 19 are done. Many of them are settings that a project has to turn on. This is left:

| | Requirement | What is left |
|---|---|---|
| 4 | F07 | a misspelled table gives a warning, but the commands still end well. A later version will refuse it. [327](https://github.com/nandanthakur/pqflow/issues/327) is open |
| 6 | E17 | the `UNION` still fails, and the documentation has the detour. [335](https://github.com/nandanthakur/pqflow/issues/335) is open |
| 9 | A19 | `late` takes only a date or a timestamp, so a log that is ordered by a counter needs the detour. C05 works |
| 16 | B11, B03, B04 | no functions for HMAC, accents and similar names. A06, JSON in text, works |
| 19 | finding 2 | `run --keep-going` builds what doesn't read a source that is down (G08), but not with `--test`: a report is still held back by a test that compares it with a model that wasn't built. [362](https://github.com/nandanthakur/pqflow/issues/362) is open |

The rest of this page is as it was agreed.

The order is:

1. results that are wrong without an error, where the fix is small
2. the other wrong results, and those that touch the same code
3. what makes Halden run programs of its own beside pqflow
4. what hurts when a run goes badly

Sizes are as in [the roadmap](https://github.com/nandanthakur/pqflow/issues/277): S is about one pull request, M two or three. They are guesses from the behaviour and the documentation, not from a design.

## Step 1: small fixes, all with an issue

| | Requirement | Issue | Size | Why here |
|---|---|---|---|---|
| 1 | A20 | [330](https://github.com/nandanthakur/pqflow/issues/330) files in subfolders are left out | S | whole files are missing, and there is no detour |
| 2 | E16 | [334](https://github.com/nandanthakur/pqflow/issues/334) `1.19` is a `DOUBLE` | S | wrong cents. **To decide:** the fix can change results and column types of existing projects, so a setting or a release that says so |
| 3 | D09 | [328](https://github.com/nandanthakur/pqflow/issues/328) `now()` is skipped | S | a report keeps yesterday's answer |
| 4 | F07 | [327](https://github.com/nandanthakur/pqflow/issues/327) misspelled tables are ignored | S | checks that never run look like checks that pass. **To decide:** an error stops projects that run today, so perhaps a warning first |
| 5 | A22 | [332](https://github.com/nandanthakur/pqflow/issues/332) unread files count as fresh | S | hides a delivery that didn't come |
| 6 | E17 | [335](https://github.com/nandanthakur/pqflow/issues/335) ambiguous `UNION` | S | an error, so less urgent. May have to be fixed in DataFusion |
| 7 | - | [333](https://github.com/nandanthakur/pqflow/issues/333) documentation | S | add finding 1 below to it |

## Step 2: the other wrong results

| | Requirement | Issue | Size | Why here |
|---|---|---|---|---|
| 8 | A07, A08 | [326](https://github.com/nandanthakur/pqflow/issues/326) column types of a CSV file | S to M | `00123` becomes `123`, and no SQL can bring it back. 14 needs it too |
| 9 | C05, A19 | [329](https://github.com/nandanthakur/pqflow/issues/329) late changes in a history | M | the history stays wrong for good |
| 10 | D08 | [336](https://github.com/nandanthakur/pqflow/issues/336) erase a person from a history and its snapshots | M | a legal duty, with no detour. Same code as 9 |
| 11 | D02 | [325](https://github.com/nandanthakur/pqflow/issues/325) add a day when a variable changes | S | loses days that no source has any more; `now()` is a detour |
| 12 | F05 | [337](https://github.com/nandanthakur/pqflow/issues/337) test a model before its Parquet file is replaced | M | `run --test` protects published tables, but not who reads the files. Documented, so a feature and not a bug |

## Step 3: fewer programs beside pqflow

Halden needs `prepare.py`, `create_views.py` and `fetch_messages.py` before pqflow can read its sources.

| | Requirement | Issue | Size | Why here |
|---|---|---|---|---|
| 13 | A17 | **new:** the file name as a column | S | shop and day are often only there |
| 14 | A10 | **new:** files that aren't UTF-8 | S | every older till and carrier |
| 15 | A14 | **new:** a JSON file that is one array | S | the usual export of a web tool |
| 16 | A06, B11, B03, B04 | **new:** functions for JSON text, HMAC, accents and similar names | M | one place in the code. **To decide:** probably new dependencies. A key given with `--vars` is stored in the state file, so HMAC needs another way to get it |
| 17 | A04 | **new:** one request per parent row | M | common in web APIs |
| 18 | A21 | [331](https://github.com/nandanthakur/pqflow/issues/331) download only new files | M | right today, but each day costs more |

## Step 4: when a run goes badly

| | Requirement | Issue | Size | Why here |
|---|---|---|---|---|
| 19 | G08 | **new:** a source that is down holds back only what reads it | M | today somebody has to choose the models by hand. Finding 2 belongs here |
| 20 | B10 | [320](https://github.com/nandanthakur/pqflow/issues/320) bad rows aside | M | needs 8 |
| 21 | G03 | **new:** publish several tables in one transaction | M | wrong today, but only between two publishes, and there is a detour. Only within one database |
| 22 | G12 | **new:** snapshots in object storage | M | production is there, and undo isn't |
| 23 | D06 | **new:** late rows together with `unique_key` | M | today it is one or the other |
| 24 | G14 | **new:** OAuth for an HTTP destination | S | sources have it already |

## No issue now

| Requirement | Why |
|---|---|
| B12 mask, B13 shared rules, G09 alerts, G10 descriptions | already under "Later" in the roadmap. Halden would take B13 first |
| A13 XML, E14 Python models | the roadmap proposes not to do them, and Halden is no reason to change that |
| G07 two schedules, G11 before and after a run | the work of a scheduler. An exit code of its own for "another run is going on" would help it, and is small |
| A18 SFTP | a tool that copies files does this, and pqflow would need another dependency |
| B15 whole-number keys | keys from a hash work (B14) |
| A05 GraphQL | wait until somebody needs it |
| A09, A11, A12, B07, C02, C03, D10, E07, E08, E09, E11, F03, F04, F06, G02, G04, G05, G13, G15 | the detour gives the right result. Some belong in the documentation as recipes, first C02 and G15 (compare values), and E09 (the latest three) |

## Two findings that aren't in the table

Both were seen on days 2 to 10, and tried again in small projects.

1. **`--full-refresh` changes the past of a `keep_history` model.** If the source has another value under the same `updated_at`, the old one is overwritten: a rate of a closed month went from 0.95 to 0.88. A normal run leaves it alone. [The documentation](https://github.com/nandanthakur/pqflow/blob/main/docs/models.md#keeping-the-history-of-a-row-keep_history) says that such versions are written again, but the warning after a change of the SQL recommends the command without saying that values can change. Proposal: a sentence in 333, no issue of its own.
2. **A run of some models can fail a test that compares them with others.** `run --test --select +report` rebuilds one side of "orders and payments agree". The other side is from yesterday, so the test fails and the report is held back, although nothing is wrong. In Halden's emergency run it held back 8 models. The way round is a run without `--test`, just when checks matter most. Proposal: decide it in 19.

## When the new issues are opened

10 and 12, the wrong results of step 2, were opened with this review. The other ten follow when their step begins, so that each is written with what the steps before it taught.
