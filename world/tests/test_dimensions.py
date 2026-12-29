import unittest
from datetime import date, datetime
from decimal import Decimal

from world.dimensions import ALWAYS, History, accounts, calendar, daily, easter
from world.office import Rate

MAY, JUNE, JULY = (datetime(2026, month, 1) for month in (5, 6, 7))


class Histories(unittest.TestCase):
    def test_a_version_ends_when_the_next_begins(self):
        history = History()
        for city, since in (("Berlin", MAY), ("Berlin", JUNE), ("Hamburg", JULY)):
            history.see(1, (city,), since)
        self.assertEqual(
            history.rows(), [(1, ("Berlin",), ALWAYS, JULY, False), (1, ("Hamburg",), JULY, None, True)]
        )

    def test_who_comes_back_has_a_third_version(self):
        history = History()
        for city, since in (("Berlin", MAY), ("Hamburg", JUNE), ("Berlin", JULY)):
            history.see(1, (city,), since)
        self.assertEqual(len(history.rows()), 3)


class Accounts(unittest.TestCase):
    def test_has_branches_of_different_depth(self):
        found = {row[0]: row[3:] for row in accounts()}
        self.assertEqual(found["1200"], (2, "1", "Vermögen > Forderungen", True))
        path = "Aufwand > Waren und Fracht > Wareneinkauf > Wareneinkauf Euroraum"
        self.assertEqual(found["6050"], (4, "6", path, True))
        self.assertFalse(found["605"][3])


class Calendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = {row[0]: row[1:] for row in calendar()}

    def test_a_year_begins_on_a_monday(self):
        self.assertEqual(self.days[date(2024, 12, 30)][:4], (2025, 1, 1, 1))
        self.assertEqual(self.days[date(2025, 12, 28)][:4], (2025, 4, 12, 52))
        self.assertEqual(self.days[date(2025, 12, 29)][:4], (2026, 1, 1, 1))

    def test_months_have_4_4_and_5_weeks_and_the_53rd_goes_to_the_last(self):
        months = {}
        for year, _, month, week, *_ in self.days.values():
            months.setdefault((year, month), set()).add(week)
        weeks = [len(months[2025, month]) for month in range(1, 13)]
        self.assertEqual(weeks, [4, 4, 5] * 4)
        self.assertEqual(len(months[2026, 12]), 6)

    def test_countries_have_their_own_holidays(self):
        self.assertEqual(self.days[date(2026, 10, 26)][5:], (True, False, True))
        self.assertEqual(self.days[date(2026, 4, 3)][5:], (False, True, True))
        self.assertEqual(self.days[date(2026, 7, 4)][5:], (False, False, False), "a Saturday")

    def test_easter(self):
        found = [easter(year) for year in (2024, 2025, 2026, 2027)]
        self.assertEqual(found, [date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5), date(2027, 3, 28)])


class Daily(unittest.TestCase):
    def test_a_weekend_has_the_rate_of_friday(self):
        friday, monday = date(2026, 1, 2), date(2026, 1, 5)
        rates = [Rate(friday, "CHF", Decimal("0.93")), Rate(monday, "CHF", Decimal("0.94"))]
        found = {row[0]: row[2:] for row in daily(rates) if row[1] == "CHF"}
        self.assertEqual(found[date(2026, 1, 4)], (Decimal("0.93"), friday))
        self.assertEqual(found[monday], (Decimal("0.94"), monday))
        self.assertEqual(max(found), date(2026, 1, 8))
