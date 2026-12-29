import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from check import case
from check.case import Outcome

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


class Content(unittest.TestCase):
    def test_repeats_a_line_between_text_and_tail(self):
        spec = {"text": "id\n", "line": "{n}", "times": 2, "tail": "x\n"}
        self.assertEqual(case.content(spec, NOW), b"id\n1\n2\nx\n")

    def test_writes_another_encoding(self):
        self.assertEqual(case.content({"text": "ü", "encoding": "latin-1"}, NOW), b"\xfc")

    def test_fills_in_a_time_that_is_soon(self):
        self.assertEqual(case.content("{in 2 seconds}", NOW), b"2026-01-01T00:00:02.000000")

    def test_makes_a_file_old(self):
        with tempfile.TemporaryDirectory() as folder:
            case.write_files(Path(folder), {"new": "x", "old": {"text": "x", "hours_old": 48}})
            new, old = (Path(folder, name).stat().st_mtime for name in ("new", "old"))
        self.assertAlmostEqual((new - old) / 3600, 48, places=1)

    def test_makes_a_database(self):
        with tempfile.TemporaryDirectory() as folder:
            case.write_files(Path(folder), {"data/a.db": {"sql": "CREATE TABLE t (id); INSERT INTO t VALUES (1)"}})
            self.assertEqual(case.read_published(Path(folder), "SELECT id FROM t", "data/a.db"), [["1"]])


class Published(unittest.TestCase):
    def test_reads_a_database_or_files(self):
        with tempfile.TemporaryDirectory() as folder:
            case.write_files(Path(folder), {"exports/a.csv": "id,name\n1,Anna\n2,\n"})
            found = case.read_published(Path(folder), "SELECT * FROM 'exports/a.csv'", None)
            self.assertEqual(found, [["1", "Anna"], ["2", "NULL"]])
            connection = sqlite3.connect(Path(folder, "exports/bi.db"))
            connection.executescript("CREATE TABLE report (id); INSERT INTO report VALUES (2), (1)")
            connection.close()
            self.assertEqual(case.read_published(Path(folder), "SELECT id FROM report", "exports/bi.db"), [["1"], ["2"]])


class Days(unittest.TestCase):
    def outcome(self, **day) -> str:
        """Of a way whose command fails, and whose report is right."""
        way = {"config": "", "model": "", "right": [["1"]], "day": [day]}
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(case, "run_pqflow", return_value=(False, "Error")),
            patch.object(case, "read_report", return_value=[["1"]]),
        ):
            return case.attempt(way, Path(folder)).result

    def test_a_day_may_fail_when_the_case_says_so(self):
        self.assertEqual(self.outcome(), "broken")
        self.assertEqual(self.outcome(may_fail=True), "native")


class Results(unittest.TestCase):
    def test_right_rows_in_any_order_are_native(self):
        self.assertEqual(case.compare({"right": [["b"], ["a"]]}, [["a"], ["b"]]).result, "native")

    def test_the_wrong_rows_that_the_case_names_are_wrong(self):
        self.assertEqual(case.compare({"right": [["1"]], "wrong": [["2"]]}, [["2"]]).result, "wrong")

    def test_any_other_rows_are_broken(self):
        self.assertEqual(case.compare({"right": [["1"]], "wrong": [["2"]]}, [["3"]]).result, "broken")

    def test_the_expected_error_is_a_gap_and_another_is_broken(self):
        self.assertEqual(case.failed({"error": "no pivot"}, "Error: no pivot here", last=True).result, "gap")
        self.assertEqual(case.failed({"error": "no pivot"}, "Error: disk full", last=True).result, "broken")

    def test_only_the_last_command_may_fail_as_it_should(self):
        self.assertEqual(case.failed({"must_fail": True}, "Error", last=True).result, "native")
        self.assertEqual(case.failed({"must_fail": True}, "Error", last=False).result, "broken")

    def test_the_error_must_be_the_one_that_the_case_names(self):
        way = {"must_fail": "3 of 3 tests failed"}
        self.assertEqual(case.failed(way, "Error: 3 of 3 tests failed", last=True).result, "native")
        self.assertEqual(case.failed(way, "Error: 2 of 3 tests failed", last=True).result, "broken")


class Detours(unittest.TestCase):
    def measured(self, *outcomes):
        with patch.object(case, "attempt", side_effect=[Outcome(o, "") for o in outcomes]):
            return case.measure({"obvious": {}, "detour": {}}).result

    def test_a_detour_makes_a_gap_a_workaround(self):
        self.assertEqual(self.measured("gap", "native"), "workaround")

    def test_a_wrong_number_stays_wrong_with_a_detour(self):
        self.assertEqual(self.measured("wrong", "native"), "wrong")

    def test_a_detour_that_fails_is_broken(self):
        self.assertEqual(self.measured("gap", "gap"), "broken")


if __name__ == "__main__":
    unittest.main()
