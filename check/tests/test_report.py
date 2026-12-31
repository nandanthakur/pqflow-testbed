import unittest

from check.case import Outcome
from check.report import render

REQUIREMENTS = {
    "A01": {"title": "Works", "expect": "native"},
    "A02": {"title": "Lies | quietly", "expect": "wrong", "issue": "nandanthakur/pqflow#1"},
    "A03": {"title": "Later", "expect": "open"},
}


class Report(unittest.TestCase):
    def setUp(self):
        outcomes = {"A01": Outcome("native", "fine"), "A02": Outcome("wrong", "1\ninstead of 2", has_detour=True)}
        self.text = render("image:1", REQUIREMENTS, outcomes)

    def test_the_wrong_ones_come_first(self):
        self.assertLess(self.text.index("| A02 |"), self.text.index("| A01 |"))

    def test_a_row_stays_one_row(self):
        row = "| A02 | Lies \\| quietly | 1 instead of 2 | [yes](gaps/A02.toml) | nandanthakur/pqflow#1 |"
        self.assertIn(row, self.text)

    def test_what_costs_too_much_has_a_part_of_its_own(self):
        text = render("image:1", REQUIREMENTS, {"A01": Outcome("costly", "built for nothing")})
        self.assertIn("## Right, but with more work than needed", text)
        self.assertIn("1 costly", text)

    def test_what_has_no_case_is_listed(self):
        self.assertIn("2 of 3 requirements are measured", self.text)
        self.assertIn("| A03 | Later | open |", self.text)

    def test_nothing_is_listed_when_everything_has_a_case(self):
        text = render("image:1", {"A01": REQUIREMENTS["A01"]}, {"A01": Outcome("native", "fine")})
        self.assertNotIn("Not measured", text)


if __name__ == "__main__":
    unittest.main()
