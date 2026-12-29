"""The right membership bridge, by the rules in docs/reports.md.

It plays everything that happened to the members in its order and looks at who is there at the end of each month.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT
from world.billing import PLANS, Billing
from world.carrier import in_utc
from world.company import BERLIN
from world.money import in_euro
from world.office import Rates

NOTHING = Decimal("0.00")
YEAR = 365


def right(today: date, billing: Billing, rates: Rates) -> dict[str, list[tuple]]:
    rows = months(today, billing, rates)
    return {"fct_membership_months": rows, "rep_membership_bridge": bridge(rows)}


def happened(billing: Billing) -> list[tuple[datetime, str, str | None]]:
    """When, to which membership, and the plan that it has since then: None when it ended."""
    first = {}
    for change in sorted(billing.changes.values(), key=lambda change: change.created_at):
        first.setdefault(change.membership_id, change.from_plan)
    events = [(m.started_at, m.id, first.get(m.id, m.plan)) for m in billing.memberships.values()]
    events += [(change.created_at, change.membership_id, change.to_plan) for change in billing.changes.values()]
    events += [(m.ended_at, m.id, None) for m in billing.memberships.values() if m.ended_at]
    return sorted(events, key=lambda event: event[0])


def months(today: date, billing: Billing, rates: Rates) -> list[tuple]:
    events, rows, before, last_day = happened(billing), [], {}, None
    month, plans = events[0][0].date().replace(day=1), {}
    while month <= today:
        end = min(month.replace(day=monthrange(month.year, month.month)[1]), today)
        midnight = in_utc(datetime.combine(end + timedelta(days=1), datetime.min.time(), BERLIN))
        while events and events[0][0] < midnight:
            _, key, plan = events.pop(0)
            plans = {**plans, key: plan}
        now = {key: plan for key, plan in plans.items() if plan}
        for key in before.keys() | now.keys():
            old, new = before.get(key), now.get(key)
            currency = billing.memberships[key].currency

            def euros(plan: str, day: date) -> Decimal:
                return in_euro(rates, day, per_month(plan), currency)

            opening = euros(old, last_day) if old else NOTHING
            closing = euros(new, end) if new else NOTHING
            moves = dict.fromkeys(["rates", "new", "expansion", "contraction", "churn"], NOTHING)
            if not old:
                moves["new"] = closing
            elif not new:
                moves["churn"] = -opening
            else:
                moves["rates"] = euros(old, end) - opening
                change = closing - euros(old, end)
                moves["expansion" if change > 0 else "contraction"] = change
            rows.append((month, key, new, opening, *moves.values(), closing))
        before, last_day = now, end
        month = (month + timedelta(days=32)).replace(day=1)
    return rows


def per_month(plan: str) -> Decimal:
    cents, days = PLANS[plan]
    return (Decimal(cents) / 100 / (12 if days == YEAR else 1)).quantize(CENT, ROUND_HALF_UP)


def bridge(rows: list[tuple]) -> list[tuple]:
    found = defaultdict(lambda: [0, 0, 0, 0, *[NOTHING] * 7])
    for month, _, plan, *amounts in rows:
        opening, closing = amounts[0], amounts[-1]
        sums = found[month]
        for place, counts in enumerate((opening > 0, not opening, not closing, closing > 0)):
            sums[place] += counts
        for place, amount in enumerate(amounts, 4):
            sums[place] += amount
    return [(month, *sums) for month, sums in found.items()]
