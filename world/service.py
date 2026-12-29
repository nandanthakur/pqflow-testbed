"""How long customers waited for the answers of support, by the rules in docs/reports.md.

It goes through each wait hour by hour and adds up the seconds in which support works.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from functools import cache

from world.company import BERLIN, State
from world.dimensions import holidays
from world.identity import STORE, SUPPORT
from world.support import Ticket

OPENS, CLOSES = 9, 17
TARGET = 8 * 60  # minutes
HOUR = timedelta(hours=1)
SATURDAY = 5
TENTH = Decimal("0.1")


def right(today: date, state: State, tickets: dict[int, Ticket], persons: dict[int, int]) -> dict[str, list[tuple]]:
    """`persons` has the person of each record."""
    rows = answers(today, state, tickets, persons)
    return {"fct_answers": rows, "rep_service_level": service_level(rows)}


def answers(today: date, state: State, tickets: dict[int, Ticket], persons: dict[int, int]) -> list[tuple]:
    country = {}
    for customer in sorted(state.customers.values(), key=lambda customer: customer.id):
        country.setdefault(persons[STORE + customer.id], customer.country)
    end = datetime.combine(today + timedelta(days=1), datetime.min.time())
    rows = []
    for ticket in tickets.values():
        home = country.get(persons[SUPPORT + ticket.id])
        for place, message in enumerate(ticket.messages):
            if message.author != "customer":
                continue
            answered_at = next((m.sent_at for m in ticket.messages[place:] if m.author == "agent"), None)
            asked = in_berlin(message.sent_at)
            minutes = working_seconds(asked, in_berlin(answered_at) if answered_at else end, home) // 60
            result = "late" if minutes > TARGET else "in time" if answered_at else "waiting"
            rows.append((message.id, ticket.id, home, message.sent_at, answered_at, asked.date(), minutes, result))
    return rows


def in_berlin(utc: datetime) -> datetime:
    return utc.replace(tzinfo=timezone.utc).astimezone(BERLIN).replace(tzinfo=None)


def working_seconds(start: datetime, end: datetime, country: str | None) -> int:
    seconds = 0
    while start < end:
        until = min(start.replace(minute=0, second=0) + HOUR, end)
        if OPENS <= start.hour < CLOSES and is_workday(start.date(), country):
            seconds += int((until - start).total_seconds())
        start = until
    return seconds


@cache
def is_workday(day: date, country: str | None) -> bool:
    # There is no list for the Netherlands, nor for who isn't in the store. For them it is Germany, where support is.
    return day.weekday() < SATURDAY and day not in holidays(country if country in ("AT", "CH") else "DE", day.year)


def service_level(rows: list[tuple]) -> list[tuple]:
    groups = defaultdict(list)
    for _, _, country, _, answered_at, day, minutes, result in rows:
        groups[day.replace(day=1), country or "unknown"].append((minutes, answered_at is not None, result))
    found = []
    for key, questions in groups.items():
        results = [result for *_, result in questions]
        in_time, late, waiting = (results.count(name) for name in ("in time", "late", "waiting"))
        percent = rounded(Fraction(100 * in_time, in_time + late)) if in_time + late else None
        waits = sorted(minutes for minutes, is_answered, _ in questions if is_answered)
        slowest = [percentile(waits, share) for share in (Fraction(1, 2), Fraction(9, 10))]
        found.append((*key, len(questions), in_time, late, waiting, percent, *slowest))
    return found


def percentile(ordered: list[int], share: Fraction) -> Decimal | None:
    """Between two values, in proportion."""
    if not ordered:
        return None
    place = share * (len(ordered) - 1)
    below = int(place)
    above = min(below + 1, len(ordered) - 1)
    return rounded(ordered[below] + (place - below) * (ordered[above] - ordered[below]))


def rounded(exact: Fraction) -> Decimal:
    """To one place. All are above zero, so half goes up."""
    return Decimal(int(exact * 10 + Fraction(1, 2))) * TENTH
