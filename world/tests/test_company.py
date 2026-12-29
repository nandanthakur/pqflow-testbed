import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone

from world.company import BERLIN, FIRST_DAY, days


class Company(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.second = days(seed=1, last=1)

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

    def test_some_orders_have_another_date_in_utc(self):
        orders = self.second.orders.values()
        self.assertTrue([o for o in orders if o.ordered_at.date() != o.ordered_at.astimezone(BERLIN).date()])
