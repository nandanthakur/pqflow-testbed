import tempfile
import unittest
from datetime import date
from pathlib import Path

from openpyxl import load_workbook

from world.office import PLANNED, budget, rates, rates_as_csv, write_budget


class Office(unittest.TestCase):
    def test_the_budget_has_a_column_per_month_and_empty_cells(self):
        rows = budget(1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "budget.xlsx"
            write_budget(path, rows)
            sheet = load_workbook(path)["Budget 2026"]
            table = {row[0]: row[1:] for row in sheet.iter_rows(values_only=True)}
        self.assertEqual(table["Konto"][2], "Mrz")
        self.assertEqual(table["4200 Memberships"][:3], (None, None, None))
        cells = [cell for name, row in table.items() if name != "Konto" for cell in row]
        self.assertEqual(sum(cell is not None for cell in cells), len(rows))

    def test_the_budget_is_near_what_will_happen(self):
        for row in budget(1):
            self.assertAlmostEqual(float(row.euros) / PLANNED[row.account], 1, delta=0.2)

    def test_there_are_no_rates_at_weekends(self):
        found = rates(1, [date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5)])
        self.assertEqual({rate.day for rate in found}, {date(2026, 7, 3)})
        self.assertEqual(rates_as_csv(found).decode().splitlines()[0], "date,currency,rate")
