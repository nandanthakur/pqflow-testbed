import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from world.answers import euros, revenue_per_day, segments
from world.company import Contact, Customer, Line, Order, State
from world.identity import CRM, STORE

MAY = datetime(2026, 5, 1, 10, tzinfo=timezone.utc)
JUNE = datetime(2026, 6, 1, 10, tzinfo=timezone.utc)


def state(customers=(), orders=(), lines=(), contacts=()) -> State:
    return State(
        {c.id: c for c in customers},
        {o.id: o for o in orders},
        {(line.order_id, line.line): line for line in lines},
        {c.id: c for c in contacts},
    )


class Segments(unittest.TestCase):
    ANNA = Customer(1, "anna@example.com", "DE", MAY)
    # Two contacts of the same person.
    PERSONS = {STORE + 1: STORE + 1, CRM + 1: STORE + 1, CRM + 2: STORE + 1}

    def test_the_contact_that_changed_last_counts(self):
        contacts = [Contact(1, "a@example.com", "club", JUNE), Contact(2, "b@example.com", "private", MAY)]
        self.assertEqual(segments(state([self.ANNA], contacts=contacts), self.PERSONS), {1: "club"})

    def test_of_two_that_changed_together_the_higher_number_counts(self):
        contacts = [Contact(1, "a@example.com", "club", MAY), Contact(2, "b@example.com", "private", MAY)]
        self.assertEqual(segments(state([self.ANNA], contacts=contacts), self.PERSONS), {1: "private"})

    def test_a_customer_without_a_contact_is_unknown(self):
        self.assertEqual(segments(state([self.ANNA]), {STORE + 1: STORE + 1}), {1: "unknown"})


class RevenuePerDay(unittest.TestCase):
    def test_rounds_each_line_and_leaves_out_cancelled_orders(self):
        orders = [Order(1, None, "paid", MAY, MAY), Order(2, None, "cancelled", MAY, MAY)]
        # 0.10 less 5% is 0.095, so 0.10 for each line. Rounded together it would be 0.19.
        lines = [Line(1, n, "HO-0001", 1, Decimal("0.10"), 5) for n in (1, 2)]
        lines.append(Line(2, 1, "HO-0001", 1, Decimal("9.00"), 0))
        found = revenue_per_day(state(orders=orders, lines=lines), {})
        self.assertEqual(found, {(date(2026, 5, 1), "guest"): (1, Decimal("0.20"))})

    def test_a_voucher_is_split_over_the_lines_by_what_they_cost(self):
        order = Order(1, None, "paid", MAY, MAY, Decimal(5))
        lines = [Line(1, 1, "A", 1, Decimal(20), 50), Line(1, 2, "B", 1, Decimal(10), 0), Line(1, 3, "C", 1, Decimal(10), 0)]
        found = euros(state(orders=[order], lines=lines))
        # Of 1.666... each, the sums so far are 1.67, 3.33 and 5.
        self.assertEqual([share for _, share in found.values()], [Decimal("1.67"), Decimal("1.66"), Decimal("1.67")])
        self.assertEqual([amount for amount, _ in found.values()], [Decimal("8.33"), Decimal("8.34"), Decimal("8.33")])

    def test_the_day_is_the_one_in_berlin(self):
        late = datetime(2026, 5, 1, 22, 30, tzinfo=timezone.utc)
        found = revenue_per_day(
            state(orders=[Order(1, None, "paid", late, late)], lines=[Line(1, 1, "HO-0001", 1, Decimal("1.00"), 0)]), {}
        )
        self.assertEqual(list(found), [(date(2026, 5, 2), "guest")])

    def test_an_order_of_a_deleted_customer_stays_as_unknown(self):
        gone = Customer(1, "a@example.com", "DE", JUNE, JUNE)
        found = revenue_per_day(
            state([gone], [Order(1, 1, "paid", MAY, MAY)], [Line(1, 1, "HO-0001", 2, Decimal("3.00"), 0)]),
            {STORE + 1: STORE + 1},
        )
        self.assertEqual(found, {(date(2026, 5, 1), "unknown"): (1, Decimal("6.00"))})
