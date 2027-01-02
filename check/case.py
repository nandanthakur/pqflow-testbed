"""One case: a tiny pqflow project in a TOML file, run the obvious way and, if there is one, by a detour."""

import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import time
import tomllib
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

from check.web import serving

TIMEOUT_SECONDS = 60
RESULTS = "results.json"
SMALL_DISK = "/small"  # of 1 MB, which `./testbed` gives to the container


@dataclass(frozen=True)
class Outcome:
    # native, workaround, costly, gap, wrong, or broken: neither right nor what the case expects
    result: str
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
        if isinstance(spec, dict) and "parquet" in spec:
            duckdb.connect().execute(f"COPY ({spec['parquet']}) TO '{path}' (FORMAT parquet)")
            continue
        path.write_bytes(content(spec, now))
        if isinstance(spec, dict) and "hours_old" in spec:
            changed = (now - timedelta(hours=spec["hours_old"])).timestamp()
            os.utime(path, (changed, changed))


def prepare(project: Path, day: dict) -> None:
    """What happened before a day's commands: files are copied, moved, removed and written, in this order."""
    for old, new in day.get("copy", {}).items():
        # With their times, by which pqflow sees that nothing changed.
        shutil.copytree(project / old, project / new)
    for old, new in day.get("move", {}).items():
        (project / new).parent.mkdir(parents=True, exist_ok=True)
        (project / old).rename(project / new)
    for name in day.get("remove", []):
        path = project / name
        shutil.rmtree(path) if path.is_dir() else path.unlink()
    write_files(project, day.get("files", {}))


def run_pqflow(project: Path, args: list[str], within: float | None = None, env: dict | None = None) -> tuple[bool, str]:
    """Run a command, by an older release if it begins with one, such as `pqflow-v0.4.1`. After `within` seconds it has failed."""
    args = [arg.replace("{project}", str(project)) for arg in args]
    program = args.pop(0) if args[0].startswith("pqflow-") else "pqflow"
    try:
        done = subprocess.run(
            [program, "-p", str(project), *args],
            capture_output=True,
            text=True,
            timeout=within or TIMEOUT_SECONDS,
            env=os.environ | (env or {}),
        )
    except subprocess.TimeoutExpired:
        if within is None:
            raise
        return False, f"still running after {within} seconds"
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


def folder_for(way: dict) -> tempfile.TemporaryDirectory:
    return tempfile.TemporaryDirectory(dir=SMALL_DISK if way.get("small_disk") else None)


def attempt(way: dict, project: Path) -> Outcome:
    """Run one way of doing it. If it has a web server, `{web}` in its settings is the address, and `{host}` that without `http://`."""
    if "web" not in way:
        return weigh(way, play(way, project), built(project), [])
    requests: list[str] = []
    with serving(way["web"], requests) as address:
        config = way["config"].replace("{web}", address).replace("{host}", address.removeprefix("http://"))
        outcome = play(way | {"config": config}, project)
    return weigh(way, outcome, built(project), requests)


def built(project: Path) -> list[str]:
    """The models that the last command built, if the case wants to know."""
    results = project / RESULTS
    if not results.exists():
        return []
    return [model["name"] for model in json.loads(results.read_text(encoding="utf-8"))["models"] if model["status"] == "built"]


def weigh(way: dict, outcome: Outcome, models: list[str], requests: list[str]) -> Outcome:
    """The right rows are costly when it took more builds or requests than the case needs."""
    if outcome.result != "native":
        return outcome
    needed, done = Counter(), Counter()
    if "built" in way:
        needed.update(f"built {name}" for name in way["built"])
        done.update(f"built {name}" for name in models)
    for part, times in way.get("requests", {}).items():
        needed[f"asked for {part}"] = times
        done[f"asked for {part}"] = sum(part in request for request in requests)
    if missing := needed - done:
        return Outcome("broken", f"the rows are right, but it should also have {listed(missing)}")
    if extra := done - needed:
        return Outcome("costly", f"needlessly {listed(extra)}")
    return outcome


def listed(work: Counter) -> str:
    return ", ".join(what if times == 1 else f"{what} {times} times" for what, times in sorted(work.items()))


def play(way: dict, project: Path) -> Outcome:
    """Run it day by day, and compare its last output."""
    write_files(project, {"pqflow.toml": way["config"], "models/report.sql": way["model"]})
    commands = [(day, args) for day in way.get("day", [{}]) for args in day.get("commands", [["run"]])]
    prepared = None
    for number, (day, args) in enumerate(commands, start=1):
        if day is not prepared:
            time.sleep(day.get("wait", 0))
            prepare(project, day)
            prepared = day
        last = number == len(commands)
        if last and "built" in way:
            args = [*args, "--results", str(project / RESULTS)]
        succeeded, output = run_pqflow(project, args, day.get("within"), day.get("env"))
        if not succeeded and not day.get("may_fail"):
            return failed(way, output, last)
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
    with folder_for(case["obvious"]) as folder:
        obvious = attempt(case["obvious"], Path(folder))
    if "detour" not in case or obvious.result in ("native", "broken"):
        return obvious
    with folder_for(case["detour"]) as folder:
        detour = attempt(case["detour"], Path(folder))
    if detour.result != "native":
        return Outcome("broken", f"the detour doesn't work: {detour.detail}")
    result = "workaround" if obvious.result == "gap" else obvious.result
    return Outcome(result, obvious.detail, has_detour=True)
