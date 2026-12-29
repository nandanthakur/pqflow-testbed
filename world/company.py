"""Halden Outdoor: what is in each system at the end of each day, made from a seed.

All times are in UTC here. What a system does with them, such as the store's local times, is up to its loader.
"""

import random
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
OPENED = datetime(2025, 1, 1, tzinfo=BERLIN)
# Day 0 is all of the time before this; day 1 is the day that starts here.
FIRST_DAY = datetime(2026, 7, 1, tzinfo=BERLIN)

CUSTOMERS, ORDERS = 5_000, 20_000
COUNTRIES = ["DE", "DE", "DE", "AT", "CH", "NL"]
SEGMENTS = ["private", "private", "private", "business", "club"]


@dataclass(frozen=True)
class Customer:
    id: int
    email: str
    country: str
    updated_at: datetime
    deleted_at: datetime | None = None


@dataclass(frozen=True)
class Order:
    id: int
    customer_id: int | None  # None: a guest
    status: str
    ordered_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Line:
    order_id: int
    line: int
    sku: str
    quantity: int
    unit_price: Decimal
    discount_percent: int


@dataclass(frozen=True)
class Contact:
    id: int
    email: str
    segment: str
    updated_at: datetime


@dataclass(frozen=True)
class State:
    """Everything that the systems hold at the end of a day, by key."""

    customers: dict[int, Customer]
    orders: dict[int, Order]
    lines: dict[tuple[int, int], Line]
    contacts: dict[int, Contact]


def days(seed: int, last: int) -> list[State]:
    """The states at the end of day 0, 1, ... `last`. The same seed gives the same company."""
    rng = random.Random(seed)
    states = [first_state(rng)]
    for number in range(1, last + 1):
        states.append(next_state(rng, states[-1], number))
    return states


def dates(number: int) -> list[date]:
    """The calendar days that a day of play covers: day 0 has all of the history."""
    if number > 0:
        return [(FIRST_DAY + timedelta(days=number - 1)).date()]
    history = (FIRST_DAY.date() - OPENED.date()).days
    return [OPENED.date() + timedelta(days=n) for n in range(history)]


def moment(rng: random.Random, start: datetime, end: datetime) -> datetime:
    """A time in [start, end), but never in the hour that a clock in Berlin shows twice: case B08 has that one."""
    # In UTC: the difference of two times in Berlin ignores that a clock changed in between.
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    time = start + timedelta(seconds=rng.randrange(int((end - start).total_seconds())))
    local = time.astimezone(BERLIN)
    is_double = local.replace(fold=0).utcoffset() != local.replace(fold=1).utcoffset()
    return time + timedelta(hours=2) if is_double else time


def new_customer(rng: random.Random, number: int, start: datetime, end: datetime) -> Customer:
    return Customer(number, f"person{number}@example.com", rng.choice(COUNTRIES), moment(rng, start, end))


def new_contact(rng: random.Random, number: int, customer: Customer, start: datetime, end: datetime) -> Contact:
    """The CRM's people type the address by hand, so it has capitals and spaces."""
    email = rng.choice([customer.email, customer.email.upper(), f" {customer.email.capitalize()} "])
    return Contact(number, email, rng.choice(SEGMENTS), moment(rng, start, end))


def new_order(
    rng: random.Random, number: int, customers: list[int], start: datetime, end: datetime
) -> tuple[Order, list[Line]]:
    customer = None if rng.random() < 0.15 else rng.choice(customers)
    ordered_at = moment(rng, start, end)
    status = rng.choices(["paid", "open", "cancelled"], [90, 4, 6])[0]
    lines = [
        Line(
            number,
            line,
            f"HO-{rng.randrange(400):04}",
            rng.randint(1, 4),
            Decimal(rng.randrange(299, 29_999)) / 100,
            rng.choice([0, 0, 0, 5, 15]),
        )
        for line in range(1, rng.randint(1, 4) + 1)
    ]
    return Order(number, customer, status, ordered_at, ordered_at), lines


def first_state(rng: random.Random) -> State:
    customers = {n: new_customer(rng, n, OPENED, FIRST_DAY) for n in range(1, CUSTOMERS + 1)}
    for n in rng.sample(sorted(customers), CUSTOMERS // 50):
        deleted_at = moment(rng, customers[n].updated_at, FIRST_DAY)
        customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
    # Not everyone is in the CRM, and some are there two or three times.
    known = rng.sample(sorted(customers), CUSTOMERS * 7 // 10)
    people = known + rng.sample(known, len(known) // 10) + rng.sample(known, len(known) // 20)
    contacts = {n: new_contact(rng, n, customers[c], OPENED, FIRST_DAY) for n, c in enumerate(people, start=1)}
    orders, lines = {}, {}
    for n in range(1, ORDERS + 1):
        add_order(orders, lines, new_order(rng, n, list(customers), OPENED, FIRST_DAY))
    return State(customers, orders, lines, contacts)


def next_state(rng: random.Random, before: State, number: int) -> State:
    """A normal day: new people and orders, and changes to some that were there."""
    start, end = FIRST_DAY + timedelta(days=number - 1), FIRST_DAY + timedelta(days=number)
    customers, contacts = dict(before.customers), dict(before.contacts)
    orders, lines = dict(before.orders), dict(before.lines)

    here = [n for n, customer in customers.items() if customer.deleted_at is None]
    for n in rng.sample(here, 5):
        deleted_at = moment(rng, start, end)
        customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
    for n in range(len(customers) + 1, len(customers) + 11):
        customers[n] = new_customer(rng, n, start, end)

    for n in rng.sample(sorted(contacts), 20):
        segment = rng.choice([other for other in SEGMENTS if other != contacts[n].segment])
        contacts[n] = replace(contacts[n], segment=segment, updated_at=moment(rng, start, end))
    for n in range(len(contacts) + 1, len(contacts) + 11):
        contacts[n] = new_contact(rng, n, customers[rng.choice(here)], start, end)

    # Orders of any age: a report that only looks at new days misses them.
    for n in rng.sample([n for n, order in orders.items() if order.status != "cancelled"], 25):
        orders[n] = replace(orders[n], status="cancelled", updated_at=moment(rng, start, end))
    for n in range(len(orders) + 1, len(orders) + 41):
        add_order(orders, lines, new_order(rng, n, list(customers), start, end))
    return State(customers, orders, lines, contacts)


def add_order(orders: dict, lines: dict, new: tuple[Order, list[Line]]) -> None:
    order, of_order = new
    orders[order.id] = order
    lines.update({(line.order_id, line.line): line for line in of_order})
