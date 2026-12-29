"""The messages of the support tickets. Run it before `pqflow run`: python fetch_messages.py FOLDER

The API gives out those of one ticket at a time, and pqflow can't ask once for each row of a source (A04). So this asks
for the tickets that changed since the last time, and writes a JSON file for each."""

import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ATTEMPTS = 4


def get(path: str, **query: object) -> dict:
    """Ask again when the API says that it has had enough, after the time that it names."""
    address = f"{os.environ['SUPPORT_URL']}{path}?{urlencode(query)}"
    request = Request(address, headers={"Authorization": f"Bearer {os.environ['SUPPORT_TOKEN']}"})
    for attempt in range(1, ATTEMPTS + 1):
        try:
            with urlopen(request, timeout=30) as answer:
                return json.load(answer)
        except HTTPError as error:
            if error.code != 429 or attempt == ATTEMPTS:
                raise
            time.sleep(int(error.headers["Retry-After"]))
    raise AssertionError("unreachable")


def changed_tickets(since: str | None) -> list[dict]:
    found, page, more = [], 1, True
    while more:
        answer = get("/tickets", page=page, **({"updated_since": since} if since else {}))
        found += answer["tickets"]
        page, more = page + 1, answer["has_more"]
    return found


def fetch(folder: Path) -> int:
    """Returns how many files are new or different. One that is the same isn't written, so that pqflow can skip."""
    folder.mkdir(parents=True, exist_ok=True)
    # Next to the folder: any new file in it, also one of another kind, makes pqflow build the model again (A22).
    mark = folder.with_suffix(".since")
    tickets = changed_tickets(mark.read_text() if mark.exists() else None)
    written = 0
    for ticket in tickets:
        messages = get(f"/tickets/{ticket['id']}/messages")["messages"]
        text = "".join(json.dumps({"ticket_id": ticket["id"]} | message) + "\n" for message in messages)
        file = folder / f"{ticket['id']}.json"
        if not file.exists() or file.read_text(encoding="utf-8") != text:
            file.write_text(text, encoding="utf-8")
            written += 1
    # Last, so that a run that fails halfway asks for the same tickets again.
    if tickets:
        mark.write_text(max(ticket["updated_at"] for ticket in tickets))
    return written


if __name__ == "__main__":
    print(f"{fetch(Path(sys.argv[1]))} tickets have new messages")
