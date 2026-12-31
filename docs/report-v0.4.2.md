# Test report: pqflow v0.4.2

31 December 2026, image `ghcr.io/nandanthakur/pqflow:v0.4.2` (`sha256:d0bf9cefa103…`), which is also `latest`.

## The short answer

- **Everything the company needs works.** Fourteen days, 1,596 checks, none failed.
- **v0.4.2 closes none of the open gaps.** Compared with the commit tested before (`20c8c84`), only the version number and the documentation are different,
  and not a line below `src/`. All 116 cases have the same result as before.
- **Looking further found six new problems.** Two change or lose data without an error: a decimal in JSON is cut off, and an erased person stays in a
  published SQLite file. A third makes every run slow in a project with many sources.
- Nearly all open points have one of **four causes in the architecture**. They are grouped by them in pqflow: [392](https://github.com/nandanthakur/pqflow/issues/392) to [396](https://github.com/nandanthakur/pqflow/issues/396).

## What was run

| | Result |
|---|---|
| `./testbed gaps` | 128 of 128 requirements, 0 different from what is expected: 13 wrong, 15 gaps, 32 detours, 3 costly, 65 that work |
| `./testbed run` | 14 days, 1,596 checks, 0 failed, 12 minutes |
| `./testbed test` | 254 tests, 0 failed |
| `./testbed large` | all rows right, 12 of 12 runs |
| By hand | about 70 small projects that combine settings, such as quarantine with `delete_missing` and publishing |

Right in all of those combinations: quarantine with `delete_missing`, `replace`, `lookback` and `late`; `together` with a failure or a rollback;
`on_vars_change`; UTF-16 with declared types and file names; summer time; histories after a rollback; files that are cut off, which are refused.

`large` ran on a laptop in low power mode, so its times are about twice those in [large.md](../large.md), which stays as it is: the program is the same. New is a
part with many sources. Its times are in the same mode:

| Part | First | Nothing new | One day more | Most memory |
|---|--:|--:|--:|--:|
| 50 million clicks | 101.0 s | 0.0 s | 56.2 s | 4,363 MB |
| 1,000 models, 100 sources | 8.5 s | 5.9 s | 6.4 s | 122 MB |
| 400 models, 400 sources | 10.0 s | **9.0 s** | 9.7 s | 98 MB |
| 100,000 files | 11.3 s | 7.9 s | 10.8 s | 470 MB |

## What changed in the testbed

- **The weekly run was wrong, not pqflow.** It demanded the old rows after a run was killed. pqflow promises the old *or* the new ones, and a kill can come just
  after they were replaced. 529 kills at random moments never left anything else.
- **Less code beside pqflow.** It reads the files of the tills itself now (encoding, file name as a column) and logs in to the CRM with OAuth. Both work since 0.4.1.
- **Five new cases**: A30, A31, D18, D19 and D20. And the part of `large` with many sources.

## What was found

| | What happens | Kind | Issue |
|---|---|---|---|
| A30 | JSON: the first 1,000 rows have whole numbers, then comes `2.75`. The output has `2` | bug, silent | [386](https://github.com/nandanthakur/pqflow/issues/386) |
| A31 | JSON: a field that is first there after row 1,000 is no column | bug, silent | [386](https://github.com/nandanthakur/pqflow/issues/386) |
| D20 | `erase_when`: the names of erased people are still in the bytes of a published SQLite file, 62 of 100 | bug, silent | [387](https://github.com/nandanthakur/pqflow/issues/387) |
| - | 400 sources and 400 models take 7.5 s with nothing to do, and in a deep folder 200 of each take 56 s | bug, slow | [391](https://github.com/nandanthakur/pqflow/issues/391) |
| D19 | `lookback`: a source without rows on one day empties all days of the window | gap, silent | [364](https://github.com/nandanthakur/pqflow/issues/364) |
| D18 | `TIMESTAMP '9999-12-31'` fails | gap | [388](https://github.com/nandanthakur/pqflow/issues/388) |
| - | the documentation shows `unique_key="day, sku"`, which fails | documentation | [389](https://github.com/nandanthakur/pqflow/issues/389) |
| - | five small things for new projects, such as a JSON file with a byte order mark | gap | [390](https://github.com/nandanthakur/pqflow/issues/390) |

The older ones are measured again: [364](https://github.com/nandanthakur/pqflow/issues/364) to [383](https://github.com/nandanthakur/pqflow/issues/383), [327](https://github.com/nandanthakur/pqflow/issues/327) (the warning is there, the error isn't) and [335](https://github.com/nandanthakur/pqflow/issues/335) (waits for DataFusion).

## Why it happens

Each issue has its cause in the code. Behind them are four in the architecture:

**1. A guess is taken for a fact ([392](https://github.com/nandanthakur/pqflow/issues/392)).** The columns of a source are guessed when it is opened, and from then on nobody knows that it was a guess.
What a project declares about a source is read by `pqflow test`, and not by a run. So it depends on the parser of the format whether a change is noticed: CSV
stops, JSON cuts off.

**2. A run counts only what it writes ([393](https://github.com/nandanthakur/pqflow/issues/393)).** Rows are left out by a filter and removed by a join, and neither gives a number. So each way of
deleting has a guard of its own, or none.

**3. Deciding and doing are one step, and the state keeps hashes ([394](https://github.com/nandanthakur/pqflow/issues/394)).** pqflow knows *whether* a model is out of date, and not *why*. It can't show a plan,
tell a renamed model from a new one, or know that nothing is to be done before it has opened and checked everything. It also forgets a model
with its file.

**4. Each connector has its own idea of waiting and of success ([395](https://github.com/nandanthakur/pqflow/issues/395)).** HTTP has time limits, Postgres hasn't. An answer 207, "some were refused", counts as a success.

What is left is small and has no common cause ([396](https://github.com/nandanthakur/pqflow/issues/396)).

## The order

By the damage first, then by what others need. Sizes are guesses: S is about one pull request, M two or three.

| Step | Issues | Size | Why now |
|---|---|---|---|
| 1. The next small release | [386](https://github.com/nandanthakur/pqflow/issues/386), [387](https://github.com/nandanthakur/pqflow/issues/387), [365](https://github.com/nandanthakur/pqflow/issues/365), [366](https://github.com/nandanthakur/pqflow/issues/366), first part of [391](https://github.com/nandanthakur/pqflow/issues/391), [389](https://github.com/nandanthakur/pqflow/issues/389) | 6 × S | wrong or lost data without a word, and every run is faster. No setting changes |
| 2. The next release that may break something | [327](https://github.com/nandanthakur/pqflow/issues/327), [364](https://github.com/nandanthakur/pqflow/issues/364), [367](https://github.com/nandanthakur/pqflow/issues/367), [370](https://github.com/nandanthakur/pqflow/issues/370), [373](https://github.com/nandanthakur/pqflow/issues/373), [372](https://github.com/nandanthakur/pqflow/issues/372) | 6 × S | each refuses something that is accepted today |
| 3. Reasons and a plan | [376](https://github.com/nandanthakur/pqflow/issues/376), then [371](https://github.com/nandanthakur/pqflow/issues/371), [374](https://github.com/nandanthakur/pqflow/issues/374), [377](https://github.com/nandanthakur/pqflow/issues/377), the rest of [391](https://github.com/nandanthakur/pqflow/issues/391) | M, then S to M each | [376](https://github.com/nandanthakur/pqflow/issues/376) is what the others stand on |
| 4. Contracts for sources | [369](https://github.com/nandanthakur/pqflow/issues/369), [368](https://github.com/nandanthakur/pqflow/issues/368) | M | a renamed field stops the run |
| 5. Working as a team | [378](https://github.com/nandanthakur/pqflow/issues/378), [379](https://github.com/nandanthakur/pqflow/issues/379), [380](https://github.com/nandanthakur/pqflow/issues/380) | 3 × M | they need the plan of step 3 |
| 6. When somebody asks | [375](https://github.com/nandanthakur/pqflow/issues/375), [381](https://github.com/nandanthakur/pqflow/issues/381), [382](https://github.com/nandanthakur/pqflow/issues/382), [383](https://github.com/nandanthakur/pqflow/issues/383), [388](https://github.com/nandanthakur/pqflow/issues/388), [390](https://github.com/nandanthakur/pqflow/issues/390) | S to M | there is a detour, or it is loud |

[335](https://github.com/nandanthakur/pqflow/issues/335) waits for DataFusion, and [243](https://github.com/nandanthakur/pqflow/issues/243), Iceberg, for a release of `iceberg-rust`.

## What isn't tested

- The upgrade of a company with 14 days of outputs from v0.4.1 to this version. H09 does it for a small project.
- Publishing to DuckDB: the image is built without it. So whether an erased person stays in such a file is open.
- Times on mains power for the new part of `large`.
