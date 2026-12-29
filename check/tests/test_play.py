import tempfile
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import duckdb

from check.play import differences, from_parquet, new_contacts

DAY = date(2026, 7, 1)
START = datetime(2026, 7, 1)
RIGHT = [(DAY, "club", 2, Decimal("5.00")), (DAY, "guest", 1, Decimal("1.00"))]


class Comparison(unittest.TestCase):
    def test_the_same_rows_in_any_order_have_no_differences(self):
        self.assertEqual(differences(RIGHT, RIGHT[::-1]), [])

    def test_a_wrong_row_is_missing_as_it_should_be_and_too_many_as_it_is(self):
        found = [(DAY, "club", 2, Decimal("5.01")), RIGHT[1]]
        self.assertEqual(
            differences(RIGHT, found), ["missing: 2026-07-01, club, 2, 5.00", "too many: 2026-07-01, club, 2, 5.01"]
        )

    def test_a_row_that_comes_twice_is_too_many(self):
        self.assertEqual(differences(RIGHT, [*RIGHT, RIGHT[1]]), ["too many: 2026-07-01, guest, 1, 1.00"])


class Contacts(unittest.TestCase):
    def test_the_newest_ones_are_sent_again_with_the_changed_ones(self):
        def state(*hours):
            contacts = {n: SimpleNamespace(updated_at=START + timedelta(hours=hour)) for n, hour in enumerate(hours)}
            return SimpleNamespace(contacts=contacts)

        self.assertEqual(new_contacts(None, state(1, 2)), 2)
        self.assertEqual(new_contacts(state(1, 2, 0), state(1, 2, 5)), 2)
        self.assertEqual(new_contacts(state(1, 2, 0), state(1, 2), [START + timedelta(hours=5)]), 2)


class Outputs(unittest.TestCase):
    def test_reads_a_model_that_is_one_file_and_one_that_is_a_folder_for_each_day(self):
        with tempfile.TemporaryDirectory() as name, patch("check.play.WORK", Path(name)):
            out = Path(name) / "out"
            (out / "parts" / "day=2026-07-01").mkdir(parents=True)
            duckdb.execute(f"COPY (SELECT 1 AS id, DATE '2026-07-01' AS day) TO '{out}/whole.parquet'")
            duckdb.execute(f"COPY (SELECT 1 AS id) TO '{out}/parts/day=2026-07-01/a.parquet'")
            self.assertEqual(from_parquet("whole"), [(1, DAY)])
            self.assertEqual(from_parquet("parts"), [(1, DAY)])
