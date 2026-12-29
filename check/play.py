"""Play the days: change the systems, run pqflow, and compare its reports with the right answers."""

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import psycopg

from world import company, store
from world.answers import Revenue, revenue_per_day
from world.crm import Crm

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".work"
SERVER = "postgres://postgres@postgres:5432"
SEED, LAST_DAY = 1, 1
SHOWN = 5


class Failed(Exception):
    """pqflow ended with an error."""


def pqflow(environment: dict[str, str], day: int, *command: str) -> None:
    """Run it. What it prints goes to .work/, and only an error is shown."""
    started = time.monotonic()
    done = subprocess.run(
        ["pqflow", "-p", str(ROOT / "project"), *command],
        env=os.environ | environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    name = " ".join(command)
    with (WORK / f"day-{day}.log").open("a", encoding="utf-8") as log:
        log.write(f"$ pqflow {name}\n{done.stdout}\n")
    if done.returncode != 0:
        raise Failed(f"pqflow {name}:\n{done.stdout}")
    print(f"  ✓ pqflow {name}  {time.monotonic() - started:.1f}s")


def from_parquet() -> Revenue:
    """What pqflow wrote, read by DuckDB."""
    path = str(WORK / "out" / "rep_revenue_per_day.parquet")
    rows = duckdb.connect().execute("SELECT day, segment, orders, revenue FROM read_parquet(?)", [path])
    return as_report(rows.fetchall())


def from_postgres() -> Revenue:
    """What pqflow published."""
    with psycopg.connect(f"{SERVER}/reports") as connection:
        rows = connection.execute("SELECT day, segment, orders, revenue FROM revenue_per_day")
        return as_report(rows.fetchall())


def as_report(rows: list[tuple]) -> Revenue:
    report = {(day, segment): (orders, revenue) for day, segment, orders, revenue in rows}
    if len(report) != len(rows):
        raise Failed(f"the report has {len(rows) - len(report)} rows whose day and segment it has already")
    return report


def differences(right: Revenue, found: Revenue) -> list[str]:
    keys = sorted(key for key in right.keys() | found.keys() if right.get(key) != found.get(key))
    return [f"{day} {segment}: {text(found.get((day, segment)))}, right is {text(right.get((day, segment)))}"
            for day, segment in keys]


def text(value: tuple | None) -> str:
    return "no row" if value is None else f"{value[0]} orders, {value[1]} euros"


def is_right(where: str, right: Revenue, found: Revenue) -> bool:
    wrong = differences(right, found)
    print(f"  {'✗' if wrong else '✓'} {where}: {len(right)} rows, {len(wrong)} different")
    for line in wrong[:SHOWN]:
        print(f"      {line}")
    return not wrong


def play(crm: Crm) -> bool:
    environment = {
        "STORE_URL": f"{SERVER}/store?sslmode=disable",
        "REPORTS_URL": f"{SERVER}/reports?sslmode=disable",
        "CRM_URL": crm.url,
        "CRM_CLIENT_ID": crm.client_id,
        "CRM_CLIENT_SECRET": crm.client_secret,
    }
    with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as server:
        server.execute("CREATE DATABASE store")
        server.execute("CREATE DATABASE reports")
    good = True
    # Nothing is prepared: the loader's temporary table has other columns each time.
    with psycopg.connect(f"{SERVER}/store", autocommit=True, prepare_threshold=None) as connection:
        store.create(connection)
        before = None
        for day, now in enumerate(company.days(SEED, LAST_DAY)):
            changed = store.load(connection, before, now)
            crm.contacts, crm.sent = now.contacts, 0
            print(f"Day {day}: " + ", ".join(f"{count} {table}" for table, count in changed.items()))
            right = revenue_per_day(now)
            pqflow(environment, day, "run", "--test")
            print(f"    the CRM sent {crm.sent} of {len(now.contacts)} contacts")
            pqflow(environment, day, "test")
            good &= is_right("the report", right, from_parquet())
            good &= is_right("published", right, from_postgres())
            # A scheduler that runs twice must not count anything twice.
            pqflow(environment, day, "run")
            good &= is_right("published, after a second run", right, from_postgres())
            before = now
    return good


def main() -> int:
    parser = argparse.ArgumentParser(prog="./testbed run")
    parser.add_argument("--pinned", action="store_true", help="fail when a report is wrong")
    options = parser.parse_args()
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    started = time.monotonic()
    try:
        with Crm(port=8080) as crm:
            good = play(crm)
    except Failed as error:
        print(f"  ✗ {error}")
        good = False
    print(f"{'All reports are right' if good else 'Not right'}, after {time.monotonic() - started:.0f}s")
    return 1 if options.pinned and not good else 0


if __name__ == "__main__":
    sys.exit(main())
