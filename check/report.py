"""gaps.md: what was measured, the worst first."""

from check.case import Outcome

ORDER = ["wrong", "gap", "workaround", "costly", "native"]
TITLES = {
    "wrong": "Wrong, without an error",
    "gap": "Gaps",
    "workaround": "Only with a detour",
    "costly": "Right, but with more work than needed",
    "native": "Works",
}


def cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def render(image: str, requirements: dict, outcomes: dict[str, Outcome]) -> str:
    counts = ", ".join(f"{sum(o.result == r for o in outcomes.values())} {r}" for r in ORDER)
    parts = [
        "# What pqflow can and can't do for Halden Outdoor\n",
        f"Made by `./testbed gaps` with `{image}`. Don't edit it.\n",
        f"{len(outcomes)} of {len(requirements)} requirements are measured: {counts}.\n",
    ]
    for result in ORDER:
        ids = sorted(i for i, outcome in outcomes.items() if outcome.result == result)
        if not ids:
            continue
        parts.append(f"## {TITLES[result]}\n")
        parts.append("| ID | Requirement | What happens | Detour | Issue |\n|---|---|---|---|---|")
        for i in ids:
            outcome, wanted = outcomes[i], requirements[i]
            detour = f"[yes](gaps/{i}.toml)" if outcome.has_detour else "-"
            issue = wanted.get("issue") or "-"
            parts.append(f"| {i} | {cell(wanted['title'])} | {cell(outcome.detail)} | {detour} | {issue} |")
        parts.append("")
    missing = sorted(set(requirements) - set(outcomes))
    if missing:
        parts.append("## Not measured yet\n")
        parts.append("| ID | Requirement | Expected |\n|---|---|---|")
        parts += [f"| {i} | {cell(requirements[i]['title'])} | {requirements[i]['expect']} |" for i in missing]
    return "\n".join(parts).rstrip("\n") + "\n"
