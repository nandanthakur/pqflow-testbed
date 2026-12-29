"""The money of the store: what customers paid, and what they got back."""

from collections import defaultdict
from dataclasses import astuple, dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal

from world.answers import euros
from world.carrier import journey
from world.company import BERLIN, State


@dataclass(frozen=True)
class Payment:
    id: int
    order_id: int
    kind: str  # sales, or why it was paid back: cancelled, returned
    amount: Decimal  # below zero when it is paid back
    paid_at: datetime  # with a zone, as all times of the store


@dataclass
class Payments:
    seed: int
    all: list[Payment] = field(default_factory=list)
    refunded: set[int] = field(default_factory=set)

    def work(self, days: list[date], before: State | None, now: State) -> list[Payment]:
        """What was paid on these days. An order is paid back once, for what happened first."""
        amounts = defaultdict(Decimal)
        for line in now.lines.values():
            amounts[line.order_id] += euros(line)
        old, wanted = before.orders if before else {}, set(days)
        sales, refunds = [], []
        for order in now.orders.values():
            if order.id not in old and order.status == "paid":
                sales.append((order.ordered_at, order.id, "sales"))
            elif order.status == "cancelled" and order.id in old and old[order.id].status == "paid":
                refunds.append((order.updated_at, order.id, "cancelled"))
        # As the carrier, who has what was paid by the evening before.
        for order in (before or now).orders.values():
            if order.status == "paid":
                for event in journey(self.seed, order.id, order.ordered_at.astimezone(BERLIN).date())[1]:
                    if event.code == "RET" and event.happened_at.date() in wanted:
                        refunds.append((event.happened_at.replace(tzinfo=timezone.utc), order.id, "returned"))
        first = {}
        for paid_at, order_id, kind in sorted(refunds):
            if order_id not in self.refunded:
                self.refunded.add(order_id)
                first[order_id] = (paid_at, order_id, kind)
        new = []
        for paid_at, order_id, kind in sorted(sales + list(first.values())):
            amount = amounts[order_id] if kind == "sales" else -amounts[order_id]
            new.append(Payment(len(self.all) + len(new) + 1, order_id, kind, amount, paid_at))
        self.all += new
        return new

    def right(self) -> dict[str, list[tuple]]:
        """The rows of the staging model, in UTC."""
        return {"stg_store_payments": [(*astuple(p)[:-1], in_utc(p.paid_at)) for p in self.all]}


def in_utc(time: datetime) -> datetime:
    return time.astimezone(timezone.utc).replace(tzinfo=None)
