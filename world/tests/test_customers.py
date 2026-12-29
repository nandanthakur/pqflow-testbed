import unittest
from datetime import date, datetime
from decimal import Decimal

from world.customers import right, scored, segment
from world.identity import BILLING, STORE, SUPPORT

TODAY = date(2026, 6, 30)


def order(number: int, customer: int | None, paid: int, refunded: int = 0) -> tuple:
    return (number, customer, "paid", datetime(2026, 6, number, 22, 30), None, Decimal(paid), Decimal(refunded))


class Scores(unittest.TestCase):
    def test_five_parts_and_the_lower_ones_have_more(self):
        found = scored({person: person * 10 for person in range(1, 8)})
        self.assertEqual(list(found.values()), [1, 1, 2, 2, 3, 4, 5])

    def test_the_same_value_goes_by_the_number_of_the_person(self):
        self.assertEqual(scored({3: 1, 1: 1, 2: 1}), {1: 1, 2: 2, 3: 3})


class Segments(unittest.TestCase):
    def test_the_first_that_fits(self):
        recent, long_ago = [date(2026, 6, 1)], [date(2025, 6, 1)]
        cases = [
            ("no order", [], None, None),
            ("best", recent, 4, 4),
            ("new", recent, 5, 1),
            ("at risk", long_ago * 3, 2, 4),
            ("asleep", long_ago, 1, 3),
            ("loyal", recent * 2, 3, 3),
            ("occasional", recent * 2, 5, 2),
        ]
        for name, days, recency, frequency in cases:
            self.assertEqual(segment(TODAY, days, recency, frequency), name)

    def test_new_is_for_less_than_90_days(self):
        found = [segment(TODAY, [date(2026, 4, day)], 5, 1) for day in (1, 2)]
        self.assertEqual(found, ["occasional", "new"])


class APerson(unittest.TestCase):
    def test_a_visit_of_a_customer_whom_the_store_does_not_have_yet_is_with_nobody(self):
        models = dict.fromkeys(["fct_orders", "fct_membership_months", "stg_tickets"], [])
        models["fct_sessions"] = [("a", "v", 9, True, None, None, TODAY)]
        models["dim_person"] = [(1, "Anna", None, None, None, 1, 0, 0, 0)]
        self.assertEqual(right(TODAY, {STORE + 1: 1}, models)["rep_customers"][0][8:10], (0, None))

    def test_has_everything_from_all_systems(self):
        persons = {STORE + 1: 1, STORE + 2: 1, BILLING + 7: 1, SUPPORT + 5: 1, SUPPORT + 6: 1, STORE + 3: 3}
        models = {
            "fct_orders": [order(1, 1, 100), order(2, 2, 50), order(3, 1, 80, 80), order(4, None, 70)],
            "fct_sessions": [("a", "v", 1, True, None, None, date(2026, 6, 9)), ("b", "w", None, False, None, None, TODAY)],
            "fct_membership_months": [
                (date(2026, 5, 1), "mem_0007", "basic", Decimal("9.90")),
                (date(2026, 6, 1), "mem_0007", "basic", Decimal("4.90")),
            ],
            "stg_tickets": [(5, "", "", "", "open"), (6, "", "", "", "solved")],
            "dim_person": [(1, "Anna", "a@example.com", None, "10115", 2, 1, 0, 2), (3, "Ben", None, None, None, 1, 0, 0, 0)],
        }
        anna, ben = right(TODAY, persons, models)["rep_customers"]
        # 22:30 in UTC is the next day in Berlin.
        self.assertEqual(anna[4:8], (2, Decimal(150), date(2026, 6, 2), date(2026, 6, 3)))
        self.assertEqual(anna[8:13], (1, date(2026, 6, 9), Decimal("4.90"), 2, 1))
        self.assertEqual(ben[4:], (0, 0, None, None, 0, None, 0, 0, 0, None, None, None, "no order"))
