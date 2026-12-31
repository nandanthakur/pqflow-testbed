import unittest
from datetime import date
from decimal import Decimal

from world.answers import RELEASED_ON
from world.catalogue import ean
from world.shelves import by_revenue, result, right

TODAY = date(2026, 6, 30)


def sold(sku: str, day: date, pieces: int, euros: int) -> tuple:
    return (1, 1, sku, pieces, day, None, Decimal(euros), Decimal(1), None, None)


class SlowStock(unittest.TestCase):
    def test_the_result_changes_after_120_and_before_14_days(self):
        found = [result(1, days, TODAY) for days in (13, 14, 120, 121, None)]
        self.assertEqual(found, ["order soon", "fine", "fine", "slow", "does not sell"])
        self.assertEqual(result(0, None, TODAY), "nothing there")

    def test_since_the_release_an_item_is_slow_after_90_days(self):
        self.assertEqual([result(1, days, RELEASED_ON) for days in (90, 91)], ["fine", "slow"])

    def test_a_until_80_percent_and_b_until_95(self):
        found = by_revenue({name: Decimal(euros) for name, euros in dict(rope=5, tent=70, lamp=10, stove=15).items()})
        self.assertEqual(found, {"tent": "A", "stove": "A", "lamp": "B", "rope": "C"})

    def test_only_the_last_90_days_say_how_fast_it_sells(self):
        stock = [(date(2026, 6, 29), ean("HO-0001"), 99, Decimal(99))]
        stock += [(TODAY, ean(sku), 10, Decimal(50)) for sku in ("HO-0001", "HO-0002", "HO-0003")]
        lines = [
            sold("HO-0001", date(2026, 4, 2), 3, 30),  # the first of the 90 days
            sold("HO-0001", date(2026, 4, 1), 5, 50),
            sold("HO-0002", date(2026, 4, 1), 5, 50),
        ]
        rows = right({"fct_daily_stock": stock, "fct_shipped_lines": lines}, TODAY)["rep_slow_stock"]
        self.assertEqual([row[1:] for row in rows], [
            (10, 50, date(2026, 4, 2), 3, 30, "A", 300, "slow"),
            (10, 50, date(2026, 4, 1), 0, 0, "C", None, "does not sell"),
            (10, 50, None, 0, 0, "C", None, "does not sell"),
        ])
