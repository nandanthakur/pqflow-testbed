import unittest
from datetime import date
from decimal import Decimal

from check.play import Failed, as_report, differences

DAY = date(2026, 7, 1)
RIGHT = {(DAY, "club"): (2, Decimal("5.00")), (DAY, "guest"): (1, Decimal("1.00"))}


class Comparison(unittest.TestCase):
    def test_equal_reports_have_no_differences(self):
        self.assertEqual(differences(RIGHT, dict(RIGHT)), [])

    def test_names_a_missing_a_wrong_and_an_extra_row(self):
        found = {(DAY, "club"): (2, Decimal("5.01")), (DAY, "private"): (1, Decimal("1.00"))}
        self.assertEqual(
            differences(RIGHT, found),
            [
                "2026-07-01 club: 2 orders, 5.01 euros, right is 2 orders, 5.00 euros",
                "2026-07-01 guest: no row, right is 1 orders, 1.00 euros",
                "2026-07-01 private: 1 orders, 1.00 euros, right is no row",
            ],
        )

    def test_a_row_that_comes_twice_is_an_error(self):
        with self.assertRaises(Failed):
            as_report([(DAY, "club", 1, Decimal("1.00"))] * 2)
