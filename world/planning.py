"""The budget against what happened, by the rules in docs/reports.md."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT
from world.clicks import local_day

Models = dict[str, list[tuple]]
REVENUE = "4"  # the ledger has it below zero
A_MONTH = timedelta(days=32)


def right(today: date, models: Models) -> Models:
    """`models` has the right rows of the models below this one. It reads the sheet as people do, an account at a time."""
    actuals = happened(models)
    plans = defaultdict(dict)
    for account, month, euros in models["stg_budget"]:
        plans[account][month] = euros
    rows = []
    for account, months in plans.items():
        key, name = account.split(" ", 1)
        planned = spent = Decimal(0)
        for month in sorted(months):
            budget = months[month]
            planned += budget
            if month > today:
                rows.append((month, key, name, budget, None, None, None, planned, None, False))
                continue
            actual = actuals[key, month].quantize(CENT, ROUND_HALF_UP)
            spent += actual
            percent = (100 * actual / budget).quantize(Decimal("0.1"), ROUND_HALF_UP)
            is_over = (month + A_MONTH).replace(day=1) <= today + timedelta(days=1)
            rows.append((month, key, name, budget, actual, actual - budget, percent, planned, spent, is_over))
    return {"rep_budget": rows}


def happened(models: Models) -> dict[tuple[str, date], Decimal]:
    """By account and month. The ledger has neither the shops nor advertising."""
    found = defaultdict(Decimal)
    for _, _, account, root, _, _, counts_on, _, _, euros in models["fct_ledger"]:
        found[account, counts_on.replace(day=1)] += -euros if root == REVENUE else euros
    for _, _, _, sold_at, _, _, _, amount, _ in models["stg_till_sales"]:
        found["4100", local_day(sold_at).replace(day=1)] += amount
    for day, _, _, euros in models["stg_ad_costs"]:
        found["6200", day.replace(day=1)] += euros
    return found
