# pqflow-testbed

A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://github.com/nandanthakur/pqflow), to find what
pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
the small cases for single requirements; the company itself follows.

You need Docker and nothing else:

```bash
./testbed gaps
```

It measures every case with the pqflow named in `pqflow-version` and writes `gaps.md`. It fails when a result differs from
`requirements.toml`.

To see what your own build of pqflow changes, build its image in a checkout of pqflow with
`docker build -t pqflow-dev-program:latest .`, and then:

```bash
./testbed gaps --pqflow pqflow-dev-program:latest
```

## A case

`gaps/<ID>.toml` is a small pqflow project in one file. `[obvious]` is what a user would write first, and `[detour]` a
way around it, if there is one. The model is always called `report`.

| Key | |
|---|---|
| `config`, `model` | `pqflow.toml` and `models/report.sql`. `output_dir` has to be `out` |
| `right` | the rows it should have, as text, in any order. Work them out by hand, never with pqflow |
| `error` | a part of the message with which pqflow refuses it today |
| `wrong` | the rows that it has today, when it finishes without an error |
| `must_fail` | `true` when an error of the last command is the right result |
| `[[obvious.day]]` | `files` to write and `commands` to run (`run` if there are none), one day after another. `wait` is in seconds |

A file is a text, or a table with `text`, `line` (repeated `times` times, with `{n}` as its number), `tail` and `encoding`.
`{in 2 seconds}` in a file becomes that time, in UTC.

| Result | When |
|---|---|
| `native` | the obvious way has the right rows |
| `workaround` | it is refused, and the detour has them |
| `gap` | it is refused with `error`, and there is no detour |
| `wrong` | it has the rows of `wrong`, whether there is a detour or not |
| `broken` | anything else: the case needs a look |

## A new pqflow

Put its image into `pqflow-version`, run `./testbed gaps`, and change `expect` in `requirements.toml` where a result
is different. Images are named after commits of pqflow's `main`; a commit that changed only documents has none.
