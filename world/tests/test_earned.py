import unittest
from datetime import date, datetime
from decimal import Decimal

from world.billing import Billing, Invoice, Refund
from world.earned import right as right_by
from world.office import Rates

MARCH, LAST = date(2026, 3, 10), date(2026, 3, 11)


def billing(*documents: Invoice | Refund, since: date = LAST) -> Billing:
    found = Billing(1)
    for document in documents:
        if isinstance(document, Invoice):
            found.invoices[document.id] = document
        else:
            found.refunds[document.id], found.refunded_from[document.id] = document, since
    return found


def invoice(cents: int = 1000, made: date = MARCH, start: date = MARCH, end: date = date(2026, 3, 13)) -> Invoice:
    return Invoice("in_1", "mem_1", cents, "EUR", start, end, datetime(made.year, made.month, made.day, 10))


def refund(cents: int) -> Refund:
    return Refund("re_1", "in_1", cents, "cancelled", datetime(2026, 3, 11, 10))


def right(today: date, found: Billing) -> dict[str, list[tuple]]:
    return right_by(today, found, Rates(1))


def per_day(found: dict[str, list[tuple]]) -> list[Decimal]:
    return [euros for *_, euros in found["fct_earned_revenue"]]


class EarnedRevenue(unittest.TestCase):
    def test_a_period_is_earned_to_the_cent(self):
        self.assertEqual(per_day(right(LAST, billing(invoice()))), [Decimal("3.33"), Decimal("3.34"), Decimal("3.33")])

    def test_half_a_cent_is_rounded_up(self):
        found = per_day(right(LAST, billing(invoice(162, end=date(2026, 3, 22)))))
        # 0.81 after six days, and 0.945 after seven.
        self.assertEqual((sum(found[:6]), sum(found[:7])), (Decimal("0.81"), Decimal("0.95")))

    def test_what_is_dated_back_is_made_up_for_on_the_day_it_was_made(self):
        found = right(LAST, billing(invoice(start=date(2026, 3, 8), end=date(2026, 3, 12))))
        self.assertEqual(per_day(found), [Decimal("7.50"), Decimal("2.50")])

    def test_what_is_made_after_its_period_is_earned_at_once(self):
        found = right(LAST, billing(invoice(start=date(2026, 3, 1), end=date(2026, 3, 5))))
        self.assertEqual(per_day(found), [Decimal(10)])

    def test_after_a_refund_of_the_rest_nothing_is_deferred(self):
        found = right(LAST, billing(invoice(), refund(667)))
        self.assertEqual(
            found["rep_deferred_revenue"],
            [
                (MARCH, Decimal(10), Decimal(0), Decimal("3.33"), Decimal("6.67")),
                (LAST, Decimal(0), Decimal("-6.67"), Decimal(0), Decimal(0)),
            ],
        )
        self.assertEqual(found["rep_revenue_to_come"], [(date(2026, 3, 1), Decimal(0))])

    def test_what_is_deferred_is_still_to_come(self):
        found = right(LAST, billing(invoice()))
        self.assertEqual(found["rep_deferred_revenue"][-1][-1], Decimal("3.33"))
        self.assertEqual(found["rep_revenue_to_come"], [(date(2026, 3, 1), Decimal("3.33"))])
