"""The right visits, the credit of campaigns and the return on their costs, by the rules in docs/reports.md."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from world.ads import campaign_key
from world.answers import CENT, split
from world.clicks import Click, local_day
from world.company import State
from world.payments import Payments, in_utc

BREAK, WINDOW = timedelta(minutes=30), timedelta(days=30)
NONE = ("none", "none")


@dataclass
class Visit:
    """It grows with each click."""

    id: str
    visitor_id: str
    started_at: datetime
    ended_at: datetime
    source: str | None
    campaign: str | None
    device: str | None
    customer_id: int | None = None
    is_signed_in: bool = False
    pages: int = 0

    @property
    def row(self) -> tuple:
        who = (self.id, self.visitor_id, self.customer_id, self.is_signed_in)
        when = (self.started_at, self.ended_at, local_day(self.started_at))
        return (*who, *when, self.pages, self.source, self.campaign, self.device)


@dataclass(frozen=True)
class Credit:
    order_id: int
    session_id: str
    day: date  # of the order
    source: str
    campaign: str
    touch: int
    touches: int
    euros: Decimal


def right(state: State, payments: Payments, clicks: list[tuple], costs: list[tuple]) -> dict[str, list[tuple]]:
    found = visits([Click(*click) for click in clicks])
    worth = defaultdict(Decimal)
    for payment in payments.all:
        worth[payment.order_id] += payment.amount
    worth = {order: euros for order, euros in worth.items() if euros > 0}
    credits = credit(state, worth, found)
    return {
        "fct_sessions": [visit.row for visit in found],
        "fct_campaign_credit": [tuple(vars(row).values()) for row in credits],
        "rep_marketing_return": marketing_return(state, worth, found, credits, costs),
    }


def visits(clicks: list[Click]) -> list[Visit]:
    """All clicks of all visitors in the order in which they happened, each added to the open visit of its visitor."""
    found, now = [], {}
    for click in sorted(clicks, key=lambda click: (click.occurred_at, click.event_id)):
        visit = now.get(click.visitor_id)
        if visit is None or click.campaign_source or click.occurred_at - visit.ended_at > BREAK:
            campaign = click.campaign_name and campaign_key(click.campaign_name)
            at = click.occurred_at
            visit = Visit(click.event_id, click.visitor_id, at, at, click.campaign_source, campaign, click.device)
            now[click.visitor_id] = visit
            found.append(visit)
        visit.ended_at = click.occurred_at
        visit.pages += 1
        if click.customer_id and not visit.is_signed_in:
            visit.customer_id, visit.is_signed_in = click.customer_id, True
    following = {}
    for visit in reversed(found):
        if visit.is_signed_in:
            following[visit.visitor_id] = visit.customer_id
        else:
            visit.customer_id = following.get(visit.visitor_id)
    return found


def credit(state: State, worth: dict[int, Decimal], found: list[Visit]) -> list[Credit]:
    of_customer = defaultdict(list)
    for visit in found:
        if visit.source and visit.customer_id:
            of_customer[visit.customer_id].append(visit)
    rows = []
    for number, euros in worth.items():
        order = state.orders[number]
        at = in_utc(order.ordered_at)
        touches = [v for v in of_customer[order.customer_id] if at - WINDOW < v.started_at <= at]
        touches.sort(key=lambda visit: (visit.started_at, visit.id))
        for touch, (visit, share) in enumerate(zip(touches, split(euros, shares(len(touches)))), 1):
            row = (number, visit.id, local_day(at), visit.source, visit.campaign, touch, len(touches), share)
            rows.append(Credit(*row))
    return rows


def shares(touches: int) -> list[Decimal]:
    """In percent."""
    if touches <= 2:
        return [Decimal(1)] * touches
    # Times the number in the middle, so that they stay whole.
    middle = touches - 2
    return [Decimal(40 * middle), *[Decimal(20)] * middle, Decimal(40 * middle)]


def marketing_return(
    state: State, worth: dict[int, Decimal], found: list[Visit], credits: list[Credit], costs: list[tuple]
) -> list[tuple]:
    counts, revenue = defaultdict(int), defaultdict(Decimal)
    spent, orders = defaultdict(Decimal), defaultdict(set)
    for visit in found:
        key = (visit.source, visit.campaign) if visit.source else NONE
        counts[local_day(visit.started_at).replace(day=1), *key] += 1
    for row in credits:
        key = (row.day.replace(day=1), row.source, row.campaign)
        orders[key].add(row.order_id)
        revenue[key] += row.euros
    for number in worth.keys() - {row.order_id for row in credits}:
        key = (local_day(in_utc(state.orders[number].ordered_at)).replace(day=1), *NONE)
        orders[key].add(number)
        revenue[key] += worth[number]
    for day, source, campaign, euros in costs:
        spent[day.replace(day=1), source, campaign] += euros
    rows = []
    for key in counts.keys() | orders.keys() | spent.keys():
        cost = spent[key].quantize(CENT, ROUND_HALF_UP)
        per_euro = (revenue[key] / cost).quantize(CENT, ROUND_HALF_UP) if cost else None
        rows.append((*key, counts[key], len(orders[key]), revenue[key], cost, per_euro))
    return rows
