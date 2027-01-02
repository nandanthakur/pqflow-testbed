"""The days on which more happens than new data, and the checks after the last one.

Each returns how it `Went`. After it comes the normal run of the day, whose rows have to be right as on any other day."""

import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import duckdb

from check.runs import (
    HISTORIES, PROJECT, ROOT, RUN, WORK, Failed, Started, all_old_or_all_new, as_query, execute, from_parquet, from_postgres, is_right,
    killed, models_with, not_the_same, nothing_was_torn, published, results, run,
)
from world import catalogue, store, support
from world.answers import Rows
from world.billing import BillingApi
from world.company import CORRECTED
from world.crm import Crm
from world.databases import Databases
from world.s3 import Bucket
from world.support import SupportApi

CHANGES = ROOT / "check" / "changes"  # the files that the company writes anew, in a folder for each such day
RENAMED, TROUBLE, RELEASE, HALF, ELECTRONIC, BACKFILL = 5, 10, 11, 12, 13, 14
WITHOUT_BILLING = ["rep_supplier_invoices", "rep_slow_stock", "rep_gross_margin", "rep_stock_outs", "rep_marketing_return"]
OLD_MODEL, NEW_MODEL = "customer_history", "customer_versions"
# The release changes these columns, and nothing else.
PLANNED = {"rep_net_revenue_per_day": {"refunds"}, "rep_slow_stock": {"result"}}
TRIAL = ROOT / ".trial"  # the new project, while production still runs the old one
SAMPLE_DAYS = 3


@dataclass
class Went:
    """`good`: whether all was as it should be. `built`: the models that are done before the normal run. `early`: rows of
    reports that have to be right already. `seen`: what was published before it, and after each run that broke off."""

    good: bool = True
    built: set[str] = field(default_factory=set)
    early: dict[str, Rows] = field(default_factory=dict)
    seen: list[dict[str, Rows]] = field(default_factory=list)


def told(is_good: bool, text: str) -> bool:
    print(f"  {'✓' if is_good else '✗'} {text}")
    return is_good


def apply_changes(day: int | str, project: Path) -> None:
    """Copy the files of that day, or of a part of it such as "11-reports". The settings among them are added."""
    changed, config = CHANGES / f"day-{day}", project / "pqflow.toml"
    settings = config.read_text(encoding="utf-8")
    shutil.copytree(changed, project, dirs_exist_ok=True)
    more = changed / "pqflow.toml"
    config.write_text(settings + (more.read_text(encoding="utf-8") if more.exists() else ""), encoding="utf-8")
    if list(changed.rglob(f"{NEW_MODEL}.sql")):
        next(project.rglob(f"{OLD_MODEL}.sql")).unlink()
    print(f"    changed: {', '.join(sorted(path.stem for path in changed.rglob('*.sql')))}")


def rename_a_column(environment: dict[str, str], day: int, yesterday: Rows) -> Went:
    """The run fails, names the column, and leaves the report of yesterday. Then somebody changes the models."""
    is_good, output = run(environment, day, *RUN)
    names_it = not is_good and store.OLD_NAME in output and store.NEW_NAME in output
    told(names_it, "pqflow stops at the renamed column, and names the old one and the new one")
    unharmed = is_right("published, after the run that failed", yesterday, from_postgres())
    apply_changes(day, PROJECT)
    return Went(names_it and unharmed, models_with("built"))


def writes_to(folder: str) -> None:
    """Give the trial an output_dir of its own."""
    config = TRIAL / "pqflow.toml"
    settings = config.read_text(encoding="utf-8")
    config.write_text(
        re.sub(r"^output_dir = .*$", f'output_dir = "../.work/{folder}"', settings, count=1, flags=re.MULTILINE), encoding="utf-8"
    )


def release(environment: dict[str, str], day: int, crm: Crm, bucket: Bucket) -> Went:
    """A history gets a better name, a report a column, and another one a new rule.

    The name goes live first (H06): a trial with --defer finds no output under a new name, and would start the history again.
    Then the two reports are tried with the rest read from production (H01), and compared with it (H02)."""
    apply_changes(day, PROJECT)
    execute(environment, day, "pqflow", "rename", OLD_MODEL, NEW_MODEL)
    _, output = run(environment, day, "pqflow", "clean")
    good = told("nothing is left" in output, "after the rename pqflow finds nothing that a model has left behind")
    execute(environment, day, *RUN)
    built, before, received = models_with("built"), published(bucket), crm.received
    shutil.rmtree(TRIAL, ignore_errors=True)
    shutil.copytree(PROJECT, TRIAL)
    reports = f"{day}-reports"
    apply_changes(reports, TRIAL)
    writes_to("trial")
    execute(environment, day, *RUN, "--defer", "../.work/out", "--no-publish", project=TRIAL)
    good &= told(models_with("built") == PLANNED.keys(), f"the trial builds {', '.join(sorted(models_with('built')))}")
    for model, columns in PLANNED.items():
        good &= differs_as_planned(environment, day, model, columns)
    good &= a_sample(environment, day)
    good &= told(published(bucket) == before and crm.received == received, "the trials published nothing")
    apply_changes(reports, PROJECT)
    return Went(good, built)


def differs_as_planned(environment: dict[str, str], day: int, model: str, columns: set[str]) -> bool:
    """Whether the trial differs from production in these columns only, and `pqflow diff` finds as much as DuckDB does."""
    is_same, output = run(environment, day, "pqflow", "diff", model, "../.work/out", "--exit-code", project=TRIAL)
    beyond = not_the_same(model, "trial", columns)
    new = set(re.findall(r"^column (\w+) is only here$", output, re.MULTILINE))
    rows = sum(int(count.replace(",", "")) for count in re.findall(r"^([\d,]+) rows? (?:is|are) only ", output, re.MULTILINE))
    found = not_the_same(model, "trial", new)
    good = not is_same and new <= columns and bool(new or rows) and rows == found and beyond == 0
    counts = f"{len(new)} new columns and {rows:,} other rows, DuckDB {found:,}, and {beyond:,} that nobody planned"
    return told(good, f"{model}: pqflow diff finds {counts}")


def a_sample(environment: dict[str, str], day: int) -> bool:
    """H08: the new project with the last days of its data, which must be enough to build every model."""
    writes_to("sample")
    execute(environment, day, *RUN[:2], *RUN[3:], "--sample", f"{SAMPLE_DAYS} days", project=TRIAL)
    models = {path.stem for path in (TRIAL / "models").rglob("*.sql")}

    def clicks(out: str) -> tuple:
        query, values = as_query("stg_clicks", out)
        return duckdb.execute(f"SELECT count(*), min(received_at), max(received_at) FROM ({query})", values).fetchone()

    (rows, began, ended), (_, _, newest) = clicks("sample"), clicks("out")
    good = models_with("built") == models and ended == newest and ended - began <= timedelta(days=SAMPLE_DAYS)
    return told(good, f"a sample of {SAMPLE_DAYS} days builds {len(models_with('built'))} of {len(models)} models, with {rows:,} clicks")


def half_a_delivery(environment: dict[str, str], day: int, desk: SupportApi, databases: Databases, bucket: Bucket) -> Went:
    """Support has given a field another name, and once that is repaired the catalogue has a tenth of its products."""
    seen = [published(bucket)]
    is_good, output = run(environment, day, *RUN)
    good = told(not is_good and "stg_tickets.status" in output, "pqflow stops at the renamed field, and names the column")
    built = models_with("built")
    seen.append(published(bucket))
    config = PROJECT / "pqflow.toml"
    old, new = (f'subject = "text"\n{support.OLD_NAME} = {kind}' for kind in ('"text"', f'{{ type = "text", from = "/{support.NEW_NAME}" }}'))
    config.write_text(config.read_text(encoding="utf-8").replace(old, new, 1), encoding="utf-8")

    left = catalogue.lose(databases.mongo, databases.products)
    is_good, output = run(environment, day, *RUN)
    names_it = not is_good and re.search(r"✗ relationships +stg_stock\.ean .*\n.*stg_product_variants", output) is not None
    says = f"with {left} of {len(databases.products)} products pqflow stops, and names the table that lacks items"
    good &= told(names_it, says)
    built |= models_with("built")
    seen.append(published(bucket))
    catalogue.load(databases.mongo, {}, databases.products)
    return Went(good, built, seen=seen)


def backfill(environment: dict[str, str], day: int, right: Rows) -> Went:
    """The store was corrected, and nothing in it says so. A run doesn't see that. Somebody reads all orders again, is cut
    off, and does it once more. `right` has the rows of the report."""
    execute(environment, day, *RUN, "--select", "+rep_revenue_per_day")
    built = models_with("built")
    shutil.copytree(WORK / "out" / "stg_store_orders", WORK / "before" / "stg_store_orders")
    stale = {row[0] for row in set(right) ^ set(from_parquet("rep_revenue_per_day"))}
    good = told(stale == set(CORRECTED), f"a normal run misses the correction of {len(stale)} days, as nothing says when it was")
    again = [*RUN, "--full-refresh", "--select", "stg_store_orders"]
    staging = WORK / "out" / ".stg_store_orders.staging"
    was_killed, _ = killed(environment, day, "while all orders are written", lambda _: staging.exists(), again)
    # Between its two steps there is no output, and the next run puts the old one back.
    left = [WORK / "out" / name for name in ("stg_store_orders", ".stg_store_orders.old")]
    shutil.copytree(next(folder for folder in left if folder.exists()), WORK / "killed" / "stg_store_orders")
    execute(environment, day, *again)
    good &= was_killed & told(all_old_or_all_new("stg_store_orders"), "after that all orders were the old ones or the new ones")
    return Went(good, built)


def billing_is_down(environment: dict[str, str], day: int, billing: BillingApi) -> tuple[bool, set[str], dict[str, Rows]]:
    """The run fails and names billing. With --keep-going, all that doesn't need it is built and tested.

    Returns whether that is so, the models that were built, and these reports."""
    billing.is_down = True
    is_good, output = run(environment, day, *RUN)
    names_it = not is_good and "billing" in output and "503" in output
    print(f"  {'✓' if names_it else '✗'} pqflow stops as billing is down, and names it")
    built = models_with("built")
    went_on = goes_on_without_billing(environment, day)
    built |= models_with("built")
    billing.is_down = False
    return names_it and went_on, built, {model: from_parquet(model) for model in WITHOUT_BILLING}


def goes_on_without_billing(environment: dict[str, str], day: int) -> bool:
    """Whether the run still ends with an error, but only models that ask billing failed, and no test did."""
    is_good, _ = run(environment, day, *RUN, "--keep-going")
    models = results()["models"]
    failed = {model["name"]: model["error"] for model in models if model["status"] in ("failed", "tests_failed")}
    others = {name: error for name, error in failed.items() if "503" not in error}
    only_billing = not is_good and bool(failed) and not others
    counts = f"{len(models_with('built'))} built, {len(failed)} failed, {len(models_with('not_run'))} not run"
    print(f"  {'✓' if only_billing else '✗'} with --keep-going only what needs billing is held back: {counts}")
    for name, error in others.items():
        print(f"      {name}: {error}")
    return only_billing


def two_at_once(environment: dict[str, str], day: int) -> bool:
    """The run of a second schedule starts while the first is at work. It is refused, and with `--wait` it starts after the first."""
    first = Started(environment, RUN)
    first.wait_until(lambda: bool(first.done()))
    is_good, output = run(environment, day, "pqflow", "run")
    refused = not is_good and "another pqflow command is using it" in output and first.process.poll() is None
    told(refused, "a second run is refused while the first is at work")
    second = Started(environment, ["pqflow", "run", "--select", "rep_revenue_per_day", "--wait", "10 minutes"])
    overlapped = second.wait_until(lambda: any("waiting" in line for line in list(second.lines))) and first.process.poll() is None
    if first.end(day, "the first of two") != 0:
        raise Failed(f"{' '.join(RUN)}:\n{''.join(first.lines)}")
    print("  ✓ the first of the two ends well")
    waited = second.end(day, "waited for the first") == 0 and overlapped
    return refused & told(waited, "with --wait the second one starts when the first is done, and ends well")


def trouble(
    environment: dict[str, str], day: int, billing: BillingApi, crm: Crm, bucket: Bucket
) -> Went:
    """Two runs are killed. Then billing is down, and when it is back a third one is killed."""
    seen, good, built = [published(bucket)], True, set()

    def kill(when: str, is_time: Callable[[Started], bool]) -> None:
        nonlocal good
        was_killed, done = killed(environment, day, when, is_time)
        good &= was_killed
        built.update(done)
        seen.append(published(bucket))

    kill("after ten models", lambda run: len(run.done()) >= 10)
    kill("while the clicks are written", lambda run: (WORK / "out" / ".stg_clicks.staging").exists())
    names_it, done, early = billing_is_down(environment, day, billing)
    crm.received = 0
    crm.answers.clear()
    kill("when the CRM has taken the segments, before it says so", lambda run: crm.received > 0)
    crm.answers.set()
    return Went(good and names_it, built | done, early, seen)


def from_scratch(environment: dict[str, str], day: int) -> bool:
    """All outputs are lost but the histories, which had a backup. pqflow builds the rest again, and it is the same."""
    config = PROJECT / "pqflow.toml"
    text = config.read_text(encoding="utf-8")
    config.write_text(text.replace('"../.work/out"', '"../.work/again"', 1), encoding="utf-8")
    for model in HISTORIES:
        if (WORK / "out" / model).exists():
            shutil.copytree(WORK / "out" / model, WORK / "again" / model)
    execute(environment, day, *RUN)
    models = sorted(path.stem for path in (PROJECT / "models").rglob("*.sql"))
    different = {model: count for model in models if (count := not_the_same(model))}
    print(f"  {'✗' if different else '✓'} built from scratch: {len(models)} models, {len(different)} different")
    for model, count in different.items():
        print(f"      {model}: {count:,} rows")
    return not different


def undone_in_object_storage(environment: dict[str, str], day: int, bucket: Bucket) -> bool:
    """G12: the outputs go to the bucket, a plan gets another price, and a rollback brings back the file from before."""
    config, plans, path = PROJECT / "pqflow.toml", PROJECT / "seeds" / "plans.csv", "undo/stg_plans.parquet"
    text = config.read_text(encoding="utf-8")
    output_dir = 'output_dir = "s3://halden/undo"\nkeep_snapshots = 1'
    config.write_text(re.sub(r"^output_dir = .*$", output_dir, text, count=1, flags=re.MULTILINE), encoding="utf-8")
    build = ["pqflow", "run", "--select", "stg_plans"]
    execute(environment, day, *build)
    before = bucket.get(path)
    prices = plans.read_text(encoding="utf-8")
    plans.write_text(prices.replace("4.90", "5.90"), encoding="utf-8")
    execute(environment, day, *build)
    replaced = bucket.get(path) != before
    execute(environment, day, "pqflow", "rollback", "stg_plans")
    undone = replaced and bucket.get(path) == before
    print(f"  {'✓' if undone else '✗'} stg_plans: a run in object storage was undone")
    return undone
