"""The right answers, in plain Python from the company's state. pqflow has no part in them.

The rules are in docs/reports.md. Change them there first, then here and in project/models/.
"""

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from world.company import BERLIN, Line, State
from world.identity import CRM, STORE

CENT = Decimal("0.01")
Revenue = dict[tuple[date, str], tuple[int, Decimal]]
Rows = list[tuple]


def segments(state: State, persons: dict[int, int]) -> dict[int, str]:
    """The segment of each customer, from the newest contact of the same person. `persons` has the person of each record."""
    newest = {}
    for contact in sorted(state.contacts.values(), key=lambda contact: (contact.updated_at, contact.id)):
        newest[persons[CRM + contact.id]] = contact.segment
    return {customer: newest.get(persons[STORE + customer], "unknown") for customer in state.customers}


def euros(line: Line) -> Decimal:
    """What the line costs, less its discount, rounded to the cent."""
    exact = line.quantity * line.unit_price * (100 - line.discount_percent) / 100
    return exact.quantize(CENT, ROUND_HALF_UP)


def revenue_per_day(state: State, persons: dict[int, int]) -> Revenue:
    """(day in Berlin, segment) -> (orders, euros)."""
    of_customer = {
        customer: segment
        for customer, segment in segments(state, persons).items()
        if state.customers[customer].deleted_at is None
    }
    amounts = defaultdict(Decimal)
    for line in state.lines.values():
        amounts[line.order_id] += euros(line)
    counts, revenue = defaultdict(int), defaultdict(Decimal)
    for order in state.orders.values():
        if order.status == "cancelled":
            continue
        segment = "guest" if order.customer_id is None else of_customer.get(order.customer_id, "unknown")
        key = (order.ordered_at.astimezone(BERLIN).date(), segment)
        counts[key] += 1
        revenue[key] += amounts[order.id]
    return {key: (counts[key], revenue[key]) for key in counts}


def as_rows(revenue: Revenue) -> Rows:
    """In the order of the columns of `rep_revenue_per_day`."""
    return [(*key, *value) for key, value in revenue.items()]
