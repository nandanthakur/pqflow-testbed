"""Measure the cases in gaps/ and compare them with requirements.toml."""

import argparse
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from check.case import Outcome, load, measure
from check.report import render

ROOT = Path(__file__).resolve().parent.parent
PARALLEL = 4


def measure_file(path: Path) -> Outcome:
    try:
        return measure(load(path))
    except Exception as error:  # One faulty case must not hide the others; it counts as broken.
        return Outcome("broken", f"{type(error).__name__}: {error}")


def by_the_run(requirements: dict) -> dict[str, Outcome]:
    """Those that need the company's servers. `./testbed run` fails when these models aren't as expected."""
    return {
        i: Outcome(wanted["expect"], f"`./testbed run` checks it with {', '.join(wanted['by'])}")
        for i, wanted in requirements.items()
        if "by" in wanted
    }


def main() -> int:
    parser = argparse.ArgumentParser(prog="./testbed gaps")
    parser.add_argument("ids", nargs="*", help="only these requirements, such as A07")
    parser.add_argument("--image", required=True)
    parser.add_argument("--pinned", action="store_true", help="fail on a difference, and write gaps.md")
    options = parser.parse_args()

    requirements = tomllib.loads((ROOT / "requirements.toml").read_text(encoding="utf-8"))
    paths = {path.stem: path for path in sorted((ROOT / "gaps").glob("*.toml"))}
    unknown = sorted((set(options.ids) - set(paths)) | (set(paths) - set(requirements)))
    if unknown:
        parser.error(f"no case or no requirement: {', '.join(unknown)}")
    if both := sorted(set(paths) & set(by_the_run(requirements))):
        parser.error(f"a case and `by`: {', '.join(both)}")
    chosen = {i: path for i, path in paths.items() if not options.ids or i in options.ids}

    with ThreadPoolExecutor(PARALLEL) as pool:
        outcomes = dict(zip(chosen, pool.map(measure_file, chosen.values())))

    different = 0
    for i, outcome in outcomes.items():
        expected = requirements[i]["expect"]
        same = outcome.result == expected
        different += not same
        print(f"{'✓' if same else '✗'} {i}  {outcome.result:<10} {requirements[i]['title']}")
        if not same:
            print(f"    expected {expected}: {outcome.detail}")
    print(f"{len(outcomes)} measured, {different} different from requirements.toml")

    broken = any(outcome.result == "broken" for outcome in outcomes.values())
    if options.pinned and not options.ids and not broken:
        (ROOT / "gaps.md").write_text(render(options.image, requirements, outcomes | by_the_run(requirements)), encoding="utf-8")
    return 1 if options.pinned and different else 0


if __name__ == "__main__":
    sys.exit(main())
