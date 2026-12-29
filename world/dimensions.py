"""The right rows of the dimensions, by the rules in docs/reports.md: customers and products with their history, the accounts,
the calendar and the exchange rates."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.answers import segments
from world.catalogue import Product
from world.company import State
from world.finance import ACCOUNTS
from world.identity import STORE
from world.office import Rate

ALWAYS = datetime(1900, 1, 1)
CALENDAR = date(2024, 12, 30), date(2027, 1, 3)
DAYS_AFTER = 3  # that the newest rate is good for


@dataclass
class History:
    """The versions of each key, oldest first, as (values, valid from). It sees the state of every evening."""

    versions: dict[object, list[tuple[tuple, object]]] = field(default_factory=dict)

    def see(self, key: object, values: tuple, since: object) -> None:
        known = self.versions.setdefault(key, [])
        if not known:
            known.append((values, ALWAYS))
        elif known[-1][0] != values:
            known.append((values, since))

    def rows(self) -> list[tuple]:
        """(key, values, valid from, valid to, is current)"""
        found = []
        for key, versions in self.versions.items():
            ends = [since for _, since in versions[1:]] + [None]
            found += [(key, values, since, end, end is None) for (values, since), end in zip(versions, ends)]
        return found


@dataclass
class Dimensions:
    """For products, a time is the number of the day of play: that of the run is known only to who starts it."""

    customers: History = field(default_factory=History)
    products: History = field(default_factory=History)

    def see(self, day: int, state: State, products: dict[str, Product]) -> None:
        for c in state.customers.values():
            since = c.updated_at.astimezone(timezone.utc).replace(tzinfo=None)
            self.customers.see(c.id, (c.country, c.postcode, c.deleted_at is not None), since)
        for p in products.values():
            for v in p.variants:
                self.products.see(v.sku, (" > ".join(p.category), v.price, p.is_discontinued), day)

    def right(self, state: State, persons: dict[int, int], products: dict[str, Product], rates: list[Rate]) -> dict:
        segment = segments(state, persons)
        items = {v.sku: (p.id, v.ean, p.name_de, v.colour, v.size) for p in products.values() for v in p.variants}
        return {
            "dim_customer": [
                (key, persons[STORE + key], *values, segment[key], *times) for key, values, *times in self.customers.rows()
            ],
            "dim_product": [(sku, *items[sku], *values, *times) for sku, values, *times in self.products.rows()],
            "dim_account": accounts(),
            "dim_date": calendar(),
            "fx_daily": daily(rates),
        }


def accounts() -> list[tuple]:
    names = {number: name for number, name, _ in ACCOUNTS}
    above = {number: parent for number, _, parent in ACCOUNTS}
    rows = []
    for number, name, parent in ACCOUNTS:
        branch = [number]
        while above[branch[0]]:
            branch.insert(0, above[branch[0]])
        path = " > ".join(names[account] for account in branch)
        rows.append((number, name, parent, len(branch), branch[0], path, number not in above.values()))
    return rows


def calendar() -> list[tuple]:
    first, last = CALENDAR
    rows = []
    for number in range((last - first).days + 1):
        day = first + timedelta(days=number)
        year, week, weekday = day.isocalendar()
        # The months of a year as the weeks that they have. A 53rd week goes to the last.
        months = [month for month, weeks in enumerate([4, 4, 5] * 4, start=1) for _ in range(weeks)] + [12]
        month = months[week - 1]
        works = [weekday <= 5 and day not in holidays(country, day.year) for country in ("DE", "AT", "CH")]
        rows.append((day, year, (month + 2) // 3, month, week, day - timedelta(days=weekday - 1), *works))
    return rows


def holidays(country: str, year: int) -> set[date]:
    """Those of the whole country."""
    fixed = {
        "DE": ["01-01", "05-01", "10-03", "12-25", "12-26"],
        "AT": ["01-01", "01-06", "05-01", "08-15", "10-26", "11-01", "12-08", "12-25", "12-26"],
        "CH": ["01-01", "08-01", "12-25"],
    }
    after_easter = {"DE": [-2, 1, 39, 50], "AT": [1, 39, 50, 60], "CH": [39]}
    moving = {easter(year) + timedelta(days=days) for days in after_easter[country]}
    return {date.fromisoformat(f"{year}-{day}") for day in fixed[country]} | moving


def easter(year: int) -> date:
    """By the rule of Gauss, which holds from 1900 to 2099."""
    d = (19 * (year % 19) + 24) % 30
    e = (2 * (year % 4) + 4 * (year % 7) + 6 * d + 5) % 7
    if d + e >= 35 or (d == 28 and e == 6 and year % 19 > 10):
        e -= 7
    return date(year, 3, 22) + timedelta(days=d + e)


def daily(rates: list[Rate]) -> list[tuple]:
    known = {(rate.day, rate.currency): rate.per_euro for rate in rates}
    first, last = min(rate.day for rate in rates), max(rate.day for rate in rates)
    rows, newest = [], {}
    for number in range((last - first).days + 1 + DAYS_AFTER):
        day = first + timedelta(days=number)
        for currency in {rate.currency for rate in rates}:
            if (day, currency) in known:
                newest[currency] = (known[day, currency], day)
            rows.append((day, currency, *newest[currency]))
        rows.append((day, "EUR", Decimal(1), day))
    return rows
