import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from world.billing import Billing, Invoice
from world.company import Customer, Line, Order, State
from world.answers import RELEASED_ON
from world.dimensions import Dimensions
from world.finance import Finance
from world.money import charges, ledger, ledger_check, net_revenue, order_lines, orders
from world.office import Rates
from world.payments import Payment, Payments

DAY, NEXT = date(2026, 6, 10), date(2026, 6, 11)
NOON = datetime(2026, 6, 10, 10)
EVENING = datetime(2026, 6, 10, 19)  # 21:00 in Berlin


def zoned(time: datetime) -> datetime:
    return time.replace(tzinfo=timezone.utc)


def bought(status: str = "paid") -> State:
    order = Order(1, 7, status, zoned(NOON), zoned(EVENING))
    return State({}, {1: order}, {(1, 1): Line(1, 1, "HO-0001", 1, Decimal(20), 0)}, {})


def paid(*kinds: str) -> Payments:
    times = zip(kinds, (NOON, EVENING))
    return Payments(
        1, [Payment(n, 1, kind, Decimal(20 if n == 1 else -20), zoned(time)) for n, (kind, time) in enumerate(times, 1)]
    )


def booked(*amounts: tuple[date, str, int]) -> Finance:
    finance = Finance(1, Rates(1))
    for day, document, amount in amounts:
        finance.book(f"{document}-{day}", NOON, day, "1200", "4000", Decimal(amount), "EUR")
    return finance


class OrderLines(unittest.TestCase):
    def test_a_customer_who_moved_lived_at_the_old_place_when_they_ordered(self):
        dimensions, here = Dimensions(), Customer(7, "a@example.com", "DE", zoned(NOON), postcode="10115")
        for customer in (here, Customer(7, "a@example.com", "AT", zoned(EVENING), postcode="1010")):
            dimensions.see(0, State({7: customer}, {}, {}, {}), {})
        right = [(1, 1, DAY, 7, "DE", "10115", "HO-0001", 1, Decimal(20), Decimal(0))]
        self.assertEqual(order_lines(bought(), dimensions), right)


class TheLifeOfAnOrder(unittest.TestCase):
    PICKED_UP, BACK = ("N000000001", NOON, "PUP"), ("N000000001", EVENING, "RET")

    def test_fills_up(self):
        stages = [
            orders(bought(), payments, events)[0][2]
            for payments, events in ((paid(), []), (paid("sales"), []), (paid("sales"), [self.PICKED_UP]))
        ]
        self.assertEqual(stages, ["open", "paid", "sent"])

    def test_an_order_that_came_back_and_is_cancelled_later_is_cancelled_and_paid_back_once(self):
        payments = paid("sales", "returned")
        found = orders(bought("cancelled"), payments, [self.PICKED_UP, self.BACK])[0]
        self.assertEqual((found[2], *found[-3:]), ("cancelled", 20, 20, 20))


class TheLedger(unittest.TestCase):
    def test_what_is_posted_into_a_closed_month_counts_when_it_was_posted(self):
        finance = booked()
        for posted_at in (datetime(2026, 5, 31, 21), datetime(2026, 5, 31, 22)):  # the second is on 1 June in Berlin
            finance.book("FREIGHT-2026-05", posted_at, date(2026, 5, 31), "6000", "1600", Decimal(5), "EUR")
        self.assertEqual([row[6] for row in ledger(finance)[::2]], [date(2026, 5, 31), date(2026, 6, 1)])


class TheCheck(unittest.TestCase):
    def reasons(self, payments: Payments, billing: Billing, finance: Finance) -> list[tuple]:
        found = charges(NEXT, payments, billing, Rates(1))
        return [(day, kind, reason) for day, kind, *_, reason in ledger_check(found, finance)]

    def test_agrees(self):
        self.assertEqual(self.reasons(paid("sales"), Billing(1), booked((DAY, "SALES", 20))), [(DAY, "sales", "agrees")])

    def test_what_billing_makes_in_the_evening_is_missing_on_that_day_and_too_much_on_the_next(self):
        billing = Billing(1, invoices={"a": Invoice("a", "mem", 490, "EUR", DAY, DAY, EVENING)})
        found = self.reasons(paid(), billing, booked((NEXT, "MEMBER", Decimal("4.90"))))
        self.assertEqual(found, [(DAY, "memberships", "after 20:00"), (NEXT, "memberships", "after 20:00")])

    def test_a_day_that_finance_has_not_booked_yet_is_not_there(self):
        billing = Billing(1, invoices={"a": Invoice("a", "mem", 490, "EUR", DAY, DAY, EVENING)})
        found = self.reasons(paid("sales"), billing, booked((DAY, "SALES", 20)))
        self.assertEqual([day for day, *_ in found], [DAY, DAY])


class Charges(unittest.TestCase):
    def test_what_is_booked_tomorrow_has_the_rate_of_today_until_then(self):
        billing = Billing(1, invoices={"a": Invoice("a", "mem", 9_900, "CHF", DAY, DAY, EVENING)})
        today, tomorrow = (charges(day, paid(), billing, Rates(1))[0] for day in (DAY, NEXT))
        self.assertEqual((today.booked_on, today.booked_euros), (NEXT, today.euros))
        self.assertNotEqual(tomorrow.booked_euros, tomorrow.euros)


class NetRevenue(unittest.TestCase):
    def test_what_is_paid_back_counts_on_the_day_it_is_paid_back(self):
        found = charges(NEXT, paid("sales", "returned"), Billing(1), Rates(1))
        self.assertEqual(net_revenue(found, NEXT), [(DAY, 20, 0, -20, 0, 0, 0)])
        self.assertEqual(net_revenue(found, RELEASED_ON), [(DAY, 20, 0, -20, 0, 0, 0, -20)])
