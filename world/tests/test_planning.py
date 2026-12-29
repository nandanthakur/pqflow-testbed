import unittest
from datetime import date, datetime
from decimal import Decimal

from world.planning import right

JANUARY, FEBRUARY, MARCH = (date(2026, month, 1) for month in (1, 2, 3))


def posting(account: str, day: date, euros: str) -> tuple:
    return (1, "d", account, account[0], None, day, day, Decimal(euros), "EUR", Decimal(euros))


def report(today: date, account: str, *postings: tuple, sales: tuple = (), costs: tuple = ()) -> list[tuple]:
    """Of each month: actual, difference, percent, the budget and the actuals so far, and whether it is over."""
    budget = [(account, month, Decimal(100)) for month in (MARCH, JANUARY, FEBRUARY)]
    models = {"stg_budget": budget, "fct_ledger": postings, "stg_till_sales": sales, "stg_ad_costs": costs}
    return [tuple(value if value is None else str(value) for value in row[4:]) for row in right(today, models)["rep_budget"]]


class TheBudget(unittest.TestCase):
    def test_revenue_is_above_zero_and_months_to_come_are_empty(self):
        found = report(date(2026, 2, 10), "4000 Web store", posting("4000", JANUARY, "-120"), posting("4000", FEBRUARY, "-30.5"))
        self.assertEqual(found[0], ("120.00", "20.00", "120.0", "100", "120.00", "True"))
        self.assertEqual(found[1], ("30.50", "-69.50", "30.5", "200", "150.50", "False"))
        self.assertEqual(found[2], (None, None, None, "300", None, "False"))

    def test_a_month_in_which_nothing_happened_is_a_zero(self):
        self.assertEqual(report(date(2026, 1, 31), "6100 Rent")[0], ("0.00", "-100.00", "0.0", "100", "0.00", "True"))

    def test_shops_and_advertising_are_not_in_the_ledger(self):
        # Half past midnight in Berlin, so it is February.
        sale = ("BER", 1, 1, datetime(2026, 1, 31, 23, 30), "HO-0001", "", 1, Decimal(40), None)
        shops = report(date(2026, 2, 28), "4100 Shops", sales=(sale,))
        self.assertEqual([row[0] for row in shops], ["0.00", "40.00", None])
        costs = ((JANUARY, "search", "tents", Decimal("1.002")), (JANUARY, "social", "tents", Decimal("1.003")))
        self.assertEqual(report(JANUARY, "6200 Marketing", costs=costs)[0][0], "2.01")
