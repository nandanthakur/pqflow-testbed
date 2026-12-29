"""Everything about a person in one row, and the segment of each, by the rules in docs/reports.md."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from world.clicks import local_day
from world.identity import BILLING, STORE, SUPPORT, number

PARTS = 5
NEW = timedelta(days=90)
NOTHING = Decimal("0.00")
Models = dict[str, list[tuple]]


@dataclass
class Bought:
    days: list[date] = field(default_factory=list)
    revenue: Decimal = NOTHING


def right(today: date, persons: dict[int, int], models: Models) -> Models:
    """`persons` has the person of each record, and `models` the right rows of the models below this one."""
    bought = defaultdict(Bought)
    for _, customer, _, ordered_at, *_, paid, refunded in models["fct_orders"]:
        if customer is not None and paid > refunded:
            person = bought[persons[STORE + customer]]
            person.days.append(local_day(ordered_at))
            person.revenue += paid - refunded
    scores = [
        scored({person: rank(b) for person, b in bought.items()})
        for rank in (lambda b: max(b.days), lambda b: len(b.days), lambda b: b.revenue)
    ]
    visits = defaultdict(list)
    for _, _, customer, _, _, _, day, *_ in models["fct_sessions"]:
        # The clicks can know a customer before the store has them.
        if customer is not None and STORE + customer in persons:
            visits[persons[STORE + customer]].append(day)
    pays = defaultdict(lambda: NOTHING)
    for month, membership, *_, closing in models["fct_membership_months"]:
        if month == today.replace(day=1):
            pays[persons[BILLING + number(membership)]] += closing
    waiting = Counter(persons[SUPPORT + row[0]] for row in models["stg_tickets"] if row[4] == "open")
    rows = []
    for person, name, email, _, postcode, *_, tickets in models["dim_person"]:
        days, revenue = (bought[person].days, bought[person].revenue) if person in bought else ([], NOTHING)
        score = [of_person.get(person) for of_person in scores]
        rows.append(
            (person, name, email, postcode, len(days), revenue, min(days, default=None), max(days, default=None))
            + (len(visits[person]), max(visits[person], default=None), pays[person], tickets, waiting[person])
            + (*score, segment(today, days, *score[:2]))
        )
    return {"rep_customers": rows}


def scored(ranks: dict[int, object]) -> dict[int, int]:
    """All persons in five parts, 5 for the best. When they can't be of the same size, the lower parts have one more."""
    ordered = sorted(ranks, key=lambda person: (ranks[person], person))
    size, more = divmod(len(ordered), PARTS)
    sizes = [size + (part < more) for part in range(PARTS)]
    parts = [part for part, count in enumerate(sizes, 1) for _ in range(count)]
    return dict(zip(ordered, parts))


def segment(today: date, days: list[date], recency: int | None, frequency: int | None) -> str:
    if not days:
        return "no order"
    if recency >= 4 and frequency >= 4:
        return "best"
    if len(days) == 1 and days[0] > today - NEW:
        return "new"
    if recency <= 2:
        return "at risk" if frequency >= 4 else "asleep"
    return "loyal" if frequency >= 3 else "occasional"
