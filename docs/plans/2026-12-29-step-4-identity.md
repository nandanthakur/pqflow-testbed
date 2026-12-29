# Step 4, part 1: the same person in four systems

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Three new models say which records of the store, billing, the CRM and support are the same person. `./testbed run` compares them row by row with the right answers, and counts how many pairs the rules missed and how many they got wrong, as the generator knows who everybody really is.

**Architecture:** A new module invents people: names, phones, postcodes, second accounts and households. The four systems get what somebody typed about them. The matching rules are written down in words, then followed twice: in SQL by pqflow, and in plain Python by `world/identity.py`. A second comparison, with the truth, measures the rules themselves.

**Tech stack:** as before. No new server, package or download.

**Design:** [design.md](../design.md). Step 4 becomes two parts. This is the first; history, trees, the calendar and rates follow.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 88 tests pass, and `./testbed run` takes about
40 seconds. All models are right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| Model | A row is | Rows on day 0 |
|---|---|---|
| `person_records` | what one system knows about somebody, brought into one form | 10,845 |
| `customer_identity` | the same record, with the person that it is | 10,845 |
| `dim_person` | a person, with the best value of each field and the number of records in each system | 5,229 |

Planted problems:

- `Müller, Anna`, `ANNA MÜLLER`, `Anna Mueller`, `Anna  Muller`, and names with two letters in the wrong order;
- phone numbers in four forms, or none;
- another email address in the CRM, in billing or in support than in the store;
- `unknown@example.com` and a phone number of zeros, typed because the form wanted something;
- customers with two accounts, people who share a phone, and some of those who also have the same name.

## What the prototype found

- **pqflow does all of it, in the obvious way**: 10,875 records in 0.1 seconds. No new gap.
- **It is fast enough for a real company.** The cost of `WITH RECURSIVE` on many rows was an open question (B05). A million records take
  1.4 seconds and 1.2 GB.
- **The rules miss 8.6% of the true pairs, and 1.7% of the pairs that they find are wrong.** The missed ones are
  mostly records that match nothing: a contact in the CRM with another address and no phone to compare, or a ticket from an address that no
  other system has. Only the name is left then. Of the 138 wrong pairs, 124 are people with the same name in the same home.
- **Allowing two wrong letters is the best limit.** With one, the rules miss 77 pairs more and get 12 fewer wrong; with three, they find none
  more and get 105 more wrong.
- **`person_id` doesn't always stay the same.** Each day it changes for 1 to 6 records, when a new one shows that two persons are one. Whoever keeps it
  elsewhere, such as the CRM in step 6, has to know. Keeping it would need the model's own last output, which pqflow can't read (B15).

## To review

| Decision | Choice | Why |
|---|---|---|
| Step 4 in two parts | people first | They have their own "done when", and history needs `customer_identity` |
| `rep_revenue_per_day` and `dim_customer` | stay as they are, with the email address alone | Their rule is written down and published. `dim_customer` gets its history in part 2, which is the time to decide |
| Limits for the rules | the run fails for more than 10% missed or 3% wrong | They are a bit above what three seeds gave: at most 8.6% and 2.1%. The rows are compared exactly anyway |
| More than 10 records with an address | it counts as made up | Somebody who writes eleven tickets would lose their address too. In ten days nobody does |
| Names, phones, postcodes | invented from short lists and random digits, `example` addresses only | No real person is in it. All postcodes have five digits, also in Vienna |

The numbers of the report change a little, as some contacts in the CRM now have another address.

## Files

| File | Does |
|---|---|
| `world/people.py` | who the people are, and how their names and numbers are typed |
| `world/company.py`, `store.py`, `crm.py`, `billing.py`, `support.py` | get names, phones and postcodes |
| `world/identity.py` | the rules in Python, the truth, and the score |
| `project/models/conformed/` | 3 models |
| `project/models/staging/`, `project/pqflow.toml` | the new columns, and tests |
| `check/play.py` | compares them, and scores the rules |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: People with names

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-4-identity.md && git commit -m "docs: add the plan for the same person in four systems"
```

- [ ] **Write the test**

`world/tests/test_people.py`:

```python
import random
import unittest

from world.company import CUSTOMERS, days
from world.people import NO_EMAIL, NO_PHONE, Person, person, person_of, typed_name, typed_phone

ZOE = Person(1, "Zoë", "Größ", "1712345678", "01067", "p1@mail.example")


class People(unittest.TestCase):
    def test_the_same_seed_gives_the_same_person(self):
        self.assertEqual(person(1, 77), person(1, 77))
        self.assertNotEqual(person(1, 77), person(2, 77))

    def test_some_have_two_accounts_and_some_live_together(self):
        own = [person_of(1, n) for n in range(1, CUSTOMERS + 1)]
        self.assertGreater(CUSTOMERS - len(set(own)), 100)
        everyone = [person(1, n) for n in set(own)]
        homes = {(p.last, p.phone, p.postcode) for p in everyone}
        self.assertGreater(len(everyone) - len(homes), 100)
        namesakes = len(everyone) - len({(p.first, p.last, p.phone, p.postcode) for p in everyone})
        self.assertGreater(namesakes, 5)

    def test_names_and_numbers_are_typed_in_many_ways(self):
        names = {typed_name(random.Random(n), ZOE) for n in range(100)}
        self.assertLessEqual({"Zoë Größ", "Größ, Zoë", "Zoe Groess", "Zoe  Gross", "ZOË GRÖSS"}, names)
        phones = {typed_phone(random.Random(n), ZOE, "AT") for n in range(100)}
        self.assertEqual(phones, {"+43 171 2345678", "00431712345678", "0171/2345678", "+43 (0)171 234-5678"})

    def test_the_office_types_something_when_it_does_not_know(self):
        contacts = days(seed=1, last=0)[0].contacts.values()
        self.assertGreater(sum(c.email.strip().lower() == NO_EMAIL for c in contacts), 10)
        self.assertGreater(sum(c.phone == NO_PHONE for c in contacts), 10)
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.people'`

- [ ] **Write the people, and give them to the four systems**

`world/people.py`:

```python
"""Who the people really are, which no system knows, and what they and others type about them.

Everything is made from the seed and a number, so that asking for a person never changes what the others are like."""

import random
import unicodedata
from dataclasses import dataclass

FIRST = [
    "Anna", "Anne", "Jan", "Jana", "Jürgen", "Zoë", "René", "Mia", "Paul", "Paula", "Lukas", "Sofie", "Käthe", "Björn",
    "Emil", "Clara", "Manuel", "Greta", "Theo", "Ida", "Felix", "Nora", "Oskar", "Helene", "Moritz", "Leonie",
]
LAST = [
    "Müller", "Schäfer", "Weiß", "Größ", "Köhler", "Bauer", "Koch", "Lindner", "Vogel", "Krämer", "Jäger", "Horn",
    "Brandt", "Pohl", "Seidel", "Voß", "Marx", "Dietz", "Fröhlich", "Kühn", "Reuter", "Noack", "Ziegler", "Hübner",
    "Auerbach", "Lorenz", "Steiner", "Gruber", "de Vries", "Jansen", "Bakker", "Egger", "Hofer", "Keller", "Frei",
]
CODES = {"DE": "49", "AT": "43", "CH": "41", "NL": "31"}
# A customer who made a second account, somebody who lives with another customer, and one who is also called the same.
SECOND_ACCOUNT, HOUSEHOLD, NAMESAKE = 0.03, 0.04, 0.10
# What somebody in the office types when the form wants something and they don't have it.
NO_EMAIL, NO_PHONE = "unknown@example.com", "+49 000 0000000"


@dataclass(frozen=True)
class Person:
    id: int
    first: str
    last: str
    phone: str  # ten digits, without the code of the country
    postcode: str
    other_email: str  # the one that the store doesn't know


def person_of(seed: int, customer: int) -> int:
    """Whose account it is: that of the person with the same number, or a second one of somebody before."""
    rng = random.Random(f"{seed} account {customer}")
    if customer > 1 and rng.random() < SECOND_ACCOUNT:
        return person_of(seed, rng.randrange(1, customer))
    return customer


def person(seed: int, number: int) -> Person:
    rng = random.Random(f"{seed} person {number}")
    first, last = rng.choice(FIRST), rng.choice(LAST)
    phone, postcode = f"1{rng.randrange(50, 80)}{rng.randrange(10**7):07}", f"{rng.randrange(1_000, 99_999):05}"
    if number > 1 and rng.random() < HOUSEHOLD:
        other = person(seed, rng.randrange(1, number))
        last, phone, postcode = other.last, other.phone, other.postcode
        if rng.random() < NAMESAKE:
            first = other.first
    return Person(number, first, last, phone, postcode, f"p{number}@mail.example")


def typed_name(rng: random.Random, who: Person) -> str:
    """As others write it down: from hearing, in capitals, or as the office sorts it."""
    first, last = who.first, who.last
    match rng.randrange(10):
        case 0:
            return f"{last}, {first}"
        case 1:
            return f"{first} {last}".upper()
        case 2:
            return as_on_an_old_keyboard(f"{first} {last}")
        case 3:
            return without_accents(f"{first}  {last}")
        case 4:
            # Two letters in the wrong order.
            place = rng.randrange(1, len(last) - 1)
            return f"{first} {last[:place]}{last[place + 1]}{last[place]}{last[place + 2 :]}"
    return f"{first} {last}"


def typed_phone(rng: random.Random, who: Person, country: str) -> str:
    code, area, rest = CODES[country], who.phone[:3], who.phone[3:]
    ways = [f"+{code} {area} {rest}", f"00{code}{area}{rest}", f"0{area}/{rest}", f"+{code} (0){area} {rest[:3]}-{rest[3:]}"]
    return rng.choice(ways)


def as_on_an_old_keyboard(text: str) -> str:
    return text.translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "é": "e", "ë": "e"}))


def without_accents(text: str) -> str:
    letters = unicodedata.normalize("NFD", text.replace("ß", "ss"))
    return "".join(letter for letter in letters if not unicodedata.combining(letter))
```

```diff
diff --git a/world/billing.py b/world/billing.py
index 0b75516..c9d2202 100644
--- a/world/billing.py
+++ b/world/billing.py
@@ -5,6 +5,7 @@ from dataclasses import astuple, dataclass, field, replace
 from datetime import date, datetime, time, timedelta
 from decimal import Decimal
 
+from world import people
 from world.carrier import in_utc
 from world.company import BERLIN, State
 from world.web import Answer, Api, seconds
@@ -20,6 +21,8 @@ PLANS = {"basic_monthly": (490, 30), "plus_monthly": (990, 30), "basic_yearly":
 class Membership:
     id: str
     email: str
+    name: str
+    postcode: str
     plan: str
     status: str  # active or cancelled
     currency: str
@@ -64,11 +67,12 @@ class Billing:
     changes: dict[str, PlanChange] = field(default_factory=dict)
     invoices: dict[str, Invoice] = field(default_factory=dict)
     refunds: dict[str, Refund] = field(default_factory=dict)
+    about: dict[str, int] = field(default_factory=dict)  # the customer of a membership, which billing doesn't know
     last_invoice: dict[str, Invoice] = field(default_factory=dict)  # by membership, for a whole period
 
     def work(self, days: list[date], now: State) -> None:
         """Invoice what is due, and let people come, change their plan and leave."""
-        emails = {membership.email for membership in self.memberships.values()}
+        members = set(self.about.values())
         for day in (day for day in days if day >= STARTED):
             rng = random.Random(f"{self.seed} billing {day}")
             for key, invoice in list(self.last_invoice.items()):
@@ -79,19 +83,26 @@ class Billing:
                 self.change(rng, self.memberships[key], day)
             for key in rng.sample(active, min(LEAVING, len(active))):
                 self.leave(rng, self.memberships[key], day)
-            people = [
+            others = [
                 customer
                 for customer in now.customers.values()
                 if customer.deleted_at is None
                 and customer.updated_at.astimezone(BERLIN).date() < day
-                and customer.email not in emails
+                and customer.id not in members
             ]
-            for customer in rng.sample(people, min(NEW, len(people))):
-                emails.add(customer.email)
+            for customer in rng.sample(others, min(NEW, len(others))):
+                members.add(customer.id)
                 currency = "CHF" if customer.country == "CH" else "EUR"
                 key, start = f"mem_{len(self.memberships) + 1:05}", at(day, rng.randrange(8, 20), rng)
                 plan = rng.choice(list(PLANS))
-                self.memberships[key] = Membership(key, customer.email, plan, "active", currency, start, None)
+                self.about[key] = customer.id
+                who = people.person(self.seed, people.person_of(self.seed, customer.id))
+                by_hand = random.Random(f"{self.seed} {key}")
+                email = who.other_email if by_hand.random() < 0.1 else customer.email
+                name = people.typed_name(by_hand, who)
+                self.memberships[key] = Membership(
+                    key, email, name, who.postcode, plan, "active", currency, start, None
+                )
                 self.invoice(self.memberships[key], day, start)
 
     def invoice(self, membership: Membership, day: date, created_at: datetime) -> None:
@@ -196,7 +207,7 @@ class BillingApi(Api):
 def membership_json(m: Membership) -> dict:
     return {
         "id": m.id,
-        "customer": {"email": m.email},
+        "customer": {"email": m.email, "name": m.name, "address": {"postal_code": m.postcode}},
         "plan": m.plan,
         "status": m.status,
         "currency": m.currency.lower(),
diff --git a/world/company.py b/world/company.py
index cf01a88..db3dff1 100644
--- a/world/company.py
+++ b/world/company.py
@@ -4,11 +4,13 @@ All times are in UTC here. What a system does with them, such as the store's loc
 """
 
 import random
-from dataclasses import dataclass, replace
+from dataclasses import dataclass, field, replace
 from datetime import date, datetime, timedelta, timezone
 from decimal import Decimal
 from zoneinfo import ZoneInfo
 
+from world import people
+
 BERLIN = ZoneInfo("Europe/Berlin")
 OPENED = datetime(2025, 1, 1, tzinfo=BERLIN)
 # Day 0 is all of the time before this; day 1 is the day that starts here.
@@ -26,6 +28,9 @@ class Customer:
     country: str
     updated_at: datetime
     deleted_at: datetime | None = None
+    name: str = ""
+    phone: str | None = None  # not everyone wants to say
+    postcode: str = ""
 
 
 @dataclass(frozen=True)
@@ -53,6 +58,8 @@ class Contact:
     email: str
     segment: str
     updated_at: datetime
+    name: str = ""
+    phone: str | None = None
 
 
 @dataclass(frozen=True)
@@ -63,14 +70,16 @@ class State:
     orders: dict[int, Order]
     lines: dict[tuple[int, int], Line]
     contacts: dict[int, Contact]
+    # The customer that a contact is about, which no system says.
+    about: dict[int, int] = field(default_factory=dict)
 
 
 def days(seed: int, last: int) -> list[State]:
     """The states at the end of day 0, 1, ... `last`. The same seed gives the same company."""
     rng = random.Random(seed)
-    states = [first_state(rng)]
+    states = [first_state(rng, seed)]
     for number in range(1, last + 1):
-        states.append(next_state(rng, states[-1], number))
+        states.append(next_state(rng, seed, states[-1], number))
     return states
 
 
@@ -92,14 +101,28 @@ def moment(rng: random.Random, start: datetime, end: datetime) -> datetime:
     return time + timedelta(hours=2) if is_double else time
 
 
-def new_customer(rng: random.Random, number: int, start: datetime, end: datetime) -> Customer:
-    return Customer(number, f"person{number}@example.com", rng.choice(COUNTRIES), moment(rng, start, end))
+def new_customer(rng: random.Random, seed: int, number: int, start: datetime, end: datetime) -> Customer:
+    """They type their own name, so it is right."""
+    who = people.person(seed, people.person_of(seed, number))
+    by_hand = random.Random(f"{seed} customer {number}")
+    country = rng.choice(COUNTRIES)
+    phone = people.typed_phone(by_hand, who, country) if by_hand.random() < 0.7 else None
+    email, name = f"person{number}@example.com", f"{who.first} {who.last}"
+    return Customer(number, email, country, moment(rng, start, end), None, name, phone, who.postcode)
 
 
-def new_contact(rng: random.Random, number: int, customer: Customer, start: datetime, end: datetime) -> Contact:
-    """The CRM's people type the address by hand, so it has capitals and spaces."""
-    email = rng.choice([customer.email, customer.email.upper(), f" {customer.email.capitalize()} "])
-    return Contact(number, email, rng.choice(SEGMENTS), moment(rng, start, end))
+def new_contact(
+    rng: random.Random, seed: int, number: int, customer: Customer, start: datetime, end: datetime
+) -> Contact:
+    """The CRM's people type it by hand, so the address has capitals and spaces, or is another one of the same person."""
+    who = people.person(seed, people.person_of(seed, customer.id))
+    by_hand = random.Random(f"{seed} contact {number}")
+    known = by_hand.choices([customer.email, who.other_email, people.NO_EMAIL], [83, 16, 1])[0]
+    said = people.typed_phone(by_hand, who, customer.country)
+    phone = by_hand.choices([said, None, people.NO_PHONE], [80, 18, 2])[0]
+    email = rng.choice([known, known.upper(), f" {known.capitalize()} "])
+    segment, updated_at = rng.choice(SEGMENTS), moment(rng, start, end)
+    return Contact(number, email, segment, updated_at, people.typed_name(by_hand, who), phone)
 
 
 def new_order(
@@ -122,46 +145,47 @@ def new_order(
     return Order(number, customer, status, ordered_at, ordered_at), lines
 
 
-def first_state(rng: random.Random) -> State:
-    customers = {n: new_customer(rng, n, OPENED, FIRST_DAY) for n in range(1, CUSTOMERS + 1)}
+def first_state(rng: random.Random, seed: int) -> State:
+    customers = {n: new_customer(rng, seed, n, OPENED, FIRST_DAY) for n in range(1, CUSTOMERS + 1)}
     for n in rng.sample(sorted(customers), CUSTOMERS // 50):
         deleted_at = moment(rng, customers[n].updated_at, FIRST_DAY)
         customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
     # Not everyone is in the CRM, and some are there two or three times.
     known = rng.sample(sorted(customers), CUSTOMERS * 7 // 10)
-    people = known + rng.sample(known, len(known) // 10) + rng.sample(known, len(known) // 20)
-    contacts = {n: new_contact(rng, n, customers[c], OPENED, FIRST_DAY) for n, c in enumerate(people, start=1)}
+    about = dict(enumerate(known + rng.sample(known, len(known) // 10) + rng.sample(known, len(known) // 20), start=1))
+    contacts = {n: new_contact(rng, seed, n, customers[c], OPENED, FIRST_DAY) for n, c in about.items()}
     orders, lines = {}, {}
     for n in range(1, ORDERS + 1):
         add_order(orders, lines, new_order(rng, n, list(customers), OPENED, FIRST_DAY))
-    return State(customers, orders, lines, contacts)
+    return State(customers, orders, lines, contacts, about)
 
 
-def next_state(rng: random.Random, before: State, number: int) -> State:
+def next_state(rng: random.Random, seed: int, before: State, number: int) -> State:
     """A normal day: new people and orders, and changes to some that were there."""
     start, end = FIRST_DAY + timedelta(days=number - 1), FIRST_DAY + timedelta(days=number)
     customers, contacts = dict(before.customers), dict(before.contacts)
-    orders, lines = dict(before.orders), dict(before.lines)
+    orders, lines, about = dict(before.orders), dict(before.lines), dict(before.about)
 
     here = [n for n, customer in customers.items() if customer.deleted_at is None]
     for n in rng.sample(here, 5):
         deleted_at = moment(rng, start, end)
         customers[n] = replace(customers[n], updated_at=deleted_at, deleted_at=deleted_at)
     for n in range(len(customers) + 1, len(customers) + 11):
-        customers[n] = new_customer(rng, n, start, end)
+        customers[n] = new_customer(rng, seed, n, start, end)
 
     for n in rng.sample(sorted(contacts), 20):
         segment = rng.choice([other for other in SEGMENTS if other != contacts[n].segment])
         contacts[n] = replace(contacts[n], segment=segment, updated_at=moment(rng, start, end))
     for n in range(len(contacts) + 1, len(contacts) + 11):
-        contacts[n] = new_contact(rng, n, customers[rng.choice(here)], start, end)
+        about[n] = rng.choice(here)
+        contacts[n] = new_contact(rng, seed, n, customers[about[n]], start, end)
 
     # Orders of any age: a report that only looks at new days misses them.
     for n in rng.sample([n for n, order in orders.items() if order.status != "cancelled"], 25):
         orders[n] = replace(orders[n], status="cancelled", updated_at=moment(rng, start, end))
     for n in range(len(orders) + 1, len(orders) + 41):
         add_order(orders, lines, new_order(rng, n, list(customers), start, end))
-    return State(customers, orders, lines, contacts)
+    return State(customers, orders, lines, contacts, about)
 
 
 def add_order(orders: dict, lines: dict, new: tuple[Order, list[Line]]) -> None:
diff --git a/world/crm.py b/world/crm.py
index 5289f5a..ddd3fcb 100644
--- a/world/crm.py
+++ b/world/crm.py
@@ -80,6 +80,11 @@ class Crm:
 def as_json(contact: Contact) -> dict:
     return {
         "id": contact.id,
-        "properties": {"email": contact.email, "segment": contact.segment},
+        "properties": {
+            "email": contact.email,
+            "segment": contact.segment,
+            "full_name": contact.name,
+            "phone": contact.phone,
+        },
         "updated_at": contact.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
     }
diff --git a/world/store.py b/world/store.py
index 54340e2..991412d 100644
--- a/world/store.py
+++ b/world/store.py
@@ -10,7 +10,8 @@ from world.company import BERLIN, State
 TABLES = """
 CREATE TABLE customers (
   id bigint PRIMARY KEY, email text NOT NULL, country text NOT NULL,
-  updated_at timestamp NOT NULL, deleted_at timestamp
+  updated_at timestamp NOT NULL, deleted_at timestamp,
+  name text NOT NULL, phone text, postcode text NOT NULL
 );
 CREATE TABLE orders (
   id bigint PRIMARY KEY, customer_id bigint, status text NOT NULL,
diff --git a/world/support.py b/world/support.py
index 5fcba7a..47e314d 100644
--- a/world/support.py
+++ b/world/support.py
@@ -5,6 +5,7 @@ import random
 from dataclasses import astuple, dataclass
 from datetime import date, datetime, timedelta, timezone
 
+from world import people
 from world.company import BERLIN, CUSTOMERS, FIRST_DAY, OPENED, moment
 from world.web import Answer, Api
 
@@ -30,11 +31,13 @@ class Message:
 class Ticket:
     id: int
     email: str
+    name: str
     subject: str
     status: str  # open: the customer waits; pending: support does; solved
     created_at: datetime
     updated_at: datetime
     messages: tuple[Message, ...]
+    customer: int  # who wrote it, which support doesn't know
 
 
 def tickets(seed: int, day: int) -> dict[int, Ticket]:
@@ -59,14 +62,19 @@ def conversation(seed: int, number: int, day: date, end: datetime) -> Ticket:
             messages.append(Message(number * 10 + place, number, author, text, naive(sent_at)))
         sent_at += timedelta(minutes=rng.randrange(5, 2_880), seconds=rng.randrange(60))
     status = "solved" if len(messages) == len(authors) else {"customer": "open", "agent": "pending"}[messages[-1].author]
+    customer = rng.randint(1, CUSTOMERS)
+    who = people.person(seed, people.person_of(seed, customer))
+    by_hand = random.Random(f"{seed} requester {number}")
     return Ticket(
         number,
-        f"person{rng.randint(1, CUSTOMERS)}@example.com",
+        who.other_email if by_hand.random() < 0.15 else f"person{customer}@example.com",
+        people.typed_name(by_hand, who),
         rng.choice(SUBJECTS),
         status,
         messages[0].sent_at,
         messages[-1].sent_at,
         tuple(messages),
+        customer,
     )
 
 
@@ -77,7 +85,7 @@ def naive(utc: datetime) -> datetime:
 def right(now: dict[int, Ticket]) -> dict[str, list[tuple]]:
     """The rows of the staging models."""
     return {
-        "stg_tickets": [astuple(ticket)[:-1] for ticket in now.values()],
+        "stg_tickets": [astuple(ticket)[:-2] for ticket in now.values()],
         "stg_ticket_messages": [astuple(message) for ticket in now.values() for message in ticket.messages],
     }
 
@@ -117,7 +125,7 @@ class SupportApi(Api):
 def ticket_json(ticket: Ticket) -> dict:
     return {
         "id": ticket.id,
-        "requester": {"email": ticket.email},
+        "requester": {"email": ticket.email, "name": ticket.name},
         "subject": ticket.subject,
         "status": ticket.status,
         "created_at": as_text(ticket.created_at),
```

- [ ] **Read the new columns**

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 92e1fb1..4298a00 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -64,6 +64,8 @@ client_secret = "${CRM_CLIENT_SECRET}"
 id = "bigint"
 email = { type = "text", from = "/properties/email" }
 segment = { type = "text", from = "/properties/segment" }
+name = { type = "text", from = "/properties/full_name" }
+phone = { type = "text", from = "/properties/phone" }
 updated_at = "timestamp"
 
 [sources.billing_memberships]
@@ -76,6 +78,8 @@ paging = { type = "last_row", from = "/id", parameter = "starting_after", more =
 [sources.billing_memberships.columns]
 id = "text"
 email = { type = "text", from = "/customer/email" }
+name = { type = "text", from = "/customer/name" }
+postcode = { type = "text", from = "/customer/address/postal_code" }
 plan = "text"
 status = "text"
 currency = "text"
@@ -135,6 +139,7 @@ incremental = { column = "updated_at", parameter = "updated_since" }
 [sources.support_tickets.columns]
 id = "bigint"
 email = { type = "text", from = "/requester/email" }
+name = { type = "text", from = "/requester/name" }
 subject = "text"
 status = "text"
 created_at = "timestamp"
```

```diff
diff --git a/project/models/staging/stg_crm_contacts.sql b/project/models/staging/stg_crm_contacts.sql
index 91d8112..dc773e0 100644
--- a/project/models/staging/stg_crm_contacts.sql
+++ b/project/models/staging/stg_crm_contacts.sql
@@ -1,5 +1,5 @@
 -- pqflow: materialized=incremental
 -- pqflow: updated_at=updated_at
 -- pqflow: unique_key=contact_id
-SELECT id AS contact_id, lower(trim(email)) AS email, segment, updated_at
+SELECT id AS contact_id, lower(trim(email)) AS email, segment, updated_at, name, phone
 FROM crm_contacts
diff --git a/project/models/staging/stg_memberships.sql b/project/models/staging/stg_memberships.sql
index 6fa5b36..139fbc1 100644
--- a/project/models/staging/stg_memberships.sql
+++ b/project/models/staging/stg_memberships.sql
@@ -1,6 +1,8 @@
 SELECT
   id AS membership_id,
   email,
+  name,
+  postcode,
   plan,
   status,
   upper(currency) AS currency,
diff --git a/project/models/staging/stg_store_customers.sql b/project/models/staging/stg_store_customers.sql
index 225459b..3fa36c1 100644
--- a/project/models/staging/stg_store_customers.sql
+++ b/project/models/staging/stg_store_customers.sql
@@ -1,2 +1,3 @@
-SELECT id AS customer_id, lower(trim(email)) AS email, country, deleted_at IS NOT NULL AS is_deleted
+SELECT
+  id AS customer_id, lower(trim(email)) AS email, country, deleted_at IS NOT NULL AS is_deleted, name, phone, postcode
 FROM store_customers
diff --git a/project/models/staging/stg_tickets.sql b/project/models/staging/stg_tickets.sql
index 08693dd..72cb1ef 100644
--- a/project/models/staging/stg_tickets.sql
+++ b/project/models/staging/stg_tickets.sql
@@ -4,6 +4,7 @@
 SELECT
   id AS ticket_id,
   email,
+  name,
   subject,
   status,
   CAST(created_at AS TIMESTAMP) AS created_at,
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 79 tests`, `OK`

Run: `./testbed run`
Expected: `Everything is right`

- [ ] **Commit**

```bash
git add world project && git commit -m "feat: give people names, phones and second addresses"
```

### Task 2: The rules, in words and in Python

- [ ] **Write the rules**

```diff
diff --git a/docs/reports.md b/docs/reports.md
index b25a13f..8bd2a66 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -20,6 +20,41 @@ changed at the same time the one with the higher number.
 
 Returns, shipping, tax and other currencies follow with step 5.
 
+## Who is the same person
+
+The store, billing, the CRM and support each know people on their own, and nothing says that two of their records are the same
+person. `person_records` has every record once, `customer_identity` says which person it is, and `dim_person` has each person once.
+
+**In one form.** Only for comparing:
+
+| Field | Rule |
+|---|---|
+| name | `Müller, Anna` is turned into `Anna Müller`. Then without capitals, accents and double spaces. `ß` is `ss`, and `ae`, `oe` and `ue` are `a`, `o` and `u`, so that `Müller`, `Mueller` and `Muller` are the same |
+| email | without capitals and without spaces around it |
+| phone | the last nine digits, which are the same with and without the code of the country |
+| email and phone | nothing, when **more than 10 records** have the same: somebody typed `unknown@example.com` because the form wanted something |
+
+**Two records match** when one of these is true:
+
+1. They have the same email address.
+2. They have the same phone number, and their names are at most 2 letters apart (added, removed or changed). People who live together
+   share a phone.
+3. They have the same name and the same postcode.
+
+**Matches are passed on**: when A is B and B is C, then A is C.
+
+| Column | Rule |
+|---|---|
+| `record_id` | the number in its system, plus 1,000,000,000 for the store, 2 for billing, 3 for the CRM and 4 for support |
+| `person_id` | the lowest `record_id` of the person. It changes when a new record shows that two persons are one |
+| `name`, `email`, `phone`, `postcode` of `dim_person` | from the record with the lowest `record_id` that has one, so the store counts most. The name is as it was typed |
+| `accounts`, `memberships`, `contacts`, `tickets` | how many records each system has |
+
+Customers who were deleted in the store are still there: their orders are too.
+
+**The rules can't be perfect**, and the generator knows who everybody really is. `./testbed run` counts pairs of records: how many of the
+same person were missed, and how many that were found are wrong. It fails for more than 10% missed or 3% wrong.
+
 ## What arrives as a file, or in S3
 
 These staging models have a row for each record of their source, and no other. All times are in UTC, without a zone. The files
```

- [ ] **Write the test**

`world/tests/test_identity.py`:

```python
import unittest
from datetime import datetime, timezone

from world.billing import Billing
from world.company import Contact, State
from world.identity import (
    CRM, STORE, SUPPORT, Record, Score, digits, letters_apart, persons, plain, records, right, score
)
from world.people import NO_EMAIL, NO_PHONE

MAY = datetime(2026, 5, 1, 10, tzinfo=timezone.utc)


class OneForm(unittest.TestCase):
    def test_a_name_is_the_same_however_it_was_typed(self):
        for typed in ("Zoë Größ", "GRÖSS, ZOË", "Zoe  Gross", "Zoe Groess"):
            self.assertEqual(plain(typed), "zo gross")

    def test_a_number_is_the_same_with_and_without_its_country(self):
        for typed in ("+43 171 2345678", "00431712345678", "0171/2345678", "+43 (0)171 234-5678"):
            self.assertEqual(digits(typed), "712345678")
        self.assertIsNone(digits(None))

    def test_what_more_than_ten_records_have_says_nothing(self):
        for count, email, phone in ((10, NO_EMAIL, "000000000"), (11, None, None)):
            contacts = {n: Contact(n, NO_EMAIL, "club", MAY, "Anna Koch", NO_PHONE) for n in range(count)}
            found = records(State({}, {}, {}, contacts), Billing(1), {})
            self.assertEqual({(record.email, record.phone) for record in found}, {(email, phone)})

    def test_counts_letters(self):
        self.assertEqual(letters_apart("anna", "anna"), 0)
        self.assertEqual(letters_apart("anna", "anne"), 1)
        self.assertEqual(letters_apart("koch", "kohc"), 2)
        self.assertEqual(letters_apart("jan", "jana"), 1)


class Persons(unittest.TestCase):
    def test_matches_are_passed_on(self):
        store = Record(STORE + 1, "Anna Koch", "a@example.com", "712345678")
        contact = Record(CRM + 1, "Anna Kohc", "b@example.com", "712345678")
        ticket = Record(SUPPORT + 1, "A.", "b@example.com")
        self.assertEqual(set(persons([ticket, contact, store]).values()), {store.id})

    def test_people_who_share_a_phone_stay_apart(self):
        anna = Record(STORE + 1, "Anna Koch", "a@example.com", "712345678", "01067")
        emil = Record(STORE + 2, "Emil Koch", "e@example.com", "712345678", "01067")
        self.assertEqual(persons([anna, emil]), {anna.id: anna.id, emil.id: emil.id})

    def test_the_same_name_needs_the_same_postcode(self):
        one, two, other = (
            Record(STORE + n, "Anna Koch", None, None, code) for n, code in enumerate(("01067", "01067", "20095"))
        )
        self.assertEqual(persons([one, two, other]), {one.id: one.id, two.id: one.id, other.id: other.id})

    def test_the_best_value_comes_from_the_first_that_has_one(self):
        store = Record(STORE + 1, "Anna Koch", "a@example.com")
        contact = Record(CRM + 1, "KOCH, Anna", "a@example.com", "712345678")
        self.assertEqual(
            right([contact, store])["dim_person"],
            [(store.id, "Anna Koch", "a@example.com", "712345678", None, 1, 0, 1, 0)],
        )


class Scores(unittest.TestCase):
    def test_counts_pairs(self):
        # 1, 2 and 3 are one person, of whom 3 wasn't found, but taken for 4.
        self.assertEqual(score({1: 1, 2: 1, 3: 1, 4: 4}, {1: 1, 2: 1, 3: 3, 4: 3}), Score(true=3, missed=2, wrong=1))
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.identity'`

- [ ] **Follow the rules in Python**

`world/identity.py`:

```python
"""Which records of four systems are the same person: by the rules in docs/reports.md, and in truth."""

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import combinations

from world.billing import Billing
from world.company import State
from world.people import person_of
from world.support import Ticket

MOST_RECORDS = 10  # an address or a number that more records have says nothing
MOST_LETTERS = 2
STORE, BILLING, CRM, SUPPORT = (n * 1_000_000_000 for n in (1, 2, 3, 4))
SYSTEMS = {STORE: "store", BILLING: "billing", CRM: "crm", SUPPORT: "support"}


@dataclass(frozen=True)
class Record:
    id: int
    name: str
    email: str | None
    phone: str | None = None
    postcode: str | None = None

    @property
    def system(self) -> str:
        return SYSTEMS[self.id // STORE * STORE]


def records(state: State, billing: Billing, tickets: dict[int, Ticket]) -> list[Record]:
    """As they were typed, but addresses and numbers in one form."""
    found = [Record(STORE + c.id, c.name, c.email, c.phone, c.postcode) for c in state.customers.values()]
    found += [Record(BILLING + number(m.id), m.name, m.email, None, m.postcode) for m in billing.memberships.values()]
    found += [Record(CRM + c.id, c.name, c.email, c.phone) for c in state.contacts.values()]
    found += [Record(SUPPORT + t.id, t.name, t.email) for t in tickets.values()]
    found = [replace(r, email=r.email.strip().lower(), phone=digits(r.phone)) for r in found]
    emails, phones = Counter(r.email for r in found), Counter(r.phone for r in found)
    return [
        replace(
            r,
            email=r.email if emails[r.email] <= MOST_RECORDS else None,
            phone=r.phone if phones[r.phone] <= MOST_RECORDS else None,
        )
        for r in found
    ]


def number(membership: str) -> int:
    return int(membership.removeprefix("mem_"))


def digits(phone: str | None) -> str | None:
    return "".join(filter(str.isdecimal, phone))[-9:] if phone else None


def plain(name: str) -> str:
    """Only for comparing: `Müller, Anna`, `ANNA MUELLER` and `Anna  Muller` are the same."""
    if "," in name:
        name = " ".join(reversed(name.split(", ")))
    letters = unicodedata.normalize("NFD", " ".join(name.lower().split()).replace("ß", "ss"))
    letters = "".join(letter for letter in letters if not unicodedata.combining(letter))
    return re.sub("([aou])e", r"\1", letters)


def letters_apart(a: str, b: str) -> int:
    """How many letters have to be added, removed or changed."""
    row = list(range(len(b) + 1))
    for i, letter in enumerate(a, start=1):
        before, row[0] = row[0], i
        for j, other in enumerate(b, start=1):
            before, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, before + (letter != other))
    return row[-1]


def persons(found: list[Record]) -> dict[int, int]:
    """The person of each record: the lowest record that it is connected with."""
    lowest = {record.id: record.id for record in found}

    def root(record: int) -> int:
        while lowest[record] != record:
            record = lowest[record]
        return record

    def join(a: Record, b: Record) -> None:
        first, second = sorted((root(a.id), root(b.id)))
        lowest[second] = first

    names = {record.id: plain(record.name) for record in found}
    for group in alike(found, lambda r: r.email):
        for other in group[1:]:
            join(group[0], other)
    for group in alike(found, lambda r: r.phone):
        for a, b in combinations(group, 2):
            if letters_apart(names[a.id], names[b.id]) <= MOST_LETTERS:
                join(a, b)
    for group in alike(found, lambda r: r.postcode and (r.postcode, names[r.id])):
        for other in group[1:]:
            join(group[0], other)
    return {record.id: root(record.id) for record in found}


def alike(found: list[Record], key) -> Iterable[list[Record]]:
    groups = defaultdict(list)
    for record in found:
        if key(record):
            groups[key(record)].append(record)
    return groups.values()


def right(found: list[Record]) -> dict[str, list[tuple]]:
    """The rows of the models."""
    of = persons(found)
    members = defaultdict(list)
    for record in sorted(found, key=lambda r: r.id):
        members[of[record.id]].append(record)
    return {
        "person_records": [(r.id, r.system, r.name, plain(r.name), r.email, r.phone, r.postcode) for r in found],
        "customer_identity": [(r.id, r.system, of[r.id]) for r in found],
        "dim_person": [
            (person, *(first(group, name) for name in ("name", "email", "phone", "postcode")))
            + tuple(sum(r.system == system for r in group) for system in SYSTEMS.values())
            for person, group in members.items()
        ],
    }


def first(group: list[Record], name: str) -> str | None:
    return next((value for r in group if (value := getattr(r, name)) is not None), None)


def truth(seed: int, state: State, billing: Billing, tickets: dict[int, Ticket]) -> dict[int, int]:
    """Who each record really is about, which only the generator knows."""
    customers = {STORE + key: key for key in state.customers}
    customers |= {BILLING + number(key): customer for key, customer in billing.about.items()}
    customers |= {CRM + key: customer for key, customer in state.about.items()}
    customers |= {SUPPORT + key: ticket.customer for key, ticket in tickets.items()}
    return {record: person_of(seed, customer) for record, customer in customers.items()}


@dataclass(frozen=True)
class Score:
    """In pairs of records of the same person."""

    true: int
    missed: int
    wrong: int


def score(true: dict[int, int], found: dict[int, int]) -> Score:
    both = pairs(Counter((true[record], found[record]) for record in true))
    of_true, of_found = pairs(Counter(true.values())), pairs(Counter(found.values()))
    return Score(of_true, of_true - both, of_found - both)


def pairs(sizes: Counter) -> int:
    return sum(n * (n - 1) // 2 for n in sizes.values())
```

- [ ] **See it pass**

Run: `./testbed test`
Expected: `Ran 88 tests`, `OK`

- [ ] **Commit**

```bash
git add docs/reports.md world && git commit -m "feat: say who is the same person, and how well the rules do"
```

### Task 3: The rules in SQL, compared

- [ ] **Write the models**

`project/models/conformed/person_records.sql`:

```sql
-- Everybody that a system knows, as often as it knows them. Names, addresses and numbers are brought into one form, so
-- that they can be compared. record_id has the system in front: 1 is the store, 2 billing, 3 the CRM and 4 support.
WITH typed AS (
  SELECT 1000000000 + customer_id AS record_id, 'store' AS system, name, email, phone, postcode FROM stg_store_customers
  UNION ALL
  SELECT 2000000000 + CAST(substr(membership_id, 5) AS BIGINT), 'billing', name, email, NULL, postcode FROM stg_memberships
  UNION ALL
  SELECT 3000000000 + contact_id, 'crm', name, email, phone, NULL FROM stg_crm_contacts
  UNION ALL
  SELECT 4000000000 + ticket_id, 'support', name, email, NULL, NULL FROM stg_tickets
), cleaned AS (
  SELECT
    record_id,
    system,
    name,
    -- "Müller, Anna" is "Anna Müller", and ü is u, whether it was typed as ü, ue or u.
    replace(replace(replace(replace(translate(
      lower(trim(regexp_replace(regexp_replace(name, '^(.*), (.*)$', '\2 \1'), ' +', ' ', 'g'))),
      'äöüéèëáàóò', 'aoueeeaaoo'
    ), 'ß', 'ss'), 'ae', 'a'), 'oe', 'o'), 'ue', 'u') AS name_key,
    lower(trim(email)) AS email,
    -- With and without the code of the country, the last nine digits are the same.
    nullif(right(regexp_replace(phone, '[^0-9]', '', 'g'), 9), '') AS phone,
    postcode
  FROM typed
)
SELECT
  record_id,
  system,
  name,
  name_key,
  -- What more than ten records have, such as unknown@example.com, says nothing about who it is.
  CASE WHEN count(*) OVER (PARTITION BY email) <= 10 THEN email END AS email,
  CASE WHEN count(*) OVER (PARTITION BY phone) <= 10 THEN phone END AS phone,
  postcode
FROM cleaned
```

`project/models/conformed/customer_identity.sql`:

```sql
-- The same person has one person_id in all systems. Two records match by one of three rules, and matches are passed on:
-- when A is B and B is C, then A is C. person_id is the lowest record_id, so that of the store if it knows them.
WITH RECURSIVE matches AS (
  SELECT a.record_id AS a, b.record_id AS b
  FROM person_records a
  JOIN person_records b ON a.email = b.email AND a.record_id <> b.record_id
  UNION
  -- People who live together share a phone, so the names have to be nearly the same too.
  SELECT a.record_id, b.record_id
  FROM person_records a
  JOIN person_records b ON a.phone = b.phone AND a.record_id <> b.record_id
  WHERE levenshtein(a.name_key, b.name_key) <= 2
  UNION
  SELECT a.record_id, b.record_id
  FROM person_records a
  JOIN person_records b ON a.postcode = b.postcode AND a.name_key = b.name_key AND a.record_id <> b.record_id
), reach AS (
  SELECT record_id, record_id AS other FROM person_records
  UNION
  SELECT r.record_id, m.b FROM reach r JOIN matches m ON m.a = r.other
)
SELECT p.record_id, p.system, min(r.other) AS person_id
FROM reach r
JOIN person_records p ON p.record_id = r.record_id
GROUP BY p.record_id, p.system
```

`project/models/conformed/dim_person.sql`:

```sql
-- One row per person, with the best value of each field: what people typed themselves in the store counts most, then
-- billing, the CRM and support. Within a system the lowest number counts, as it was there first.
SELECT DISTINCT
  i.person_id,
  first_value(r.name) IGNORE NULLS OVER best AS name,
  first_value(r.email) IGNORE NULLS OVER best AS email,
  first_value(r.phone) IGNORE NULLS OVER best AS phone,
  first_value(r.postcode) IGNORE NULLS OVER best AS postcode,
  count(*) FILTER (WHERE r.system = 'store') OVER best AS accounts,
  count(*) FILTER (WHERE r.system = 'billing') OVER best AS memberships,
  count(*) FILTER (WHERE r.system = 'crm') OVER best AS contacts,
  count(*) FILTER (WHERE r.system = 'support') OVER best AS tickets
FROM customer_identity i
JOIN person_records r ON r.record_id = i.record_id
WINDOW best AS (PARTITION BY i.person_id ORDER BY r.record_id ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 92e1fb1..4298a00 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -157,6 +162,17 @@ order_id = ["not_null", { relationships = { table = "stg_store_orders", column =
 [tests.stg_crm_contacts]
 contact_id = ["not_null", "unique"]
 
+[tests.person_records]
+record_id = ["not_null", "unique", { relationships = { table = "customer_identity", column = "record_id" } }]
+
+[tests.customer_identity]
+record_id = ["not_null", "unique"]
+person_id = ["not_null", { relationships = { table = "dim_person", column = "person_id" } }]
+
+[tests.dim_person]
+person_id = ["not_null", "unique"]
+name = ["not_null"]
+
 [tests.dim_customer]
 customer_id = ["not_null", "unique"]
 
```

- [ ] **Compare them, and score the rules**

```diff
diff --git a/check/play.py b/check/play.py
index 0ea6ef5..f483e8c 100644
--- a/check/play.py
+++ b/check/play.py
@@ -13,7 +13,7 @@ from pathlib import Path
 import duckdb
 import psycopg
 
-from world import company, store, support
+from world import company, identity, store, support
 from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.billing import Billing, BillingApi
@@ -29,6 +29,8 @@ SERVER = "postgres://postgres@postgres:5432"
 S3_HOST = "s3:9000"
 SEED, LAST_DAY = 1, 1
 SHOWN = 5
+# Of all pairs of records of the same person, and of all pairs that the model found.
+MOST_MISSED, MOST_WRONG = 0.10, 0.03
 CREATE_VIEWS = ["python", "create_views.py"]
 FETCH = ["python", "fetch_messages.py", "../.work/prepared/messages"]
 PREPARE = ["python", "prepare.py", "../.work/incoming", "../.work/prepared"]
@@ -99,6 +101,15 @@ def is_right(where: str, right: Rows, found: Rows) -> bool:
     return not wrong
 
 
+def finds_the_persons(true: dict[int, int]) -> bool:
+    """How well the rules do, also when the model follows them. The generator knows who everybody is."""
+    score = identity.score(true, {record: person for record, _, person in from_parquet("customer_identity")})
+    good = score.missed <= MOST_MISSED * score.true and score.wrong <= MOST_WRONG * (score.true - score.missed + score.wrong)
+    pairs = f"{score.true:,} pairs of the same person, {score.missed:,} missed, {score.wrong:,} wrong"
+    print(f"  {'✓' if good else '✗'} customer_identity: {pairs}")
+    return good
+
+
 def has_skipped(expected: set[str]) -> bool:
     """Whether the last run left out exactly the models whose files are the same as before."""
     models = json.loads((WORK / "results.json").read_text(encoding="utf-8"))["models"]
@@ -160,8 +171,10 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             good &= has_skipped(set() if day == 0 else READS_FILES - new - {"stg_ticket_messages"})
             execute(environment, day, "pqflow", "test")
             right = files.right | databases.right() | billing.billing.right() | support.right(desk.tickets)
-            for model, rows in right.items():
+            records = identity.records(now, billing.billing, desk.tickets)
+            for model, rows in (right | identity.right(records)).items():
                 good &= is_right(model, rows, from_parquet(model))
+            good &= finds_the_persons(identity.truth(SEED, now, billing.billing, desk.tickets))
             good &= is_right("rep_revenue_per_day", report, from_parquet("rep_revenue_per_day"))
             good &= is_right("published", report, from_postgres())
             # A scheduler that runs twice must not count anything twice, or build again what hasn't changed.
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 88 tests`, `OK`

Run: `./testbed run`
Expected, with exit code 0 (the times differ, and by a few also the number of requests to support):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 14560 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.6s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  4.8s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  3.5s
    the CRM sent 4025 of 4025 contacts, billing was asked 23 times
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
  ✓ stg_memberships: 728 rows, 0 different
  ✓ stg_plan_changes: 180 rows, 0 different
  ✓ stg_membership_invoices: 1,058 rows, 0 different
  ✓ stg_refunds: 174 rows, 0 different
  ✓ stg_tickets: 1,092 rows, 0 different
  ✓ stg_ticket_messages: 4,362 rows, 0 different
  ✓ person_records: 10,845 rows, 0 different
  ✓ customer_identity: 10,845 rows, 0 different
  ✓ dim_person: 5,229 rows, 0 different
  ✓ customer_identity: 8,952 pairs of the same person, 775 missed, 136 wrong
  ✓ rep_revenue_per_day: 2,689 rows, 0 different
  ✓ published: 2,689 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  1.1s
  ✓ skipped: stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,689 rows, 0 different
Day 1: 15 customers, 65 orders, 84 order_lines, 6 products, 73 movements, 5 receipts, 1 items out of stock, 40 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
    support was asked 9 times for 1094 tickets
  ✓ pqflow run --test --results ../.work/results.json  3.8s
    the CRM sent 31 of 4035 contacts, billing was asked 11 times
  ✓ skipped: stg_budget
  ✓ pqflow test  1.5s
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
  ✓ stg_memberships: 736 rows, 0 different
  ✓ stg_plan_changes: 182 rows, 0 different
  ✓ stg_membership_invoices: 1,076 rows, 0 different
  ✓ stg_refunds: 175 rows, 0 different
  ✓ stg_tickets: 1,094 rows, 0 different
  ✓ stg_ticket_messages: 4,369 rows, 0 different
  ✓ person_records: 10,875 rows, 0 different
  ✓ customer_identity: 10,875 rows, 0 different
  ✓ dim_person: 5,237 rows, 0 different
  ✓ customer_identity: 8,999 pairs of the same person, 775 missed, 138 wrong
  ✓ rep_revenue_per_day: 2,691 rows, 0 different
  ✓ published: 2,691 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  1.1s
  ✓ skipped: stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,691 rows, 0 different
Everything is right, after 38s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 5,262 rows in `dim_person` at the end, and `9,118 pairs of the same person, 678 missed, 79 wrong`

- [ ] **Commit**

```bash
git add project check/play.py && git commit -m "feat: match people across four systems"
```

### Task 4: Does it notice a mistake? And the documentation

Make each change, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **A shared phone is enough.** In `customer_identity.sql`, remove the line with `levenshtein`. Expected: on day 0 `customer_identity: 10,845 rows, 486 different`, and 725 wrong pairs
- [ ] **`unknown@example.com` counts.** In `person_records.sql`, replace the `CASE` for `email` by `email`. Expected: on day 0 `customer_identity: 10,845 rows, 154 different`, and 3,215 wrong pairs

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index 64de87d..5a5203c 100644
--- a/README.md
+++ b/README.md
@@ -4,7 +4,7 @@ A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://gith
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
 its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
-30 models and one report.
+33 models and one report.
 
 You need Docker and nothing else:
 
@@ -35,6 +35,7 @@ minutes and needs the internet: there are no images of it any more. It also star
 | | |
 |---|---|
 | `world/company.py` | what each system holds at the end of each day, made from a seed |
+| `world/people.py` | who the people really are, and the many ways in which their names and numbers are typed |
 | `world/store.py`, `world/crm.py` | bring it into the systems: a Postgres database, and a web API with OAuth |
 | `world/tills.py`, `world/carrier.py`, `world/office.py`, `world/bank.py` | write the files of the shops, of the carrier and of the office, and serve the exchange rates |
 | `world/clicks.py`, `world/s3.py` | write the click stream, with late and repeated events, and put it into S3 |
@@ -43,6 +44,7 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/billing.py`, `world/support.py` | two more web APIs on `world/web.py`: memberships like Stripe's, and tickets whose messages come one ticket at a time |
 | `world/files.py` | lets them arrive day by day, and knows the right rows of their staging models |
 | `world/answers.py` | the right answers for the report, by the rules in [docs/reports.md](docs/reports.md) |
+| `world/identity.py` | which records are the same person, by those rules and in truth |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
 | `check/play.py` | plays the days and compares |
 
diff --git a/docs/design.md b/docs/design.md
index 3011f4a..8854979 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -94,7 +94,7 @@ About 70 models in four folders, with 5 to 8 steps between a source and a report
 | Folder | About | Examples |
 |---|---|---|
 | `staging/` | 28 | one per table or file: names, types, UTC, no duplicates |
-| `conformed/` | 14 | `customer_identity` (the same person in five systems), `dim_customer` and `dim_product` with history, `dim_account` (tree), `dim_date` (4-4-5 calendar), `fx_daily` |
+| `conformed/` | 14 | `customer_identity` (the same person in four systems), `dim_customer` and `dim_product` with history, `dim_account` (tree), `dim_date` (4-4-5 calendar), `fx_daily` |
 | `facts/` | 14 | order lines, payments, stock movements, daily stock, the life of an order, sessions, ledger, membership changes |
 | `reports/` | 14 | see below |
 
@@ -155,7 +155,7 @@ nobody knows until it is built.
 | B02 | Normalise phone numbers and email addresses | native | tried |
 | B03 | Compare names without accents (`Müller`, `Muller`) | workaround: `translate` with a list of accents; no `unaccent` or `normalize` | tried |
 | B04 | Similar names | workaround: `levenshtein` is there; `soundex` and Jaro-Winkler aren't | tried |
-| B05 | Groups of matches (A = B, B = C) | native: `WITH RECURSIVE`; its cost on many rows is unknown | tried |
+| B05 | Groups of matches (A = B, B = C) | native: `WITH RECURSIVE`; a million records in groups of two take 1.4 seconds and 1.2 GB | tried |
 | B06 | The best value of each field, by trust in the system | native | tried |
 | B07 | Small lookup tables kept with the project | workaround: a CSV source | tried |
 | B08 | Local times to UTC, also in the hour that happens twice | native: `AT TIME ZONE`; of the hour that comes twice it takes the later one, as Postgres does | tried |
@@ -314,7 +314,7 @@ Each is one pull request, and useful even if the next never comes. Gaps come ear
 | 1 | **The repository** with `./testbed gaps`, the pinned image, and **the small projects** for all gaps that need only files, `requirements.toml`, the comparison, a first `gaps.md` | every "tried" row above is measured with an image of `main` |
 | 2 | **One thin line through everything**: store and CRM, 6 models, one report, published to Postgres; right answers; days 0 and 1; `./testbed run` | the report equals the right answer on both days |
 | 3 | **All systems** with their planted problems, and `staging/`, in four parts: files, the click stream in S3, the three databases, the two other APIs | every source is read, or its gap is measured |
-| 4 | **`conformed/`**: identity, history, trees, rates | matches are compared with the true persons: how many were missed, how many wrong |
+| 4 | **`conformed/`**, in two parts: identity; then history, trees, the calendar and rates | matches are compared with the true persons: how many were missed, how many wrong |
 | 5 | **Money**: orders, stock, ledger, first in first out, earned revenue | the three systems agree to the cent |
 | 6 | **Growth**: sessions, campaigns, membership, segments, and all destinations | all reports are right on day 0 |
 | 7 | **Days 1 to 10**, failures included, and the comparison with a build from scratch | every requirement has a measured result |
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 88 tests`, `OK`; `39 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop**

```bash
git add README.md docs/design.md && git commit -m "docs: describe how people are matched"
```
