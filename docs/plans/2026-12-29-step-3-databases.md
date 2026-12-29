# Step 3, part 3: the warehouse, finance and the catalogue

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `./testbed run` also plays the warehouse in MySQL, finance in SQL Server and the catalogue in MongoDB, with their planted problems, and shows that ten new staging models have exactly the right rows on days 0 and 1.

**Architecture:** Each system gets a module in `world/` that works through the days: the warehouse ships what the carrier picks up, orders what runs low and receives it; finance books sales, cancellations, rent and invoices from the same events. So the three agree with the store and with each other, as step 5 needs. A loader brings what changed into each server, and pqflow reads all three directly. The player compares every model row by row.

**Tech stack:** as before, and new: MySQL 8.4, Azure SQL Edge (SQL Server) and MongoDB 8, with their Python clients.

**Design:** [design.md](../design.md). This is the third of the four parts of step 3; the two web APIs (billing, support) follow.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 63 tests pass, and `./testbed run` takes about
30 seconds. All models are right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| System | Tables | Rows on day 0 | Planted problems |
|---|---|---|---|
| Warehouse, MySQL | stock, movements, receipts | 397, 49,944, 3,386 | only today's stock; an item that runs out is deleted for real; items have the code on the box and not the store's; boxes with fewer than ordered |
| Finance, SQL Server | accounts, cost centres, postings, purchase orders, supplier invoices | 13, 7, 14,560, 3,434, 3,386 | an account tree of uneven depth; a posting on 1 July into June; invoices for more than came, or at a higher price; `money`, `datetimeoffset`, padded `char` |
| Catalogue, MongoDB | products with their variants | 167 with 400 variants | a list of objects in each product; fields that are missing; a weight as `300 g` or as `2.5`; no time of change |

On day 1 the warehouse moves 73 times and one item runs out, finance posts 40 lines, among them two for June, and 6 invoices are paid, and
6 products change.

## What the prototype found

- **pqflow reads all three without a problem**: the types of SQL Server, offsets into UTC, deleted rows, appending postings and movements,
  and merging invoices by their number. No new gap.
- **Lists of objects (A06) are half a gap.** `unnest` makes a row of each variant, but as JSON text, and a regular expression for each field
  would be fragile. A view in MongoDB lifts the fields, `project/create_views.py`, in 25 lines. Somebody has to be allowed to make it: pqflow only reads.
- **A watermark on the booking date loses the late posting** without an error. `posted_at` finds it. The planted problem works.
- **Memory is no problem yet.** At most, the five servers took 1.9 GB: SQL Server 510 MB, MongoDB 510, MySQL 450, MinIO 280, Postgres 130.

## To review

| Decision | Choice | Why |
|---|---|---|
| **SQL Server** | `mcr.microsoft.com/azure-sql-edge`, a smaller edition | It is the one that runs on this Mac's processor, and pqflow is tested with it. Microsoft has retired it, so it gets no more updates. **Starting it accepts Microsoft's licence**; pqflow's `docker-compose.yml` does the same |
| **Three new Python packages** | `pymongo` 4.20.3 (1.1 MB, by MongoDB), `pymssql` 2.6.0 (3.3 MB), `PyMySQL` 1.2.4 (46 KB), and `dnspython`, which `pymongo` needs; only in the testbed's container | Python has nothing built in for these servers |
| Passwords | none for MySQL and MongoDB, as they are on a network without a way in or out. SQL Server insists, and gets a new one for each run | No secret is in the repository |
| MySQL's shipments | movements of the kind `ship`, no table of their own | The carrier already has the parcels |
| Goods and invoices | an invoice comes on the day of the goods, and is paid 30 days later | It is enough for comparing order, receipt and invoice in step 5 |
| Incremental models | postings and movements are appended, invoices are merged, the others are built whole | Only these have a time that says what is new. The stock must be whole, or deleted rows would stay |

## Files

| File | Does |
|---|---|
| `compose.yml`, `testbed`, `check/Dockerfile` | the servers, the password and the clients |
| `world/catalogue.py`, `world/warehouse.py`, `world/finance.py` | what happens in each system, its loader and its right rows |
| `world/databases.py` | connects to the three and lets them work day by day |
| `project/create_views.py` | the two views in MongoDB |
| `project/models/staging/`, `project/data_tests/`, `project/pqflow.toml` | 10 models, 2 tests in SQL |
| `check/play.py` | plays them too, and compares |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: Three servers

- [ ] **Commit what is there first**: the number of A21's issue, and this plan

```bash
git add requirements.toml && git commit -m "chore: name the issue of A21"
```

```bash
git add docs/plans/2026-12-29-step-3-databases.md && git commit -m "docs: add the plan for the databases of step 3"
```

- [ ] **Add the servers and their clients**

```diff
diff --git a/compose.yml b/compose.yml
index f748374..820a174 100644
--- a/compose.yml
+++ b/compose.yml
@@ -39,6 +39,47 @@ services:
       interval: 1s
       retries: 30
 
+  # The warehouse.
+  mysql:
+    image: mysql:8.4
+    environment:
+      MYSQL_ALLOW_EMPTY_PASSWORD: "yes"
+      MYSQL_DATABASE: warehouse
+    command: ["--performance-schema=OFF", "--skip-log-bin", "--innodb-flush-log-at-trx-commit=0"]
+    tmpfs: /var/lib/mysql
+    mem_limit: 768m
+    healthcheck:
+      # Over TCP, as for Postgres.
+      test: ["CMD", "mysql", "--host", "127.0.0.1", "--user", "root", "--execute", "SELECT 1"]
+      interval: 1s
+      retries: 60
+
+  # Finance. This edition of SQL Server is the one that also runs on ARM, and the one that pqflow is tested with.
+  mssql:
+    image: mcr.microsoft.com/azure-sql-edge:latest
+    environment:
+      # Whoever runs this accepts Microsoft's licence for it.
+      ACCEPT_EULA: "1"
+      MSSQL_SA_PASSWORD: ${MSSQL_PASSWORD}
+      MSSQL_MEMORY_LIMIT_MB: "1024"
+    mem_limit: 1536m
+    healthcheck:
+      # The image has no client.
+      test: ["CMD", "bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/1433"]
+      interval: 1s
+      retries: 60
+
+  # The catalogue.
+  mongodb:
+    image: mongo:8
+    command: ["--wiredTigerCacheSizeGB", "0.25"]
+    tmpfs: /data/db
+    mem_limit: 768m
+    healthcheck:
+      test: ["CMD", "mongosh", "--quiet", "--eval", "db.runCommand({ ping: 1 })"]
+      interval: 1s
+      retries: 60
+
 networks:
   default:
     internal: true
```

```diff
diff --git a/testbed b/testbed
index 9517d4d..71a6601 100755
--- a/testbed
+++ b/testbed
@@ -32,7 +32,8 @@ in_container() {
   local tag
   tag="pqflow-testbed:$(printf '%s' "$image" | cksum | cut -d' ' -f1)"
   docker build --quiet --build-arg PQFLOW_IMAGE="$image" --tag "$tag" check > /dev/null
-  docker run --rm --network "$network" --env S3_KEY --env S3_SECRET --user "$(id -u):$(id -g)" --volume "$PWD:/testbed" "$tag" "$@"
+  docker run --rm --network "$network" --env S3_KEY --env S3_SECRET --env MSSQL_PASSWORD \
+    --user "$(id -u):$(id -g)" --volume "$PWD:/testbed" "$tag" "$@"
 }
 
 random_hex() { od -An -N"$1" -tx1 /dev/urandom | tr -d ' \n'; }
@@ -48,7 +49,9 @@ case "$command" in
   run)
     # New ones for each run: the server is gone after it.
     S3_KEY="$(random_hex 8)" S3_SECRET="$(random_hex 20)"
-    export S3_KEY S3_SECRET
+    # SQL Server wants letters of both cases and digits.
+    MSSQL_PASSWORD="Aa1$(random_hex 16)"
+    export S3_KEY S3_SECRET MSSQL_PASSWORD
     remove_servers() { docker compose --progress quiet down --volumes --timeout 1; }
     trap remove_servers EXIT
     remove_servers
```

```diff
diff --git a/check/Dockerfile b/check/Dockerfile
index c55fed9..0bb418a 100644
--- a/check/Dockerfile
+++ b/check/Dockerfile
@@ -3,7 +3,8 @@ ARG PQFLOW_IMAGE
 FROM ${PQFLOW_IMAGE} AS pqflow
 
 FROM python:3.13-slim-trixie
-RUN pip install --no-cache-dir duckdb==1.4.3 openpyxl==3.1.5 "psycopg[binary]==3.2.13"
+RUN pip install --no-cache-dir duckdb==1.4.3 openpyxl==3.1.5 "psycopg[binary]==3.2.13" \
+    pymongo==4.20.3 pymssql==2.6.0 PyMySQL==1.2.4
 COPY --from=pqflow /usr/local/bin/pqflow /usr/local/bin/pqflow
 WORKDIR /testbed
 ENV PYTHONDONTWRITEBYTECODE=1
```

- [ ] **See that everything still runs**

Run: `./testbed run`
Expected: `Everything is right`. The new servers start, are healthy, and aren't used yet

- [ ] **Commit**

```bash
git add compose.yml testbed check/Dockerfile && git commit -m "feat: start MySQL, SQL Server and MongoDB"
```

### Task 2: The catalogue and the warehouse

- [ ] **Write the rules**

```diff
diff --git a/docs/reports.md b/docs/reports.md
index c600f4a..49b618a 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -38,3 +38,21 @@ say the time in Berlin.
 
 Two more things have to agree: the lines of each till file with the total at its end, and the records of the carrier with the
 numbers at the end of its files.
+
+## What is in the warehouse, in finance and in the catalogue
+
+These staging models have a row for each row of their table, as it is now, unless a rule says something else. All times are in UTC,
+without a zone.
+
+| Model | A row is | Rules |
+|---|---|---|
+| `stg_stock` | an item that is in stock | an item that is out of stock has no row |
+| `stg_stock_movements` | something that came in (`receive`, `return`) or went out (`ship`) | what went out has a quantity below zero. They add up to the stock |
+| `stg_receipts` | a box from a supplier | it can have fewer than were ordered |
+| `stg_accounts` | an account | `parent` is the account above it, and NULL at the top. The branches differ in depth |
+| `stg_cost_centres` | a cost centre | - |
+| `stg_postings` | one side of a booking | those of a document add up to zero. `booked_on` says to which month it belongs, which can be over when it is posted |
+| `stg_purchase_orders` | an item ordered from a supplier | the cost has four decimals, in the currency of the supplier |
+| `stg_supplier_invoices` | an invoice of a supplier | as it is now: `open`, and `paid` once it is due |
+| `stg_products` | a product | the weight is in grams, whether it was typed as `300 g` or as `2.5`, which means kilograms. The categories are joined with ` > `, the widest first. Without a word about it, a product is on sale |
+| `stg_product_variants` | an item | `ean` is the code on its box, a text with a zero in front, and the only name that the warehouse knows |
```

- [ ] **Write the tests**

`world/tests/test_catalogue.py`:

```python
import unittest
from decimal import Decimal

from world.catalogue import SKUS, Product, Variant, as_document, ean, products

VARIANT = Variant("HO-0001", ean("HO-0001"), Decimal("19.90"), "rot", None)


class Catalogue(unittest.TestCase):
    def test_a_code_has_13_digits_with_a_zero_in_front_and_a_check_digit(self):
        code = ean("HO-0123")
        self.assertRegex(code, r"^040120000123\d$")
        self.assertEqual(sum(int(d) * (3 if place % 2 else 1) for place, d in enumerate(code)) % 10, 0)

    def test_each_item_is_in_one_product(self):
        skus = [variant.sku for product in products(1, 0).values() for variant in product.variants]
        self.assertEqual(skus, SKUS)

    def test_a_field_without_a_value_is_missing_and_weights_are_written_in_two_ways(self):
        light = Product("P-1", "Zelt", None, ("Camping", "Zelte"), 300, False, (VARIANT,))
        document = as_document(light)
        self.assertEqual((document["name"], document["weight"]), ({"de": "Zelt"}, "300 g"))
        self.assertEqual(document["variants"][0]["attributes"], {"colour": "rot"})
        self.assertNotIn("discontinued", document)
        heavy = as_document(Product("P-1", "Zelt", "Tent", ("Camping",), 2_500, True, ()))
        self.assertEqual((heavy["weight"], heavy["discontinued"]), (2.5, True))

    def test_a_day_changes_a_few_products(self):
        before, now = products(1, 0), products(1, 1)
        changed = [key for key in now if now[key] != before[key]]
        self.assertTrue(5 <= len(changed) <= 6)
```

`world/tests/test_warehouse.py`:

```python
import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.catalogue import ean
from world.company import Line, Order, State
from world.warehouse import Warehouse

DAYS = [date(2026, 5, 1) + timedelta(days=n) for n in range(60)]


def paid(orders: int) -> State:
    """Orders over some weeks, all for the same item, so that it runs out."""
    noon = datetime(2026, 5, 1, 12, tzinfo=timezone.utc)
    times = {n: noon + timedelta(days=n % 40) for n in range(1, orders + 1)}
    return State(
        {},
        {n: Order(n, None, "paid", time, time) for n, time in times.items()},
        {(n, 1): Line(n, 1, "HO-0007", 3, Decimal(1), 0) for n in times},
        {},
    )


class TheWarehouse(unittest.TestCase):
    def setUp(self):
        self.warehouse = Warehouse(1)
        self.warehouse.work(DAYS, paid(200))

    def test_the_stock_is_the_sum_of_the_movements_and_never_below_zero(self):
        stock = Counter()
        for movement in self.warehouse.movements:
            stock[movement.item] += movement.quantity
            self.assertGreaterEqual(stock[movement.item], 0)
        self.assertEqual(dict(stock), dict(self.warehouse.stock))

    def test_ships_each_parcel_once_and_takes_some_back(self):
        kinds = Counter(movement.kind for movement in self.warehouse.movements if movement.order_id)
        self.assertEqual(kinds["ship"], 200)
        self.assertGreater(kinds["return"], 0)

    def test_an_item_that_is_out_of_stock_has_no_row(self):
        self.warehouse.stock[ean("HO-0007")] = 0
        self.assertNotIn(ean("HO-0007"), [item for item, _ in self.warehouse.right()["stg_stock"]])

    def test_day_by_day_brings_the_same_as_all_at_once(self):
        other = Warehouse(1)
        for day in DAYS:
            other.work([day], paid(200))
        self.assertEqual(other.right(), self.warehouse.right())
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError`, twice

- [ ] **Write the systems**

`world/catalogue.py`:

```python
"""The catalogue: products with a list of variants in MongoDB. Nothing in it says when a product changed."""

import random
from dataclasses import dataclass, replace
from decimal import Decimal

from bson.decimal128 import Decimal128
from pymongo import ReplaceOne
from pymongo.database import Database

SKUS = [f"HO-{number:04}" for number in range(400)]
KINDS = [
    (["Camping", "Zelte", "Leichtzelte"], "Zelt", "Tent"),
    (["Camping", "Schlafsäcke"], "Schlafsack", "Sleeping bag"),
    (["Kochen"], "Kocher", "Stove"),
    (["Bekleidung", "Jacken"], "Jacke", "Jacket"),
]
NAMES = ["Fjäll", "Halden", "Nordwand", "Kiebitz", "Größe", "O'Hara"]
COLOURS, SIZES = ["rot", "blau", "grün"], ["S", "M", "L", "XL"]


@dataclass(frozen=True)
class Variant:
    sku: str
    ean: str
    price: Decimal
    colour: str | None
    size: str | None


@dataclass(frozen=True)
class Product:
    id: str
    name_de: str
    name_en: str | None
    category: tuple[str, ...]
    grams: int
    is_discontinued: bool
    variants: tuple[Variant, ...]


def ean(sku: str) -> str:
    """The code on the box, which is all that the warehouse knows: 13 digits, zeros in front included."""
    digits = f"04012{int(sku.removeprefix('HO-')):07}"
    total = sum(int(digit) * (3 if place % 2 else 1) for place, digit in enumerate(digits))
    return f"{digits}{-total % 10}"


def price(rng: random.Random) -> Decimal:
    return Decimal(rng.randrange(299, 29_999)) / 100


def products(seed: int, day: int) -> dict[str, Product]:
    """The catalogue at the end of a day of play. Each day some prices change, and a product is taken out of sale."""
    rng = random.Random(f"{seed} catalogue")
    found, left = {}, list(SKUS)
    while left:
        skus = [left.pop(0) for _ in range(min(rng.randint(1, 4), len(left)))]
        category, german, english = rng.choice(KINDS)
        name = f'"{rng.choice(NAMES)}" {rng.randint(1, 9)}'
        has_sizes = category[0] == "Bekleidung"
        variants = tuple(
            Variant(sku, ean(sku), price(rng), rng.choice([*COLOURS, None]), rng.choice(SIZES) if has_sizes else None)
            for sku in skus
        )
        number = f"P-{len(found) + 1:03}"
        found[number] = Product(
            number,
            f"{german} {name}",
            f"{english} {name}" if rng.random() < 0.8 else None,
            tuple(category),
            rng.randrange(50, 9_000),
            rng.random() < 0.05,
            variants,
        )
    for number in range(1, day + 1):
        rng = random.Random(f"{seed} catalogue {number}")
        for key in rng.sample(sorted(found), 5):
            first, *others = found[key].variants
            found[key] = replace(found[key], variants=(replace(first, price=price(rng)), *others))
        key = rng.choice(sorted(found))
        found[key] = replace(found[key], is_discontinued=True)
    return found


def as_document(product: Product) -> dict:
    """As people typed it in: fields that are missing when there is nothing to say, and weights in two ways."""
    is_light = product.grams < 1_000
    document = {
        "_id": product.id,
        "name": {"de": product.name_de} | ({"en": product.name_en} if product.name_en else {}),
        "category": list(product.category),
        "weight": f"{product.grams} g" if is_light else product.grams / 1_000,
        "variants": [
            {"sku": variant.sku, "ean": variant.ean, "price": Decimal128(variant.price)}
            | {"attributes": {k: v for k, v in (("colour", variant.colour), ("size", variant.size)) if v}}
            for variant in product.variants
        ],
    }
    return document | ({"discontinued": True} if product.is_discontinued else {})


def load(database: Database, before: dict[str, Product], now: dict[str, Product]) -> int:
    """Replace what changed. Returns how many products did."""
    changed = [product for key, product in now.items() if before.get(key) != product]
    database.products.bulk_write([ReplaceOne({"_id": p.id}, as_document(p), upsert=True) for p in changed])
    return len(changed)


def right(now: dict[str, Product]) -> dict[str, list[tuple]]:
    """The rows of the staging models."""
    return {
        "stg_products": [
            (p.id, p.name_de, p.name_en, " > ".join(p.category), p.grams, p.is_discontinued) for p in now.values()
        ],
        "stg_product_variants": [
            (v.sku, p.id, v.ean, v.price, v.colour, v.size) for p in now.values() for v in p.variants
        ],
    }
```

`world/warehouse.py`:

```python
"""The warehouse: a MySQL database that knows items only by the code on the box, and the stock only as it is now."""

import random
from collections import defaultdict
from dataclasses import astuple, dataclass, field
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

    def buy(self, item: str, quantity: int, day: date) -> Purchase:
        purchase = Purchase(f"PO-{len(self.purchases) + 1:06}", item, quantity, day)
        self.purchases.append(purchase)
        return purchase

    def receive(self, rng: random.Random, purchase: Purchase, day: date, is_short: bool | None = None) -> None:
        """Now and then a box has fewer than were ordered."""
        is_short = rng.random() < 0.03 if is_short is None else is_short
        quantity = purchase.quantity - (rng.randint(1, 3) if is_short else 0)
        at = in_utc(datetime.combine(day, time(6, rng.randrange(60)), BERLIN))
        self.receipts.append(Receipt(len(self.receipts) + 1, purchase.number, purchase.item, quantity, at))
        self.move(purchase.item, "receive", quantity, None, at)

    def move(self, item: str, kind: str, quantity: int, order_id: int | None, at: datetime) -> None:
        self.movements.append(Movement(len(self.movements) + 1, item, kind, quantity, order_id, at))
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
    """Add what is new. An item that is out of stock has no row: it is deleted."""
    added = {}
    with connection.cursor() as cursor:
        for table, rows in (("movements", warehouse.movements), ("receipts", warehouse.receipts)):
            cursor.execute(f"SELECT count(*) FROM {table}")
            new = [astuple(row) for row in rows[cursor.fetchone()[0] :]]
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
```

- [ ] **See them pass**

Run: `./testbed test`
Expected: `Ran 59 tests`, `OK`

- [ ] **Commit**

```bash
git add docs/reports.md world && git commit -m "feat: add the catalogue and the warehouse"
```

### Task 3: Finance

- [ ] **Write the test**

`world/tests/test_finance.py`:

```python
import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.company import Line, Order, State
from world.finance import DAYS_TO_PAY, Finance
from world.warehouse import Warehouse

JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
FIRST_OF_JULY = date(2026, 7, 1)


def state(status: str, changed: datetime) -> State:
    noon = datetime(2026, 6, 10, 12, tzinfo=timezone.utc)
    return State({}, {1: Order(1, None, status, noon, changed)}, {(1, 1): Line(1, 1, "HO-0001", 2, Decimal("9.99"), 5)}, {})


class TheLedger(unittest.TestCase):
    def setUp(self):
        june = state("paid", datetime(2026, 6, 10, 12, tzinfo=timezone.utc))
        july = state("cancelled", datetime(2026, 7, 1, 9, tzinfo=timezone.utc))
        warehouse, self.finance = Warehouse(1), Finance(1)
        warehouse.work(JUNE, june)
        self.finance.work(JUNE, None, june, warehouse)
        self.booked_in_june = len(self.finance.postings)
        warehouse.work([FIRST_OF_JULY], june)
        self.finance.work([FIRST_OF_JULY], june, july, warehouse)

    def amounts(self, document: str) -> dict[str, Decimal]:
        return {posting.account: posting.amount for posting in self.finance.postings if posting.document == document}

    def test_each_document_adds_up_to_zero(self):
        totals = Counter()
        for posting in self.finance.postings:
            totals[posting.document] += posting.amount
        self.assertEqual(set(totals.values()), {0})

    def test_a_sale_is_taken_back_on_the_day_it_is_cancelled(self):
        self.assertEqual(self.amounts("SALES-2026-06-10"), {"1200": Decimal("18.98"), "4000": Decimal("-18.98")})
        self.assertEqual(self.amounts("CANCEL-2026-07-01"), {"4000": Decimal("18.98"), "1200": Decimal("-18.98")})

    def test_freight_is_booked_late_into_the_month_that_is_over(self):
        late = [p for p in self.finance.postings[self.booked_in_june :] if p.booked_on < FIRST_OF_JULY]
        self.assertEqual({(p.document, p.booked_on) for p in late}, {("FREIGHT-2026-06", date(2026, 6, 30))})
        self.assertEqual({p.posted_at.date() for p in late}, {FIRST_OF_JULY})

    def test_an_invoice_is_paid_when_it_is_due(self):
        due = JUNE[0] + timedelta(days=DAYS_TO_PAY)
        self.assertEqual(due, FIRST_OF_JULY)
        for invoice in self.finance.invoices.values():
            self.assertEqual(invoice.status, "paid" if invoice.due_on <= due else "open")
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.finance'`

- [ ] **Write it.** The euros of a line get a function of their own, as finance books the same amounts that the report adds up

```diff
diff --git a/world/answers.py b/world/answers.py
index 17fb4cf..0b34e56 100644
--- a/world/answers.py
+++ b/world/answers.py
@@ -7,7 +7,7 @@ from collections import defaultdict
 from datetime import date
 from decimal import ROUND_HALF_UP, Decimal
 
-from world.company import BERLIN, State
+from world.company import BERLIN, Line, State
 
 CENT = Decimal("0.01")
 Revenue = dict[tuple[date, str], tuple[int, Decimal]]
@@ -29,22 +29,27 @@ def segments(state: State) -> dict[int, str]:
     }
 
 
+def euros(line: Line) -> Decimal:
+    """What the line costs, less its discount, rounded to the cent."""
+    exact = line.quantity * line.unit_price * (100 - line.discount_percent) / 100
+    return exact.quantize(CENT, ROUND_HALF_UP)
+
+
 def revenue_per_day(state: State) -> Revenue:
     """(day in Berlin, segment) -> (orders, euros)."""
     of_customer = segments(state)
     amounts = defaultdict(Decimal)
     for line in state.lines.values():
-        exact = line.quantity * line.unit_price * (100 - line.discount_percent) / 100
-        amounts[line.order_id] += exact.quantize(CENT, ROUND_HALF_UP)
-    counts, euros = defaultdict(int), defaultdict(Decimal)
+        amounts[line.order_id] += euros(line)
+    counts, revenue = defaultdict(int), defaultdict(Decimal)
     for order in state.orders.values():
         if order.status == "cancelled":
             continue
         segment = "guest" if order.customer_id is None else of_customer.get(order.customer_id, "unknown")
         key = (order.ordered_at.astimezone(BERLIN).date(), segment)
         counts[key] += 1
-        euros[key] += amounts[order.id]
-    return {key: (counts[key], euros[key]) for key in counts}
+        revenue[key] += amounts[order.id]
+    return {key: (counts[key], revenue[key]) for key in counts}
 
 
 def as_rows(revenue: Revenue) -> Rows:
```

`world/finance.py`:

```python
"""Finance: the ledger, the accounts and what suppliers want, in SQL Server."""

import random
from collections import defaultdict
from dataclasses import astuple, dataclass, field, replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

import pymssql

from world.answers import CENT, euros
from world.company import BERLIN, State
from world.office import SHOPS
from world.warehouse import Purchase, Warehouse

TABLES = """
CREATE TABLE accounts (number char(8) PRIMARY KEY, name nvarchar(60) NOT NULL, parent char(8));
CREATE TABLE cost_centres (code char(8) PRIMARY KEY, name nvarchar(60) NOT NULL);
CREATE TABLE postings (
  id bigint PRIMARY KEY, document varchar(20) NOT NULL, posted_at datetimeoffset NOT NULL, booked_on date NOT NULL,
  account char(8) NOT NULL, cost_centre char(8), amount decimal(15, 2) NOT NULL, currency char(3) NOT NULL
);
CREATE TABLE purchase_orders (
  number varchar(12) PRIMARY KEY, supplier nvarchar(60) NOT NULL, item varchar(13) NOT NULL, quantity int NOT NULL,
  unit_cost money NOT NULL, currency char(3) NOT NULL, ordered_on date NOT NULL
);
CREATE TABLE supplier_invoices (
  number varchar(20) PRIMARY KEY, purchase_order varchar(12) NOT NULL, quantity int NOT NULL, total money NOT NULL,
  currency char(3) NOT NULL, due_on date NOT NULL, status varchar(10) NOT NULL, updated_at datetime NOT NULL
);
"""
# Some branches of the tree have two levels, some four.
ACCOUNTS = [
    ("1", "Vermögen", None),
    ("1200", "Forderungen", "1"),
    ("1600", "Verbindlichkeiten", "1"),
    ("1800", "Bank", "1"),
    ("4", "Erlöse", None),
    ("4000", "Web store", "4"),
    ("6", "Aufwand", None),
    ("60", "Waren und Fracht", "6"),
    ("6000", "Fracht", "60"),
    ("605", "Wareneinkauf", "60"),
    ("6050", "Wareneinkauf Euroraum", "605"),
    ("6051", "Wareneinkauf übrige Länder", "605"),
    ("6100", "Miete", "6"),
]
COST_CENTRES = [("WEB", "Web store"), *((shop.id, f"Laden {shop.name}") for shop in SHOPS)]
SUPPLIERS = [("Zeltwerk Müller", "EUR"), ("Alpin Größ AG", "CHF"), ("Summit Gear Inc.", "USD"), ("Nähhaus Süd", "EUR")]
DAYS_TO_PAY = 30


@dataclass(frozen=True)
class Posting:
    id: int
    document: str
    posted_at: datetime  # in UTC, as all times here
    booked_on: date
    account: str
    cost_centre: str | None
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class PurchaseOrder:
    number: str
    supplier: str
    item: str
    quantity: int
    unit_cost: Decimal
    currency: str
    ordered_on: date


@dataclass(frozen=True)
class Invoice:
    number: str
    purchase_order: str
    quantity: int
    total: Decimal
    currency: str
    due_on: date
    status: str
    updated_at: datetime


@dataclass
class Finance:
    seed: int
    postings: list[Posting] = field(default_factory=list)
    orders: dict[str, PurchaseOrder] = field(default_factory=dict)
    invoices: dict[str, Invoice] = field(default_factory=dict)
    received: int = 0

    def work(self, days: list[date], before: State | None, now: State, warehouse: Warehouse) -> None:
        """Book what was sold, cancelled, bought and paid on these days. Goods are invoiced on the day they come."""
        for purchase in warehouse.purchases[len(self.orders) :]:
            self.orders[purchase.number] = self.priced(purchase)
        receipts = defaultdict(list)
        for receipt in warehouse.receipts[self.received :]:
            receipts[receipt.received_at.date()].append(receipt)
        self.received = len(warehouse.receipts)
        due = defaultdict(list)
        for invoice in self.invoices.values():
            due[invoice.due_on].append(invoice.number)
        sold, cancelled = self.sales(before, now)
        for day in days:
            if day.day == 1:
                self.month(day)
            for number in due[day]:
                invoice = replace(self.invoices[number], status="paid", updated_at=at(day, 10))
                self.invoices[number] = invoice
                self.book(f"PAY-{number}", at(day, 10), day, "1600", "1800", invoice.total, invoice.currency)
            for receipt in receipts[day]:
                invoice = self.invoice(receipt.purchase_order, day)
                due[invoice.due_on].append(invoice.number)
            self.book(f"SALES-{day}", at(day, 23), day, "1200", "4000", sold[day], "EUR", "WEB")
            self.book(f"CANCEL-{day}", at(day, 23), day, "4000", "1200", cancelled[day], "EUR", "WEB")

    def sales(self, before: State | None, now: State) -> tuple[dict[date, Decimal], dict[date, Decimal]]:
        """The euros of the orders that were paid, by the day they were placed, and of those cancelled after that."""
        amounts = defaultdict(Decimal)
        for line in now.lines.values():
            amounts[line.order_id] += euros(line)
        old = before.orders if before else {}
        sold, cancelled = defaultdict(Decimal), defaultdict(Decimal)
        for order in now.orders.values():
            if order.status == "paid" and order.id not in old:
                sold[order.ordered_at.astimezone(BERLIN).date()] += amounts[order.id]
            if order.status == "cancelled" and order.id in old and old[order.id].status == "paid":
                cancelled[order.updated_at.astimezone(BERLIN).date()] += amounts[order.id]
        return sold, cancelled

    def month(self, day: date) -> None:
        """The rent of the month that begins, and freight for the one that is over: it is booked into the closed month."""
        rng = random.Random(f"{self.seed} month {day}")
        for shop in SHOPS:
            self.book(f"RENT-{shop.id}-{day:%Y-%m}", at(day, 8), day, "6100", "1800", Decimal(4_250), "EUR", shop.id)
        last = day - timedelta(days=1)
        amount = Decimal(rng.randrange(100_000, 500_000)) / 100
        self.book(f"FREIGHT-{last:%Y-%m}", at(day, 9), last, "6000", "1600", amount, "EUR", "WEB")

    def priced(self, purchase: Purchase) -> PurchaseOrder:
        rng = random.Random(f"{self.seed} supplier {purchase.item}")
        supplier, currency = rng.choice(SUPPLIERS)
        cost = Decimal(rng.randrange(10_000, 900_000)) / 10_000  # with four decimals
        return PurchaseOrder(
            purchase.number, supplier, purchase.item, purchase.quantity, cost, currency, purchase.ordered_on
        )

    def invoice(self, order_number: str, day: date) -> Invoice:
        """Suppliers invoice what was ordered, also when the box had fewer. Sometimes the price is higher."""
        order = self.orders[order_number]
        rng = random.Random(f"{self.seed} invoice {order_number}")
        factor = Decimal("1.05") if rng.random() < 0.02 else Decimal(1)
        total = (order.quantity * order.unit_cost * factor).quantize(CENT, ROUND_HALF_UP)
        due_on = day + timedelta(days=DAYS_TO_PAY)
        number = f"INV-{order_number}"
        invoice = Invoice(number, order_number, order.quantity, total, order.currency, due_on, "open", at(day, 12))
        self.invoices[number] = invoice
        account = "6050" if order.currency == "EUR" else "6051"
        self.book(number, at(day, 12), day, account, "1600", total, order.currency)
        return invoice

    def book(
        self,
        document: str,
        posted_at: datetime,
        booked_on: date,
        debit: str,
        credit: str,
        amount: Decimal,
        currency: str,
        cost_centre: str | None = None,
    ) -> None:
        """Two postings that add up to zero, or none for an amount of zero."""
        if amount:
            for account, signed in ((debit, amount), (credit, -amount)):
                number = len(self.postings) + 1
                self.postings.append(
                    Posting(number, document, posted_at, booked_on, account, cost_centre, signed, currency)
                )

    def right(self) -> dict[str, list[tuple]]:
        """The rows of the staging models."""
        return {
            "stg_accounts": ACCOUNTS,
            "stg_cost_centres": COST_CENTRES,
            "stg_postings": [astuple(posting) for posting in self.postings],
            "stg_purchase_orders": [astuple(order) for order in self.orders.values()],
            "stg_supplier_invoices": [astuple(invoice) for invoice in self.invoices.values()],
        }


def at(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour), BERLIN).astimezone(timezone.utc).replace(tzinfo=None)


def create(connection: pymssql.Connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute(TABLES)
        insert(cursor, "accounts", ACCOUNTS)
        insert(cursor, "cost_centres", COST_CENTRES)
    connection.commit()


def load(connection: pymssql.Connection, finance: Finance) -> dict[str, int]:
    """Add what is new, and change the invoices that were paid."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM postings")
        postings = finance.postings[cursor.fetchone()[0] :]
        # The program of finance writes the time in Berlin, with its offset.
        insert(cursor, "postings", [astuple(replace(p, posted_at=with_offset(p.posted_at))) for p in postings])
        cursor.execute("SELECT count(*) FROM purchase_orders")
        orders = list(finance.orders.values())[cursor.fetchone()[0] :]
        insert(cursor, "purchase_orders", [astuple(order) for order in orders])
        cursor.execute("SELECT number, status FROM supplier_invoices")
        there = dict(cursor.fetchall())
        invoices = list(finance.invoices.values())
        insert(cursor, "supplier_invoices", [astuple(i) for i in invoices if i.number not in there])
        paid = [i for i in invoices if there.get(i.number, i.status) != i.status]
        for invoice in paid:
            cursor.execute(
                "UPDATE supplier_invoices SET status = %s, updated_at = %s WHERE number = %s",
                (invoice.status, invoice.updated_at, invoice.number),
            )
    connection.commit()
    new = len(invoices) - len(there)
    return {"postings": len(postings), "purchase orders": len(orders), "invoices": new, "invoices paid": len(paid)}


def with_offset(utc: datetime) -> str:
    return utc.replace(tzinfo=timezone.utc).astimezone(BERLIN).isoformat()


def insert(cursor: pymssql.Cursor, table: str, rows: list[tuple]) -> None:
    """Many rows at a time: SQL Server takes up to 1,000 in one statement."""
    for start in range(0, len(rows), 500):
        part = rows[start : start + 500]
        places = ", ".join(["(" + ", ".join(["%s"] * len(part[0])) + ")"] * len(part))
        cursor.execute(f"INSERT INTO {table} VALUES {places}", tuple(value for row in part for value in row))
```

`world/databases.py`:

```python
"""The warehouse, finance and the catalogue: three servers of three makers, changed together day after day."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date

import pymongo
import pymssql
import pymysql
from pymongo.database import Database

from world import catalogue, finance, warehouse
from world.catalogue import Product
from world.company import State
from world.finance import Finance
from world.warehouse import Warehouse


@dataclass
class Databases:
    seed: int
    mysql: pymysql.Connection
    mssql: pymssql.Connection
    mongo: Database
    warehouse: Warehouse = field(init=False)
    finance: Finance = field(init=False)
    products: dict[str, Product] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.warehouse, self.finance = Warehouse(self.seed), Finance(self.seed)
        warehouse.create(self.mysql)
        finance.create(self.mssql)

    def work(self, day: int, days: list[date], before: State | None, now: State) -> dict[str, int]:
        """Bring all three to the end of a day of play. Returns how much changed."""
        products = catalogue.products(self.seed, day)
        changed = {"products": catalogue.load(self.mongo, self.products, products)}
        self.products = products
        # As the carrier, the warehouse has what was paid by the evening before.
        self.warehouse.work(days, before or now)
        self.finance.work(days, before, now, self.warehouse)
        return changed | warehouse.load(self.mysql, self.warehouse) | finance.load(self.mssql, self.finance)

    def right(self) -> dict[str, list[tuple]]:
        return self.warehouse.right() | self.finance.right() | catalogue.right(self.products)


def urls(password: str) -> dict[str, str]:
    """What pqflow gets. The servers are on a network of their own, and only SQL Server insists on a password."""
    return {
        "WAREHOUSE_URL": "mysql://root@mysql:3306/warehouse?sslmode=disabled",
        "FINANCE_URL": f"mssql://sa:{password}@mssql:1433/finance?sslmode=disable",
        "CATALOGUE_URL": "mongodb://mongodb:27017/catalogue?tls=false",
    }


@contextmanager
def connected(seed: int) -> Iterator[Databases]:
    password = os.environ["MSSQL_PASSWORD"]
    with pymssql.connect("mssql", "sa", password, autocommit=True) as server, server.cursor() as cursor:
        cursor.execute("CREATE DATABASE finance")
    with (
        pymysql.connect(host="mysql", user="root", database="warehouse", init_command="SET time_zone = '+00:00'") as mysql,
        pymssql.connect("mssql", "sa", password, "finance") as mssql,
        pymongo.MongoClient("mongodb://mongodb:27017") as mongo,
    ):
        yield Databases(seed, mysql, mssql, mongo["catalogue"])
```

- [ ] **See it pass**

Run: `./testbed test`
Expected: `Ran 63 tests`, `OK`

- [ ] **Commit**

```bash
git add world && git commit -m "feat: add finance, and connect the three databases"
```

### Task 4: The models, compared row by row

- [ ] **Write the views and the models**

`project/create_views.py`:

```python
"""Views in the catalogue's MongoDB. pqflow reads nested documents as JSON text, which its SQL can't take apart (A06)."""

import os

import pymongo

VIEWS = {
    "products_flat": [
        {"$set": {"name_de": "$name.de", "name_en": "$name.en"}},
        {"$unset": ["name", "variants"]},
    ],
    "variants_flat": [
        {"$unwind": "$variants"},
        {
            "$project": {
                "_id": 0,
                "product_id": "$_id",
                "sku": "$variants.sku",
                "ean": "$variants.ean",
                "price": "$variants.price",
                "colour": "$variants.attributes.colour",
                "size": "$variants.attributes.size",
            }
        },
    ],
}

if __name__ == "__main__":
    with pymongo.MongoClient(os.environ["CATALOGUE_URL"]) as client:
        database = client.get_default_database()
        for name, pipeline in VIEWS.items():
            database.create_collection(name, viewOn="products", pipeline=pipeline)
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 6e452c9..586a056 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -3,12 +3,25 @@ output_dir = "../.work/out"
 [connections]
 store = { type = "postgres", connection = "${STORE_URL}" }
 reports = { type = "postgres", connection = "${REPORTS_URL}" }
+warehouse = { type = "mysql", connection = "${WAREHOUSE_URL}" }
+finance = { type = "mssql", connection = "${FINANCE_URL}" }
+catalogue = { type = "mongodb", connection = "${CATALOGUE_URL}" }
 
 [sources]
 store_customers = { connection = "store", table = "customers" }
 store_orders = { connection = "store", table = "orders" }
 store_order_lines = { connection = "store", table = "order_lines" }
 
+warehouse_stock = { connection = "warehouse", table = "stock" }
+warehouse_movements = { connection = "warehouse", table = "movements" }
+warehouse_receipts = { connection = "warehouse", table = "receipts" }
+
+finance_accounts = { connection = "finance", table = "accounts" }
+finance_cost_centres = { connection = "finance", table = "cost_centres" }
+finance_postings = { connection = "finance", table = "postings" }
+finance_purchase_orders = { connection = "finance", table = "purchase_orders" }
+finance_supplier_invoices = { connection = "finance", table = "supplier_invoices" }
+
 # Each line is one text column, as "~" is in none of them: the lines of a till's file differ in length, and those of the
 # carrier have fixed widths.
 till_lines = { path = "../.work/prepared/tills", format = "csv", has_header = false, delimiter = "~" }
@@ -21,6 +34,17 @@ shops = { type = "sqlite", connection = "../.work/incoming/shops.db", table = "s
 # A folder per day, dt=2026-07-01, with what the tracker received on it.
 clicks = { path = "s3://halden/clicks/", format = "json", compression = "gzip" }
 
+# Views that create_views.py makes. The columns are declared: a field that is in no document of a sample would be missing.
+[sources.catalogue_products]
+connection = "catalogue"
+table = "products_flat"
+columns = { _id = "text", name_de = "text", name_en = "text", category = "text[]", weight = "text", discontinued = "boolean" }
+
+[sources.catalogue_variants]
+connection = "catalogue"
+table = "variants_flat"
+columns = { product_id = "text", sku = "text", ean = "text", price = "decimal(10, 2)", colour = "text", size = "text" }
+
 [sources.crm_contacts]
 type = "http_api"
 url = "${CRM_URL}/contacts"
@@ -80,3 +104,45 @@ euros = ["not_null"]
 [tests.stg_clicks]
 event_id = ["not_null", "unique"]
 occurred_at = ["not_null"]
+
+[tests.stg_products]
+product_id = ["not_null", "unique"]
+name_de = ["not_null"]
+grams = ["not_null"]
+
+[tests.stg_product_variants]
+sku = ["not_null", "unique"]
+ean = ["not_null", "unique"]
+product_id = ["not_null", { relationships = { table = "stg_products", column = "product_id" } }]
+
+[tests.stg_stock]
+ean = ["not_null", "unique", { relationships = { table = "stg_product_variants", column = "ean" } }]
+
+[tests.stg_stock_movements]
+movement_id = ["not_null", "unique"]
+ean = ["not_null", { relationships = { table = "stg_product_variants", column = "ean" } }]
+kind = ["not_null", { accepted_values = ["receive", "ship", "return"] }]
+
+[tests.stg_receipts]
+receipt_id = ["not_null", "unique"]
+purchase_order = ["not_null", { relationships = { table = "stg_purchase_orders", column = "purchase_order" } }]
+
+[tests.stg_accounts]
+account = ["not_null", "unique"]
+parent = [{ relationships = { table = "stg_accounts", column = "account" } }]
+
+[tests.stg_cost_centres]
+cost_centre = ["not_null", "unique"]
+
+[tests.stg_postings]
+posting_id = ["not_null", "unique"]
+account = ["not_null", { relationships = { table = "stg_accounts", column = "account" } }]
+cost_centre = [{ relationships = { table = "stg_cost_centres", column = "cost_centre" } }]
+
+[tests.stg_purchase_orders]
+purchase_order = ["not_null", "unique"]
+
+[tests.stg_supplier_invoices]
+invoice = ["not_null", "unique"]
+purchase_order = ["not_null", { relationships = { table = "stg_purchase_orders", column = "purchase_order" } }]
+status = ["not_null", { accepted_values = ["open", "paid"] }]
```

`project/models/staging/stg_stock.sql`:

```sql
-- What is there now. An item that is out of stock has no row.
SELECT item AS ean, quantity FROM warehouse_stock
```

`project/models/staging/stg_stock_movements.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=moved_at
SELECT id AS movement_id, item AS ean, kind, quantity, order_id, moved_at FROM warehouse_movements
```

`project/models/staging/stg_receipts.sql`:

```sql
SELECT id AS receipt_id, purchase_order, item AS ean, quantity, received_at FROM warehouse_receipts
```

`project/models/staging/stg_accounts.sql`:

```sql
SELECT number AS account, name, parent FROM finance_accounts
```

`project/models/staging/stg_cost_centres.sql`:

```sql
SELECT code AS cost_centre, name FROM finance_cost_centres
```

`project/models/staging/stg_postings.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=posted_at
-- booked_on can be in a month that is over; posted_at never is, so it finds what is new.
SELECT id AS posting_id, document, posted_at, booked_on, account, cost_centre, amount, currency FROM finance_postings
```

`project/models/staging/stg_purchase_orders.sql`:

```sql
SELECT number AS purchase_order, supplier, item AS ean, quantity, unit_cost, currency, ordered_on
FROM finance_purchase_orders
```

`project/models/staging/stg_supplier_invoices.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=invoice
SELECT number AS invoice, purchase_order, quantity, total, currency, due_on, status, updated_at
FROM finance_supplier_invoices
```

`project/models/staging/stg_products.sql`:

```sql
-- A weight is a number in kilograms, or a text such as "300 g".
SELECT
  _id AS product_id,
  name_de,
  name_en,
  array_to_string(category, ' > ') AS category,
  CASE
    WHEN weight LIKE '% g' THEN CAST(replace(weight, ' g', '') AS BIGINT)
    ELSE CAST(CAST(weight AS DECIMAL(12, 3)) * 1000 AS BIGINT)
  END AS grams,
  coalesce(discontinued, false) AS is_discontinued
FROM catalogue_products
```

`project/models/staging/stg_product_variants.sql`:

```sql
SELECT sku, product_id, ean, price, colour, size FROM catalogue_variants
```

`project/data_tests/ledger_adds_up.sql`:

```sql
-- The postings of a document add up to zero.
SELECT document, sum(amount) AS difference
FROM stg_postings
GROUP BY document
HAVING sum(amount) <> 0
```

`project/data_tests/stock_agrees_with_its_movements.sql`:

```sql
-- What came in less what went out is what is there. An item that is out of stock has no row in stg_stock.
WITH moved AS (SELECT ean, sum(quantity) AS quantity FROM stg_stock_movements GROUP BY ean)
SELECT moved.ean, moved.quantity, stock.quantity AS counted
FROM moved
LEFT JOIN stg_stock AS stock ON stock.ean = moved.ean
WHERE moved.quantity <> coalesce(stock.quantity, 0)
```

- [ ] **Play the three systems, and compare them**

```diff
diff --git a/check/play.py b/check/play.py
index d148558..8d4fb34 100644
--- a/check/play.py
+++ b/check/play.py
@@ -17,6 +17,7 @@ from world import company, store
 from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.crm import Crm
+from world.databases import Databases, connected, urls
 from world.files import Files
 from world.s3 import REGION, Bucket
 
@@ -26,6 +27,7 @@ SERVER = "postgres://postgres@postgres:5432"
 S3_HOST = "s3:9000"
 SEED, LAST_DAY = 1, 1
 SHOWN = 5
+CREATE_VIEWS = ["python", "create_views.py"]
 PREPARE = ["python", "prepare.py", "../.work/incoming", "../.work/prepared"]
 # pqflow can see whether files have changed, but not a database, SQLite included, or a web server.
 READS_FILES = {
@@ -64,8 +66,8 @@ def execute(environment: dict[str, str], day: int, *command: str) -> None:
 def from_parquet(model: str) -> Rows:
     """What pqflow wrote, read by DuckDB."""
     folder = WORK / "out" / model
-    # A partitioned model is a folder with one for each value, whose name has the last column.
-    path = f"{folder}/*/*.parquet" if folder.is_dir() else f"{folder}.parquet"
+    # A model that grows is a folder. With partitions it has one for each value, whose name has the last column.
+    path = f"{folder}/**/*.parquet" if folder.is_dir() else f"{folder}.parquet"
     query = "SELECT * FROM read_parquet(?, hive_partitioning = ?)"
     return duckdb.connect().execute(query, [path, folder.is_dir()]).fetchall()
 
@@ -103,7 +105,7 @@ def has_skipped(expected: set[str]) -> bool:
     return skipped == expected
 
 
-def play(crm: Crm, bank: Bank, bucket: Bucket) -> bool:
+def play(crm: Crm, bank: Bank, bucket: Bucket, databases: Databases) -> bool:
     environment = {
         "STORE_URL": f"{SERVER}/store?sslmode=disable",
         "REPORTS_URL": f"{SERVER}/reports?sslmode=disable",
@@ -116,7 +118,7 @@ def play(crm: Crm, bank: Bank, bucket: Bucket) -> bool:
         "AWS_REGION": REGION,
         "AWS_ENDPOINT": f"http://{bucket.host}",
         "AWS_ALLOW_HTTP": "true",
-    }
+    } | urls(os.environ["MSSQL_PASSWORD"])
     with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as server:
         server.execute("CREATE DATABASE store")
         server.execute("CREATE DATABASE reports")
@@ -129,18 +131,21 @@ def play(crm: Crm, bank: Bank, bucket: Bucket) -> bool:
         before = None
         for day, now in enumerate(company.days(SEED, LAST_DAY)):
             changed = store.load(connection, before, now)
+            changed |= databases.work(day, company.dates(day), before, now)
             crm.contacts, crm.sent = now.contacts, 0
             # The carrier has what was paid by the evening before.
             new = files.arrive(company.dates(day), before or now)
             bank.file = files.rates
             print(f"Day {day}: " + ", ".join(f"{count} {table}" for table, count in changed.items()))
             report = as_rows(revenue_per_day(now))
+            if before is None:
+                execute(environment, day, *CREATE_VIEWS)
             execute(environment, day, *PREPARE)
             execute(environment, day, "pqflow", "run", "--test", "--results", "../.work/results.json")
             print(f"    the CRM sent {crm.sent} of {len(now.contacts)} contacts")
             good &= has_skipped(set() if day == 0 else READS_FILES - new)
             execute(environment, day, "pqflow", "test")
-            for model, rows in files.right.items():
+            for model, rows in (files.right | databases.right()).items():
                 good &= is_right(model, rows, from_parquet(model))
             good &= is_right("rep_revenue_per_day", report, from_parquet("rep_revenue_per_day"))
             good &= is_right("published", report, from_postgres())
@@ -162,8 +167,8 @@ def main() -> int:
     started = time.monotonic()
     bucket = Bucket(S3_HOST, "halden", os.environ["S3_KEY"], os.environ["S3_SECRET"])
     try:
-        with Crm(port=8080) as crm, Bank(port=8081) as bank:
-            good = play(crm, bank, bucket)
+        with Crm(port=8080) as crm, Bank(port=8081) as bank, connected(SEED) as databases:
+            good = play(crm, bank, bucket, databases)
     except Failed as error:
         print(f"  ✗ {error}")
         good = False
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 63 tests`, `OK`

Run: `./testbed run`
Expected, with exit code 0 (the times differ):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 14560 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.6s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.0s
  ✓ pqflow run --test --results ../.work/results.json  3.1s
    the CRM sent 4025 of 4025 contacts
  ✓ skipped: nothing
  ✓ pqflow test  1.5s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,418 rows, 0 different
  ✓ stg_shipments: 18,005 rows, 0 different
  ✓ stg_shipment_events: 35,918 rows, 0 different
  ✓ stg_freight_charges: 25,620 rows, 0 different
  ✓ stg_clicks: 114,480 rows, 0 different
  ✓ stg_exchange_rates: 780 rows, 0 different
  ✓ stg_stock: 397 rows, 0 different
  ✓ stg_stock_movements: 49,944 rows, 0 different
  ✓ stg_receipts: 3,386 rows, 0 different
  ✓ stg_accounts: 13 rows, 0 different
  ✓ stg_cost_centres: 7 rows, 0 different
  ✓ stg_postings: 14,560 rows, 0 different
  ✓ stg_purchase_orders: 3,434 rows, 0 different
  ✓ stg_supplier_invoices: 3,386 rows, 0 different
  ✓ stg_products: 167 rows, 0 different
  ✓ stg_product_variants: 400 rows, 0 different
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ pqflow run --results ../.work/results.json  0.9s
  ✓ skipped: stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
Day 1: 15 customers, 65 orders, 84 order_lines, 6 products, 73 movements, 5 receipts, 1 items out of stock, 40 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.1s
  ✓ pqflow run --test --results ../.work/results.json  3.4s
    the CRM sent 31 of 4035 contacts
  ✓ skipped: stg_budget
  ✓ pqflow test  1.4s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,520 rows, 0 different
  ✓ stg_shipments: 18,034 rows, 0 different
  ✓ stg_shipment_events: 35,983 rows, 0 different
  ✓ stg_freight_charges: 27,108 rows, 0 different
  ✓ stg_clicks: 114,706 rows, 0 different
  ✓ stg_exchange_rates: 782 rows, 0 different
  ✓ stg_stock: 398 rows, 0 different
  ✓ stg_stock_movements: 50,017 rows, 0 different
  ✓ stg_receipts: 3,391 rows, 0 different
  ✓ stg_accounts: 13 rows, 0 different
  ✓ stg_cost_centres: 7 rows, 0 different
  ✓ stg_postings: 14,600 rows, 0 different
  ✓ stg_purchase_orders: 3,437 rows, 0 different
  ✓ stg_supplier_invoices: 3,391 rows, 0 different
  ✓ stg_products: 167 rows, 0 different
  ✓ stg_product_variants: 400 rows, 0 different
  ✓ rep_revenue_per_day: 2,712 rows, 0 different
  ✓ published: 2,712 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ pqflow run --results ../.work/results.json  0.9s
  ✓ skipped: stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_till_sales
  ✓ published, after a second run: 2,712 rows, 0 different
Everything is right, after 29s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 15,002 rows in `stg_postings` and 396 in `stg_stock` at the end

- [ ] **Commit**

```bash
git add project check/play.py && git commit -m "feat: read the warehouse, finance and the catalogue"
```

### Task 5: Does it notice a mistake? And the documentation

Make each change, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **The booking date as the watermark.** In `stg_postings.sql`, `updated_at=booked_on`. Expected: on day 1 `stg_postings: 14,600 rows, 2 different`, and `FREIGHT-2026-06` is missing
- [ ] **Invoices without a key.** In `stg_supplier_invoices.sql`, remove the line with `unique_key`. Expected: on day 1 `pqflow run --test` fails, as `invoice` isn't unique in 6 cases

- [ ] **Describe the three systems**

```diff
diff --git a/README.md b/README.md
index 86a6158..3af3a8c 100644
--- a/README.md
+++ b/README.md
@@ -3,7 +3,8 @@
 A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://github.com/nandanthakur/pqflow), to find what
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
-everything that arrives as a file and the click stream in S3, with 14 models and one report.
+its warehouse, finance and catalogue, everything that arrives as a file and the click stream in S3, with 24 models and one
+report.
 
 You need Docker and nothing else:
 
@@ -29,7 +30,7 @@ To see what your own build of pqflow changes, build its image in a checkout of p
 
 `./testbed run` starts the servers, plays the days, checks the reports after each, and removes the servers. Run one at a
 time: a second one takes the servers away from the first. The first run builds MinIO from its source, which takes some
-minutes and needs the internet: there are no images of it any more.
+minutes and needs the internet: there are no images of it any more. It also starts SQL Server, for which you accept Microsoft's licence.
 
 | | |
 |---|---|
@@ -37,9 +38,11 @@ minutes and needs the internet: there are no images of it any more.
 | `world/store.py`, `world/crm.py` | bring it into the systems: a Postgres database, and a web API with OAuth |
 | `world/tills.py`, `world/carrier.py`, `world/office.py`, `world/bank.py` | write the files of the shops, of the carrier and of the office, and serve the exchange rates |
 | `world/clicks.py`, `world/s3.py` | write the click stream, with late and repeated events, and put it into S3 |
+| `world/warehouse.py`, `world/finance.py`, `world/catalogue.py` | what happens in the warehouse (MySQL), in finance (SQL Server) and in the catalogue (MongoDB), and its right rows |
+| `world/databases.py` | connects to these three, and changes them day by day |
 | `world/files.py` | lets them arrive day by day, and knows the right rows of their staging models |
 | `world/answers.py` | the right answers for the report, by the rules in [docs/reports.md](docs/reports.md) |
-| `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement |
+| `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB |
 | `check/play.py` | plays the days and compares |
 
 `.work/` has what pqflow wrote and printed, until the next run.
diff --git a/docs/design.md b/docs/design.md
index 1010a90..06844a2 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -129,7 +129,7 @@ nobody knows until it is built.
 | A03 | Only new rows of a web API | native; not where the time is inside a filter text | docs |
 | A04 | One request per parent row, such as the messages of each ticket | gap | not in the docs |
 | A05 | GraphQL with pages | gap | docs |
-| A06 | Lists of objects from MongoDB as rows | gap: they arrive as JSON text, which SQL here can't take apart. A view in MongoDB helps | docs, tried |
+| A06 | Lists of objects from MongoDB as rows | gap: they arrive as JSON text, which SQL here can't take apart. `unnest` makes a row of each, still as JSON text. A view in MongoDB helps | docs, tried |
 | A07 | Declare the column types of a CSV file | **wrong**: `00123` becomes `123`, and money becomes `DOUBLE` | tried |
 | A08 | A text that first appears after row 1,000 of a number column | workaround: the model fails, unless the header is read as a row, which makes all columns text | tried |
 | A09 | Numbers and dates as `1.234,56` and `31.12.2026` | workaround: read as text, convert in SQL | tried |
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 63 tests`, `OK`; `37 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop**

```bash
git add README.md docs/design.md && git commit -m "docs: describe the warehouse, finance and the catalogue"
```
