"""The carrier: a file of fixed widths for each day, and a bill in XML on the first of each month."""

import random
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as xml

from world.company import BERLIN, State


@dataclass(frozen=True)
class Shipment:
    tracking: str
    order_id: int
    grams: int


@dataclass(frozen=True)
class Event:
    tracking: str
    happened_at: datetime
    code: str  # PUP picked up, DLV delivered, RET brought back


@dataclass(frozen=True)
class Charge:
    bill: str
    tracking: str
    kind: str
    euros: Decimal


@dataclass(frozen=True)
class Delivered:
    shipments: list[Shipment]
    events: list[Event]
    charges: list[Charge]


def journey(seed: int, order_id: int, ordered: date) -> tuple[Shipment, list[Event]]:
    rng = random.Random(f"{seed} parcel {order_id}")
    shipment = Shipment(f"N{order_id:09}", order_id, rng.randrange(150, 20_000))
    picked_up = ordered + timedelta(days=rng.randint(1, 2))
    arrived = picked_up + timedelta(days=rng.randint(1, 4))
    steps = [(picked_up, "PUP", 17), (arrived, "RET" if rng.random() < 0.03 else "DLV", rng.randrange(8, 17))]
    return shipment, [
        Event(shipment.tracking, in_utc(datetime.combine(day, time(hour, rng.randrange(60)), BERLIN)), code)
        for day, code, hour in steps
    ]


def in_utc(local: datetime) -> datetime:
    return local.astimezone(timezone.utc).replace(tzinfo=None)


def deliver(folder: Path, seed: int, days: list[date], paid: State) -> Delivered:
    """The files of these days, for the orders that are paid. Returns what is in them."""
    (folder / "tracking").mkdir(parents=True, exist_ok=True)
    (folder / "bills").mkdir(parents=True, exist_ok=True)
    found = Delivered([], [], [])
    parcels, events, months = defaultdict(list), defaultdict(list), defaultdict(list)
    for order in paid.orders.values():
        if order.status == "paid":
            shipment, steps = journey(seed, order.id, order.ordered_at.astimezone(BERLIN).date())
            for event in steps:
                day = event.happened_at.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()
                events[day].append(event)
                if event.code == "PUP":
                    parcels[day].append(shipment)
                    months[(day.year, day.month)].append(shipment)
    for day in days:
        (folder / "tracking" / f"NORD_{day:%Y%m%d}.txt").write_text(as_file(day, parcels[day], events[day]))
        found.shipments.extend(parcels[day])
        found.events.extend(events[day])
        before = day - timedelta(days=1)
        if day.day == 1 and (before.year, before.month) in months:
            bill = f"NR-{before:%Y-%m}"
            charges = [charge for shipment in months[(before.year, before.month)] for charge in priced(bill, shipment)]
            write_bill(folder / "bills" / f"{bill}.xml", bill, charges)
            found.charges.extend(charges)
    return found


def as_file(day: date, shipments: list[Shipment], events: list[Event]) -> str:
    """H and T are the first and the last line, S a shipment, E something that happened to one."""
    lines = [f"H{day:%Y%m%d}"]
    lines += [f"S{s.tracking}{s.order_id:010}{s.grams:08}" for s in shipments]
    for event in events:
        local = event.happened_at.replace(tzinfo=timezone.utc).astimezone(BERLIN)
        lines.append(f"E{event.tracking}{local:%Y%m%d%H%M}{event.code}")
    lines.append(f"T{len(shipments) + len(events):08}")
    return "\n".join(lines) + "\n"


def priced(bill: str, shipment: Shipment) -> list[Charge]:
    """Freight for every shipment, and more for one above 10 kg."""
    charges = [Charge(bill, shipment.tracking, "freight", Decimal(390 + shipment.grams // 100) / 100)]
    if shipment.grams > 10_000:
        charges.append(Charge(bill, shipment.tracking, "heavy", Decimal("4.50")))
    return charges


def write_bill(path: Path, bill: str, charges: list[Charge]) -> None:
    """Each shipment has a list of its own charges, over several lines."""
    root = xml.Element("Bill", number=bill)
    of_shipment = {}
    for charge in charges:
        if charge.tracking not in of_shipment:
            of_shipment[charge.tracking] = xml.SubElement(root, "Shipment", tracking=charge.tracking)
        xml.SubElement(of_shipment[charge.tracking], "Charge", kind=charge.kind).text = str(charge.euros)
    xml.indent(root)
    xml.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
