"""One case: a tiny pqflow project in a TOML file, run the obvious way and, if there is one, by a detour."""

import os
import sqlite3
import subprocess
import tempfile
import time
import tomllib
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

from check.web import serving

TIMEOUT_SECONDS = 60


@dataclass(frozen=True)
class Outcome:
    result: str  # native, workaround, gap, wrong, or broken: neither right nor what the case expects
    detail: str
    has_detour: bool = False


def load(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def content(spec: str | dict, now: datetime) -> bytes:
    """A file's bytes. A table repeats a line, or writes another encoding than UTF-8."""
    if isinstance(spec, str):
        spec = {"text": spec}
    lines = "".join(spec["line"].replace("{n}", str(n)) + "\n" for n in range(1, spec.get("times", 0) + 1))
    text = spec.get("text", "") + lines + spec.get("tail", "")
    soon = (now + timedelta(seconds=2)).strftime("%Y-%m-%dT%H:%M:%S.%f")
    return text.replace("{in 2 seconds}", soon).encode(spec.get("encoding", "utf-8"))


def write_files(project: Path, files: dict) -> None:
    now = datetime.now(timezone.utc)
    for name, spec in files.items():
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(spec, dict) and "sql" in spec:
            with closing(sqlite3.connect(path)) as database:
                database.executescript(spec["sql"])
            continue
        path.write_bytes(content(spec, now))
        if isinstance(spec, dict) and "hours_old" in spec:
            changed = (now - timedelta(hours=spec["hours_old"])).timestamp()
            os.utime(path, (changed, changed))


def run_pqflow(project: Path, args: list[str]) -> tuple[bool, str]:
    args = [arg.replace("{project}", str(project)) for arg in args]
    done = subprocess.run(
        ["pqflow", "-p", str(project), *args], capture_output=True, text=True, timeout=TIMEOUT_SECONDS
    )
    return done.returncode == 0, done.stdout + done.stderr


def read_report(project: Path) -> list[list[str]]:
    """The rows of the model `report`, as text and sorted. DuckDB reads them, so pqflow doesn't check itself."""
    output = project / "out" / "report"
    files = output / "**" / "*.parquet" if output.is_dir() else output.with_suffix(".parquet")
    rows = duckdb.connect().execute(
        "SELECT CAST(COLUMNS(*) AS VARCHAR) FROM read_parquet(?, hive_partitioning = true)", [str(files)]
    )
    return sorted([["NULL" if value is None else value for value in row] for row in rows.fetchall()])


def read_published(project: Path, query: str, database: str | None) -> list[list[str]]:
    """What a query finds in a SQLite database that pqflow published to or, without one, in files below exports/."""
    if database:
        connection = sqlite3.connect(project / database)
        rows = connection.execute(query).fetchall()
        connection.close()
    else:
        rows = duckdb.connect().execute(query.replace("exports/", f"{project}/exports/")).fetchall()
    return sorted([["NULL" if value is None else str(value) for value in row] for row in rows])


def attempt(way: dict, project: Path) -> Outcome:
    """Run one way of doing it. If it has a web server, `{web}` in its settings is the address."""
    if "web" not in way:
        return play(way, project)
    with serving(way["web"]) as address:
        return play(way | {"config": way["config"].replace("{web}", address)}, project)


def play(way: dict, project: Path) -> Outcome:
    """Run it day by day, and compare its last output."""
    write_files(project, {"pqflow.toml": way["config"], "models/report.sql": way["model"]})
    commands = [(day, args) for day in way.get("day", [{}]) for args in day.get("commands", [["run"]])]
    prepared = None
    for number, (day, args) in enumerate(commands, start=1):
        if day is not prepared:
            time.sleep(day.get("wait", 0))
            write_files(project, day.get("files", {}))
            prepared = day
        succeeded, output = run_pqflow(project, args)
        if not succeeded and not day.get("may_fail"):
            return failed(way, output, last=number == len(commands))
    if way.get("must_fail"):
        return Outcome("wrong", "no error")
    if "query" in way:
        return compare(way, read_published(project, way["query"], way.get("database")))
    return compare(way, read_report(project))


def failed(way: dict, output: str, last: bool) -> Outcome:
    wanted = way.get("must_fail")
    if last and (wanted is True or wanted and wanted in output):
        return Outcome("native", "an error, as it should be")
    if "error" in way and way["error"] in output:
        return Outcome("gap", way["error"])
    return Outcome("broken", output.strip()[-600:])


def compare(way: dict, rows: list[list[str]]) -> Outcome:
    if rows == sorted(way["right"]):
        return Outcome("native", "the right rows")
    if "wrong" in way and rows == sorted(way["wrong"]):
        return Outcome("wrong", f"{rows} instead of {sorted(way['right'])}")
    return Outcome("broken", f"got {rows}, right is {sorted(way['right'])}")


def measure(case: dict) -> Outcome:
    """The obvious way decides. A detour turns a gap into a workaround, but a wrong number stays wrong."""
    with tempfile.TemporaryDirectory() as folder:
        obvious = attempt(case["obvious"], Path(folder))
    if "detour" not in case or obvious.result in ("native", "broken"):
        return obvious
    with tempfile.TemporaryDirectory() as folder:
        detour = attempt(case["detour"], Path(folder))
    if detour.result != "native":
        return Outcome("broken", f"the detour doesn't work: {detour.detail}")
    result = "workaround" if obvious.result == "gap" else obvious.result
    return Outcome(result, obvious.detail, has_detour=True)
