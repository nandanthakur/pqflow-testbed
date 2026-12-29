import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.carrier import journey
from world.company import Line, Order, State
from world.payments import Payments

NOON = datetime(2026, 6, 10, 12, tzinfo=timezone.utc)
JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
FIRST_OF_JULY = date(2026, 7, 1)


def state(orders: dict[int, str], changed: datetime = NOON) -> State:
    return State(
        {},
        {n: Order(n, None, status, NOON, changed) for n, status in orders.items()},
        {(n, 1): Line(n, 1, "HO-0001", 2, Decimal("9.99"), 5) for n in orders},
        {},
    )


def comes_back(wanted: bool) -> int:
    """An order whose parcel does or doesn't."""
    return next(n for n in range(1, 999) if (journey(1, n, NOON.date())[1][1].code == "RET") == wanted)


class ThePayments(unittest.TestCase):
    def test_only_a_paid_order_has_a_payment(self):
        order = comes_back(False)
        found = Payments(1).work(JUNE, None, state({order: "paid", 1001: "open", 1002: "cancelled"}))
        self.assertEqual([(p.order_id, p.kind, p.amount) for p in found], [(order, "sales", Decimal("18.98"))])

    def test_who_cancels_gets_it_back_but_only_if_they_had_paid(self):
        order, payments = comes_back(False), Payments(1)
        june = state({order: "paid", 1001: "open"})
        payments.work(JUNE, None, june)
        july = state({order: "cancelled", 1001: "cancelled"}, datetime(2026, 7, 1, 9, tzinfo=timezone.utc))
        found = payments.work([FIRST_OF_JULY], june, july)
        self.assertEqual([(p.order_id, p.kind, p.amount) for p in found], [(order, "cancelled", Decimal("-18.98"))])

    def test_a_parcel_that_came_back_is_paid_back_once_also_when_the_order_is_cancelled_later(self):
        order, payments = comes_back(True), Payments(1)
        june = state({order: "paid"})
        self.assertEqual([p.kind for p in payments.work(JUNE, None, june)], ["sales", "returned"])
        july = state({order: "cancelled"}, datetime(2026, 7, 1, 9, tzinfo=timezone.utc))
        self.assertEqual(payments.work([FIRST_OF_JULY], june, july), [])
