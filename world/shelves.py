"""How long the stock of each item lasts, and how much the item matters, by the rules in docs/reports.md."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from world.answers import RELEASED_ON
from world.catalogue import ean

WINDOW = 90  # days
SLOW, SLOW_BEFORE, SOON = 90, 120, 14  # days: until the release of RELEASED_ON the rule for slow was another
NOTHING = Decimal("0.00")
Models = dict[str, list[tuple]]


def right(models: Models, played: date) -> Models:
    """`models` has the right rows of the models below this one, and `played` is the day of play."""
    today = max(day for day, *_ in models["fct_daily_stock"])
    first = today - timedelta(days=WINDOW - 1)
    pieces, revenue, last_sold = defaultdict(int), defaultdict(lambda: NOTHING), {}
    for _, _, sku, quantity, shipped_on, _, amount, *_ in models["fct_shipped_lines"]:
        item = ean(sku)
        last_sold[item] = max(shipped_on, last_sold.get(item, shipped_on))
        if shipped_on >= first:
            pieces[item] += quantity
            revenue[item] += amount
    stock = {item: rest for day, item, *rest in models["fct_daily_stock"] if day == today}
    classes = by_revenue({item: revenue[item] for item in stock})
    rows = []
    for item, (quantity, value) in stock.items():
        sold = pieces[item]
        days = quantity * WINDOW // sold if sold else None
        rows.append(
            (item, quantity, value, last_sold.get(item), sold, revenue[item])
            + (classes[item], days, result(quantity, days, played))
        )
    return {"rep_slow_stock": rows}


def by_revenue(revenue: dict[str, Decimal]) -> dict[str, str]:
    """From the best item down: A until 80% of all revenue is reached, B until 95%, and then C."""
    total, so_far, classes = sum(revenue.values()), Decimal(0), {}
    for item in sorted(revenue, key=lambda item: (-revenue[item], item)):
        classes[item] = "A" if so_far * 100 < total * 80 else "B" if so_far * 100 < total * 95 else "C"
        so_far += revenue[item]
    return classes


def result(quantity: int, days: int | None, played: date) -> str:
    if quantity == 0:
        return "nothing there"
    if days is None:
        return "does not sell"
    slow = SLOW if played >= RELEASED_ON else SLOW_BEFORE
    return "slow" if days > slow else "order soon" if days < SOON else "fine"
