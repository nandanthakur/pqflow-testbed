"""The tills of the shops: one file per shop and day, in Latin-1, as a German program from 1998 writes it."""

import random
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from world.company import BERLIN
from world.office import SHOPS

NAMES = ["Zelt Größe L", 'Schlafsack "Fjäll"', "Kocher", "Rucksack 40 l", "Stirnlampe", "Wanderstöcke"]
# On this day a till was offline, and its last receipt is missing in the file. The next day both files come again, one
# as it was and one complete.
OFFLINE_DAY = date(2026, 7, 1)
OFFLINE, AS_BEFORE = "HAM", "BER"
POSTCODES = ["01067", "04109", "20095", "50667", "80331", "99084"]


@dataclass(frozen=True)
class Sale:
    shop_id: str
    receipt: int
    line: int
    sold_at: datetime
    sku: str
    name: str
    quantity: int  # below zero: brought back
    amount: Decimal
    postcode: str | None  # not everyone wants to say


def sales(seed: int, shop: str, day: date) -> list[Sale]:
    rng = random.Random(f"{seed} tills {shop} {day}")
    found = []
    for number in range(1, rng.randint(5, 12) + 1):
        receipt = int(f"{day:%y%m%d}{number:03}")
        sold_at = datetime.combine(day, time(rng.randrange(10, 20), rng.randrange(60)), BERLIN)
        postcode = rng.choice([None, *POSTCODES])
        sign = -1 if rng.random() < 0.05 else 1
        for line in range(1, rng.randint(1, 3) + 1):
            quantity, price = rng.randint(1, 3), Decimal(rng.randrange(299, 149_999)) / 100
            sku = rng.randrange(400)
            found.append(
                Sale(shop, receipt, line, sold_at.astimezone(timezone.utc).replace(tzinfo=None), f"HO-{sku:04}",
                     NAMES[sku % len(NAMES)], sign * quantity, sign * quantity * price, postcode)
            )
    return found


def deliver(folder: Path, seed: int, days: list[date]) -> dict[tuple[str, date], list[Sale]]:
    """Write a file for each shop and day, but not for Sundays, and those that come again. Returns what is in them."""
    delivered = {}
    for shop in SHOPS:
        (folder / shop.id).mkdir(parents=True, exist_ok=True)
        for day in days:
            for of_day in arriving(shop.id, day):
                rows = sales(seed, shop.id, of_day)
                if (shop.id, of_day, day) == (OFFLINE, OFFLINE_DAY, OFFLINE_DAY):
                    rows = [row for row in rows if row.receipt != rows[-1].receipt]
                (folder / shop.id / f"{of_day}.csv").write_bytes(as_file(shop.name, of_day, rows).encode("latin-1"))
                delivered[shop.id, of_day] = rows
    return delivered


def arriving(shop: str, day: date) -> list[date]:
    """The days whose files this shop sends on this one."""
    again = []
    if day == OFFLINE_DAY + timedelta(days=1) and shop in (OFFLINE, AS_BEFORE):
        again = [OFFLINE_DAY]
    return again + ([day] if day.weekday() != 6 else [])


def as_file(shop: str, day: date, rows: list[Sale]) -> str:
    """Two lines before the header, a total at the end, and lines of different length."""
    lines = [f"Kassenbericht;{day:%d.%m.%Y}", f"Filiale;{shop};", "Bon;Pos;Zeit;Artikel;Bezeichnung;Menge;Betrag;PLZ"]
    for row in rows:
        local = row.sold_at.replace(tzinfo=timezone.utc).astimezone(BERLIN)
        lines.append(f"{row.receipt};{row.line};{local:%H:%M};{row.sku};{row.name};{row.quantity};"
                     f"{german(row.amount)};{row.postcode or ''}")
    lines.append(f"Summe;;;;;{sum(row.quantity for row in rows)};{german(sum(row.amount for row in rows))}")
    return "\n".join(lines) + "\n"


def german(amount: Decimal) -> str:
    """1.234,56"""
    return f"{amount:,.2f}".translate(str.maketrans(",.", ".,"))
