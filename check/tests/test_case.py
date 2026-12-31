import shutil
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.request import urlopen

import duckdb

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

    def test_makes_a_parquet_file(self):
        with tempfile.TemporaryDirectory() as folder:
            case.write_files(Path(folder), {"data/a.parquet": {"parquet": "SELECT 1 AS id, 'it''s' AS name"}})
            found = duckdb.connect().execute("SELECT * FROM read_parquet(?)", [f"{folder}/data/a.parquet"]).fetchall()
        self.assertEqual(found, [(1, "it's")])


class Prepare(unittest.TestCase):
    def test_moves_and_removes_before_it_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            case.write_files(project, {"models/old.sql": "1", "out/old/a": "2", "out/gone/a": "3", "gone.csv": "4"})
            case.prepare(
                project,
                {
                    "move": {"models/old.sql": "models/new.sql", "out/old": "moved/out/new"},
                    "remove": ["out/gone", "gone.csv"],
                    "files": {"models/old.sql": "5"},
                },
            )
            left = {str(p.relative_to(project)): p.read_text() for p in project.rglob("*") if p.is_file()}
        self.assertEqual(left, {"models/old.sql": "5", "models/new.sql": "1", "moved/out/new/a": "2"})

    def test_copies_a_folder_with_its_times_before_it_moves(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            case.write_files(project, {"prod/a": {"text": "1", "hours_old": 48}})
            case.prepare(project, {"copy": {"prod": "dev/out"}, "move": {"prod": "old"}})
            old, copied = project / "old/a", project / "dev/out/a"
            self.assertEqual(copied.read_text(), "1")
            self.assertEqual(copied.stat().st_mtime, old.stat().st_mtime)

    def test_a_missing_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder, self.assertRaises(FileNotFoundError):
            case.prepare(Path(folder), {"remove": ["gone.csv"]})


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


class Programs(unittest.TestCase):
    """With the real pqflow, in projects that any version can run."""

    def attempt(self, **way) -> Outcome:
        with tempfile.TemporaryDirectory() as folder:
            return case.attempt({"config": 'output_dir = "out"\n[sources]\n', "right": [["1"]]} | way, Path(folder))

    def test_a_command_can_use_an_older_release(self):
        with tempfile.TemporaryDirectory() as folder:
            for release in ("v0.3.0", "v0.4.0", "v0.4.1"):
                with self.subTest(release):
                    succeeded, output = case.run_pqflow(Path(folder), [f"pqflow-{release}", "--version"])
                    self.assertTrue(succeeded, output)
                    self.assertIn(release.removeprefix("v"), output)

    def test_a_command_that_takes_too_long_fails(self):
        source = 'a = { type = "postgres", connection = "postgres://etl@{host}/shop", table = "a" }\n'
        outcome = self.attempt(
            config=f'output_dir = "out"\n[sources]\n{source}',
            model="SELECT * FROM a",
            web=[{"never": True}],
            day=[{"within": 1}],
            error="still running after 1 second",
        )
        self.assertEqual(outcome.result, "gap", outcome.detail)

    def test_more_builds_than_needed_are_costly(self):
        def built(*names: str) -> str:
            files = {"models/first.sql": "SELECT 1 AS id"}
            days = [{"files": files}, {"files": {"models/report.sql": "SELECT id, 2 AS n FROM first"}}]
            way = {"model": "SELECT id FROM first", "right": [["1", "2"]], "day": days}
            return self.attempt(**way, built=list(names)).result

        self.assertEqual(built("report"), "native")
        self.assertEqual(built(), "costly")
        self.assertEqual(built("first", "report"), "broken")


class Requests(unittest.TestCase):
    def outcome(self, needed: int, right: str = "1") -> str:
        """Of a way that asks twice for topics and once for something else."""

        def ask(project: Path, *_) -> tuple[bool, str]:
            address = (project / "pqflow.toml").read_text()
            for path in ("/topics?id=1", "/topics?id=2", "/tickets"):
                urlopen(address + path).close()
            return True, ""

        way = {"config": "{web}", "model": "", "right": [[right]], "wrong": [["1"]]}
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(case, "run_pqflow", side_effect=ask),
            patch.object(case, "read_report", return_value=[["1"]]),
        ):
            return case.attempt(way | {"web": [{"json": "[]"}], "requests": {"/topics": needed}}, Path(folder)).result

    def test_more_requests_than_needed_are_costly(self):
        self.assertEqual(self.outcome(needed=2), "native")
        self.assertEqual(self.outcome(needed=1), "costly")

    def test_fewer_requests_than_needed_are_broken(self):
        self.assertEqual(self.outcome(needed=3), "broken")

    def test_wrong_rows_are_worse_than_costly_ones(self):
        self.assertEqual(self.outcome(needed=1, right="2"), "wrong")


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


class Disks(unittest.TestCase):
    def test_a_case_can_ask_for_a_small_disk(self):
        sizes = []

        def look(way: dict, project: Path) -> Outcome:
            sizes.append(shutil.disk_usage(project).total)
            return Outcome("gap", "")

        with patch.object(case, "attempt", side_effect=look):
            case.measure({"obvious": {"small_disk": True}, "detour": {}})
        small, usual = sizes
        self.assertEqual(small, 1024 * 1024)
        self.assertGreater(usual, small)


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
