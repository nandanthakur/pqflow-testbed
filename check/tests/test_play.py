import tempfile
import tomllib
import unittest
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import duckdb

from check.play import new_contacts
from check.runs import BUILT, all_old_or_all_new, differences, from_parquet, not_the_same, nothing_was_torn
from check.special_days import apply_changes, without_publishing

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
        with tempfile.TemporaryDirectory() as name, patch("check.runs.WORK", Path(name)):
            out = Path(name) / "out"
            (out / "parts" / "day=2026-07-01").mkdir(parents=True)
            duckdb.execute(f"COPY (SELECT 1 AS id, DATE '2026-07-01' AS day) TO '{out}/whole.parquet'")
            duckdb.execute(f"COPY (SELECT 1 AS id) TO '{out}/parts/day=2026-07-01/a.parquet'")
            self.assertEqual(from_parquet("whole"), [(1, DAY)])
            self.assertEqual(from_parquet("parts"), [(1, DAY)])

    def test_counts_the_rows_that_only_one_of_two_outputs_has(self):
        with tempfile.TemporaryDirectory() as name, patch("check.runs.WORK", Path(name)):
            for out, numbers in (("out", "1, 2, 2"), ("again", "1, 2, 3")):
                (Path(name) / out).mkdir()
                duckdb.execute(f"COPY (SELECT unnest([{numbers}]) AS id) TO '{name}/{out}/a.parquet'")
                duckdb.execute(f"COPY (SELECT 1 AS id) TO '{name}/{out}/b.parquet'")
            self.assertEqual((not_the_same("a"), not_the_same("b")), (2, 0))

    def test_a_history_may_have_more_rows_and_another_end(self):
        with tempfile.TemporaryDirectory() as name, patch("check.runs.WORK", Path(name)):
            row = "SELECT {} AS id, 1 AS valid_from, {} AS valid_to"
            for out, rows in (("out", [(1, "NULL")]), ("again", [(1, 5), (1, "NULL")])):
                (Path(name) / out).mkdir()
                query = " UNION ALL ".join(row.format(*values) for values in rows)
                duckdb.execute(f"COPY ({query}) TO '{name}/{out}/booking_rates.parquet'")
            self.assertEqual(not_the_same("booking_rates"), 0)


    def test_a_trial_may_have_another_column_and_a_model_another_name(self):
        with tempfile.TemporaryDirectory() as name, patch("check.runs.WORK", Path(name)):
            for out, columns in (("out", "1 AS id, 'fine' AS result"), ("trial", "1 AS id, 'slow' AS result, 5 AS more")):
                (Path(name) / out).mkdir()
                duckdb.execute(f"COPY (SELECT {columns}) TO '{name}/{out}/a.parquet'")
                duckdb.execute(f"COPY (SELECT 1 AS id) TO '{name}/{out}/{'old' if out == 'out' else 'new'}.parquet'")
            self.assertEqual(not_the_same("a", "trial"), 2)
            self.assertEqual(not_the_same("a", "trial", but={"more"}), 2)
            self.assertEqual(not_the_same("a", "trial", but={"more", "result"}), 0)
            self.assertEqual(not_the_same("new", "trial", was="old"), 0)


class Changes(unittest.TestCase):
    def test_new_files_replace_the_old_ones_a_renamed_model_moves_and_settings_are_added(self):
        with tempfile.TemporaryDirectory() as name, patch("check.special_days.CHANGES", Path(name) / "changes"):
            changed, project = Path(name) / "changes" / "day-3", Path(name) / "project"
            for folder in (changed, project):
                (folder / "models" / "conformed").mkdir(parents=True)
            (project / "pqflow.toml").write_text('output_dir = "out"\n')
            (project / "models" / "conformed" / "customer_history.sql").write_text("old")
            (changed / "pqflow.toml").write_text("[tests.a]\n")
            (changed / "models" / "conformed" / "customer_versions.sql").write_text("new")
            apply_changes(3, project)
            self.assertEqual((project / "pqflow.toml").read_text(), 'output_dir = "out"\n[tests.a]\n')
            self.assertEqual([path.stem for path in project.rglob("*.sql")], ["customer_versions"])

    def test_a_trial_publishes_nothing_and_writes_to_a_folder_of_its_own(self):
        text = 'output_dir = "../.work/out"\n[models.a]\npublish = { type = "file" }\n[tests.a]\nid = ["unique"]\n'
        found = tomllib.loads(without_publishing(text))
        self.assertEqual(found, {"output_dir": "../.work/trial", "models": {"a": {}}, "tests": {"a": {"id": ["unique"]}}})


class Killed(unittest.TestCase):
    def test_a_place_has_all_of_yesterday_or_all_of_today(self):
        old, new = [(1, "old"), (2, "old")], [(1, "new"), (2, "new")]
        self.assertTrue(nothing_was_torn([{"a": old, "b": old}, {"a": old, "b": new}], {"a": new, "b": new}))
        self.assertFalse(nothing_was_torn([{"a": old}, {"a": [new[0], old[1]]}], {"a": new}))

    def test_a_model_has_all_old_rows_or_all_new_ones_as_a_kill_can_come_just_after_they_were_replaced(self):
        for left, is_whole in (("1, 2", True), ("1, 3", True), ("1, 2, 3", False), ("1", False)):
            with self.subTest(left), tempfile.TemporaryDirectory() as name, patch("check.runs.WORK", Path(name)):
                for out, numbers in (("before", "1, 2"), ("killed", left), ("out", "1, 3")):
                    (Path(name) / out).mkdir()
                    duckdb.execute(f"COPY (SELECT unnest([{numbers}]) AS id) TO '{name}/{out}/a.parquet'")
                self.assertEqual(all_old_or_all_new("a"), is_whole)

    def test_knows_a_model_that_is_done_from_a_test_and_a_copy(self):
        lines = [
            "✓ stg_shops                              6 rows     2.1 KB     13ms  -> ./../.work/out/stg_shops.parquet",
            "✓ not_null         booking_rates.per_euro",
            "→ rep_budget               published 69 rows to budget  20ms",
            "- stg_plans                up to date",
        ]
        self.assertEqual([found[1] for line in lines if (found := BUILT.match(line))], ["stg_shops"])
