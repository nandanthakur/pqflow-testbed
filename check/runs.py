"""Run pqflow in the company's project, read what it wrote and published, and compare that with other rows."""

import json
import os
import re
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Collection
from pathlib import Path
from threading import Thread

import duckdb
import psycopg

from world import clickhouse, exports
from world.answers import Rows
from world.s3 import Bucket

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".work"
PROJECT = ROOT / ".project"  # a copy, as the company changes its project while the days go by
SERVER = "postgres://postgres@postgres:5432"
RUN = ["pqflow", "run", "--test", "--results", "../.work/results.json"]
# What the sources have forgotten, and nobody can build again. The customers got another name on day 11.
HISTORIES = ["booking_rates", "customer_history", "customer_versions", "product_sightings", "segment_sightings"]
# The models that are copied to the dashboards, and their tables.
DASHBOARDS = {
    "rep_net_revenue_per_day": "net_revenue_per_day",
    "rep_budget": "budget",
    "rep_customers": "customers",
    "stg_tickets": "tickets",
}
SHOWN = 5
# "✓ stg_shops    6 rows    2.1 KB    13ms  -> ./../.work/out/stg_shops.parquet"
BUILT = re.compile(r"✓ (\w+) .* -> ")


class Failed(Exception):
    """pqflow, or the program before it, ended with an error."""


def run(environment: dict[str, str], day: int, *command: str, project: Path = PROJECT) -> tuple[bool, str]:
    """Whether it ends well, and what it prints, which goes to .work/ too."""
    done = subprocess.run(
        command,
        cwd=project,
        env=os.environ | environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    with (WORK / f"day-{day}.log").open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(command)}\n{done.stdout}\n")
    return done.returncode == 0, done.stdout


def execute(environment: dict[str, str], day: int, *command: str, project: Path = PROJECT) -> None:
    started, name = time.monotonic(), " ".join(command)
    is_good, output = run(environment, day, *command, project=project)
    if not is_good:
        raise Failed(f"{name}:\n{output}")
    print(f"  ✓ {name}  {time.monotonic() - started:.1f}s")


class Started:
    """pqflow at work, while something else happens. `lines` has what it printed so far."""

    def __init__(self, environment: dict[str, str], command: list[str]) -> None:
        self.command = command
        self.lines: list[str] = []
        self.process = subprocess.Popen(
            command, cwd=PROJECT, env=os.environ | environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        self.reader = Thread(target=lambda: self.lines.extend(self.process.stdout), daemon=True)
        self.reader.start()

    def done(self) -> set[str]:
        return {found[1] for line in list(self.lines) if (found := BUILT.match(line))}

    def wait_until(self, is_time: Callable[[], bool]) -> bool:
        """Whether it came to that, before pqflow ended and within a minute."""
        latest = time.monotonic() + 60
        while self.process.poll() is None and time.monotonic() < latest:
            if is_time():
                return True
            time.sleep(0.001)
        return False

    def end(self, day: int, how: str) -> int:
        """Returns the exit code, below zero when it was killed."""
        code = self.process.wait()
        self.reader.join()
        with (WORK / f"day-{day}.log").open("a", encoding="utf-8") as log:
            log.write(f"$ {' '.join(self.command)}\n{''.join(self.lines)}({how})\n\n")
        return code


def killed(
    environment: dict[str, str], day: int, when: str, is_time: Callable[[Started], bool], command: list[str] = RUN
) -> tuple[bool, set[str]]:
    """Start a run and kill it at that time. Returns whether it came to that, and the models that were done."""
    started = Started(environment, command)
    was_time = started.wait_until(lambda: is_time(started))
    started.process.kill()
    was_killed = started.end(day, f"killed {when}") < 0 and was_time
    print(f"  {'✓' if was_killed else '✗'} killed {when}, with {len(started.done())} models done")
    return was_killed, started.done()


def results() -> dict:
    """What pqflow wrote about the last run."""
    return json.loads((WORK / "results.json").read_text(encoding="utf-8"))


def models_with(status: str) -> set[str]:
    """Those of the last run."""
    return {model["name"] for model in results()["models"] if model["status"] == status}


PLAN = re.compile(r"^(build|maybe|skip|view) +(\w+)", re.MULTILINE)


def planned(environment: dict[str, str], day: int) -> dict[str, str]:
    """H03: what pqflow says that the next run will do with each model."""
    is_good, output = run(environment, day, "pqflow", "run", "--test", "--dry-run")
    if not is_good:
        raise Failed(f"pqflow run --test --dry-run:\n{output}")
    return {model: what for what, model in PLAN.findall(output)}


def kept_to(plan: dict[str, str]) -> bool:
    """Whether the last run did that. `maybe` is right either way, as it depends on rows that nobody has seen yet."""
    did = {model["name"]: model["status"] for model in results()["models"]}
    right = {"build": {"built"}, "maybe": {"built", "skipped"}, "skip": {"skipped"}}
    other = {name for name in plan.keys() | did.keys() if did.get(name) not in right.get(plan.get(name), set())}
    counts = ", ".join(f"{count} {what}" for what, count in sorted(Counter(plan.values()).items()))
    print(f"  {'✗' if other else '✓'} the run did what --dry-run said: {counts}")
    for name in sorted(other):
        print(f"      {name}: {plan.get(name, 'not in the plan')}, and then {did.get(name, 'not in the run')}")
    return not other


def as_query(model: str, out: str = "out") -> tuple[str, list]:
    folder = WORK / out / model
    # A model that grows is a folder. With partitions it has one for each value, whose name has the last column.
    path = f"{folder}/**/*.parquet" if folder.is_dir() else f"{folder}.parquet"
    return "SELECT * FROM read_parquet(?, hive_partitioning = ?)", [path, folder.is_dir()]


def from_parquet(model: str) -> Rows:
    """What pqflow wrote, read by DuckDB."""
    return duckdb.connect().execute(*as_query(model)).fetchall()


def not_the_same(model: str, other: str = "again", but: Collection[str] = (), first: str = "out") -> int:
    """How many rows only one of the two outputs has, without the columns of `but`.

    The last run added to a history, so there only its old rows count."""
    connection, columns = duckdb.connect(), []
    for table, out in (("before", first), ("after", other)):
        query, values = as_query(model, out)
        connection.execute(f"CREATE TEMP TABLE {table} AS {query}", values)
        names = [row[0] for row in connection.execute(f"DESCRIBE {table}").fetchall()]
        columns.append([name for name in names if name not in but])
    if columns[0] != columns[1]:
        return connection.execute("SELECT (SELECT count(*) FROM before) + (SELECT count(*) FROM after)").fetchone()[0]
    left_out = {"valid_from", "valid_to"} if model in HISTORIES else set()
    kept = ", ".join(f'"{name}"' for name in columns[0] if name not in left_out)
    gone = f"(SELECT {kept} FROM before EXCEPT ALL SELECT {kept} FROM after)"
    added = f"(SELECT {kept} FROM after EXCEPT ALL SELECT {kept} FROM before)"
    query = gone if model in HISTORIES else f"({gone} UNION ALL {added})"
    return connection.execute(f"SELECT count(*) FROM {query}").fetchone()[0]


def all_old_or_all_new(model: str) -> bool:
    """Whether a kill left the rows from `before`, or those that the model has now. pqflow replaces them just before it
    says so, thus both are right."""
    return 0 in (not_the_same(model, "killed", first="before"), not_the_same(model, "killed"))


def from_postgres() -> Rows:
    """What pqflow published."""
    with psycopg.connect(f"{SERVER}/reports") as connection:
        return connection.execute("SELECT day, segment, orders, revenue FROM revenue_per_day").fetchall()


def from_clickhouse(table: str) -> Rows:
    path = WORK / f"dashboards-{table}.parquet"
    path.write_bytes(clickhouse.table(table))
    # It says that its times are in UTC, and the models don't.
    query = "SELECT * FROM read_parquet(?)"
    connection = duckdb.connect()
    connection.execute("SET TimeZone = 'UTC'")
    zoned = [name for name, kind, *_ in connection.execute(f"DESCRIBE {query}", [str(path)]).fetchall() if "ZONE" in kind]
    if zoned:
        query = f"SELECT * REPLACE ({', '.join(f'CAST({name} AS TIMESTAMP) AS {name}' for name in zoned)}) FROM read_parquet(?)"
    return connection.execute(query, [str(path)]).fetchall()


def published(bucket: Bucket) -> dict[str, Rows]:
    """What others see, by place."""
    places = {"reports": from_postgres()}
    places |= {f"dashboards: {table}": from_clickhouse(table) for table in DASHBOARDS.values()}
    paths = map(exports.path, exports.COUNTRIES)
    places |= {path: exports.from_csv(bucket.get(path)) for path in paths}
    return {place: sorted(rows, key=str) for place, rows in places.items()}


def nothing_was_torn(seen: list[dict[str, Rows]], now: dict[str, Rows]) -> bool:
    """Whether each place always had all rows of yesterday or all of today, never a mix."""
    before, *later = seen
    torn = sorted({place for places in later for place, rows in places.items() if rows not in (before[place], now[place])})
    print(f"  {'✗' if torn else '✓'} {len(before)} published tables and files were whole after each run that failed or was killed")
    for place in torn:
        print(f"      neither of yesterday nor of today: {place}")
    return not torn


def differences(right: Rows, found: Rows) -> list[str]:
    """Each row that is missing or too many, also when it is there but not as often as it should be."""
    wanted, there = Counter(right), Counter(found)
    lines = [("missing", row) for row in (wanted - there).elements()]
    lines += [("too many", row) for row in (there - wanted).elements()]
    lines.sort(key=lambda line: (str(line[1]), line[0]))
    return [f"{what}: {', '.join(map(str, row))}" for what, row in lines]


def is_right(where: str, right: Rows, found: Rows) -> bool:
    wrong = differences(right, found)
    print(f"  {'✗' if wrong else '✓'} {where}: {len(right):,} rows, {len(wrong)} different")
    for line in wrong[:SHOWN]:
        print(f"      {line}")
    return not wrong


def is_count(what: str, right: int, found: int) -> bool:
    print(f"  {'✓' if found == right else '✗'} {what}: {found:,}" + ("" if found == right else f", right is {right:,}"))
    return found == right
