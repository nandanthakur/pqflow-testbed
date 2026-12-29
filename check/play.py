"""Play the days: change the systems, run pqflow, and compare its models with the right answers."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import psycopg

from world import (
    clickhouse, company, customers, earned, erasure, exports, goods, identity, members, money, planning,
    service, shelves, store, support, visits,
)
from world.answers import Rows, as_rows, revenue_per_day
from world.bank import Bank
from world.billing import Billing, BillingApi
from world.crm import Crm
from world.dimensions import ALWAYS, Dimensions
from world.databases import Databases, connected, urls
from world.erasure import Erased
from world.files import OF_TILLS, Files
from world.office import Rate, Rates
from world.payments import Payments
from world.s3 import REGION, Bucket
from world.support import SupportApi
from world.traffic import Traffic

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".work"
PROJECT = ROOT / ".project"  # a copy, as the company changes its project while the days go by
CHANGES = ROOT / "check" / "changes"  # the files that it writes anew, in a folder for each such day
SERVER = "postgres://postgres@postgres:5432"
S3_HOST = "s3:9000"
SEED, LAST_DAY = 1, 9
SHOWN = 5
# The models that are copied to the dashboards, and their tables.
DASHBOARDS = {
    "rep_net_revenue_per_day": "net_revenue_per_day",
    "rep_budget": "budget",
    "rep_customers": "customers",
    "stg_tickets": "tickets",
}
# Of all pairs of records of the same person, and of all pairs that the model found.
MOST_MISSED, MOST_WRONG = 0.10, 0.03
CREATE_VIEWS = ["python", "create_views.py"]
FETCH = ["python", "fetch_messages.py", "../.work/prepared/messages"]
RUN = ["pqflow", "run", "--test", "--results", "../.work/results.json"]
PREPARE = ["python", "prepare.py", "../.work/incoming", "../.work/prepared"]
# pqflow can see whether files have changed, but not a database, SQLite included, or a web server.
READS_FILES = {
    *OF_TILLS,
    "stg_shipments",
    "stg_shipment_events",
    "stg_freight_charges",
    "stg_budget",
    "stg_ad_costs",
    "stg_clicks",
    "stg_ticket_messages",
    "stg_plans",
    "dim_date",
    "fct_sessions",
}


class Failed(Exception):
    """pqflow, or the program before it, ended with an error."""


def run(environment: dict[str, str], day: int, *command: str) -> tuple[bool, str]:
    """Whether it ends well, and what it prints, which goes to .work/ too."""
    done = subprocess.run(
        command,
        cwd=PROJECT,
        env=os.environ | environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    with (WORK / f"day-{day}.log").open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(command)}\n{done.stdout}\n")
    return done.returncode == 0, done.stdout


def execute(environment: dict[str, str], day: int, *command: str) -> None:
    started, name = time.monotonic(), " ".join(command)
    is_good, output = run(environment, day, *command)
    if not is_good:
        raise Failed(f"{name}:\n{output}")
    print(f"  ✓ {name}  {time.monotonic() - started:.1f}s")


def change_the_project(environment: dict[str, str], day: int, published: Rows) -> tuple[bool, set[str]]:
    """The run fails, names the column, and leaves the report of yesterday. Then somebody changes the models.

    Returns whether that is so, and the models that were built all the same."""
    is_good, output = run(environment, day, *RUN)
    names_it = not is_good and store.OLD_NAME in output and store.NEW_NAME in output
    print(f"  {'✓' if names_it else '✗'} pqflow stops at the renamed column, and names the old one and the new one")
    unharmed = is_right("published, after the run that failed", published, from_postgres())
    changed = CHANGES / f"day-{day}"
    shutil.copytree(changed, PROJECT, dirs_exist_ok=True)
    print(f"    changed: {', '.join(sorted(path.stem for path in changed.rglob('*.sql')))}")
    return names_it and unharmed, models_with("built")


def from_parquet(model: str) -> Rows:
    """What pqflow wrote, read by DuckDB."""
    folder = WORK / "out" / model
    # A model that grows is a folder. With partitions it has one for each value, whose name has the last column.
    path = f"{folder}/**/*.parquet" if folder.is_dir() else f"{folder}.parquet"
    query = "SELECT * FROM read_parquet(?, hive_partitioning = ?)"
    return duckdb.connect().execute(query, [path, folder.is_dir()]).fetchall()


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


def destinations_are_right(right: dict[str, Rows], bucket: Bucket, crm: Crm, segments: exports.Segments, changed: int) -> bool:
    """What pqflow published, read where it is, and that the CRM got only what changed."""
    good = True
    for model, table in DASHBOARDS.items():
        good &= is_right(f"dashboards: {table}", right[model], from_clickhouse(table))
    for country in exports.COUNTRIES:
        path = exports.path(country)
        found = exports.from_csv(bucket.get(path))
        good &= is_right(path, exports.as_text(right[f"export_orders_{country.lower()}"]), found)
    there = [(contact, segment) for contact, (segment, _) in crm.segments.items()]
    good &= is_right("CRM: segments", list(segments.now.items()), there)
    print(f"  {'✓' if crm.received == changed else '✗'} CRM: {crm.received:,} segments received, {changed:,} have changed")
    return good and crm.received == changed


def with_days(rows: Rows, starts: list[datetime]) -> Rows:
    """The history of the products has the times of runs. Instead of each, the number of the day whose run it was."""

    def day(value: object) -> object:
        return bisect_right(starts, value) - 1 if isinstance(value, datetime) and value != ALWAYS else value

    return [tuple(map(day, row)) for row in rows]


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


def new_contacts(before: company.State | None, now: company.State, deleted: Iterable[datetime] = ()) -> int:
    """How many the CRM has to send: on the first day all, and then those since the newest change that pqflow knows."""
    if before is None:
        return len(now.contacts)
    newest = max(contact.updated_at for contact in before.contacts.values())
    changes = [*(contact.updated_at for contact in now.contacts.values()), *deleted]
    return sum(changed_at >= newest for changed_at in changes)


def nothing_is_left(erased: Erased) -> bool:
    """Whether no address and no phone of the people who were erased is in any file that pqflow wrote, or in the dashboards."""
    connection, found = duckdb.connect(), []
    tables = [(str(path.relative_to(WORK)), path) for path in sorted((WORK / "out").rglob("*.parquet"))]
    for table in DASHBOARDS.values():
        path = WORK / f"dashboards-{table}.parquet"
        path.write_bytes(clickhouse.table(table))
        tables.append((f"dashboards: {table}", path))
    for name, path in tables:
        columns = connection.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchall()
        for column in [column for column, kind, *_ in columns if kind == "VARCHAR"]:
            texts = connection.execute(f'SELECT DISTINCT "{column}" FROM read_parquet(?)', [str(path)]).fetchall()
            if any(text and erasure.has_word(text, erased.words) for (text,) in texts):
                found.append(f"{name}: {column}")
    people = f"{len(erased.words)} addresses and phones of {erasure.PEOPLE} people"
    print(f"  {'✗' if found else '✓'} erased: {people}, looked for in {len(tables)} files and tables")
    for place in found:
        print(f"      still in {place}")
    return not found


def finds_the_persons(true: dict[int, int]) -> bool:
    """How well the rules do, also when the model follows them. The generator knows who everybody is."""
    score = identity.score(true, {record: person for record, _, person in from_parquet("customer_identity")})
    good = score.missed <= MOST_MISSED * score.true and score.wrong <= MOST_WRONG * (score.true - score.missed + score.wrong)
    pairs = f"{score.true:,} pairs of the same person, {score.missed:,} missed, {score.wrong:,} wrong"
    print(f"  {'✓' if good else '✗'} customer_identity: {pairs}")
    return good


def models_with(status: str) -> set[str]:
    """Those of the last run."""
    models = json.loads((WORK / "results.json").read_text(encoding="utf-8"))["models"]
    return {model["name"] for model in models if model["status"] == status}


def has_skipped(expected: set[str]) -> bool:
    """Whether the last run left out exactly the models whose files are the same as before."""
    skipped = models_with("skipped")
    print(f"  {'✓' if skipped == expected else '✗'} skipped: {', '.join(sorted(skipped)) or 'nothing'}")
    if skipped != expected:
        print(f"      right is: {', '.join(sorted(expected)) or 'nothing'}")
    return skipped == expected


def play(
    last: int,
    crm: Crm,
    bank: Bank,
    billing: BillingApi,
    desk: SupportApi,
    bucket: Bucket,
    traffic: Traffic,
    databases: Databases,
) -> bool:
    environment = {
        "STORE_URL": f"{SERVER}/store?sslmode=disable",
        "REPORTS_URL": f"{SERVER}/reports?sslmode=disable",
        "CRM_URL": crm.url,
        "CRM_CLIENT_ID": crm.client_id,
        "CRM_CLIENT_SECRET": crm.client_secret,
        "CRM_WRITE_TOKEN": crm.write_token,
        "DASHBOARDS_URL": clickhouse.URL,
        "RATES_URL": bank.url,
        "BILLING_URL": billing.url,
        "BILLING_TOKEN": billing.token,
        "SUPPORT_URL": desk.url,
        "SUPPORT_TOKEN": desk.token,
        "AWS_ACCESS_KEY_ID": bucket.key,
        "AWS_SECRET_ACCESS_KEY": bucket.secret,
        "AWS_REGION": REGION,
        "AWS_ENDPOINT": traffic.url,
        "AWS_ALLOW_HTTP": "true",
    } | urls(os.environ["MSSQL_PASSWORD"])
    with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as server:
        server.execute("CREATE DATABASE store")
        server.execute("CREATE DATABASE reports")
    bucket.create()
    clickhouse.create()
    dimensions, segments, starts = Dimensions(), exports.Segments(), []
    states, payments, rates, erased = company.days(SEED, last), Payments(SEED), databases.rates, None
    files = Files(WORK / "incoming", bucket.put, SEED, rates, list(states[-1].orders.values()))
    good = True
    # Nothing is prepared: the loader's temporary table has other columns each time.
    with psycopg.connect(f"{SERVER}/store", autocommit=True, prepare_threshold=None) as connection:
        store.create(connection)
        before, report = None, []
        for day, now in enumerate(states):
            today = rates.today = company.dates(day)[-1]
            paid = payments.work(company.dates(day), before, now)
            billing.billing.work(company.dates(day), now)
            desk.tickets, desk.requests = support.tickets(SEED, day), 0
            if today == erasure.ERASED_ON:
                erased = erasure.choose(SEED, now, billing.billing, desk.tickets)
                crm.delete(erased.contacts, erased.at.replace(tzinfo=timezone.utc))
                segments.forget(erased.contacts)
            if erased:
                now = erasure.from_store_and_crm(now, erased)
                erasure.from_billing(billing.billing, erased)
                desk.tickets = erasure.from_support(desk.tickets, erased)
            if today == store.RENAMED_ON:
                store.rename(connection)
            changed = store.load(connection, before, now, paid)
            changed |= databases.work(day, company.dates(day), before, now, paid, billing.billing)
            crm.contacts, crm.sent, crm.received, crm.is_busy = now.contacts, 0, 0, True
            # The carrier has what was paid by the evening before.
            new = files.arrive(company.dates(day), before or now)
            # Every day somebody writes to support.
            new.add("stg_ticket_messages")
            if "stg_clicks" in new:
                new.add("fct_sessions")
            bank.file = files.rates
            print(f"Day {day}: " + ", ".join(f"{count} {table}" for table, count in changed.items()))
            persons = identity.persons(records := identity.records(now, billing.billing, desk.tickets))
            yesterday, report = report, as_rows(revenue_per_day(now, persons))
            dimensions.see(day, now, databases.products)
            starts.append(datetime.now(timezone.utc).replace(tzinfo=None))
            if before is None:
                execute(environment, day, *CREATE_VIEWS)
            execute(environment, day, *PREPARE)
            execute(environment, day, *FETCH)
            print(f"    support was asked {desk.requests} times for {len(desk.tickets)} tickets")
            known = before
            if (CHANGES / f"day-{day}").exists():
                is_good, built = change_the_project(environment, day, yesterday)
                good &= is_good
                new -= built
                known = now if "stg_crm_contacts" in built else before
                crm.sent = 0
            billing.requests = 0
            execute(environment, day, *RUN)
            print(f"    billing was asked {billing.requests} times")
            good &= is_count("contacts that the CRM sent", new_contacts(known, now, crm.deleted.values()), crm.sent)
            good &= has_skipped(set() if day == 0 else READS_FILES - new)
            execute(environment, day, "pqflow", "test")
            right = files.right | databases.right() | billing.billing.right() | support.right(desk.tickets)
            ours = [Rate(on, currency, rates.per_euro(on, currency)) for on, currency, _ in right["stg_exchange_rates"]]
            right |= payments.right() | identity.right(records) | dimensions.right(now, persons, databases.products, ours)
            events = files.right["stg_shipment_events"]
            ledger = databases.finance
            right |= money.right(today, now, dimensions, payments, events, billing.billing, ledger)
            freight = files.right["stg_freight_charges"]
            right |= goods.right(now, databases.warehouse, ledger, payments, freight, databases.products)
            right |= earned.right(today, billing.billing, rates)
            right |= visits.right(now, payments, right["stg_clicks"], right["stg_ad_costs"])
            right |= members.right(today, billing.billing, rates)
            right |= service.right(today, now, desk.tickets, persons)
            right |= customers.right(today, persons, right) | planning.right(today, right) | shelves.right(right)
            right |= exports.right(right)
            changed = segments.see(day, now, persons, right["rep_customers"])
            right["crm_segments"] = segments.changes
            for model, rows in right.items():
                found = from_parquet(model)
                good &= is_right(model, rows, with_days(found, starts) if model in ("dim_product", "crm_segments") else found)
            good &= finds_the_persons(identity.truth(SEED, now, billing.billing, desk.tickets))
            good &= is_right("rep_revenue_per_day", report, from_parquet("rep_revenue_per_day"))
            good &= is_right("published", report, from_postgres())
            good &= destinations_are_right(right, bucket, crm, segments, changed)
            if erased:
                good &= nothing_is_left(erased)
            crm.received = 0
            traffic.read.clear()
            # A scheduler that runs twice must not count anything twice, or build again what hasn't changed.
            execute(environment, day, *PREPARE)
            execute(environment, day, *FETCH)
            execute(environment, day, "pqflow", "run", "--results", "../.work/results.json")
            good &= has_skipped(READS_FILES)
            # A21, issue 331: nothing is new, and pqflow gets every file of the clicks all the same.
            good &= is_count("files of clicks read again", files.clicks, traffic.files("halden/clicks"))
            good &= is_right("published, after a second run", report, from_postgres())
            good &= destinations_are_right(right, bucket, crm, segments, 0)
            before = now
    return good


def main() -> int:
    parser = argparse.ArgumentParser(prog="./testbed run")
    parser.add_argument("--pinned", action="store_true", help="fail when a model is wrong")
    parser.add_argument("--days", type=int, default=LAST_DAY, choices=range(LAST_DAY + 1), help="stop after so many")
    options = parser.parse_args()
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    shutil.rmtree(PROJECT, ignore_errors=True)
    shutil.copytree(ROOT / "project", PROJECT, ignore=shutil.ignore_patterns("__pycache__"))
    started = time.monotonic()
    bucket = Bucket(S3_HOST, "halden", os.environ["S3_KEY"], os.environ["S3_SECRET"])
    try:
        with (
            Crm(port=8080) as crm,
            Bank(port=8081) as bank,
            BillingApi(Billing(SEED), port=8082) as billing,
            SupportApi(port=8083) as desk,
            Traffic(S3_HOST, port=8084) as traffic,
            connected(SEED, Rates(SEED)) as databases,
        ):
            good = play(options.days, crm, bank, billing, desk, bucket, traffic, databases)
    except Failed as error:
        print(f"  ✗ {error}")
        good = False
    print(f"{'Everything is right' if good else 'Not right'}, after {time.monotonic() - started:.0f}s")
    return 1 if options.pinned and not good else 0


if __name__ == "__main__":
    sys.exit(main())
