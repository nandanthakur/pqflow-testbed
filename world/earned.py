"""The right rows about memberships that are paid at once and earned day by day, by the rules in docs/reports.md.

It goes through the calendar and keeps what is still owed for each document, where the model spreads each document at once.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT
from world.billing import Billing
from world.company import BERLIN
from world.money import in_euro
from world.office import Rates

NOTHING = Decimal("0.00")


@dataclass
class Document:
    """An invoice, or a refund with an amount below zero."""

    id: str
    membership_id: str
    made_on: date
    first_day: date
    period_end: date  # the first day after it
    euros: Decimal
    earned: Decimal = NOTHING

    def earn(self, day: date) -> Decimal:
        """What counts on this day: all that should be earned by its end, less what was earned before."""
        until, whole = (day - self.first_day).days + 1, (self.period_end - self.first_day).days
        # Divided last: a third times three is less than one, and half a cent would be rounded down.
        due = (self.euros * min(until, whole) / whole).quantize(CENT, ROUND_HALF_UP)
        earned, self.earned = due - self.earned, due
        return earned


def right(today: date, billing: Billing, rates: Rates) -> dict[str, list[tuple]]:
    found = documents(billing, rates)
    rows = earned(found)
    return {
        "fct_earned_revenue": rows,
        "rep_deferred_revenue": deferred(today, found, rows),
        "rep_revenue_to_come": to_come(today, rows),
    }


def documents(billing: Billing, rates: Rates) -> list[Document]:
    """The generator knows from when a refund counts. The model has to find it out."""
    found = []
    for i in billing.invoices.values():
        found.append((i.id, i.membership_id, i.created_at, i.period_start, i.period_end, i.cents, i.currency))
    for r in billing.refunds.values():
        i = billing.invoices[r.invoice_id]
        found.append((r.id, i.membership_id, r.created_at, billing.refunded_from[r.id], i.period_end, -r.cents, i.currency))
    made = []
    for key, membership, created_at, first_day, period_end, cents, currency in found:
        day = created_at.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()
        euros = in_euro(rates, day, Decimal(cents) / 100, currency)
        made.append(Document(key, membership, day, first_day, period_end, euros))
    return made


def earned(found: list[Document]) -> list[tuple]:
    """Up to the last day of every period, also those to come."""
    starting = defaultdict(list)
    for document in found:
        starting[max(document.first_day, document.made_on)].append(document)
    rows, running, day = [], [], min(starting)
    while running or day <= max(starting):
        # What was made after its period counts on that one day.
        running = [document for document in running if document.period_end > day] + starting[day]
        rows += [(d.id, d.membership_id, d.first_day, day, d.earn(day)) for d in running]
        day += timedelta(days=1)
    return rows


def deferred(today: date, found: list[Document], rows: list[tuple]) -> list[tuple]:
    days = defaultdict(lambda: [NOTHING] * 3)
    for document in found:
        days[document.made_on][document.euros < 0] += document.euros
    for *_, day, euros in rows:
        if day <= today:
            days[day][2] += euros
    result, owed = [], NOTHING
    for day, (billed, refunded, of_day) in sorted(days.items()):
        owed += billed + refunded - of_day
        result.append((day, billed, refunded, of_day, owed))
    return result


def to_come(today: date, rows: list[tuple]) -> list[tuple]:
    months = defaultdict(Decimal)
    for *_, day, euros in rows:
        if day > today:
            months[day.replace(day=1)] += euros
    return list(months.items())
