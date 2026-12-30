"""Billing: who pays for a membership, in a web API like Stripe's. Amounts are in cents, times in seconds since 1970."""

import random
from dataclasses import astuple, dataclass, field, replace
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from world import people
from world.carrier import in_utc
from world.company import BERLIN, State
from world.web import Answer, Api, seconds

STARTED = date(2026, 4, 1)  # the budget has memberships from this month on
PAGE = 100
NEW, LEAVING, CHANGING = 8, 2, 2  # a day
# The cents of a period, and its days.
PLANS = {"basic_monthly": (490, 30), "plus_monthly": (990, 30), "basic_yearly": (4_900, 365), "plus_yearly": (9_900, 365)}


@dataclass(frozen=True)
class Membership:
    id: str
    email: str
    name: str
    postcode: str
    plan: str
    status: str  # active or cancelled
    currency: str
    started_at: datetime
    ended_at: datetime | None


@dataclass(frozen=True)
class PlanChange:
    id: str
    membership_id: str
    from_plan: str
    to_plan: str
    effective_at: datetime  # before created_at: a change can be dated back
    created_at: datetime


@dataclass(frozen=True)
class Invoice:
    id: str
    membership_id: str
    cents: int
    currency: str
    period_start: date
    period_end: date  # the first day after it
    created_at: datetime


@dataclass(frozen=True)
class Refund:
    id: str
    invoice_id: str
    cents: int
    reason: str
    created_at: datetime


@dataclass
class Billing:
    seed: int
    memberships: dict[str, Membership] = field(default_factory=dict)
    changes: dict[str, PlanChange] = field(default_factory=dict)
    invoices: dict[str, Invoice] = field(default_factory=dict)
    refunds: dict[str, Refund] = field(default_factory=dict)
    about: dict[str, int] = field(default_factory=dict)  # the customer of a membership, which billing doesn't know
    refunded_from: dict[str, date] = field(default_factory=dict)  # by refund, which day it counts from. Billing doesn't say
    last_invoice: dict[str, Invoice] = field(default_factory=dict)  # by membership, for a whole period

    def work(self, days: list[date], now: State) -> None:
        """Invoice what is due, and let people come, change their plan and leave."""
        members = set(self.about.values())
        for day in (day for day in days if day >= STARTED):
            rng = random.Random(f"{self.seed} billing {day}")
            for key, invoice in list(self.last_invoice.items()):
                if invoice.period_end == day and self.memberships[key].status == "active":
                    self.invoice(self.memberships[key], day, at(day, 3, rng))
            active = [m.id for m in self.memberships.values() if m.status == "active"]
            for key in rng.sample(active, min(CHANGING, len(active))):
                self.change(rng, self.memberships[key], day)
            for key in rng.sample(active, min(LEAVING, len(active))):
                self.leave(rng, self.memberships[key], day)
            others = [
                customer
                for customer in now.customers.values()
                if customer.deleted_at is None
                and customer.updated_at.astimezone(BERLIN).date() < day
                and customer.id not in members
            ]
            for customer in rng.sample(others, min(NEW, len(others))):
                members.add(customer.id)
                currency = "CHF" if customer.country == "CH" else "EUR"
                key, start = f"mem_{len(self.memberships) + 1:05}", at(day, rng.randrange(8, 20), rng)
                plan = rng.choice(list(PLANS))
                self.about[key] = customer.id
                who = people.person(self.seed, people.person_of(self.seed, customer.id))
                by_hand = random.Random(f"{self.seed} {key}")
                email = who.other_email if by_hand.random() < 0.1 else customer.email
                name = people.typed_name(by_hand, who)
                self.memberships[key] = Membership(
                    key, email, name, who.postcode, plan, "active", currency, start, None
                )
                self.invoice(self.memberships[key], day, start)

    def invoice(self, membership: Membership, day: date, created_at: datetime) -> None:
        cents, length = PLANS[membership.plan]
        invoice = self.charge(membership, cents, day, day + timedelta(days=length), created_at)
        self.last_invoice[membership.id] = invoice

    def charge(self, membership: Membership, cents: int, start: date, end: date, created_at: datetime) -> Invoice:
        key = f"in_{len(self.invoices) + 1:06}"
        self.invoices[key] = Invoice(key, membership.id, cents, membership.currency, start, end, created_at)
        return self.invoices[key]

    def change(self, rng: random.Random, membership: Membership, day: date) -> None:
        """To the other plan of the same length, up to 20 days back. The rest of the period is charged or paid back."""
        name, length = membership.plan.split("_")
        plan = f"{'plus' if name == 'basic' else 'basic'}_{length}"
        invoice = self.last_invoice[membership.id]
        since = max(day - timedelta(days=rng.randrange(21)), invoice.period_start)
        created_at = at(day, 21, rng)
        key = f"chg_{len(self.changes) + 1:05}"
        effective_at = max(at(since, 0), membership.started_at)
        self.changes[key] = PlanChange(key, membership.id, membership.plan, plan, effective_at, created_at)
        difference = part(PLANS[plan][0] - PLANS[membership.plan][0], since, invoice)
        self.memberships[membership.id] = replace(membership, plan=plan)
        if difference > 0:
            self.charge(membership, difference, since, invoice.period_end, created_at)
        elif difference < 0:
            self.refund(invoice, -difference, "downgrade", since, created_at)

    def leave(self, rng: random.Random, membership: Membership, day: date) -> None:
        """Who paid for a year gets the rest back."""
        ended_at = at(day, 22, rng)
        self.memberships[membership.id] = replace(membership, status="cancelled", ended_at=ended_at)
        invoice = self.last_invoice[membership.id]
        rest = part(PLANS[membership.plan][0], day, invoice)
        if membership.plan.endswith("yearly") and rest > 0:
            self.refund(invoice, rest, "cancelled", day, ended_at)

    def refund(self, invoice: Invoice, cents: int, reason: str, since: date, created_at: datetime) -> None:
        key = f"re_{len(self.refunds) + 1:05}"
        self.refunded_from[key] = since
        self.refunds[key] = Refund(key, invoice.id, cents, reason, created_at)

    def right(self) -> dict[str, list[tuple]]:
        """The rows of the staging models, amounts in whole units."""
        return {
            "stg_memberships": [astuple(membership) for membership in self.memberships.values()],
            "stg_plan_changes": [(*astuple(change), seconds(change.created_at)) for change in self.changes.values()],
            "stg_membership_invoices": [
                (i.id, i.membership_id, units(i.cents), i.currency, i.period_start, i.period_end, i.created_at)
                + (seconds(i.created_at),)
                for i in self.invoices.values()
            ],
            "stg_refunds": [
                (r.id, r.invoice_id, units(r.cents), r.reason, r.created_at, seconds(r.created_at))
                for r in self.refunds.values()
            ],
        }


def at(day: date, hour: int, rng: random.Random | None = None) -> datetime:
    """A time on that day in Berlin, in UTC without a zone."""
    minute, second = (rng.randrange(60), rng.randrange(60)) if rng else (0, 0)
    return in_utc(datetime.combine(day, time(hour, minute, second), BERLIN))


def part(cents: int, since: date, invoice: Invoice) -> int:
    """The share of the days of the period that are left, rounded to a cent towards zero."""
    left, whole = (invoice.period_end - since).days, (invoice.period_end - invoice.period_start).days
    return int(Decimal(cents * left) / whole)


def units(cents: int) -> Decimal:
    return Decimal(cents) / 100


class BillingApi(Api):
    """Lists of 100 rows, the newest first, like Stripe's."""

    def __init__(self, billing: Billing, port: int = 0) -> None:
        super().__init__(port)
        self.billing = billing
        self.is_down = False

    def answer(self, path: str, query: dict[str, str]) -> Answer:
        if self.is_down:
            return 503, {"error": "down for maintenance"}
        billing = self.billing
        lists = {
            "/v1/memberships": (billing.memberships, membership_json),
            "/v1/plan_changes": (billing.changes, change_json),
            "/v1/invoices": (billing.invoices, invoice_json),
            "/v1/refunds": (billing.refunds, refund_json),
        }
        if path not in lists:
            return 404, {"error": "no such list"}
        rows, as_json = lists[path]
        found = [as_json(row) for row in reversed(rows.values())]
        if "created[gte]" in query:
            found = [row for row in found if row["created"] >= int(query["created[gte]"])]
        if "starting_after" in query:
            found = found[[row["id"] for row in found].index(query["starting_after"]) + 1 :]
        return 200, {"object": "list", "data": found[:PAGE], "has_more": len(found) > PAGE}


def membership_json(m: Membership) -> dict:
    return {
        "id": m.id,
        "customer": {"email": m.email, "name": m.name, "address": {"postal_code": m.postcode}},
        "plan": m.plan,
        "status": m.status,
        "currency": m.currency.lower(),
        "created": seconds(m.started_at),
        "ended": m.ended_at and seconds(m.ended_at),
    }


def change_json(c: PlanChange) -> dict:
    data = {"membership": c.membership_id, "from": c.from_plan, "to": c.to_plan, "effective": seconds(c.effective_at)}
    return {"id": c.id, "created": seconds(c.created_at), "data": data}


def invoice_json(i: Invoice) -> dict:
    return {
        "id": i.id,
        "created": seconds(i.created_at),
        "membership": i.membership_id,
        "amount": i.cents,
        "currency": i.currency.lower(),
        "period": {"start": str(i.period_start), "end": str(i.period_end)},
    }


def refund_json(r: Refund) -> dict:
    return {
        "id": r.id,
        "created": seconds(r.created_at),
        "invoice": r.invoice_id,
        "amount": r.cents,
        "reason": r.reason,
    }
