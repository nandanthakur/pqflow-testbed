"""Two people ask to be erased, and every system does it in its own way.

The store, billing and support keep their rows and take out who it was, as the money and the answers still count. The CRM
deletes the contact, and says so in a row with nothing but its number.
"""

import random
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone

from world.billing import Billing, at
from world.company import State
from world.identity import BILLING, CRM, STORE, SUPPORT, Record, digits, number, records, truth
from world.support import Ticket

ERASED_ON = date(2026, 7, 9)
PEOPLE = 2
NO_TEXT = "[gelöscht]"


@dataclass(frozen=True)
class Erased:
    """The numbers of their rows in each system, and the words by which they could still be found."""

    customers: frozenset[int] = frozenset()
    memberships: frozenset[str] = frozenset()
    contacts: frozenset[int] = frozenset()
    tickets: frozenset[int] = frozenset()
    words: frozenset[str] = field(default=frozenset(), repr=False)
    at: datetime = at(ERASED_ON, 10)  # in UTC, without a zone


def choose(seed: int, state: State, billing: Billing, tickets: dict[int, Ticket]) -> Erased:
    """Two people whom all four systems know, who are no members any more, and share no address and no phone with others."""
    who = truth(seed, state, billing, tickets)
    of_person, users = defaultdict(list), defaultdict(set)
    for record in records(state, billing, tickets):
        of_person[who[record.id]].append(record)
        for word in words([record]):
            users[word].add(who[record.id])
    ended = {BILLING + number(m.id) for m in billing.memberships.values() if m.ended_at}
    found = [
        person
        for person, theirs in of_person.items()
        if len({record.system for record in theirs}) == 4
        and all(record.id in ended for record in theirs if record.system == "billing")
        and all(users[word] == {person} for word in words(theirs))
    ]
    theirs = [r for person in random.Random(f"{seed} erased").sample(sorted(found), PEOPLE) for r in of_person[person]]
    return Erased(
        frozenset(r.id - STORE for r in theirs if r.system == "store"),
        frozenset(m for m in billing.memberships if BILLING + number(m) in {r.id for r in theirs}),
        frozenset(r.id - CRM for r in theirs if r.system == "crm"),
        frozenset(r.id - SUPPORT for r in theirs if r.system == "support"),
        frozenset(words(theirs)),
    )


def words(found: Iterable[Record]) -> set[str]:
    """Addresses and phones, as `records` has them. A name says little: many have the same."""
    return {word for record in found for word in (record.email, record.phone) if word}


def from_store_and_crm(state: State, erased: Erased) -> State:
    """The orders stay: the customer of each has a number and a country, and nothing else."""
    when = erased.at.replace(tzinfo=timezone.utc)
    customers = {
        n: replace(
            customer, email=address("store", n), name=f"erased {n}", phone=None, postcode="", updated_at=when,
            deleted_at=customer.deleted_at or when,
        )
        if n in erased.customers
        else customer
        for n, customer in state.customers.items()
    }
    contacts, about = (
        {n: value for n, value in rows.items() if n not in erased.contacts} for rows in (state.contacts, state.about)
    )
    return replace(state, customers=customers, contacts=contacts, about=about)


def from_billing(billing: Billing, erased: Erased) -> None:
    for key in erased.memberships:
        blank = {"email": address("billing", key), "name": f"erased {key}", "postcode": ""}
        billing.memberships[key] = replace(billing.memberships[key], **blank)


def from_support(tickets: dict[int, Ticket], erased: Erased) -> dict[int, Ticket]:
    """What they wrote goes too, and what support answered stays."""
    found = dict(tickets)
    for n in erased.tickets:
        messages = tuple(replace(m, text=NO_TEXT) if m.author == "customer" else m for m in tickets[n].messages)
        blank = {"email": address("support", n), "name": f"erased {n}", "messages": messages}
        found[n] = replace(tickets[n], updated_at=max(tickets[n].updated_at, erased.at), **blank)
    return found


def address(system: str, key: object) -> str:
    """Another one for each row, or the rows would look like the same person."""
    return f"erased-{system}-{key}@example.com"


def has_word(text: str, words: Iterable[str]) -> bool:
    """Whether one of the words is in the text, however it is written."""
    small, numbers = text.lower(), digits(text)
    return any(word in small or word == numbers for word in words)
