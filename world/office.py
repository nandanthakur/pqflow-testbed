"""What people keep by hand: the budget in Excel, the register of the shops in SQLite, and the bank's exchange rates."""

import random
import sqlite3
from dataclasses import astuple, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook

MONTHS = ["Jan", "Feb", "Mrz", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
# About what each account has in a month, in euros.
PLANNED = {
    "4000 Web store": 880_000,
    "4100 Shops": 3_500_000,
    "4200 Memberships": 9_000,
    "6000 Freight": 4_000,
    "6100 Rent": 25_500,
    "6200 Marketing": 3_100,
}


@dataclass(frozen=True)
class Shop:
    id: str
    name: str
    country: str
    latitude: float
    longitude: float
    opened: date


SHOPS = [
    Shop("BER", "Berlin", "DE", 52.5200, 13.4050, date(2011, 3, 1)),
    Shop("HAM", "Hamburg", "DE", 53.5511, 9.9937, date(2012, 9, 15)),
    Shop("KOE", "Köln", "DE", 50.9375, 6.9603, date(2014, 5, 2)),
    Shop("MUC", "München", "DE", 48.1351, 11.5820, date(2015, 4, 1)),
    Shop("WIE", "Wien", "AT", 48.2082, 16.3738, date(2018, 10, 1)),
    Shop("ZRH", "Zürich", "CH", 47.3769, 8.5417, date(2021, 6, 1)),
]


@dataclass(frozen=True)
class Budget:
    account: str
    month: date
    euros: Decimal


@dataclass(frozen=True)
class Rate:
    day: date
    currency: str
    per_euro: Decimal


def write_shops(path: Path) -> None:
    connection = sqlite3.connect(path)
    columns = "id TEXT, name TEXT, country TEXT, latitude REAL, longitude REAL, opened DATE"
    connection.execute(f"CREATE TABLE shops ({columns})")
    rows = [(*astuple(shop)[:-1], shop.opened.isoformat()) for shop in SHOPS]
    connection.executemany("INSERT INTO shops VALUES (?, ?, ?, ?, ?, ?)", rows)
    connection.commit()
    connection.close()


def budget(seed: int) -> list[Budget]:
    """Up to a fifth more or less than what will happen. Some type whole euros and some cents. Memberships start in April, so the
    cells before are empty."""
    rng = random.Random(f"{seed} budget")
    return [
        Budget(account, date(2026, month, 1), typed(rng, rng.randrange(PLANNED[account] * 80, PLANNED[account] * 120)))
        for account in PLANNED
        for month in range(1, 13)
        if month >= 4 or "Memberships" not in account
    ]


def typed(rng: random.Random, cents: int) -> Decimal:
    return Decimal(cents // 100) if rng.random() < 0.5 else Decimal(cents) / 100


def write_budget(path: Path, rows: list[Budget]) -> None:
    """A column per month, on the second sheet."""
    book = Workbook()
    book.active.title = "Notizen"
    book.active.append(["Stand: Dezember, freigegeben von der Geschäftsführung"])
    sheet = book.create_sheet("Budget 2026")
    sheet.append(["Konto", *MONTHS])
    cells = {(row.account, row.month.month): row.euros for row in rows}
    for account in PLANNED:
        sheet.append([account, *(cells.get((account, month)) for month in range(1, 13))])
    book.save(path)


def rates(seed: int, days: list[date]) -> list[Rate]:
    """None at weekends."""
    found = []
    for day in days:
        if day.weekday() < 5:
            rng = random.Random(f"{seed} rates {day}")
            found.append(Rate(day, "CHF", Decimal(rng.randrange(9_200, 9_700)) / 10_000))
            found.append(Rate(day, "USD", Decimal(rng.randrange(10_400, 11_800)) / 10_000))
    return found


def rates_as_csv(rows: list[Rate]) -> bytes:
    return "".join(["date,currency,rate\n", *(f"{r.day},{r.currency},{r.per_euro:.4f}\n" for r in rows)]).encode()
