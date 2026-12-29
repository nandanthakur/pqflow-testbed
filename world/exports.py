"""What leaves the company, by the rules in docs/reports.md: a file of orders for each country, and the segments for the CRM."""

import csv
import io
from collections.abc import Iterable
from dataclasses import dataclass, field

from world.company import State
from world.identity import CRM

COUNTRIES = ("AT", "CH", "DE", "NL")
HEADER = ["order_id", "ordered_on", "country", "postcode", "amount"]
Models = dict[str, list[tuple]]


def right(models: Models) -> Models:
    """`models` has the right rows of the models below these."""
    kept = {row[0] for row in models["fct_orders"] if row[-2] > row[-1]}
    found = {}
    for order, _, day, _, country, postcode, _, _, amount, _ in models["fct_order_lines"]:
        if order in kept and country:
            *_, so_far = found.get(order, (0,))
            found[order] = (order, day, country, postcode, so_far + amount)
    rows = [found[order] for order in sorted(found)]
    of_country = {country: [row for row in rows if row[2] == country] for country in COUNTRIES}
    return {"export_orders": rows} | {f"export_orders_{name.lower()}": found for name, found in of_country.items()}


def path(country: str) -> str:
    return f"exports/orders_{country}.csv"


def from_csv(body: bytes) -> list[tuple]:
    """The rows as text, without the header, which has to be right too."""
    header, *rows = csv.reader(io.StringIO(body.decode("utf-8")), delimiter=";")
    if header != HEADER:
        raise RuntimeError(f"the header is {header}")
    return [tuple(row) for row in rows]


def as_text(rows: list[tuple]) -> list[tuple]:
    return [tuple("" if value is None else str(value) for value in row) for row in rows]


@dataclass
class Segments:
    """What the CRM has to know of each contact, and every change of it with the number of its day."""

    now: dict[int, str] = field(default_factory=dict)
    changes: list[tuple] = field(default_factory=list)

    def forget(self, contacts: Iterable[int]) -> None:
        """The CRM has deleted them. What it was told before stays in the changes."""
        self.now = {contact: segment for contact, segment in self.now.items() if contact not in contacts}

    def see(self, day: int, state: State, persons: dict[int, int], customers: list[tuple]) -> int:
        """`customers` has the right rows of rep_customers. Returns how many contacts have another segment than before."""
        of_person = {row[0]: row[-1] for row in customers}
        now = {contact: of_person[persons[CRM + contact]] for contact in state.contacts}
        changed = [(contact, segment, day) for contact, segment in now.items() if self.now.get(contact) != segment]
        self.now = now
        self.changes += changed
        return len(changed)
