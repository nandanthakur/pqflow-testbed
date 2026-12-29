import tempfile
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from world.tills import (
    AS_BEFORE, BAD, BAD_DAY, CORRECTED, OFFLINE, OFFLINE_DAY, Sale, as_file, deliver, german, with_a_mistake,
)

NOON = datetime(2026, 7, 1, 10)  # in UTC; 12:00 in Berlin


class Tills(unittest.TestCase):
    def test_writes_numbers_as_in_germany(self):
        self.assertEqual([german(Decimal(n)) for n in ("1234567.5", "0.05", "-12")], ["1.234.567,50", "0,05", "-12,00"])

    def test_a_file_has_lines_before_the_header_and_a_total_at_the_end(self):
        rows = [
            Sale("KOE", 7, 1, NOON, "HO-0001", 'Schlafsack "Fjäll"', 1, Decimal("1234.50"), "01067"),
            Sale("KOE", 8, 1, NOON, "HO-0002", "Kocher", -1, Decimal("-4.50"), None),
        ]
        self.assertEqual(
            as_file("Köln", date(2026, 7, 1), rows).splitlines(),
            [
                "Kassenbericht;01.07.2026",
                "Filiale;Köln;",
                "Bon;Pos;Zeit;Artikel;Bezeichnung;Menge;Betrag;PLZ",
                '7;1;12:00;HO-0001;Schlafsack "Fjäll";1;1.234,50;01067',
                "8;1;12:00;HO-0002;Kocher;-1;-4,50;",
                "Summe;;;;;0;1.230,00",
            ],
        )

    def test_shops_are_closed_on_sundays_and_write_latin_1(self):
        with tempfile.TemporaryDirectory() as folder:
            found = deliver(Path(folder), 1, [date(2026, 7, 4), date(2026, 7, 5)])
            files = sorted(Path(folder).glob("KOE/*"))
            self.assertEqual([file.name for file in files], ["2026-07-04.csv"])
            self.assertIn(b"K\xf6ln", files[0].read_bytes())
        self.assertEqual({row.sold_at.date() for file in found.values() for row in file.sales}, {date(2026, 7, 4)})


class FilesThatComeAgain(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def arrive(self, day: date) -> tuple[dict, dict[str, bytes]]:
        found = deliver(self.folder, 1, [day])
        return found, {f"{path.parent.name} {path.stem}": path.read_bytes() for path in self.folder.glob("*/*.csv")}

    def test_one_is_the_same_and_one_has_the_receipt_that_was_missing(self):
        first, before = self.arrive(OFFLINE_DAY)
        second, after = self.arrive(OFFLINE_DAY + timedelta(days=1))
        again = {shop for shop, day in second if day == OFFLINE_DAY}
        self.assertEqual(again, {OFFLINE, AS_BEFORE})
        self.assertEqual(before[f"{AS_BEFORE} {OFFLINE_DAY}"], after[f"{AS_BEFORE} {OFFLINE_DAY}"])
        whole, short = (len(found[OFFLINE, OFFLINE_DAY].sales) for found in (second, first))
        self.assertGreater(whole, short)

    def test_a_bad_line_is_put_aside_until_the_file_comes_again(self):
        first, before = self.arrive(BAD_DAY)
        rejected = {shop: [row.reason for row in file.rejected] for (shop, _), file in first.items() if file.rejected}
        self.assertEqual(rejected, {shop: [reason] for shop, reason in BAD.items()})
        for (shop, day), file in first.items():
            lines = before[f"{shop} {day}"].decode("latin-1").splitlines()
            self.assertEqual(len(lines), 4 + len(file.sales) + len(file.rejected))
            self.assertTrue(all(row.text in lines for row in file.rejected))
        second, _ = self.arrive(BAD_DAY + timedelta(days=1))
        self.assertEqual({shop for shop, day in second if day == BAD_DAY}, {CORRECTED})
        old, new = first[CORRECTED, BAD_DAY], second[CORRECTED, BAD_DAY]
        self.assertEqual((new.sales[1:], new.rejected), (old.sales, []))

    def test_a_mistake_changes_one_cell(self):
        line = "7;1;12:00;HO-0001;Kocher;1;1.234,50;01067"
        self.assertEqual(
            [with_a_mistake(line, reason) for reason in ("amount", "time", "quantity")],
            [line.replace("4,50", "4,5O"), line.replace("12:00", "25:61"), line.replace(";1;1.234", ";;1.234")],
        )
