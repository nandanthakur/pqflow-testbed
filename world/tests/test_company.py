import unittest
from collections import Counter
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from world.company import (
    BACKFILL_DAY, BERLIN, CORRECTED, DAYS_UNTIL_REFUND, FIRST_DAY, LATE_REFUND_DAY, MOVING_DAY, STRANGER_DAY, as_placed,
    days, stranger,
)


class Company(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nine = days(seed=1, last=9)
        cls.first, cls.second = cls.nine[:2]

    def test_the_same_seed_gives_the_same_company(self):
        self.assertEqual(days(seed=1, last=1), [self.first, self.second])

    def test_every_change_of_a_day_is_in_that_day(self):
        """Also over a change of the clocks: an incremental model misses a row that is older than the newest it has."""
        end = FIRST_DAY + timedelta(days=1)
        for name in ("customers", "orders", "contacts"):
            before, now = getattr(self.first, name), getattr(self.second, name)
            changed = [row for key, row in now.items() if before.get(key) != row]
            self.assertTrue(changed)
            self.assertLess(max(row.updated_at for row in before.values()), FIRST_DAY)
            self.assertGreaterEqual(min(row.updated_at for row in changed), FIRST_DAY)
            self.assertLess(max(row.updated_at for row in changed), end)

    def test_some_customers_move_and_some_only_have_a_new_phone(self):
        both = [(old, self.second.customers[n]) for n, old in self.first.customers.items()]
        moved = [new for old, new in both if (old.country, old.postcode) != (new.country, new.postcode)]
        called = [new for old, new in both if old.phone != new.phone]
        self.assertEqual((len(moved), len(called)), (10, 10))

    def test_nothing_happens_in_the_hour_that_comes_twice(self):
        start = datetime(2025, 10, 26, 0, tzinfo=timezone.utc)
        times = [order.ordered_at for order in self.second.orders.values()]
        self.assertFalse([time for time in times if start <= time < start + timedelta(hours=2)])

    def test_has_the_problems_that_the_models_must_solve(self):
        now = self.second
        emails = [contact.email.strip().lower() for contact in now.contacts.values()]
        self.assertLess(len(set(emails)), len(emails), "the same person twice")
        self.assertTrue([c for c in now.contacts.values() if c.email != c.email.strip().lower()])
        self.assertTrue([c for c in now.customers.values() if c.deleted_at])
        self.assertTrue([o for o in now.orders.values() if o.customer_id is None])
        old = [o for o in now.orders.values() if o != self.first.orders.get(o.id) and o.ordered_at < FIRST_DAY]
        self.assertEqual(len(old), 25, "orders of earlier days that were cancelled")

    def test_some_orders_have_a_voucher_and_none_is_free(self):
        costs = Counter()
        for line in self.second.lines.values():
            costs[line.order_id] += line.quantity * line.unit_price
        vouchers = {n: order.voucher for n, order in self.second.orders.items() if order.voucher}
        self.assertGreater(len(vouchers), len(self.second.orders) / 20)
        self.assertTrue(all(costs[n] >= 4 * voucher for n, voucher in vouchers.items()))

    def test_every_day_stays_in_its_order_when_something_special_happens(self):
        """Also on those days a change is newer than all of the day before, or pqflow would miss it."""
        states = self.nine
        for number, (before, now) in enumerate(zip(states, states[1:]), start=1):
            end = FIRST_DAY + timedelta(days=number)
            for name in ("customers", "orders", "contacts"):
                rows, old = getattr(now, name), getattr(before, name)
                times = [row.updated_at for key, row in rows.items() if old.get(key) != row]
                self.assertTrue(end - timedelta(days=1) <= min(times) <= max(times) < end, (number, name))

    def test_somebody_moves_between_two_orders_of_a_day(self):
        before, now = self.nine[MOVING_DAY - 1 : MOVING_DAY + 1]
        found = [
            c
            for n, c in now.customers.items()
            if n in before.customers and before.customers[n].country != c.country
            and {o.ordered_at < c.updated_at for o in now.orders.values() if o.customer_id == n and o.id not in before.orders}
            == {True, False}
        ]
        self.assertGreaterEqual(len(found), 1)

    def test_somebody_new_orders_a_day_before_the_crm_knows_them(self):
        now, later = self.nine[STRANGER_DAY : STRANGER_DAY + 2]
        who = stranger(now).id
        self.assertTrue([o for o in now.orders.values() if o.customer_id == who and o.status == "paid"])
        self.assertNotIn(who, now.about.values())
        self.assertIn(who, later.about.values())

    def test_an_order_is_refunded_after_45_days(self):
        before, now = self.nine[LATE_REFUND_DAY - 1 : LATE_REFUND_DAY + 1]
        day = (FIRST_DAY + timedelta(days=LATE_REFUND_DAY - 1 - DAYS_UNTIL_REFUND)).date()
        self.assertTrue([
            o for n, o in now.orders.items()
            if o.status == "cancelled" and o.ordered_at.astimezone(BERLIN).date() == day and before.orders[n].status == "paid"
        ])

    def test_some_orders_have_another_date_in_utc(self):
        orders = self.second.orders.values()
        self.assertTrue([o for o in orders if o.ordered_at.date() != o.ordered_at.astimezone(BERLIN).date()])


class Backfill(unittest.TestCase):
    def test_guests_of_three_days_in_june_turn_out_to_be_customers_and_nothing_says_when(self):
        states = days(1, BACKFILL_DAY)
        before, now = states[-2].orders, states[-1].orders
        found = {n: order for n, order in now.items() if n in before and before[n].customer_id != order.customer_id}
        self.assertGreater(len(found), 0)
        self.assertEqual({order.ordered_at.astimezone(BERLIN).date() for order in found.values()}, set(CORRECTED))
        for n, order in found.items():
            self.assertIsNone(before[n].customer_id)
            self.assertEqual(replace(order, customer_id=None), before[n])
        left = [o for o in now.values() if o.ordered_at.astimezone(BERLIN).date() in CORRECTED and o.status != "cancelled"]
        self.assertNotIn(None, {order.customer_id for order in left})
        # What the tracker saw then stays as it was.
        placed = as_placed(states)
        self.assertEqual({placed[n].customer_id for n in found}, {None})
        self.assertEqual({n: o for n, o in placed.items() if n not in found}, {n: o for n, o in now.items() if n not in found})
