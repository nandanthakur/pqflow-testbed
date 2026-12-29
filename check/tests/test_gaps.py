import tomllib
import unittest

from check.case import Outcome
from check.gaps import ROOT, by_the_run


class Requirements(unittest.TestCase):
    def test_what_the_run_checks_has_no_case_and_names_models(self):
        requirements = tomllib.loads((ROOT / "requirements.toml").read_text(encoding="utf-8"))
        models = {path.stem for path in (ROOT / "project/models").rglob("*.sql")}
        for i in by_the_run(requirements):
            with self.subTest(i):
                self.assertFalse((ROOT / "gaps" / f"{i}.toml").exists())
                self.assertLessEqual(set(requirements[i]["by"]), models)

    def test_its_result_is_the_expected_one(self):
        found = by_the_run({"A02": {"expect": "native", "by": ["a", "b"]}, "A04": {"expect": "gap"}})
        self.assertEqual(found, {"A02": Outcome("native", "`./testbed run` checks it with a, b")})


if __name__ == "__main__":
    unittest.main()
