"""The warehouse: a MySQL database that knows items only by the code on the box, and the stock only as it is now."""

import random
from collections import defaultdict
from dataclasses import astuple, dataclass, field, replace
from datetime import date, datetime, time, timedelta

from pymysql.connections import Connection

from world.carrier import in_utc, journey
from world.catalogue import SKUS, ean
from world.company import BERLIN, State

TABLES = [
    "CREATE TABLE stock (item char(13) PRIMARY KEY, quantity int NOT NULL)",
    """CREATE TABLE movements (
      id bigint PRIMARY KEY, item char(13) NOT NULL, kind enum('receive', 'ship', 'return') NOT NULL,
      quantity int NOT NULL, order_id bigint, moved_at timestamp NOT NULL, KEY (moved_at)
    )""",
    """CREATE TABLE receipts (
      id bigint PRIMARY KEY, purchase_order varchar(12) NOT NULL, item char(13) NOT NULL,
      quantity int NOT NULL, received_at timestamp NOT NULL
    )""",
]
# On this day somebody notes a box twice, and on the next the warehouse deletes the second one.
TWICE_ON = date(2026, 7, 8)
LOW = 10  # with fewer in stock, more are ordered


@dataclass(frozen=True)
class Movement:
    id: int
    item: str
    kind: str
    quantity: int
    order_id: int | None
    moved_at: datetime


@dataclass(frozen=True)
class Receipt:
    id: int
    purchase_order: str
    item: str
    quantity: int
    received_at: datetime


@dataclass(frozen=True)
class Purchase:
    """What was ordered from a supplier. Finance has it, not the warehouse."""

    number: str
    item: str
    quantity: int
    ordered_on: date


@dataclass
class Warehouse:
    seed: int
    stock: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    movements: list[Movement] = field(default_factory=list)
    receipts: list[Receipt] = field(default_factory=list)
    purchases: list[Purchase] = field(default_factory=list)
    coming: dict[str, tuple[date, Purchase]] = field(default_factory=dict)
    deleted: int = 0  # movements, and as many receipts. Their numbers are never used again

    def work(self, days: list[date], paid: State) -> None:
        """Receive, ship and take back on these days, for the parcels that the carrier moves on them."""
        lines = defaultdict(list)
        for line in paid.lines.values():
            lines[line.order_id].append(line)
        parcels, wanted = defaultdict(list), set(days)
        for order in paid.orders.values():
            if order.status == "paid":
                for event in journey(self.seed, order.id, order.ordered_at.astimezone(BERLIN).date())[1]:
                    day = event.happened_at.date()  # neither a pick-up nor a delivery is near midnight
                    if day in wanted and event.code in ("PUP", "RET"):
                        parcels[day].append((event, order.id))
        for day in days:
            rng = random.Random(f"{self.seed} warehouse {day}")
            if day == TWICE_ON + timedelta(days=1):
                self.delete_the_second_box()
            if not self.purchases:
                for sku in SKUS:
                    self.receive(rng, self.buy(ean(sku), rng.randrange(30, 80), day), day)
            for due, purchase in [value for value in self.coming.values() if value[0] == day]:
                del self.coming[purchase.item]
                self.receive(rng, purchase, due)
            for event, order_id in sorted(parcels[day], key=lambda parcel: (parcel[0].happened_at, parcel[1])):
                for line in lines[order_id]:
                    item = ean(line.sku)
                    if event.code == "RET":
                        self.move(item, "return", line.quantity, order_id, event.happened_at)
                        continue
                    missing = line.quantity - self.stock[item]
                    if missing > 0:
                        # The supplier next door brings what is missing, and exactly that.
                        self.receive(rng, self.buy(item, missing, day), day, is_short=False)
                    self.move(item, "ship", -line.quantity, order_id, event.happened_at)
            for item, quantity in self.stock.items():
                if quantity < LOW and item not in self.coming:
                    due = day + timedelta(days=rng.randint(3, 14))
                    self.coming[item] = (due, self.buy(item, rng.randrange(20, 60), day))
            if day == TWICE_ON:
                self.note_again(self.receipts[-1])

    def note_again(self, box: Receipt) -> None:
        self.receipts.append(replace(box, id=box.id + 1))
        self.move(box.item, "receive", box.quantity, None, box.received_at)

    def delete_the_second_box(self) -> None:
        """Nothing has been taken out of it, as it was the last thing of its day."""
        self.receipts.pop()
        movement = self.movements.pop()
        self.stock[movement.item] -= movement.quantity
        self.deleted += 1

    def buy(self, item: str, quantity: int, day: date) -> Purchase:
        purchase = Purchase(f"PO-{len(self.purchases) + 1:06}", item, quantity, day)
        self.purchases.append(purchase)
        return purchase

    def receive(self, rng: random.Random, purchase: Purchase, day: date, is_short: bool | None = None) -> None:
        """Now and then a box has fewer than were ordered."""
        is_short = rng.random() < 0.03 if is_short is None else is_short
        quantity = purchase.quantity - (rng.randint(1, 3) if is_short else 0)
        at = in_utc(datetime.combine(day, time(6, rng.randrange(60)), BERLIN))
        self.receipts.append(Receipt(len(self.receipts) + self.deleted + 1, purchase.number, purchase.item, quantity, at))
        self.move(purchase.item, "receive", quantity, None, at)

    def move(self, item: str, kind: str, quantity: int, order_id: int | None, at: datetime) -> None:
        self.movements.append(Movement(len(self.movements) + self.deleted + 1, item, kind, quantity, order_id, at))
        self.stock[item] += quantity

    def right(self) -> dict[str, list[tuple]]:
        """The rows of the staging models."""
        return {
            "stg_stock": [(item, quantity) for item, quantity in self.stock.items() if quantity],
            "stg_stock_movements": [astuple(movement) for movement in self.movements],
            "stg_receipts": [astuple(receipt) for receipt in self.receipts],
        }


def create(connection: Connection) -> None:
    with connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(table)


def load(connection: Connection, warehouse: Warehouse) -> dict[str, int]:
    """Add what is new, and delete what is gone. An item that is out of stock has no row."""
    added = {}
    with connection.cursor() as cursor:
        for table, rows in (("movements", warehouse.movements), ("receipts", warehouse.receipts)):
            cursor.execute(f"SELECT id FROM {table}")
            there, now = {number for (number,) in cursor.fetchall()}, {row.id for row in rows}
            cursor.executemany(f"DELETE FROM {table} WHERE id = %s", sorted(there - now))
            new = [astuple(row) for row in rows if row.id not in there]
            places = ", ".join(["%s"] * len(new[0])) if new else ""
            cursor.executemany(f"INSERT INTO {table} VALUES ({places})", new)
            added[table] = len(new)
        cursor.executemany(
            "INSERT INTO stock VALUES (%s, %s) ON DUPLICATE KEY UPDATE quantity = VALUES(quantity)",
            [(item, quantity) for item, quantity in warehouse.stock.items() if quantity],
        )
        gone = [item for item, quantity in warehouse.stock.items() if not quantity]
        added["items out of stock"] = cursor.executemany("DELETE FROM stock WHERE item = %s", gone) or 0
    connection.commit()
    return added
