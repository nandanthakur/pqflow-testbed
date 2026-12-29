import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.catalogue import ean
from world.company import Line, Order, State
from world.warehouse import TWICE_ON, Warehouse

DAYS = [date(2026, 5, 1) + timedelta(days=n) for n in range(60)]


def paid(orders: int) -> State:
    """Orders over some weeks, all for the same item, so that it runs out."""
    noon = datetime(2026, 5, 1, 12, tzinfo=timezone.utc)
    times = {n: noon + timedelta(days=n % 40) for n in range(1, orders + 1)}
    return State(
        {},
        {n: Order(n, None, "paid", time, time) for n, time in times.items()},
        {(n, 1): Line(n, 1, "HO-0007", 3, Decimal(1), 0) for n in times},
        {},
    )


class TheWarehouse(unittest.TestCase):
    def setUp(self):
        self.warehouse = Warehouse(1)
        self.warehouse.work(DAYS, paid(200))

    def test_the_stock_is_the_sum_of_the_movements_and_never_below_zero(self):
        stock = Counter()
        for movement in self.warehouse.movements:
            stock[movement.item] += movement.quantity
            self.assertGreaterEqual(stock[movement.item], 0)
        self.assertEqual(dict(stock), dict(self.warehouse.stock))

    def test_ships_each_parcel_once_and_takes_some_back(self):
        kinds = Counter(movement.kind for movement in self.warehouse.movements if movement.order_id)
        self.assertEqual(kinds["ship"], 200)
        self.assertGreater(kinds["return"], 0)

    def test_an_item_that_is_out_of_stock_has_no_row(self):
        self.warehouse.stock[ean("HO-0007")] = 0
        self.assertNotIn(ean("HO-0007"), [item for item, _ in self.warehouse.right()["stg_stock"]])

    def test_day_by_day_brings_the_same_as_all_at_once(self):
        other = Warehouse(1)
        for day in DAYS:
            other.work([day], paid(200))
        self.assertEqual(other.right(), self.warehouse.right())

    def test_a_box_that_was_noted_twice_is_there_once_the_day_after(self):
        numbers, stocks = [], []
        for day in (TWICE_ON - timedelta(days=1), TWICE_ON, TWICE_ON + timedelta(days=1)):
            self.warehouse.work([day], State({}, {}, {}, {}))
            numbers.append([movement.id for movement in self.warehouse.movements])
            stocks.append(dict(self.warehouse.stock))
        *_, box, again = numbers[1]
        self.assertEqual(again, box + 1)
        self.assertNotIn(again, numbers[2])
        self.assertEqual(len(numbers[2]), len(set(numbers[2])))
        moved = Counter()
        for movement in self.warehouse.movements:
            moved[movement.item] += movement.quantity
        self.assertEqual(moved, stocks[2])
