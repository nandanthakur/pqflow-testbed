"""Halden Outdoor: what is in each system at the end of each day, made from a seed.

All times are in UTC here. What a system does with them, such as the store's local times, is up to its loader.
"""

import random
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from world import people

BERLIN = ZoneInfo("Europe/Berlin")
OPENED = datetime(2025, 1, 1, tzinfo=BERLIN)
# Day 0 is all of the time before this; day 1 is the day that starts here.
FIRST_DAY = datetime(2026, 7, 1, tzinfo=BERLIN)

CUSTOMERS, ORDERS = 5_000, 20_000
# What happens once. Every day has late, changed and deleted rows too: these make sure of the cases that are hard.
MOVING_DAY, STRANGER_DAY, LATE_REFUND_DAY, BACKFILL_DAY = 3, 4, 8, 14
CORRECTED = [date(2026, 6, day) for day in (10, 11, 12)]  # on BACKFILL_DAY
DAYS_UNTIL_REFUND = 45
NEW_CUSTOMERS = 10  # a day
COUNTRIES = ["DE", "DE", "DE", "AT", "CH", "NL"]
VOUCHERS = [Decimal(5), Decimal(10), Decimal(20)]
SEGMENTS = ["private", "private", "private", "business", "club"]


@dataclass(frozen=True)
class Customer:
    id: int
    email: str
    country: str
    updated_at: datetime
    deleted_at: datetime | None = None
    name: str = ""
    phone: str | None = None  # not everyone wants to say
    postcode: str = ""


@dataclass(frozen=True)
class Order:
    id: int
    customer_id: int | None  # None: a guest
    status: str
    ordered_at: datetime
    updated_at: datetime
    voucher: Decimal = Decimal(0)  # euros less for the whole order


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
    name: str = ""
    phone: str | None = None


@dataclass(frozen=True)
class State:
    """Everything that the systems hold at the end of a day, by key."""

    customers: dict[int, Customer]
    orders: dict[int, Order]
    lines: dict[tuple[int, int], Line]
    contacts: dict[int, Contact]
    # The customer that a contact is about, which no system says.
    about: dict[int, int] = field(default_factory=dict)


def days(seed: int, last: int) -> list[State]:
    """The states at the end of day 0, 1, ... `last`. The same seed gives the same company."""
    rng = random.Random(seed)
    states = [first_state(rng, seed)]
    for number in range(1, last + 1):
        states.append(next_state(rng, seed, states[-1], number))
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


def new_customer(rng: random.Random, seed: int, number: int, start: datetime, end: datetime) -> Customer:
    """They type their own name, so it is right."""
    who = people.person(seed, people.person_of(seed, number))
    by_hand = random.Random(f"{seed} customer {number}")
    country = rng.choice(COUNTRIES)
    phone = people.typed_phone(by_hand, who, country) if by_hand.random() < 0.7 else None
    email, name = f"person{number}@example.com", f"{who.first} {who.last}"
    return Customer(number, email, country, moment(rng, start, end), None, name, phone, who.postcode)


def new_contact(
    rng: random.Random, seed: int, number: int, customer: Customer, start: datetime, end: datetime
) -> Contact:
    """The CRM's people type it by hand, so the address has capitals and spaces, or is another one of the same person."""
    who = people.person(seed, people.person_of(seed, customer.id))
    by_hand = random.Random(f"{seed} contact {number}")
    known = by_hand.choices([customer.email, who.other_email, people.NO_EMAIL], [83, 16, 1])[0]
    said = people.typed_phone(by_hand, who, customer.country)
    phone = by_hand.choices([said, None, people.NO_PHONE], [80, 18, 2])[0]
    email = rng.choice([known, known.upper(), f" {known.capitalize()} "])
    segment, updated_at = rng.choice(SEGMENTS), moment(rng, start, end)
    return Contact(number, email, segment, updated_at, people.typed_name(by_hand, who), phone)


def new_order(
    rng: random.Random, seed: int, number: int, customers: list[int], start: datetime, end: datetime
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
    return Order(number, customer, status, ordered_at, ordered_at, voucher(seed, number, lines)), lines


def voucher(seed: int, number: int, lines: list[Line]) -> Decimal:
    """One order in eight has one. It needs an order of four times its value, so nothing is ever free."""
    dice = random.Random(f"{seed} voucher {number}")
    value = dice.choice(VOUCHERS) if dice.random() < 0.125 else Decimal(0)
    return value if sum(line.quantity * line.unit_price for line in lines) >= 4 * value else Decimal(0)


def first_state(rng: random.Random, seed: int) -> State:
    customers = {n: new_customer(rng, seed, n, OPENED, FIRST_DAY) for n in range(1, CUSTOMERS + 1)}
    for n in rng.sample(sorted(customers), CUSTOMERS // 50):
        deleted_at = moment(rng, customers[n].updated_at, FIRST_DAY)
        customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
    # Not everyone is in the CRM, and some are there two or three times.
    known = rng.sample(sorted(customers), CUSTOMERS * 7 // 10)
    about = dict(enumerate(known + rng.sample(known, len(known) // 10) + rng.sample(known, len(known) // 20), start=1))
    contacts = {n: new_contact(rng, seed, n, customers[c], OPENED, FIRST_DAY) for n, c in about.items()}
    orders, lines = {}, {}
    for n in range(1, ORDERS + 1):
        add_order(orders, lines, new_order(rng, seed, n, list(customers), OPENED, FIRST_DAY))
    return State(customers, orders, lines, contacts, about)


def next_state(rng: random.Random, seed: int, before: State, number: int) -> State:
    """A normal day: new people and orders, and changes to some that were there."""
    start, end = FIRST_DAY + timedelta(days=number - 1), FIRST_DAY + timedelta(days=number)
    customers, contacts = dict(before.customers), dict(before.contacts)
    orders, lines, about = dict(before.orders), dict(before.lines), dict(before.about)

    here = [n for n, customer in customers.items() if customer.deleted_at is None]
    for n in rng.sample(here, 5):
        deleted_at = moment(rng, start, end)
        customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
    for n in range(len(customers) + 1, len(customers) + 1 + NEW_CUSTOMERS):
        customers[n] = new_customer(rng, seed, n, start, end)

    # Some move, and some only have a new phone. With dice of their own, so that everything else stays as it was.
    dice = random.Random(f"{seed} moves {number}")
    changing = dice.sample([n for n, customer in before.customers.items() if customers[n].deleted_at is None], 20)
    for n in changing[:10]:
        home = {"country": dice.choice(COUNTRIES), "postcode": f"{dice.randrange(1_000, 99_999):05}"}
        customers[n] = replace(customers[n], updated_at=moment(dice, start, end), **home)
    for n in changing[10:]:
        phone = f"+49 1{dice.randrange(50, 80)} {dice.randrange(10**7):07}"
        customers[n] = replace(customers[n], updated_at=moment(dice, start, end), phone=phone)

    for n in rng.sample(sorted(contacts), 20):
        segment = rng.choice([other for other in SEGMENTS if other != contacts[n].segment])
        contacts[n] = replace(contacts[n], segment=segment, updated_at=moment(rng, start, end))
    for n in range(len(contacts) + 1, len(contacts) + 11):
        about[n] = rng.choice(here)
        contacts[n] = new_contact(rng, seed, n, customers[about[n]], start, end)

    # Orders of any age: a report that only looks at new days misses them.
    for n in rng.sample([n for n, order in orders.items() if order.status != "cancelled"], 25):
        orders[n] = replace(orders[n], status="cancelled", updated_at=moment(rng, start, end))
    for n in range(len(orders) + 1, len(orders) + 41):
        add_order(orders, lines, new_order(rng, seed, n, list(customers), start, end))
    now = State(customers, orders, lines, contacts, about)
    if number == MOVING_DAY:
        move_between_two_orders(seed, before, now, start)
    if number == STRANGER_DAY:
        who = stranger(now)
        place_order(random.Random(f"{seed} stranger"), seed, now, who.id, who.updated_at + timedelta(minutes=1))
    if number == STRANGER_DAY + 1:
        # One of today's new contacts is about them, so their order gets another segment.
        who, contact = stranger(before), max(contacts)
        about[contact] = who.id
        new = new_contact(random.Random(f"{seed} stranger in the CRM"), seed, contact, who, start, end)
        contacts[contact] = replace(new, email=who.email)
    if number == LATE_REFUND_DAY:
        refund_late(seed, now, start)
    if number == BACKFILL_DAY:
        find_the_guests(seed, now)
    return now


def move_between_two_orders(seed: int, before: State, now: State, start: datetime) -> None:
    """One order goes to the old address and one to the new, on the same day."""
    dice = random.Random(f"{seed} moves between two orders")
    here = [n for n, c in before.customers.items() if c == now.customers[n] and c.deleted_at is None and c.country == "DE"]
    who = dice.choice(here)
    for hour in (9, 18):
        place_order(dice, seed, now, who, start + timedelta(hours=hour))
    moved_at = start + timedelta(hours=12)
    now.customers[who] = replace(now.customers[who], country="AT", postcode="1010", updated_at=moved_at)


def stranger(state: State) -> Customer:
    """Of the customers who were new on STRANGER_DAY the first one, who orders at once. The CRM hears of them a day later."""
    return min(list(state.customers.values())[-NEW_CUSTOMERS:], key=lambda customer: customer.updated_at)


def refund_late(seed: int, now: State, start: datetime) -> None:
    day = (start - timedelta(days=DAYS_UNTIL_REFUND)).date()
    of_day = [o for o in now.orders.values() if o.status == "paid" and o.ordered_at.astimezone(BERLIN).date() == day]
    order = random.Random(f"{seed} late refund").choice(of_day)
    now.orders[order.id] = replace(order, status="cancelled", updated_at=start + timedelta(hours=11))


def find_the_guests(seed: int, now: State) -> None:
    """For three days the store has saved everybody as a guest who paid with a new button. Somebody puts the customers in with a
    script, which leaves updated_at as it was."""
    dice = random.Random(f"{seed} guests")
    here = [n for n, customer in now.customers.items() if customer.deleted_at is None]
    for order in list(now.orders.values()):
        is_guest = order.customer_id is None and order.status != "cancelled"
        if is_guest and order.ordered_at.astimezone(BERLIN).date() in CORRECTED:
            now.orders[order.id] = replace(order, customer_id=dice.choice(here))


def as_placed(states: list[State]) -> dict[int, Order]:
    """All orders until the last day, each with the customer whom the store knew at first: what the tracker saw stays so."""
    first = {}
    for state in states:
        for number, order in state.orders.items():
            first.setdefault(number, order.customer_id)
    return {number: replace(order, customer_id=first[number]) for number, order in states[-1].orders.items()}


def place_order(rng: random.Random, seed: int, now: State, customer: int, at: datetime) -> None:
    number = max(now.orders) + 1
    order, lines = new_order(rng, seed, number, [customer], at, at + timedelta(minutes=1))
    add_order(now.orders, now.lines, (replace(order, customer_id=customer, status="paid"), lines))


def add_order(orders: dict, lines: dict, new: tuple[Order, list[Line]]) -> None:
    order, of_order = new
    orders[order.id] = order
    lines.update({(line.order_id, line.line): line for line in of_order})
