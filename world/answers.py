"""The right answers, in plain Python from the company's state. pqflow has no part in them.

The rules are in docs/reports.md. Change them there first, then here and in project/models/.
"""

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from world.company import BERLIN, Line, State

CENT = Decimal("0.01")
Revenue = dict[tuple[date, str], tuple[int, Decimal]]
Rows = list[tuple]


def segments(state: State) -> dict[int, str]:
    """The segment of each customer that isn't deleted, from the newest contact with the same address."""
    newest = {}
    for contact in state.contacts.values():
        email = contact.email.strip().lower()
        rank = (contact.updated_at, contact.id)
        if email not in newest or rank > newest[email][0]:
            newest[email] = (rank, contact.segment)
    return {
        customer.id: newest[customer.email][1] if customer.email in newest else "unknown"
        for customer in state.customers.values()
        if customer.deleted_at is None
    }


def euros(line: Line) -> Decimal:
    """What the line costs, less its discount, rounded to the cent."""
    exact = line.quantity * line.unit_price * (100 - line.discount_percent) / 100
    return exact.quantize(CENT, ROUND_HALF_UP)


def revenue_per_day(state: State) -> Revenue:
    """(day in Berlin, segment) -> (orders, euros)."""
    of_customer = segments(state)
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
