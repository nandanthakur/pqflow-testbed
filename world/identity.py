"""Which records of four systems are the same person: by the rules in docs/reports.md, and in truth."""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import combinations

from world.billing import Billing
from world.company import State
from world.people import person_of
from world.support import Ticket

MOST_RECORDS = 10  # an address or a number that more records have says nothing
MOST_LETTERS = 2
STORE, BILLING, CRM, SUPPORT = (n * 1_000_000_000 for n in (1, 2, 3, 4))
SYSTEMS = {STORE: "store", BILLING: "billing", CRM: "crm", SUPPORT: "support"}


@dataclass(frozen=True)
class Record:
    id: int
    name: str
    email: str | None
    phone: str | None = None
    postcode: str | None = None

    @property
    def system(self) -> str:
        return SYSTEMS[self.id // STORE * STORE]


def records(state: State, billing: Billing, tickets: dict[int, Ticket]) -> list[Record]:
    """As they were typed, but addresses and numbers in one form."""
    found = [Record(STORE + c.id, c.name, c.email, c.phone, c.postcode) for c in state.customers.values()]
    found += [Record(BILLING + number(m.id), m.name, m.email, None, m.postcode) for m in billing.memberships.values()]
    found += [Record(CRM + c.id, c.name, c.email, c.phone) for c in state.contacts.values()]
    found += [Record(SUPPORT + t.id, t.name, t.email) for t in tickets.values()]
    found = [replace(r, email=r.email.strip().lower(), phone=digits(r.phone)) for r in found]
    emails, phones = Counter(r.email for r in found), Counter(r.phone for r in found)
    return [
        replace(
            r,
            email=r.email if emails[r.email] <= MOST_RECORDS else None,
            phone=r.phone if phones[r.phone] <= MOST_RECORDS else None,
        )
        for r in found
    ]


def number(membership: str) -> int:
    return int(membership.removeprefix("mem_"))


def digits(phone: str | None) -> str | None:
    return "".join(filter(str.isdecimal, phone))[-9:] if phone else None


def plain(name: str) -> str:
    """Only for comparing: `Müller, Anna`, `ANNA MUELLER` and `Anna  Muller` are the same."""
    if "," in name:
        name = " ".join(reversed(name.split(", ")))
    letters = unicodedata.normalize("NFD", " ".join(name.lower().split()).replace("ß", "ss"))
    letters = "".join(letter for letter in letters if not unicodedata.combining(letter))
    return re.sub("([aou])e", r"\1", letters)


def letters_apart(a: str, b: str) -> int:
    """How many letters have to be added, removed or changed."""
    row = list(range(len(b) + 1))
    for i, letter in enumerate(a, start=1):
        before, row[0] = row[0], i
        for j, other in enumerate(b, start=1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (letter != other))
    return row[-1]


def persons(found: list[Record]) -> dict[int, int]:
    """The person of each record: the lowest record that it is connected with."""
    lowest = {record.id: record.id for record in found}

    def root(record: int) -> int:
        while lowest[record] != record:
            record = lowest[record]
        return record

    def join(a: Record, b: Record) -> None:
        first, second = sorted((root(a.id), root(b.id)))
        lowest[second] = first

    names = {record.id: plain(record.name) for record in found}
    for group in alike(found, lambda r: r.email):
        for other in group[1:]:
            join(group[0], other)
    for group in alike(found, lambda r: r.phone):
        for a, b in combinations(group, 2):
            if letters_apart(names[a.id], names[b.id]) <= MOST_LETTERS:
                join(a, b)
    for group in alike(found, lambda r: r.postcode and (r.postcode, names[r.id])):
        for other in group[1:]:
            join(group[0], other)
    return {record.id: root(record.id) for record in found}


def alike(found: list[Record], key) -> Iterable[list[Record]]:
    groups = defaultdict(list)
    for record in found:
        if key(record):
            groups[key(record)].append(record)
    return groups.values()


def right(found: list[Record]) -> dict[str, list[tuple]]:
    """The rows of the models."""
    of = persons(found)
    members = defaultdict(list)
    for record in sorted(found, key=lambda r: r.id):
        members[of[record.id]].append(record)
    return {
        "person_records": [(r.id, r.system, r.name, plain(r.name), r.email, r.phone, r.postcode) for r in found],
        "customer_identity": [(r.id, r.system, of[r.id]) for r in found],
        "dim_person": [
            (person, *(first(group, name) for name in ("name", "email", "phone", "postcode")))
            + tuple(sum(r.system == system for r in group) for system in SYSTEMS.values())
            for person, group in members.items()
        ],
    }


def first(group: list[Record], name: str) -> str | None:
    return next((value for r in group if (value := getattr(r, name)) is not None), None)


def truth(seed: int, state: State, billing: Billing, tickets: dict[int, Ticket]) -> dict[int, int]:
    """Who each record really is about, which only the generator knows."""
    customers = {STORE + key: key for key in state.customers}
    customers |= {BILLING + number(key): customer for key, customer in billing.about.items()}
    customers |= {CRM + key: customer for key, customer in state.about.items()}
    customers |= {SUPPORT + key: ticket.customer for key, ticket in tickets.items()}
    return {record: person_of(seed, customer) for record, customer in customers.items()}


@dataclass(frozen=True)
class Score:
    """In pairs of records of the same person."""

    true: int
    missed: int
    wrong: int


def score(true: dict[int, int], found: dict[int, int]) -> Score:
    both = pairs(Counter((true[record], found[record]) for record in true))
    of_true, of_found = pairs(Counter(true.values())), pairs(Counter(found.values()))
    return Score(of_true, of_true - both, of_found - both)


def pairs(sizes: Counter) -> int:
    return sum(n * (n - 1) // 2 for n in sizes.values())
