"""How pqflow does with much of everything: clicks, models and files. Only wrong rows are a failure, as times depend on the machine."""

import argparse
import json
import subprocess
import sys
import tempfile
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
FIRST_DAY = date(2026, 1, 1)
Rows = list[tuple]


@dataclass(frozen=True)
class Run:
    part: str
    what: str
    seconds: float
    megabytes: int  # the most memory that it had at one time
    built: int
    wrong: int | None  # rows that only one side has; None: it failed
    error: str = ""


class Clicks:
    """A file of clicks for each day, in which one of 50 comes twice. The report counts them, and who they were from."""

    name = "clicks"
    settings = 'clicks = "data"'
    models = {
        "stg_clicks": """
-- pqflow: materialized=incremental
-- pqflow: updated_at=received_at
-- pqflow: partition_by=day
-- pqflow: lookback="1 day"
WITH copies AS (SELECT *, row_number() OVER (PARTITION BY event_id ORDER BY received_at) AS copy FROM clicks)
SELECT event_id, visitor_id, received_at, path, cents, CAST(received_at AS DATE) AS day FROM copies WHERE copy = 1
""",
        "visits": """
SELECT day, visitor_id, count(*) AS clicks, sum(cents) AS cents, min(received_at) AS began FROM stg_clicks GROUP BY day, visitor_id
""",
        "report": """
SELECT day, count(*) AS visitors, CAST(sum(clicks) AS BIGINT) AS clicks, CAST(sum(cents) AS BIGINT) AS cents FROM visits GROUP BY day
""",
    }

    def __init__(self, clicks: int = 50_000_000, days: int = 50) -> None:
        self.a_day, self.days = clicks // days, days

    def fill(self, folder: Path) -> None:
        for day in range(self.days):
            self.write(folder, day)

    def change(self, folder: Path) -> None:
        self.write(folder, self.days)

    def write(self, folder: Path, day: int) -> None:
        """The copy has the same time as its first, so it doesn't matter which one counts."""
        start = FIRST_DAY + timedelta(days=day)
        first = day * self.a_day
        duckdb.execute(f"""
            COPY (
              SELECT
                n AS event_id, hash(n) % 200000 AS visitor_id, '/p/' || hash(n + 1) % 400 AS path,
                TIMESTAMP '{start}' + to_seconds(CAST((n - {first}) * 86400 // {self.a_day} AS BIGINT)) AS received_at,
                CAST(hash(n + 2) % 10000 AS BIGINT) AS cents
              FROM (
                FROM range({first}, {first + self.a_day}) t(n) UNION ALL
                SELECT n FROM range({first}, {first + self.a_day}, 50) t(n)
              )
            ) TO '{folder}/{start}.parquet'
        """)

    def right(self, folder: Path) -> Rows:
        query = f"""
            SELECT CAST(received_at AS DATE), count(DISTINCT visitor_id), count(*), CAST(sum(cents) AS BIGINT)
            FROM (SELECT DISTINCT * FROM '{folder}/*.parquet') GROUP BY 1
        """
        return duckdb.execute(query).fetchall()


class Models:
    """Layers of models. Each adds two of the layer below, so a file that changes reaches one more in each layer."""

    def __init__(self, wide: int = 100, deep: int = 10, name: str = "models") -> None:
        self.wide, self.deep, self.name = wide, deep, name
        self.settings = "\n".join(f'file_{n} = "data/{n}.csv"' for n in range(wide))
        self.models = {f"m_0_{n}": f"SELECT id, value FROM file_{n}" for n in range(wide)}
        for layer in range(1, deep):
            for n in range(wide):
                left, right = f"m_{layer - 1}_{n}", f"m_{layer - 1}_{(n + 1) % wide}"
                query = f"SELECT a.id, a.value + b.value AS value FROM {left} a JOIN {right} b ON b.id = a.id"
                self.models[f"m_{layer}_{n}"] = query
        self.values = [[n * 10 + row for row in range(10)] for n in range(wide)]

    def fill(self, folder: Path) -> None:
        for n in range(self.wide):
            self.write(folder, n)

    def change(self, folder: Path) -> None:
        self.values[0] = [value + 1_000 for value in self.values[0]]
        self.write(folder, 0)

    def write(self, folder: Path, n: int) -> None:
        lines = "".join(f"{row},{value}\n" for row, value in enumerate(self.values[n]))
        (folder / f"{n}.csv").write_text(f"id,value\n{lines}")

    def right(self, folder: Path) -> Rows:
        layer = self.values
        for _ in range(1, self.deep):
            layer = [[a + b for a, b in zip(layer[n], layer[(n + 1) % self.wide])] for n in range(self.wide)]
        return [(n, row, value) for n, values in enumerate(layer) for row, value in enumerate(values)]

    def found(self, out: Path) -> Rows:
        pattern = rf"m_{self.deep - 1}_(\d+)\.parquet"
        query = f"SELECT CAST(regexp_extract(filename, '{pattern}', 1) AS BIGINT), id, value"
        return duckdb.execute(f"{query} FROM read_parquet('{out}/m_{self.deep - 1}_*.parquet', filename = true)").fetchall()


class Files:
    """Small files in one folder, as a program writes them that sends each receipt on its own."""

    name = "files"
    settings = 'sales = { path = "data", format = "csv" }'
    models = {"report": "SELECT shop, count(*) AS sales, sum(cents) AS cents FROM sales GROUP BY shop"}

    def __init__(self, files: int = 100_000, more: int = 200) -> None:
        self.files, self.more = files, more
        self.count, self.cents = Counter(), Counter()

    def fill(self, folder: Path) -> None:
        self.write(folder, range(self.files))

    def change(self, folder: Path) -> None:
        self.write(folder, range(self.files, self.files + self.more))

    def write(self, folder: Path, numbers: range) -> None:
        for n in numbers:
            sales = [(f"shop {(n + row) % 7}", n * 31 % 9_973 + row) for row in range(5)]
            (folder / f"{n:06}.csv").write_text("shop,cents\n" + "".join(f"{shop},{cents}\n" for shop, cents in sales))
            for shop, cents in sales:
                self.count[shop] += 1
                self.cents[shop] += cents

    def right(self, folder: Path) -> Rows:
        return [(shop, self.count[shop], self.cents[shop]) for shop in self.count]


Part = Clicks | Models | Files


def found(part: Part, out: Path) -> Rows:
    return part.found(out) if isinstance(part, Models) else duckdb.execute(f"FROM '{out}/report.parquet'").fetchall()


# A program starts with the most memory of the one that started it, and this one has DuckDB in it. So a small one stands between.
WATCH = """
import json, os, subprocess, sys, time
started = time.monotonic()
process = subprocess.Popen(sys.argv[1:], stdout=sys.stderr)
_, status, usage = os.wait4(process.pid, 0)
print(json.dumps([time.monotonic() - started, usage.ru_maxrss // 1024, os.waitstatus_to_exitcode(status)]))
"""


def watched(command: list[str]) -> tuple[float, int, str]:
    """How long it took, its most memory in MB, and its error."""
    done = subprocess.run([sys.executable, "-c", WATCH, *command], capture_output=True, text=True, check=True)
    seconds, megabytes, code = json.loads(done.stdout)
    return seconds, megabytes, (done.stderr.strip()[-300:] or f"exit code {code}") if code else ""


def measure(part: Part, project: Path) -> list[Run]:
    data = project / "data"
    (project / "models").mkdir(parents=True)
    data.mkdir()
    (project / "pqflow.toml").write_text(f'output_dir = "out"\n\n[sources]\n{part.settings}\n')
    for name, query in part.models.items():
        (project / "models" / f"{name}.sql").write_text(query.lstrip())
    runs = []
    for what, prepare in (("first", part.fill), ("nothing new", None), ("one day more", part.change)):
        if prepare:
            prepare(data)
        command = ["pqflow", "-p", str(project), "run", "--results", str(project / "results.json")]
        seconds, megabytes, error = watched(command)
        if error:
            runs.append(Run(part.name, what, seconds, megabytes, 0, None, error))
            break
        models = json.loads((project / "results.json").read_text(encoding="utf-8"))["models"]
        built = sum(model["status"] == "built" for model in models)
        right, there = Counter(part.right(data)), Counter(found(part, project / "out"))
        runs.append(Run(part.name, what, seconds, megabytes, built, ((right - there) + (there - right)).total()))
    return runs


def change(before: float, now: float) -> str:
    return f"{(now / before - 1) * 100:+.0f}%"


def render(image: str, runs: list[Run], pinned: list[Run] = ()) -> str:
    """With `pinned`, that version comes first in each pair of columns."""

    def rows(run: Run) -> str:
        return "failed" if run.wrong is None else f"✗ {run.wrong:,} wrong" if run.wrong else "✓"

    before = {(run.part, run.what): run for run in pinned}
    lines = [f"With `{image}`" + (", next to the pinned version" if pinned else "") + ".", ""]
    if pinned:
        lines += ["| Part | Run | Pinned | This | | Pinned | This | | Rows |", "|---|---|--:|--:|--:|--:|--:|--:|---|"]
    else:
        lines += ["| Part | Run | Time | Most memory | Models built | Rows |", "|---|---|--:|--:|--:|---|"]
    for run in runs:
        old = before.get((run.part, run.what))
        cells = [run.part, run.what]
        if old:
            cells += [f"{old.seconds:.1f} s", f"{run.seconds:.1f} s", change(old.seconds, run.seconds)]
            cells += [f"{old.megabytes:,} MB", f"{run.megabytes:,} MB", change(old.megabytes, run.megabytes)]
        elif pinned:
            cells += ["-", f"{run.seconds:.1f} s", "-", "-", f"{run.megabytes:,} MB", "-"]
        else:
            cells += [f"{run.seconds:.1f} s", f"{run.megabytes:,} MB", f"{run.built:,}"]
        lines.append(f"| {' | '.join([*cells, rows(run)])} |")
    return "\n".join(lines) + "\n"


HEAD = """# How pqflow does with much of everything

`./testbed large` wrote this. Don't edit it. Times are of one machine, so compare them only with others from the same table.

- **clicks**: 50 million in 50 files, one of 50 twice. Three models: once each, by visitor and day, by day.
- **models**: 1,000 in ten layers. Then one of 100 files changes, which 55 models depend on.
- **sources**: 400 models, and each reads a small file of its own.
- **files**: 100,000 small CSV files in one folder. Then 200 more.

"""


def main() -> int:
    parser = argparse.ArgumentParser(prog="./testbed large")
    parser.add_argument("--image", required=True)
    parser.add_argument("--save", type=Path, help="keep the numbers for --against")
    parser.add_argument("--against", type=Path, help="those of the pinned version")
    parser.add_argument("--write", action="store_true", help="write large.md")
    options = parser.parse_args()
    runs = []
    for part in (Clicks(), Models(), Models(wide=400, deep=1, name="sources"), Files()):
        with tempfile.TemporaryDirectory() as folder:
            for run in measure(part, Path(folder)):
                runs.append(run)
                mark = "✓" if run.wrong == 0 else "✗"
                print(f"{mark} {run.part}, {run.what}: {run.seconds:.1f} s, {run.megabytes:,} MB, {run.built:,} built", flush=True)
                if run.wrong != 0:
                    print(f"    {run.error or f'{run.wrong:,} wrong rows'}", flush=True)
    if options.save:
        options.save.write_text(json.dumps([asdict(run) for run in runs]), encoding="utf-8")
    pinned = [Run(**run) for run in json.loads(options.against.read_text(encoding="utf-8"))] if options.against else []
    if pinned:
        print("\n" + render(options.image, runs, pinned))
    good = all(run.wrong == 0 for run in runs)
    if options.write and good:
        (ROOT / "large.md").write_text(HEAD + render(options.image, runs), encoding="utf-8")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
