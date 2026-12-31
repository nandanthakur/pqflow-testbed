"""The right rows of the facts about money and of the reports on them, by the rules in docs/reports.md."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT, RELEASED_ON, euros, of_orders
from world.billing import Billing
from world.company import BERLIN, State
from world.dimensions import ALWAYS, Dimensions, accounts
from world.finance import Finance, booking_day
from world.office import Rates
from world.payments import Payments, in_utc

KINDS = ["sales", "cancelled", "returned", "memberships", "membership refunds"]
PAID_BACK = ["cancelled", "returned", "membership refunds"]
OF_DOCUMENT = dict(zip(["SALES", "CANCEL", "RETURN", "MEMBER", "MREFUND"], KINDS))
CUSTOMERS_OWE = "1200"  # the account that every sale and every refund goes through


@dataclass(frozen=True)
class Charge:
    """A row of fct_payments: money from or to a customer, in the store or in billing."""

    system: str
    payment_id: str
    kind: str
    day: date
    amount: Decimal
    currency: str
    euros: Decimal
    booked_on: date
    booked_euros: Decimal


def right(
    today: date,
    state: State,
    dimensions: Dimensions,
    payments: Payments,
    events: list[tuple],
    billing: Billing,
    finance: Finance,
) -> dict[str, list[tuple]]:
    found = charges(today, payments, billing, finance.rates)
    return {
        "fct_order_lines": order_lines(state, dimensions),
        "fct_orders": orders(state, payments, events),
        "fct_payments": [tuple(vars(charge).values()) for charge in found],
        "fct_ledger": ledger(finance),
        "rep_net_revenue_per_day": net_revenue(found, today),
        "rep_ledger_check": ledger_check(found, finance),
    }


def order_lines(state: State, dimensions: Dimensions) -> list[tuple]:
    """Each line with the place where its customer lived then."""
    homes = defaultdict(list)
    for customer, (country, postcode, _), since, *_ in dimensions.customers.rows():
        homes[customer].append((since, country, postcode))
    rows, amounts = [], euros(state)
    for line in state.lines.values():
        order = state.orders[line.order_id]
        then = in_utc(order.ordered_at)
        lived = [home for home in homes[order.customer_id] if home[0] <= then] or [(ALWAYS, None, None)]
        _, country, postcode = max(lived, key=lambda home: home[0])
        day = order.ordered_at.astimezone(BERLIN).date()
        rows.append(
            (order.id, line.line, day, order.customer_id, country, postcode, line.sku, line.quantity)
            + amounts[order.id, line.line]
        )
    return rows


def orders(state: State, payments: Payments, events: list[tuple]) -> list[tuple]:
    """`events` are those of the carrier. The number of a parcel has that of its order."""
    happened = {(int(tracking[1:]), code): time for tracking, time, code in events}
    paid = {(payment.order_id, payment.kind): payment for payment in payments.all}
    amounts = of_orders(state)
    rows = []
    for order in state.orders.values():
        sent, delivered, returned = (happened.get((order.id, code)) for code in ("PUP", "DLV", "RET"))
        sale = paid.get((order.id, "sales"))
        refund = paid.get((order.id, "cancelled")) or paid.get((order.id, "returned"))
        cancelled = in_utc(order.updated_at) if order.status == "cancelled" else None
        reached = [("cancelled", cancelled), ("returned", returned), ("delivered", delivered), ("sent", sent), ("paid", sale)]
        stage = next((name for name, there in reached if there), "open")
        times = (in_utc(order.ordered_at), sale and in_utc(sale.paid_at), sent, delivered, returned, cancelled)
        money = (amounts[order.id], sale.amount if sale else Decimal(0), -refund.amount if refund else Decimal(0))
        rows.append((order.id, order.customer_id, stage, *times, *money))
    return rows


def charges(today: date, payments: Payments, billing: Billing, rates: Rates) -> list[Charge]:
    """What is booked tomorrow has the rate of today until then."""
    found = []
    for p in payments.all:
        day = p.paid_at.astimezone(BERLIN).date()
        found.append(Charge("store", str(p.id), p.kind, day, p.amount, "EUR", p.amount, day, p.amount))
    of_billing = [(i.id, KINDS[3], i.cents, i.currency, i.created_at) for i in billing.invoices.values()]
    for r in billing.refunds.values():
        of_billing.append((r.id, KINDS[4], -r.cents, billing.invoices[r.invoice_id].currency, r.created_at))
    for key, kind, cents, currency, created_at in of_billing:
        amount, booked_on = Decimal(cents) / 100, booking_day(created_at)
        day = created_at.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()
        in_euros = [in_euro(rates, min(on, today), amount, currency) for on in (day, booked_on)]
        found.append(Charge("billing", key, kind, day, amount, currency, in_euros[0], booked_on, in_euros[1]))
    return found


def in_euro(rates: Rates, day: date, amount: Decimal, currency: str) -> Decimal:
    per_euro = Decimal(1) if currency == "EUR" else rates.per_euro(day, currency)
    return (amount / per_euro).quantize(CENT, ROUND_HALF_UP)


def ledger(finance: Finance) -> list[tuple]:
    root = {row[0]: row[4] for row in accounts()}
    rows = []
    for p in finance.postings:
        posted: datetime = p.posted_at.replace(tzinfo=timezone.utc).astimezone(BERLIN)
        is_late = (posted.year, posted.month) > (p.booked_on.year, p.booked_on.month)
        amount = in_euro(finance.rates, p.booked_on, p.amount, p.currency)
        rows.append(
            (p.id, p.document, p.account, root[p.account], p.cost_centre, p.booked_on)
            + (posted.date() if is_late else p.booked_on, p.amount, p.currency, amount)
        )
    return rows


def net_revenue(found: list[Charge], today: date) -> list[tuple]:
    """Since the release there is a column more, with all that was paid back."""
    days = defaultdict(lambda: dict.fromkeys(KINDS, Decimal(0)))
    for charge in found:
        days[charge.day][charge.kind] += charge.euros
    rows = [(day, *amounts.values(), sum(amounts.values())) for day, amounts in days.items()]
    if today < RELEASED_ON:
        return rows
    return [(*row, sum(days[row[0]][kind] for kind in PAID_BACK)) for row in rows]


def ledger_check(found: list[Charge], finance: Finance) -> list[tuple]:
    """The mistakes are those that finance really made, not guessed from the numbers as the model has to."""
    in_system, expected, in_ledger = defaultdict(Decimal), defaultdict(Decimal), defaultdict(Decimal)
    for charge in found:
        in_system[charge.day, charge.kind] += charge.euros
        expected[charge.booked_on, charge.kind] += charge.booked_euros
    for posting in finance.postings:
        if posting.account == CUSTOMERS_OWE:
            in_ledger[posting.booked_on, OF_DOCUMENT[posting.document.split("-")[0]]] += posting.amount
    last = max(posting.booked_on for posting in finance.postings)
    rows = []
    for key in sorted(in_system.keys() | expected.keys() | in_ledger.keys()):
        day, kind = key
        if day > last:
            continue
        difference = in_ledger[key] - in_system[key]
        if kind == "sales" and day in finance.mistakes:
            reason = finance.mistakes[day]
        elif expected[key] != in_system[key]:
            reason = "after 20:00"
        else:
            reason = "rounding" if difference else "agrees"
        rows.append((day, kind, in_system[key], in_ledger[key], difference, reason))
    return rows
