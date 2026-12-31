import tempfile
import unittest
from pathlib import Path

from check.large import Clicks, Files, Models, Run, measure, render, watched

FIRST, AGAIN, CHANGED = "first", "nothing new", "one day more"


class Large(unittest.TestCase):
    def runs(self, part) -> dict[str, Run]:
        with tempfile.TemporaryDirectory() as folder:
            return {run.what: run for run in measure(part, Path(folder))}

    def test_clicks_are_right_on_the_first_day_and_with_one_more(self):
        runs = self.runs(Clicks(clicks=20_000, days=4))
        self.assertEqual([run.wrong for run in runs.values()], [0, 0, 0])
        self.assertEqual((runs[AGAIN].built, runs[FIRST].built), (0, 3))
        self.assertGreater(runs[FIRST].megabytes, 1)

    def test_a_changed_file_reaches_only_what_reads_it(self):
        runs = self.runs(Models(wide=5, deep=3))
        self.assertEqual([run.wrong for run in runs.values()], [0, 0, 0])
        self.assertEqual([run.built for run in runs.values()], [15, 0, 1 + 2 + 3])

    def test_models_that_each_read_a_source_of_their_own_are_a_part_too(self):
        runs = self.runs(Models(wide=6, deep=1, name="sources"))
        self.assertEqual([(run.part, run.wrong, run.built) for run in runs.values()], [("sources", 0, 6), ("sources", 0, 0), ("sources", 0, 1)])

    def test_small_files_are_all_read(self):
        runs = self.runs(Files(files=300, more=7))
        self.assertEqual([run.wrong for run in runs.values()], [0, 0, 0])

    def test_wrong_rows_are_counted(self):
        part = Files(files=3, more=1)
        part.right = lambda folder: [("nobody", 1, 1)]
        self.assertGreater(self.runs(part)[FIRST].wrong, 0)

    def test_a_run_that_fails_is_wrong_and_says_why(self):
        part = Files(files=3, more=1)
        part.models = {"report": "SELECT nothing FROM sales"}
        first = self.runs(part)[FIRST]
        self.assertIsNone(first.wrong)
        self.assertIn("nothing", first.error)


class Memory(unittest.TestCase):
    def test_what_this_program_needs_doesnt_count(self):
        """On Linux a program starts with the most memory of the one that started it."""
        ours = bytearray(300_000_000)
        ours[::4096] = b"x" * len(ours[::4096])
        _, megabytes, error = watched(["true"])
        self.assertEqual(error, "")
        self.assertLess(megabytes, 100)


class Table(unittest.TestCase):
    def test_shows_another_version_next_to_the_pinned_one(self):
        ours, theirs = Run("clicks", FIRST, 10.0, 2_000, 3, 0), Run("clicks", FIRST, 12.5, 1_000, 3, 0)
        self.assertIn("| clicks | first | 10.0 s | 2,000 MB | 3 | ✓ |", render("a", [ours]))
        self.assertIn("| clicks | first | 10.0 s | 12.5 s | +25% | 2,000 MB | 1,000 MB | -50% | ✓ |", render("b", [theirs], [ours]))
