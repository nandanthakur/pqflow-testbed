# Step 2: one thin line through everything

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `./testbed run` builds a small Halden Outdoor from its store and its CRM, plays days 0 and 1, and shows that one report is right after each, as a Parquet file and as published to Postgres.

**Architecture:** A generator makes the state of the company at the end of each day from a seed. A loader brings the changes into Postgres, and a small web API with OAuth serves the CRM. pqflow runs six models over both and publishes the report. The right answers are computed from the same states in plain Python, by rules that are written down in words, and compared with what DuckDB and Postgres return.

**Tech stack:** Bash, Docker Compose, Postgres 17, Python 3.13 with DuckDB 1.4.3 and, new, psycopg 3.2.13; the pinned pqflow.

**Design:** [design.md](../design.md). This is step 2 of its eight.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository. 31 tests pass, and `./testbed run` takes about
6 seconds once the images are there. The report has 2,707 rows after day 0 and 2,712 after day 1, all right. So are five days with the seeds
2 and 3. Copy the files as they are.

## What it builds

```
store (Postgres)  customers    -> stg_store_customers ----+
                  orders       -> stg_store_orders -------|--------------+
                  order_lines  -> stg_store_order_lines --|--------------+-> rep_revenue_per_day -> reports (Postgres)
CRM (web API)     contacts     -> stg_crm_contacts -------+-> dim_customer +
```

| | Rows on day 0 | What day 1 changes |
|---|---|---|
| customers | 5,000, of which 100 are deleted | 10 new, 5 deleted |
| orders | 20,000, about 15% by guests | 40 new, 25 of any age cancelled |
| order lines | 50,130 | those of the new orders |
| contacts | 4,025 for 3,500 people | 10 new, for people who may be there already; 20 in another segment |

## To review

| Decision | Choice | Why |
|---|---|---|
| **A new dependency** | `psycopg[binary]`, only in the testbed's container | Something has to fill Postgres and read the published table. DuckDB's own Postgres extension would be downloaded on each run |
| Where the CRM runs | in pqflow's container, not in one of its own | pqflow takes `http://` only on its own machine, and certificates for a made-up server would test nothing that the company needs |
| The report's segment | the customer's segment of today, also for old orders | It makes day 1 change the past. The segment as it was then needs history, which is step 4 |
| "Untouched models must have been skipped" | not checked yet | pqflow builds everything that reads a database or an API on every run, as documented. In this step that is all of it. In its place, a second run on the same day must not change a number. The design gets a line about it |
| Passwords | none: Postgres trusts everyone, in a network without a way in or out. The CRM's secret is made for each run | Nothing to keep out of the repository |
| Requirements | `gaps.md` stays as it is | This run shows that A02 (pages and OAuth) and A03 (only new rows: on day 1 the CRM sends 31 of 4,035 contacts) work. How the main project's results get into `gaps.md` is part of step 7 |

`./testbed run --pqflow` with 0.4.1 stops at once: that release doesn't read subfolders of `models/`. It shows the message and exits 0, as the design says for another image.

## Files

| File | Does |
|---|---|
| `docs/reports.md` | the rules of the report, in words |
| `world/company.py` | the state of all systems at the end of each day |
| `world/answers.py` | the right answers |
| `world/store.py` | brings the changes of a day into Postgres |
| `world/crm.py` | the CRM's API |
| `compose.yml` | the servers |
| `project/` | the pqflow project: 6 models, 14 checks |
| `check/play.py` | plays the days, runs pqflow, compares |
| `testbed`, `check/Dockerfile`, `.gitignore`, `README.md`, `docs/design.md` | changed |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: The company and its right answers

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-2-thin-line.md && git commit -m "docs: add the plan of step 2"
```

- [ ] **Write the rules**

`docs/reports.md`:

```markdown
# The rules of the reports

In words first. `world/answers.py` and `project/models/` each follow them on their own, and `./testbed run` compares the two.
When they differ, this page decides who is wrong. If it doesn't say, the page is what has to change.

## Revenue per day

`rep_revenue_per_day`, published to the table `revenue_per_day`: one row per day and segment that has an order.

| Column | Rule |
|---|---|
| `day` | the date on which the order was placed, on a clock in Berlin |
| `segment` | `guest` for an order without a customer. Otherwise the segment of the customer in the CRM, as it is **now**, also for old orders. `unknown` when the CRM doesn't have them, or when the customer was deleted in the store |
| `orders` | how many orders. Cancelled ones don't count, also when they are cancelled later |
| `revenue` | the euros of their lines: quantity × price, less the discount. **Each line** is rounded to the cent, half a cent up, and then they are added |

**The same person.** A contact of the CRM belongs to a customer of the store when the email addresses are equal, without
capitals and without spaces around them. If there are several, the one that changed last counts, and of those that
changed at the same time the one with the higher number.

Returns, shipping, tax and other currencies follow with step 5.
```

- [ ] **Let `./testbed test` find tests in every folder, and add the client for Postgres to the container**

In `testbed`:

```diff
-  test) in_container unittest discover --start-directory check/tests --top-level-directory . ;;
+  test) in_container unittest discover --start-directory . --top-level-directory . ;;
```

`check/Dockerfile`:

```diff
diff --git a/check/Dockerfile b/check/Dockerfile
index 8210a78..313d2ec 100644
--- a/check/Dockerfile
+++ b/check/Dockerfile
@@ -1,9 +1,9 @@
-# pqflow's program next to Python and DuckDB, which reads what pqflow wrote.
+# pqflow's program next to Python, DuckDB, which reads what pqflow wrote, and a client for the store.
 ARG PQFLOW_IMAGE
 FROM ${PQFLOW_IMAGE} AS pqflow
 
 FROM python:3.13-slim-trixie
-RUN pip install --no-cache-dir duckdb==1.4.3
+RUN pip install --no-cache-dir duckdb==1.4.3 "psycopg[binary]==3.2.13"
 COPY --from=pqflow /usr/local/bin/pqflow /usr/local/bin/pqflow
 WORKDIR /testbed
 ENV PYTHONDONTWRITEBYTECODE=1
```

- [ ] **Write the tests**, with `world/__init__.py` and `world/tests/__init__.py` empty

`world/tests/test_company.py`:

```python
import unittest
from datetime import datetime, timedelta, timezone

from world.company import BERLIN, FIRST_DAY, days


class Company(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first, cls.second = days(seed=1, last=1)

    def test_the_same_seed_gives_the_same_company(self):
        self.assertEqual(days(seed=1, last=1), [self.first, self.second])

    def test_every_change_of_a_day_is_in_that_day(self):
        """Also over a change of the clocks: an incremental model misses a row that is older than the newest it has."""
        end = FIRST_DAY + timedelta(days=1)
        for name in ("customers", "orders", "contacts"):
            before, now = getattr(self.first, name), getattr(self.second, name)
            changed = [row for key, row in now.items() if before.get(key) != row]
            self.assertTrue(changed)
            self.assertLess(max(row.updated_at for row in before.values()), FIRST_DAY)
            self.assertGreaterEqual(min(row.updated_at for row in changed), FIRST_DAY)
            self.assertLess(max(row.updated_at for row in changed), end)

    def test_nothing_happens_in_the_hour_that_comes_twice(self):
        start = datetime(2025, 10, 26, 0, tzinfo=timezone.utc)
        times = [order.ordered_at for order in self.second.orders.values()]
        self.assertFalse([time for time in times if start <= time < start + timedelta(hours=2)])

    def test_has_the_problems_that_the_models_must_solve(self):
        now = self.second
        emails = [contact.email.strip().lower() for contact in now.contacts.values()]
        self.assertLess(len(set(emails)), len(emails), "the same person twice")
        self.assertTrue([c for c in now.contacts.values() if c.email != c.email.strip().lower()])
        self.assertTrue([c for c in now.customers.values() if c.deleted_at])
        self.assertTrue([o for o in now.orders.values() if o.customer_id is None])
        old = [o for o in now.orders.values() if o != self.first.orders.get(o.id) and o.ordered_at < FIRST_DAY]
        self.assertEqual(len(old), 25, "orders of earlier days that were cancelled")

    def test_some_orders_have_another_date_in_utc(self):
        orders = self.second.orders.values()
        self.assertTrue([o for o in orders if o.ordered_at.date() != o.ordered_at.astimezone(BERLIN).date()])
```

`world/tests/test_answers.py`:

```python
import unittest
from datetime import date, datetime, timezone
from decimal import Decimal

from world.answers import revenue_per_day, segments
from world.company import Contact, Customer, Line, Order, State

MAY = datetime(2026, 5, 1, 10, tzinfo=timezone.utc)
JUNE = datetime(2026, 6, 1, 10, tzinfo=timezone.utc)


def state(customers=(), orders=(), lines=(), contacts=()) -> State:
    return State(
        {c.id: c for c in customers},
        {o.id: o for o in orders},
        {(line.order_id, line.line): line for line in lines},
        {c.id: c for c in contacts},
    )


class Segments(unittest.TestCase):
    def test_the_contact_that_changed_last_counts(self):
        anna = Customer(1, "anna@example.com", "DE", MAY)
        contacts = [Contact(1, " ANNA@example.com ", "club", JUNE), Contact(2, "anna@example.com", "private", MAY)]
        self.assertEqual(segments(state([anna], contacts=contacts)), {1: "club"})

    def test_of_two_that_changed_together_the_higher_number_counts(self):
        anna = Customer(1, "anna@example.com", "DE", MAY)
        contacts = [Contact(1, "anna@example.com", "club", MAY), Contact(2, "anna@example.com", "private", MAY)]
        self.assertEqual(segments(state([anna], contacts=contacts)), {1: "private"})

    def test_a_customer_without_a_contact_is_unknown_and_a_deleted_one_is_left_out(self):
        customers = [Customer(1, "a@example.com", "DE", MAY), Customer(2, "b@example.com", "DE", MAY, MAY)]
        self.assertEqual(segments(state(customers)), {1: "unknown"})


class RevenuePerDay(unittest.TestCase):
    def test_rounds_each_line_and_leaves_out_cancelled_orders(self):
        orders = [Order(1, None, "paid", MAY, MAY), Order(2, None, "cancelled", MAY, MAY)]
        # 0.10 less 5% is 0.095, so 0.10 for each line. Rounded together it would be 0.19.
        lines = [Line(1, n, "HO-0001", 1, Decimal("0.10"), 5) for n in (1, 2)]
        lines.append(Line(2, 1, "HO-0001", 1, Decimal("9.00"), 0))
        found = revenue_per_day(state(orders=orders, lines=lines))
        self.assertEqual(found, {(date(2026, 5, 1), "guest"): (1, Decimal("0.20"))})

    def test_the_day_is_the_one_in_berlin(self):
        late = datetime(2026, 5, 1, 22, 30, tzinfo=timezone.utc)
        found = revenue_per_day(
            state(orders=[Order(1, None, "paid", late, late)], lines=[Line(1, 1, "HO-0001", 1, Decimal("1.00"), 0)])
        )
        self.assertEqual(list(found), [(date(2026, 5, 2), "guest")])

    def test_an_order_of_a_deleted_customer_stays_as_unknown(self):
        gone = Customer(1, "a@example.com", "DE", JUNE, JUNE)
        found = revenue_per_day(
            state([gone], [Order(1, 1, "paid", MAY, MAY)], [Line(1, 1, "HO-0001", 2, Decimal("3.00"), 0)])
        )
        self.assertEqual(found, {(date(2026, 5, 1), "unknown"): (1, Decimal("6.00"))})
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError` for `world.company` and for `world.answers`

- [ ] **Write the company and the answers**

`world/company.py`:

```python
"""Halden Outdoor: what is in each system at the end of each day, made from a seed.

All times are in UTC here. What a system does with them, such as the store's local times, is up to its loader.
"""

import random
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
OPENED = datetime(2025, 1, 1, tzinfo=BERLIN)
# Day 0 is all of the time before this; day 1 is the day that starts here.
FIRST_DAY = datetime(2026, 7, 1, tzinfo=BERLIN)

CUSTOMERS, ORDERS = 5_000, 20_000
COUNTRIES = ["DE", "DE", "DE", "AT", "CH", "NL"]
SEGMENTS = ["private", "private", "private", "business", "club"]


@dataclass(frozen=True)
class Customer:
    id: int
    email: str
    country: str
    updated_at: datetime
    deleted_at: datetime | None = None


@dataclass(frozen=True)
class Order:
    id: int
    customer_id: int | None  # None: a guest
    status: str
    ordered_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Line:
    order_id: int
    line: int
    sku: str
    quantity: int
    unit_price: Decimal
    discount_percent: int


@dataclass(frozen=True)
class Contact:
    id: int
    email: str
    segment: str
    updated_at: datetime


@dataclass(frozen=True)
class State:
    """Everything that the systems hold at the end of a day, by key."""

    customers: dict[int, Customer]
    orders: dict[int, Order]
    lines: dict[tuple[int, int], Line]
    contacts: dict[int, Contact]


def days(seed: int, last: int) -> list[State]:
    """The states at the end of day 0, 1, ... `last`. The same seed gives the same company."""
    rng = random.Random(seed)
    states = [first_state(rng)]
    for number in range(1, last + 1):
        states.append(next_state(rng, states[-1], number))
    return states


def moment(rng: random.Random, start: datetime, end: datetime) -> datetime:
    """A time in [start, end), but never in the hour that a clock in Berlin shows twice: case B08 has that one."""
    # In UTC: the difference of two times in Berlin ignores that a clock changed in between.
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    time = start + timedelta(seconds=rng.randrange(int((end - start).total_seconds())))
    local = time.astimezone(BERLIN)
    is_double = local.replace(fold=0).utcoffset() != local.replace(fold=1).utcoffset()
    return time + timedelta(hours=2) if is_double else time


def new_customer(rng: random.Random, number: int, start: datetime, end: datetime) -> Customer:
    return Customer(number, f"person{number}@example.com", rng.choice(COUNTRIES), moment(rng, start, end))


def new_contact(rng: random.Random, number: int, customer: Customer, start: datetime, end: datetime) -> Contact:
    """The CRM's people type the address by hand, so it has capitals and spaces."""
    email = rng.choice([customer.email, customer.email.upper(), f" {customer.email.capitalize()} "])
    return Contact(number, email, rng.choice(SEGMENTS), moment(rng, start, end))


def new_order(
    rng: random.Random, number: int, customers: list[int], start: datetime, end: datetime
) -> tuple[Order, list[Line]]:
    customer = None if rng.random() < 0.15 else rng.choice(customers)
    ordered_at = moment(rng, start, end)
    status = rng.choices(["paid", "open", "cancelled"], [90, 4, 6])[0]
    lines = [
        Line(
            number,
            line,
            f"HO-{rng.randrange(400):04}",
            rng.randint(1, 4),
            Decimal(rng.randrange(299, 29_999)) / 100,
            rng.choice([0, 0, 0, 5, 15]),
        )
        for line in range(1, rng.randint(1, 4) + 1)
    ]
    return Order(number, customer, status, ordered_at, ordered_at), lines


def first_state(rng: random.Random) -> State:
    customers = {n: new_customer(rng, n, OPENED, FIRST_DAY) for n in range(1, CUSTOMERS + 1)}
    for n in rng.sample(sorted(customers), CUSTOMERS // 50):
        deleted_at = moment(rng, customers[n].updated_at, FIRST_DAY)
        customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
    # Not everyone is in the CRM, and some are there two or three times.
    known = rng.sample(sorted(customers), CUSTOMERS * 7 // 10)
    people = known + rng.sample(known, len(known) // 10) + rng.sample(known, len(known) // 20)
    contacts = {n: new_contact(rng, n, customers[c], OPENED, FIRST_DAY) for n, c in enumerate(people, start=1)}
    orders, lines = {}, {}
    for n in range(1, ORDERS + 1):
        add_order(orders, lines, new_order(rng, n, list(customers), OPENED, FIRST_DAY))
    return State(customers, orders, lines, contacts)


def next_state(rng: random.Random, before: State, number: int) -> State:
    """A normal day: new people and orders, and changes to some that were there."""
    start, end = FIRST_DAY + timedelta(days=number - 1), FIRST_DAY + timedelta(days=number)
    customers, contacts = dict(before.customers), dict(before.contacts)
    orders, lines = dict(before.orders), dict(before.lines)

    here = [n for n, customer in customers.items() if customer.deleted_at is None]
    for n in rng.sample(here, 5):
        deleted_at = moment(rng, start, end)
        customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
    for n in range(len(customers) + 1, len(customers) + 11):
        customers[n] = new_customer(rng, n, start, end)

    for n in rng.sample(sorted(contacts), 20):
        segment = rng.choice([other for other in SEGMENTS if other != contacts[n].segment])
        contacts[n] = replace(contacts[n], segment=segment, updated_at=moment(rng, start, end))
    for n in range(len(contacts) + 1, len(contacts) + 11):
        contacts[n] = new_contact(rng, n, customers[rng.choice(here)], start, end)

    # Orders of any age: a report that only looks at new days misses them.
    for n in rng.sample([n for n, order in orders.items() if order.status != "cancelled"], 25):
        orders[n] = replace(orders[n], status="cancelled", updated_at=moment(rng, start, end))
    for n in range(len(orders) + 1, len(orders) + 41):
        add_order(orders, lines, new_order(rng, n, list(customers), start, end))
    return State(customers, orders, lines, contacts)


def add_order(orders: dict, lines: dict, new: tuple[Order, list[Line]]) -> None:
    order, of_order = new
    orders[order.id] = order
    lines.update({(line.order_id, line.line): line for line in of_order})
```

`world/answers.py`:

```python
"""The right answers, in plain Python from the company's state. pqflow has no part in them.

The rules are in docs/reports.md. Change them there first, then here and in project/models/.
"""

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from world.company import BERLIN, State

CENT = Decimal("0.01")
Revenue = dict[tuple[date, str], tuple[int, Decimal]]


def segments(state: State) -> dict[int, str]:
    """The segment of each customer that isn't deleted, from the newest contact with the same address."""
    newest = {}
    for contact in state.contacts.values():
        email = contact.email.strip().lower()
        rank = (contact.updated_at, contact.id)
        if email not in newest or rank > newest[email][0]:
            newest[email] = (rank, contact.segment)
    return {
        customer.id: newest[customer.email][1] if customer.email in newest else "unknown"
        for customer in state.customers.values()
        if customer.deleted_at is None
    }


def revenue_per_day(state: State) -> Revenue:
    """(day in Berlin, segment) -> (orders, euros)."""
    of_customer = segments(state)
    amounts = defaultdict(Decimal)
    for line in state.lines.values():
        exact = line.quantity * line.unit_price * (100 - line.discount_percent) / 100
        amounts[line.order_id] += exact.quantize(CENT, ROUND_HALF_UP)
    counts, euros = defaultdict(int), defaultdict(Decimal)
    for order in state.orders.values():
        if order.status == "cancelled":
            continue
        segment = "guest" if order.customer_id is None else of_customer.get(order.customer_id, "unknown")
        key = (order.ordered_at.astimezone(BERLIN).date(), segment)
        counts[key] += 1
        euros[key] += amounts[order.id]
    return {key: (counts[key], euros[key]) for key in counts}
```

- [ ] **See them pass**

Run: `./testbed test`
Expected: `Ran 25 tests`, `OK`

- [ ] **Commit**

```bash
git add docs/reports.md testbed check/Dockerfile world && git commit -m "feat: make a company and the right answers for its first report"
```

### Task 2: The store and the CRM

- [ ] **Write the test of the API**

`world/tests/test_crm.py`:

```python
import json
import unittest
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from world.company import Contact
from world.crm import PAGE, REQUESTS_PER_TOKEN, Crm

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


class Api(unittest.TestCase):
    def setUp(self):
        self.crm = self.enterContext(Crm())
        self.crm.contacts = {
            n: Contact(n, "a@example.com", "club", START + timedelta(minutes=n)) for n in range(1, PAGE + 11)
        }

    def token(self, secret: str | None = None) -> str:
        form = {
            "grant_type": "client_credentials",
            "client_id": self.crm.client_id,
            "client_secret": secret or self.crm.client_secret,
        }
        with urlopen(f"{self.crm.url}/token", urlencode(form).encode()) as answer:
            return json.load(answer)["access_token"]

    def get(self, token: str, **query: object) -> dict:
        request = Request(f"{self.crm.url}/contacts?{urlencode(query)}", headers={"Authorization": f"Bearer {token}"})
        with urlopen(request) as answer:
            return json.load(answer)

    def assert_refused(self, call, *arguments):
        with self.assertRaises(HTTPError) as caught:
            call(*arguments)
        caught.exception.close()
        self.assertEqual(caught.exception.code, 401)

    def test_two_pages_have_every_contact_once(self):
        token = self.token()
        first = self.get(token)
        second = self.get(token, after=first["paging"]["after"])
        ids = [row["id"] for row in first["data"] + second["data"]]
        self.assertEqual(ids, list(range(1, PAGE + 11)))
        self.assertIsNone(second["paging"]["after"])
        self.assertEqual(self.crm.sent, PAGE + 10)

    def test_sends_only_what_changed_since_a_time(self):
        since = (START + timedelta(minutes=PAGE + 9)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = self.get(self.token(), updated_since=since)["data"]
        self.assertEqual([row["id"] for row in rows], [PAGE + 9, PAGE + 10])

    def test_refuses_a_wrong_login_and_a_token_that_ran_out(self):
        self.assert_refused(self.token, "wrong")
        self.assert_refused(self.get, "made-up")
        token = self.token()
        for _ in range(REQUESTS_PER_TOKEN):
            self.get(token)
        self.assert_refused(self.get, token)
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.crm'`

- [ ] **Write the API, the loader and the servers**

`world/crm.py`:

```python
"""The CRM: a web API with OAuth and pages. It runs next to pqflow, which takes http:// only on its own machine."""

import json
import secrets
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from world.company import Contact

PAGE = 500
# So few that a token runs out while the contacts are read.
REQUESTS_PER_TOKEN = 3


class Crm:
    """`contacts` is what it holds; `sent` counts the contacts that it gave out."""

    def __init__(self, port: int = 0) -> None:
        self.contacts: dict[int, Contact] = {}
        self.sent = 0
        self.client_id, self.client_secret = "halden-etl", secrets.token_hex(16)
        self.tokens: dict[str, int] = {}
        crm = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
                self.answer(*crm.log_in({name: values[0] for name, values in form.items()}))

            def do_GET(self) -> None:
                token = self.headers.get("Authorization", "").removeprefix("Bearer ")
                query = {name: values[0] for name, values in parse_qs(urlsplit(self.path).query).items()}
                self.answer(*crm.page(token, query))

            def answer(self, status: int, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self) -> "Crm":
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()

    def log_in(self, form: dict[str, str]) -> tuple[int, dict]:
        login = (form.get("grant_type"), form.get("client_id"), form.get("client_secret"))
        if login != ("client_credentials", self.client_id, self.client_secret):
            return 401, {"error": "invalid_client"}
        token = secrets.token_hex(16)
        self.tokens[token] = REQUESTS_PER_TOKEN
        return 200, {"access_token": token, "token_type": "Bearer", "expires_in": 3600}

    def page(self, token: str, query: dict[str, str]) -> tuple[int, dict]:
        if self.tokens.get(token, 0) == 0:
            return 401, {"error": "invalid_token"}
        self.tokens[token] -= 1
        since = datetime.fromisoformat(query["updated_since"]) if "updated_since" in query else None
        after = int(query.get("after", 0))
        found = [c for n, c in sorted(self.contacts.items()) if n > after and (since is None or c.updated_at >= since)]
        rows = found[:PAGE]
        self.sent += len(rows)
        more = str(rows[-1].id) if len(found) > PAGE else None
        return 200, {"data": [as_json(contact) for contact in rows], "paging": {"after": more}}


def as_json(contact: Contact) -> dict:
    return {
        "id": contact.id,
        "properties": {"email": contact.email, "segment": contact.segment},
        "updated_at": contact.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
```

`world/store.py`:

```python
"""The web store: a Postgres database. It writes the time on the wall in Berlin, without saying so."""

from dataclasses import astuple
from datetime import datetime

import psycopg

from world.company import BERLIN, State

TABLES = """
CREATE TABLE customers (
  id bigint PRIMARY KEY, email text NOT NULL, country text NOT NULL,
  updated_at timestamp NOT NULL, deleted_at timestamp
);
CREATE TABLE orders (
  id bigint PRIMARY KEY, customer_id bigint, status text NOT NULL,
  ordered_at timestamp NOT NULL, updated_at timestamp NOT NULL
);
CREATE TABLE order_lines (
  order_id bigint, line integer, sku text NOT NULL, quantity integer NOT NULL,
  unit_price numeric(10, 2) NOT NULL, discount_percent integer NOT NULL,
  PRIMARY KEY (order_id, line)
);
"""
KEYS = {"customers": 1, "orders": 1, "order_lines": 2}  # how many of the first columns are the key


def create(connection: psycopg.Connection) -> None:
    connection.execute(TABLES)


def load(connection: psycopg.Connection, before: State | None, now: State) -> dict[str, int]:
    """Bring the store from one state to the next. Returns how many rows of each table changed."""
    changed = {
        "customers": changes(before and before.customers, now.customers),
        "orders": changes(before and before.orders, now.orders),
        "order_lines": changes(before and before.lines, now.lines),
    }
    with connection.transaction(), connection.cursor() as cursor:
        for table, rows in changed.items():
            cursor.execute(f"CREATE TEMP TABLE incoming (LIKE {table}) ON COMMIT DROP")
            with cursor.copy("COPY incoming FROM STDIN") as copy:
                for row in rows:
                    copy.write_row([local(value) for value in astuple(row)])
            names = [column.name for column in cursor.execute("SELECT * FROM incoming LIMIT 0").description]
            key, others = names[: KEYS[table]], names[KEYS[table] :]
            updates = ", ".join(f"{name} = excluded.{name}" for name in others)
            cursor.execute(
                f"INSERT INTO {table} SELECT * FROM incoming ON CONFLICT ({', '.join(key)}) DO UPDATE SET {updates}"
            )
            cursor.execute("DROP TABLE incoming")
    return {table: len(rows) for table, rows in changed.items()}


def changes(before: dict | None, now: dict) -> list:
    return [row for key, row in now.items() if before is None or before.get(key) != row]


def local(value: object) -> object:
    return value.astimezone(BERLIN).replace(tzinfo=None) if isinstance(value, datetime) else value
```

`compose.yml`:

```yaml
# The company's servers. `./testbed run` starts them and removes them with their data.
name: pqflow-testbed

services:
  # The web store's database, and next to it the one that gets the reports.
  postgres:
    image: postgres:17
    environment:
      # No password: the network below has no way in or out.
      POSTGRES_HOST_AUTH_METHOD: trust
    command: ["-c", "fsync=off", "-c", "full_page_writes=off"]
    tmpfs: /var/lib/postgresql/data
    mem_limit: 512m
    healthcheck:
      # Over TCP: while the image sets itself up, the server only listens on its socket.
      test: ["CMD", "pg_isready", "--host", "127.0.0.1", "--username", "postgres"]
      interval: 1s
      retries: 60

networks:
  default:
    internal: true
```

- [ ] **See the tests pass**

Run: `./testbed test`
Expected: `Ran 28 tests`, `OK`. The loader has no test of its own: it needs the server, and task 4 runs both.

Run: `docker compose config --quiet`
Expected: nothing, which means that `compose.yml` is valid

- [ ] **Commit**

```bash
git add world compose.yml && git commit -m "feat: add the store and the CRM"
```

### Task 3: The pqflow project

- [ ] **Create the project**

`project/pqflow.toml`:

```toml
output_dir = "../.work/out"

[connections]
store = { type = "postgres", connection = "${STORE_URL}" }
reports = { type = "postgres", connection = "${REPORTS_URL}" }

[sources]
store_customers = { connection = "store", table = "customers" }
store_orders = { connection = "store", table = "orders" }
store_order_lines = { connection = "store", table = "order_lines" }

[sources.crm_contacts]
type = "http_api"
url = "${CRM_URL}/contacts"
rows = "/data"
paging = { type = "cursor", from = "/paging/after", parameter = "after" }
incremental = { column = "updated_at", parameter = "updated_since" }

[sources.crm_contacts.oauth]
token_url = "${CRM_URL}/token"
client_id = "${CRM_CLIENT_ID}"
client_secret = "${CRM_CLIENT_SECRET}"

[sources.crm_contacts.columns]
id = "bigint"
email = { type = "text", from = "/properties/email" }
segment = { type = "text", from = "/properties/segment" }
updated_at = "timestamp"

[models.rep_revenue_per_day]
publish = { connection = "reports", table = "revenue_per_day" }

[tests.stg_store_customers]
customer_id = ["not_null", "unique"]

[tests.stg_store_orders]
order_id = ["not_null", "unique"]
status = ["not_null", { accepted_values = ["open", "paid", "cancelled"] }]
customer_id = [{ relationships = { table = "stg_store_customers", column = "customer_id" } }]

[tests.stg_store_order_lines]
order_id = ["not_null", { relationships = { table = "stg_store_orders", column = "order_id" } }]

[tests.stg_crm_contacts]
contact_id = ["not_null", "unique"]

[tests.dim_customer]
customer_id = ["not_null", "unique"]
```

`project/models/staging/stg_store_customers.sql`:

```sql
SELECT id AS customer_id, lower(trim(email)) AS email, country, deleted_at IS NOT NULL AS is_deleted
FROM store_customers
```

`project/models/staging/stg_store_orders.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=order_id
-- The store writes the time in Berlin without a zone. updated_at stays as it is, so that Postgres can filter by it.
SELECT id AS order_id, customer_id, status, ordered_at AT TIME ZONE 'Europe/Berlin' AS ordered_at, updated_at
FROM store_orders
```

`project/models/staging/stg_store_order_lines.sql`:

```sql
SELECT
  order_id, line, sku, quantity,
  CAST(round(quantity * unit_price * (100 - discount_percent) / 100, 2) AS DECIMAL(12, 2)) AS amount
FROM store_order_lines
```

`project/models/staging/stg_crm_contacts.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=contact_id
SELECT id AS contact_id, lower(trim(email)) AS email, segment, updated_at
FROM crm_contacts
```

`project/models/conformed/dim_customer.sql`:

```sql
-- The CRM has some people more than once: the contact that changed last counts.
WITH newest AS (
  SELECT email, segment
  FROM stg_crm_contacts
  QUALIFY row_number() OVER (PARTITION BY email ORDER BY updated_at DESC, contact_id DESC) = 1
)
SELECT c.customer_id, c.country, coalesce(n.segment, 'unknown') AS segment
FROM stg_store_customers c
LEFT JOIN newest n ON n.email = c.email
WHERE NOT c.is_deleted
```

`project/models/reports/rep_revenue_per_day.sql`:

```sql
WITH amounts AS (
  SELECT order_id, sum(amount) AS amount FROM stg_store_order_lines GROUP BY order_id
)
SELECT
  CAST(o.ordered_at AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
  CASE WHEN o.customer_id IS NULL THEN 'guest' ELSE coalesce(c.segment, 'unknown') END AS segment,
  count(*) AS orders,
  CAST(sum(a.amount) AS DECIMAL(14, 2)) AS revenue
FROM stg_store_orders o
JOIN amounts a ON a.order_id = o.order_id
LEFT JOIN dim_customer c ON c.customer_id = o.customer_id
WHERE o.status <> 'cancelled'
GROUP BY 1, 2
```

`project/data_tests/revenue_is_complete.sql`:

```sql
-- The report has the money of every order that wasn't cancelled.
SELECT *
FROM (SELECT sum(revenue) AS total FROM rep_revenue_per_day) r
CROSS JOIN (
  SELECT sum(l.amount) AS total
  FROM stg_store_order_lines l
  JOIN stg_store_orders o ON o.order_id = l.order_id
  WHERE o.status <> 'cancelled'
) l
WHERE r.total IS DISTINCT FROM l.total
```

- [ ] **See that pqflow loads it and finds the order**

```bash
docker run --rm --volume "$PWD:/testbed" --env STORE_URL=postgres://x@x/x --env REPORTS_URL=postgres://y@y/y --env CRM_URL=http://127.0.0.1:1 --env CRM_CLIENT_ID=x --env CRM_CLIENT_SECRET=x "$(cat pqflow-version)" --project /testbed/project dag
```

Expected: the six models, with `rep_revenue_per_day` last

- [ ] **Commit**

```bash
git add project && git commit -m "feat: add the models from the store and the CRM to revenue per day"
```

### Task 4: Play the days

- [ ] **Write the test of the comparison**

`check/tests/test_play.py`:

```python
import unittest
from datetime import date
from decimal import Decimal

from check.play import Failed, as_report, differences

DAY = date(2026, 7, 1)
RIGHT = {(DAY, "club"): (2, Decimal("5.00")), (DAY, "guest"): (1, Decimal("1.00"))}


class Comparison(unittest.TestCase):
    def test_equal_reports_have_no_differences(self):
        self.assertEqual(differences(RIGHT, dict(RIGHT)), [])

    def test_names_a_missing_a_wrong_and_an_extra_row(self):
        found = {(DAY, "club"): (2, Decimal("5.01")), (DAY, "private"): (1, Decimal("1.00"))}
        self.assertEqual(
            differences(RIGHT, found),
            [
                "2026-07-01 club: 2 orders, 5.01 euros, right is 2 orders, 5.00 euros",
                "2026-07-01 guest: no row, right is 1 orders, 1.00 euros",
                "2026-07-01 private: 1 orders, 1.00 euros, right is no row",
            ],
        )

    def test_a_row_that_comes_twice_is_an_error(self):
        with self.assertRaises(Failed):
            as_report([(DAY, "club", 1, Decimal("1.00"))] * 2)
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'check.play'`

- [ ] **Write the player**

`check/play.py`:

```python
"""Play the days: change the systems, run pqflow, and compare its reports with the right answers."""

import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb
import psycopg

from world import company, store
from world.answers import Revenue, revenue_per_day
from world.crm import Crm

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / ".work"
SERVER = "postgres://postgres@postgres:5432"
SEED, LAST_DAY = 1, 1
SHOWN = 5


class Failed(Exception):
    """pqflow ended with an error."""


def pqflow(environment: dict[str, str], day: int, *command: str) -> None:
    """Run it. What it prints goes to .work/, and only an error is shown."""
    started = time.monotonic()
    done = subprocess.run(
        ["pqflow", "-p", str(ROOT / "project"), *command],
        env=os.environ | environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    name = " ".join(command)
    with (WORK / f"day-{day}.log").open("a", encoding="utf-8") as log:
        log.write(f"$ pqflow {name}\n{done.stdout}\n")
    if done.returncode != 0:
        raise Failed(f"pqflow {name}:\n{done.stdout}")
    print(f"  ✓ pqflow {name}  {time.monotonic() - started:.1f}s")


def from_parquet() -> Revenue:
    """What pqflow wrote, read by DuckDB."""
    path = str(WORK / "out" / "rep_revenue_per_day.parquet")
    rows = duckdb.connect().execute("SELECT day, segment, orders, revenue FROM read_parquet(?)", [path])
    return as_report(rows.fetchall())


def from_postgres() -> Revenue:
    """What pqflow published."""
    with psycopg.connect(f"{SERVER}/reports") as connection:
        rows = connection.execute("SELECT day, segment, orders, revenue FROM revenue_per_day")
        return as_report(rows.fetchall())


def as_report(rows: list[tuple]) -> Revenue:
    report = {(day, segment): (orders, revenue) for day, segment, orders, revenue in rows}
    if len(report) != len(rows):
        raise Failed(f"the report has {len(rows) - len(report)} rows whose day and segment it has already")
    return report


def differences(right: Revenue, found: Revenue) -> list[str]:
    keys = sorted(key for key in right.keys() | found.keys() if right.get(key) != found.get(key))
    return [f"{day} {segment}: {text(found.get((day, segment)))}, right is {text(right.get((day, segment)))}"
            for day, segment in keys]


def text(value: tuple | None) -> str:
    return "no row" if value is None else f"{value[0]} orders, {value[1]} euros"


def is_right(where: str, right: Revenue, found: Revenue) -> bool:
    wrong = differences(right, found)
    print(f"  {'✗' if wrong else '✓'} {where}: {len(right)} rows, {len(wrong)} different")
    for line in wrong[:SHOWN]:
        print(f"      {line}")
    return not wrong


def play(crm: Crm) -> bool:
    environment = {
        "STORE_URL": f"{SERVER}/store?sslmode=disable",
        "REPORTS_URL": f"{SERVER}/reports?sslmode=disable",
        "CRM_URL": crm.url,
        "CRM_CLIENT_ID": crm.client_id,
        "CRM_CLIENT_SECRET": crm.client_secret,
    }
    with psycopg.connect(f"{SERVER}/postgres", autocommit=True) as server:
        server.execute("CREATE DATABASE store")
        server.execute("CREATE DATABASE reports")
    good = True
    # Nothing is prepared: the loader's temporary table has other columns each time.
    with psycopg.connect(f"{SERVER}/store", autocommit=True, prepare_threshold=None) as connection:
        store.create(connection)
        before = None
        for day, now in enumerate(company.days(SEED, LAST_DAY)):
            changed = store.load(connection, before, now)
            crm.contacts, crm.sent = now.contacts, 0
            print(f"Day {day}: " + ", ".join(f"{count} {table}" for table, count in changed.items()))
            right = revenue_per_day(now)
            pqflow(environment, day, "run", "--test")
            print(f"    the CRM sent {crm.sent} of {len(now.contacts)} contacts")
            pqflow(environment, day, "test")
            good &= is_right("the report", right, from_parquet())
            good &= is_right("published", right, from_postgres())
            # A scheduler that runs twice must not count anything twice.
            pqflow(environment, day, "run")
            good &= is_right("published, after a second run", right, from_postgres())
            before = now
    return good


def main() -> int:
    parser = argparse.ArgumentParser(prog="./testbed run")
    parser.add_argument("--pinned", action="store_true", help="fail when a report is wrong")
    options = parser.parse_args()
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir()
    started = time.monotonic()
    try:
        with Crm(port=8080) as crm:
            good = play(crm)
    except Failed as error:
        print(f"  ✗ {error}")
        good = False
    print(f"{'All reports are right' if good else 'Not right'}, after {time.monotonic() - started:.0f}s")
    return 1 if options.pinned and not good else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Add the command.** After this `testbed` is:

`testbed`:

```text
#!/usr/bin/env bash
# The one command of the testbed. It needs only Docker.
#
#   ./testbed gaps [ID...]                    measure the cases in gaps/ with the pinned pqflow, and write gaps.md
#   ./testbed gaps --pqflow IMAGE [ID...]     the same with another pqflow: show what differs, change nothing
#   ./testbed run                             play the company's days with the pinned pqflow, and check its reports
#   ./testbed run --pqflow IMAGE              the same with another pqflow: show what is wrong, but don't fail for it
#   ./testbed test                            the tests of the testbed's own code
set -euo pipefail
cd "$(dirname "$0")"

command="${1:-}"
[[ $# -eq 0 ]] || shift
pinned="$(cat pqflow-version)"
image="$pinned" ids=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pqflow)
      image="${2:?--pqflow needs an image}"
      shift 2
      ;;
    *)
      ids+=("$1")
      shift
      ;;
  esac
done

network=none

in_container() {
  local tag
  tag="pqflow-testbed:$(printf '%s' "$image" | cksum | cut -d' ' -f1)"
  docker build --quiet --build-arg PQFLOW_IMAGE="$image" --tag "$tag" check > /dev/null
  docker run --rm --network "$network" --user "$(id -u):$(id -g)" --volume "$PWD:/testbed" "$tag" "$@"
}

case "$command" in
  gaps)
    if [[ "$image" == "$pinned" ]]; then
      in_container check.gaps --image "$image" --pinned ${ids[@]+"${ids[@]}"}
    else
      in_container check.gaps --image "$image" ${ids[@]+"${ids[@]}"}
    fi
    ;;
  run)
    remove_servers() { docker compose --progress quiet down --volumes --timeout 1; }
    trap remove_servers EXIT
    remove_servers
    docker compose --progress quiet up --detach --wait || {
      docker compose logs
      exit 1
    }
    network=pqflow-testbed_default
    if [[ "$image" == "$pinned" ]]; then in_container check.play --pinned; else in_container check.play; fi
    ;;
  test) in_container unittest discover --start-directory . --top-level-directory . ;;
  *)
    sed -n '2,8s/^# \{0,1\}//p' "$0" >&2
    exit 2
    ;;
esac
```

`.gitignore`:

```diff
diff --git a/.gitignore b/.gitignore
index c18dd8d..110e651 100644
--- a/.gitignore
+++ b/.gitignore
@@ -1 +1,2 @@
 __pycache__/
+.work/
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 31 tests`, `OK`

Run: `./testbed run`
Expected, with exit code 0 (the times differ):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines
  ✓ pqflow run --test  0.2s
    the CRM sent 4025 of 4025 contacts
  ✓ pqflow test  0.0s
  ✓ the report: 2707 rows, 0 different
  ✓ published: 2707 rows, 0 different
  ✓ pqflow run  0.1s
  ✓ published, after a second run: 2707 rows, 0 different
Day 1: 15 customers, 65 orders, 84 order_lines
  ✓ pqflow run --test  0.1s
    the CRM sent 31 of 4035 contacts
  ✓ pqflow test  0.0s
  ✓ the report: 2712 rows, 0 different
  ✓ published: 2712 rows, 0 different
  ✓ pqflow run  0.1s
  ✓ published, after a second run: 2712 rows, 0 different
All reports are right, after 2s
```

Run: `docker ps --all --filter name=pqflow-testbed --quiet`
Expected: nothing

- [ ] **Commit**

```bash
git add testbed .gitignore check && git commit -m "feat: play two days and compare the report with the right answers"
```

### Task 5: Does it notice a mistake? And the documentation

A check that can't fail proves nothing. Make each change, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **The day in UTC.** In `rep_revenue_per_day.sql`, change `'Europe/Berlin' AS DATE` to `'UTC' AS DATE`. Expected: `the report: 2707 rows, 1506 different`
- [ ] **The oldest contact.** In `dim_customer.sql`, change `updated_at DESC` to `updated_at ASC`. Expected: `the report: 2707 rows, 1063 different`
- [ ] **Orders that are only appended.** In `stg_store_orders.sql`, remove the line with `unique_key`. Expected: day 0 is right, and on day 1 `pqflow run --test` fails, as `order_id` isn't unique any more

- [ ] **Change `README.md` and the design**

````diff
diff --git a/README.md b/README.md
index 2dd747b..08b6754 100644
--- a/README.md
+++ b/README.md
@@ -2,7 +2,7 @@
 
 A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://github.com/nandanthakur/pqflow), to find what
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
-the small cases for single requirements; the company itself follows.
+the small cases for single requirements, and one line through the company: its store and its CRM, 6 models, one report.
 
 You need Docker and nothing else:
 
@@ -10,7 +10,11 @@ You need Docker and nothing else:
 ./testbed gaps
 ```
 
-It measures every case with the pqflow named in `pqflow-version` and writes `gaps.md`. It fails when a result differs from
+```bash
+./testbed run
+```
+
+`gaps` measures every case with the pqflow named in `pqflow-version` and writes `gaps.md`. It fails when a result differs from
 `requirements.toml`.
 
 To see what your own build of pqflow changes, build its image in a checkout of pqflow with
@@ -20,6 +24,21 @@ To see what your own build of pqflow changes, build its image in a checkout of p
 ./testbed gaps --pqflow pqflow-dev-program:latest
 ```
 
+## The company
+
+`./testbed run` starts the servers, plays the days, checks the reports after each, and removes the servers. Run one at a
+time: a second one takes the servers away from the first.
+
+| | |
+|---|---|
+| `world/company.py` | what each system holds at the end of each day, made from a seed |
+| `world/store.py`, `world/crm.py` | bring it into the systems: a Postgres database, and a web API with OAuth |
+| `world/answers.py` | the right answers, by the rules in [docs/reports.md](docs/reports.md) |
+| `project/` | the pqflow project |
+| `check/play.py` | plays the days and compares |
+
+`.work/` has what pqflow wrote and printed, until the next run.
+
 ## A case
 
 `gaps/<ID>.toml` is a small pqflow project in one file. `[obvious]` is what a user would write first, and `[detour]` a
diff --git a/docs/design.md b/docs/design.md
index 747da8a..6d6f4ca 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -1,6 +1,6 @@
 # Testbed: a whole company's ETL, to find pqflow's gaps
 
-Status: approved on 29 December 2026. The plan of step 1 is in [plans/](plans/2026-12-29-step-1-gaps.md).
+Status: approved on 29 December 2026. The plans of the steps are in [plans/](plans/).
 
 ## Problem
 
@@ -81,7 +81,8 @@ After each day:
 
 1. `pqflow run --test`, then `pqflow test`.
 2. Every report is compared with the right answers.
-3. Untouched models must have been skipped.
+3. Untouched models must have been skipped. This is for models that read only files: pqflow can't see whether a database or
+   an API has changed, so it builds what reads them on every run.
 
 After day 10 a second, empty output is built from scratch. **It must equal the one that grew day by day**, except for
 history that the sources no longer have. This one check finds most mistakes of incremental models.
@@ -287,7 +288,8 @@ pqflow-testbed/
   compose.yml           the servers, with a memory limit for each
   pqflow-version        the pinned image
   requirements.toml
-  world/                generator, right answers, loader for the servers, the three web APIs; its Dockerfile
+  world/                generator, right answers, loader for the servers, the three web APIs. They run next to
+                        pqflow, which takes http:// only on its own machine
   project/              pqflow.toml, models/, data_tests/
   gaps/<ID>.toml        one small project per gap
   check/                plays the days, compares
````

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 31 tests`, `OK`; `36 measured, 0 different from requirements.toml`; `All reports are right`

- [ ] **Commit, and stop**

```bash
git add README.md docs/design.md && git commit -m "docs: describe the company and how to run it"
```

Step 3 adds the other eleven systems.

## What the prototype taught

- **A row that is a little too old is lost without a word.** The first generator let some rows of day 0 slip into the first hour of
  day 1, and one order that was older than them never arrived. pqflow does what it documents, but in a real company two
  servers with clocks that differ do the same. Only a check between orders and lines noticed. It is C05 for `unique_key`, and worth a planted fault in step 7.
- **Two days are few.** The loader first broke on day 2. After task 4, play five days once with `SEED, LAST_DAY = 2, 5` in
  `check/play.py`, and set it back.
