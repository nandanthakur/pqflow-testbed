"""What advertising costs, as the platform exports it: a file with a row per day and campaign, in millionths of a euro."""

import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from world.company import OPENED

# The platform has names of its own for what the links call `tents`, `summer_sale` and `alps-2026`. A newsletter costs nothing.
PAID = [("Search", "Tents"), ("Social", "Summer Sale"), ("Partner", "Alps 2026")]
DAYS_OPEN = 3  # for so long the costs of a day still grow


@dataclass(frozen=True)
class AdCost:
    day: date
    channel: str
    campaign: str
    micros: int


def ad_costs(seed: int, today: date) -> list[AdCost]:
    """All days so far, as the platform says it today."""
    found, day = [], OPENED.date()
    while day <= today:
        rng = random.Random(f"{seed} ads {day}")
        for channel, campaign in PAID:
            micros = rng.randrange(8_000_000, 60_000_000)
            found.append(AdCost(day, channel, campaign, micros * 9 // 10 if (today - day).days < DAYS_OPEN else micros))
        day += timedelta(days=1)
    return found


def write_ad_costs(path: Path, rows: list[AdCost]) -> None:
    lines = [f"{row.day},{row.channel},{row.campaign},{row.micros}\n" for row in rows]
    path.write_text("day,channel,campaign,cost_micros\n" + "".join(lines), encoding="utf-8")


def staged(rows: list[AdCost]) -> list[tuple]:
    return [(r.day, r.channel.lower(), campaign_key(r.campaign), Decimal(r.micros) / 1_000_000) for r in rows]


def campaign_key(name: str) -> str:
    """The same for `Summer Sale` and `summer_sale`."""
    return "".join(letter for letter in name.lower() if letter.isalnum())
