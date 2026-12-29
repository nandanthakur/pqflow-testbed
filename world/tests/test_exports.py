import unittest
from datetime import date
from decimal import Decimal

from world.company import State
from world.exports import Segments, as_text, from_csv, right
from world.identity import CRM

DAY = date(2026, 7, 1)


def line(order: int, number: int, country: str | None, euros: str) -> tuple:
    return (order, number, DAY, 1, country, None, "HO-0001", 1, Decimal(euros), Decimal(0))


def order(number: int, paid: int, refunded: int = 0) -> tuple:
    return (number, 1, "paid", Decimal(paid), Decimal(refunded))


class Files(unittest.TestCase):
    def test_a_country_has_its_orders_that_were_paid_and_kept(self):
        found = right({
            "fct_orders": [order(1, 5), order(2, 5), order(3, 5, 5), order(4, 0), order(5, 5)],
            "fct_order_lines": [
                line(2, 1, "AT", "1.10"), line(2, 2, "AT", "2.20"), line(1, 1, "AT", "5.00"),
                line(3, 1, "AT", "5"), line(4, 1, "AT", "5"), line(5, 1, None, "5"),
            ],
        })
        self.assertEqual([(row[0], str(row[-1])) for row in found["export_orders_at"]], [(1, "5.00"), (2, "3.30")])
        self.assertEqual((found["export_orders_ch"], len(found["export_orders"])), ([], 2))

    def test_the_text_of_a_file(self):
        body = b"order_id;ordered_on;country;postcode;amount\n1;2026-07-01;AT;;5.00\n"
        self.assertEqual(from_csv(body), as_text([(1, DAY, "AT", None, Decimal("5.00"))]))
        with self.assertRaisesRegex(RuntimeError, "header"):
            from_csv(b"id\n1\n")


class TheCrm(unittest.TestCase):
    def test_has_to_know_only_what_changed(self):
        state = State({}, {}, {}, {1: None, 2: None})
        persons, segments = {CRM + 1: 10, CRM + 2: 20}, Segments()
        days = [[(10, "new"), (20, "best")], [(10, "loyal"), (20, "best")], [(10, "loyal"), (20, "best")]]
        self.assertEqual([segments.see(day, state, persons, rows) for day, rows in enumerate(days)], [2, 1, 0])
        self.assertEqual(segments.now, {1: "loyal", 2: "best"})
        segments.forget([1])
        self.assertEqual(segments.now, {2: "best"})
        self.assertEqual(segments.changes, [(1, "new", 0), (2, "best", 0), (1, "loyal", 1)])
