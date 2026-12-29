# Step 6, part 2: customers, service, budget and slow stock

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Four reports that need everything built so far: one row per person with a segment for marketing, the share of questions that support answers within 8 working hours, the budget against what happened, and how long the stock of each item lasts. `./testbed run` compares five new models row by row, and two new requirements, E18 and E19, get a measured result.

**Architecture:** One new fact, `fct_answers`, and four reports on the facts and dimensions that are there. No new source. The right answers work in another way where there is one: `world/service.py` goes through each wait hour by hour, where the SQL adds up overlaps with days of the calendar, and `world/planning.py` goes through the sheet month by month, where the SQL uses windows. The generator's budget gets plausible amounts.

**Tech stack:** as before. No new server, package or download.

**Design:** [design.md](../design.md). Step 6 has three parts:

1. **Marketing and memberships**: done.
2. **Customers and service**: this plan.
3. **Destinations**: ClickHouse, files in S3 and the CRM, which gets the segments of this part. G01 to G05.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 172 tests pass, and `./testbed run` takes 65 to
75 seconds. All models are right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| Model | A row is | Rows on day 0 | On day 1 |
|---|---|---|---|
| `fct_answers` | a question to support, with how long it waited | 2,183 | 2,187 |
| `rep_service_level` | a month and a country | 90 | 92 |
| `rep_customers` | a person | 5,229 | 5,238 |
| `rep_budget` | an account in a month of 2026 | 69 | 69 |
| `rep_slow_stock` | an item | 400 | 400 |

After day 1:

| Segment | Persons | Orders | Revenue |
|---|---|---|---|
| best | 1,038 | 5,426 | 4,947,797.30 € |
| loyal | 982 | 3,718 | 3,391,420.76 € |
| asleep | 1,443 | 2,740 | 2,439,251.32 € |
| at risk | 395 | 1,791 | 1,625,908.73 € |
| occasional | 624 | 1,168 | 1,050,068.14 € |
| new | 110 | 110 | 101,192.24 € |
| no order | 646 | 0 | 0.00 € |

| Questions from | All | In time | Late | Still waiting |
|---|---|---|---|---|
| Germany | 911 | 706 | 203 | 2 |
| Austria | 340 | 267 | 72 | 1 |
| Switzerland | 330 | 254 | 76 | 0 |
| the Netherlands | 304 | 235 | 67 | 2 |
| unknown | 302 | 234 | 68 | 0 |

| June 2026 | Budget | Actual | Percent |
|---|---|---|---|
| 4000 Web store | 867,846.27 € | 876,570.65 € | 101.0 |
| 4100 Shops | 3,776,880.90 € | 3,769,705.81 € | 99.8 |
| 4200 Memberships | 7,940.58 € | 9,144.68 € | 115.2 |
| 6000 Freight | 4,062.27 € | 4,173.28 € | 102.7 |
| 6100 Rent | 26,706.15 € | 25,500.00 € | 95.5 |
| 6200 Marketing | 3,089.00 € | 3,134.98 € | 101.5 |

Of the 400 items, 18 last more than 120 days (34,763.13 € of stock), 29 less than 14 days, and 2 are out of stock.

## What the prototype found

- **No new gap.** All five models planned and ran the first time, and agreed with the Python the first time they were compared. Working hours need no function of their own: a join with the calendar and `greatest` and `least` are enough.
- **The budget made no sense.** The generator picked any amount from 10 thousand to 90 million for every account: a rent of 60 million euros in January against 25,500 paid. Nobody noticed in step 3, as only the reading of the sheet was compared. It is now within a fifth of what happens.
- **A visit before its customer.** On six days some visits belong to customers whom the store gets only days later, as part 1 lets people look around before they order. The SQL left them out without a word, and the Python failed. The rules now say it: such a visit is with nobody until the store has the customer. Two days don't show this.
- **Support doesn't know the country.** It comes through the identity of the person. 302 of 2,187 questions are from people whom the rules don't find in the store, and 114 persons have accounts in two or more countries.
- **Two of six accounts aren't in the ledger.** Sales of the shops are only in the till files, and advertising only at the ad platform. A budget report on the ledger alone would show them as zero.

## To review

| Decision | Choice | Why |
|---|---|---|
| Working hours | Monday to Friday, 9 to 17 in Berlin, for everybody | Support is one team. The design says "working hours per country", and here only the holidays depend on it |
| Holidays | those of the country of the customer | A question from Vienna doesn't wait on an Austrian holiday, though Berlin works. The Netherlands and unknown countries count as Germany: `holidays.csv` has no others |
| The target | 8 working hours, for each question and not only the first of a ticket | A second question is waited for just the same |
| Who still waits | is late once the 8 hours are over, else left out of the percentage | Otherwise the last days would always look bad, or an old question without an answer would never count |
| Segments | seven, by rules on recency and frequency. The value gets a score but doesn't decide | The usual ones, cut down. They are in one `CASE`, and part 3 sends them to the CRM |
| Equal values | the lower `person_id` comes first | Five equal parts need some order. So two persons with the same number of orders can have different scores |
| The budget | one row per account and month of the sheet | Accounts without a budget aren't there. A test fails when the ledger has something on an account of the budget that the report lacks |
| Zürich | its till amounts count as euros | The files name no currency, and neither does `stg_till_sales`. In truth they would be francs |
| Slow and soon | more than 120 and less than 14 days, by the sales of 90 days | With 180 days only one item would be slow |

## Files

| File | Does |
|---|---|
| `gaps/E18.toml`, `gaps/E19.toml` | the small cases |
| `world/office.py` | a plausible budget |
| `world/service.py` | the right working hours and service level |
| `world/customers.py` | the right row and segment of each person |
| `world/planning.py` | the right budget against actuals |
| `world/shelves.py` | the right slow stock |
| `project/models/` | 1 fact and 4 reports |
| `project/data_tests/` | 2 tests in SQL |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: Two small cases

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-6-customers.md && git commit -m "docs: add the plan for customers, service, budget and slow stock"
```

- [ ] **Write the cases**

`gaps/E18.toml`:

```toml
# Support works Monday to Friday from 9 to 17. From Friday 16:30 to Monday 9:15 are 45 minutes. From Thursday 10:00 over Christmas
# to Monday 10:00 are 7 hours and one. On a weekend nothing counts.

[obvious]
config = '''
output_dir = "out"

[sources]
questions = "data/questions.csv"
holidays = "data/holidays.csv"
'''
model = '''
WITH days AS (
  SELECT
    id, asked, answered,
    unnest(generate_series(date_trunc('day', asked), date_trunc('day', answered), INTERVAL '1 day')) AS day
  FROM questions
), open AS (
  SELECT
    d.id,
    greatest(d.asked, d.day + INTERVAL '9 hours') AS from_then,
    least(d.answered, d.day + INTERVAL '17 hours') AS to_then,
    date_part('isodow', d.day) <= 5 AND h.day IS NULL AS is_workday
  FROM days d
  LEFT JOIN holidays h ON h.day = CAST(d.day AS DATE)
)
SELECT
  id,
  CAST(sum(CASE WHEN is_workday AND to_then > from_then THEN date_part('epoch', to_then) - date_part('epoch', from_then) ELSE 0 END)
    AS BIGINT) / 60 AS minutes
FROM open
GROUP BY id
'''
right = [["weekend", "45"], ["christmas", "480"], ["sunday", "0"]]

[[obvious.day]]
[obvious.day.files]
"data/questions.csv" = '''
id,asked,answered
weekend,2026-05-29T16:30:00,2026-06-01T09:15:00
christmas,2026-12-24T10:00:00,2026-12-28T10:00:00
sunday,2026-05-30T12:00:00,2026-05-31T12:00:00
'''
"data/holidays.csv" = '''
day,name
2026-12-25,Christmas Day
2026-12-26,Boxing Day
'''
```

`gaps/E19.toml`:

```toml
# Of 100 euros the tent brings 70 and the stove 15: with it 80% are reached, so both are A. The lamp ends at 95%: B. The rope is C.

[obvious]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
'''
model = '''
WITH ranked AS (
  SELECT
    item, euros,
    sum(euros) OVER (ORDER BY euros DESC, item ROWS UNBOUNDED PRECEDING) - euros AS before,
    sum(euros) OVER () AS total
  FROM sales
)
SELECT item, CASE WHEN before * 100 < total * 80 THEN 'A' WHEN before * 100 < total * 95 THEN 'B' ELSE 'C' END AS class
FROM ranked
'''
right = [["tent", "A"], ["stove", "A"], ["lamp", "B"], ["rope", "C"]]

[[obvious.day]]
[obvious.day.files]
"data/sales.csv" = '''
item,euros
rope,5
tent,70
lamp,10
stove,15
'''
```

```diff
diff --git a/docs/design.md b/docs/design.md
index 7b20a42..aa6cec9 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -216,6 +216,8 @@ nobody knows until it is built.
 | E15 | An amount split over rows, with no cent lost | native: round the sum so far, not each share | tried |
 | E16 | Tax on an amount, exact to the cent | **wrong**: `1.19` is a `DOUBLE`, so 2.50 with 19% tax is 2.97 instead of 2.98 | tried |
 | E17 | Amounts of two models below each other, each in a column of its own | workaround: a `UNION ALL` fails when a 0 takes the name of a column beside it; name the columns of the second part too | tried |
+| E18 | Working hours between two times | native: a row per day, and add up its overlaps with the opening hours | tried |
+| E19 | Items by their share of the revenue (ABC) | native: the sum so far as a window | tried |
 
 ### F. Quality
 
diff --git a/requirements.toml b/requirements.toml
index 975e193..d5fb218 100644
--- a/requirements.toml
+++ b/requirements.toml
@@ -296,6 +296,14 @@ title = "Amounts of two models below each other, each in a column of its own"
 expect = "workaround"
 issue = "nandanthakur/pqflow#335"
 
+[E18]
+title = "Working hours between two times"
+expect = "native"
+
+[E19]
+title = "Items by their share of the revenue (ABC)"
+expect = "native"
+
 [F01]
 title = "Checks of columns, relations and types"
 expect = "native"
```

- [ ] **Measure**

Run: `./testbed gaps`
Expected: `61 measured, 0 different from requirements.toml`. It writes `gaps.md` again:

```diff
diff --git a/gaps.md b/gaps.md
index 0c7c076..72181a5 100644
--- a/gaps.md
+++ b/gaps.md
@@ -2,7 +2,7 @@
 
 Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.
 
-59 of 92 requirements are measured: 8 wrong, 10 gap, 15 workaround, 26 native.
+61 of 94 requirements are measured: 8 wrong, 10 gap, 15 workaround, 28 native.
 
 ## Wrong, without an error
 
@@ -81,6 +81,8 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | E12 | Runs of days without stock | the right rows | - | - |
 | E13 | Matching with tolerances | the right rows | - | - |
 | E15 | An amount split over rows, with no cent lost | the right rows | - | - |
+| E18 | Working hours between two times | the right rows | - | - |
+| E19 | Items by their share of the revenue (ABC) | the right rows | - | - |
 | F02 | Systems have to agree, within a tolerance | an error, as it should be | - | - |
 
 ## Not measured yet
```

- [ ] **Commit**

```bash
git add gaps gaps.md requirements.toml docs/design.md && git commit -m "feat: measure working hours and items by their share of the revenue"
```

### Task 2: The rules, and a plausible budget

- [ ] **Write the rules**, also those for the next tasks

```diff
diff --git a/docs/reports.md b/docs/reports.md
index 1dd9f68..4e37da4 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -181,6 +181,62 @@ A change of plan counts when it was **made**, also when it is dated back, so a m
 
 **`rep_membership_bridge`**: one row per month with their sums, and how many members were there, came, left and are there.
 
+## Customers
+
+**`rep_customers`**: one row per person of `dim_person`, with what all systems know about them.
+
+| Column | Rule |
+|---|---|
+| `orders`, `revenue`, `first_order`, `last_order` | An order counts when it was paid and not paid back. The date is that in Berlin. An order of a guest is with nobody |
+| `visits`, `last_visit` | the visits of their accounts. The clicks can know a customer before the store has them: until then their visits are with nobody |
+| `pays_per_month` | what their memberships are worth now: `closing` of this month in the bridge |
+| `tickets`, `open_tickets` | all, and those in which the customer waits |
+| `recency`, `frequency`, `value` | 1 to 5, from `last_order`, `orders` and `revenue`. Who has an order is put in order and cut into five parts of the same size, 5 for the best. If that doesn't come out even, the lower parts have one more. With the same value the lower `person_id` comes first. NULL without an order |
+
+The `segment` is the first of these that is true:
+
+| Segment | When |
+|---|---|
+| `no order` | no order counts |
+| `best` | `recency` and `frequency` are 4 or 5 |
+| `new` | one order, less than 90 days ago |
+| `at risk` | `recency` is 1 or 2, `frequency` 4 or 5: they bought often and have stopped |
+| `asleep` | `recency` is 1 or 2 |
+| `loyal` | `frequency` is 3 or more |
+| `occasional` | everybody else |
+
+This is another one than the `segment` of the CRM, which people set by hand.
+
+## Service level
+
+Support works Monday to Friday from 9:00 to 17:00 in Berlin, and not on holidays **in the country of the customer**. It has to answer within
+8 working hours.
+
+**`fct_answers`**: one row per message of a customer.
+
+| Column | Rule |
+|---|---|
+| `country` | Support doesn't know it. It is that of the person in the store, as it is now, and of the oldest account if they have several. NULL when they aren't in the store |
+| `answered_at` | the next message of support in the ticket. NULL if there is none |
+| `minutes` | whole working minutes until then. Without an answer until the end of the last day with a payment. Holidays are those of Germany, but in Austria and Switzerland their own. There is no list for the Netherlands |
+| `result` | `late` when `minutes` is above 480, also without an answer. Else `waiting` without an answer, and `in time` with one |
+
+**`rep_service_level`**: one row per month and country in which a customer asked. `percent_in_time` is without those who are `waiting`. `median_minutes`
+and `slowest_tenth_minutes` (the 90th percentile) are of the questions with an answer. All three have one decimal place, and are NULL when there is nothing to count.
+
+## Budget
+
+**`rep_budget`**: one row per account and month of the budget of 2026.
+
+| Column | Rule |
+|---|---|
+| `actual` | Accounts 4000, 4200, 6000 and 6100 from the ledger, by `counts_on`. The shops (4100) from the tills, by the date in Berlin, and advertising (6200) from the ad platform: neither is in the ledger. Revenue is above zero. 0 when nothing happened, NULL when the month hasn't begun |
+| `difference`, `percent` | `actual` less the budget, and `actual` in percent of it |
+| `budget_so_far`, `actual_so_far` | from January to this month |
+| `is_over` | whether the month has ended. Until then `actual` is only a part of it |
+
+The tills don't say a currency. The amounts of Zürich count as euros, as they do in `stg_till_sales`.
+
 ## Goods
 
 **What a piece costs.** What the order to the supplier says, in euros at the rate of the day on which the box came, rounded to four decimals. A higher
@@ -203,6 +259,16 @@ When an order has the same item in two lines, the first movement belongs to the
 
 **`rep_stock_outs`**: one row for days in a row on whose end nothing of an item was there. `is_still_out` when the last of them is the last day.
 
+**`rep_slow_stock`**: one row per item, on the last day with a movement of any item.
+
+| Column | Rule |
+|---|---|
+| `last_sold` | when it was last sent to a customer, NULL if never |
+| `sold`, `revenue` | what was sent in the last 90 days, the last one included. What came back isn't taken off |
+| `class` | The items by `revenue`, the best first, and with the same revenue by `ean`. `A` until 80% of all revenue is reached, `B` until 95%, then `C`. The item that reaches the limit still belongs to the better class |
+| `lasts_days` | `quantity` × 90 / `sold`, rounded down. NULL when nothing was sold |
+| `result` | the first that fits: `nothing there`, `does not sell`, `slow` when it lasts more than 120 days, `order soon` when less than 14, `fine` |
+
 **`rep_gross_margin`**: one row per month and category, as the product has it **today**. `margin` is `revenue` less `cost` and `freight`.
 
 | What | Counts on the day |
```

- [ ] **Write the test**

```diff
diff --git a/world/tests/test_office.py b/world/tests/test_office.py
index 71ee1bc..97afe38 100644
--- a/world/tests/test_office.py
+++ b/world/tests/test_office.py
@@ -5,7 +5,7 @@ from pathlib import Path
 
 from openpyxl import load_workbook
 
-from world.office import budget, rates, rates_as_csv, write_budget
+from world.office import PLANNED, budget, rates, rates_as_csv, write_budget
 
 
 class Office(unittest.TestCase):
@@ -21,6 +21,10 @@ class Office(unittest.TestCase):
         cells = [cell for name, row in table.items() if name != "Konto" for cell in row]
         self.assertEqual(sum(cell is not None for cell in cells), len(rows))
 
+    def test_the_budget_is_near_what_will_happen(self):
+        for row in budget(1):
+            self.assertAlmostEqual(float(row.euros) / PLANNED[row.account], 1, delta=0.2)
+
     def test_there_are_no_rates_at_weekends(self):
         found = rates(1, [date(2026, 7, 3), date(2026, 7, 4), date(2026, 7, 5)])
         self.assertEqual({rate.day for rate in found}, {date(2026, 7, 3)})
```

- [ ] **See it fail**

Run: `./testbed test`
Expected: `ImportError: cannot import name 'PLANNED' from 'world.office'`

- [ ] **Plan what will about happen**

```diff
diff --git a/world/office.py b/world/office.py
index 60df5ff..f83bb6f 100644
--- a/world/office.py
+++ b/world/office.py
@@ -10,7 +10,15 @@ from pathlib import Path
 from openpyxl import Workbook
 
 MONTHS = ["Jan", "Feb", "Mrz", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
-ACCOUNTS = ["4000 Web store", "4100 Shops", "4200 Memberships", "6000 Freight", "6100 Rent", "6200 Marketing"]
+# About what each account has in a month, in euros.
+PLANNED = {
+    "4000 Web store": 880_000,
+    "4100 Shops": 3_500_000,
+    "4200 Memberships": 9_000,
+    "6000 Freight": 4_000,
+    "6100 Rent": 25_500,
+    "6200 Marketing": 3_100,
+}
 
 
 @dataclass(frozen=True)
@@ -58,16 +66,21 @@ def write_shops(path: Path) -> None:
 
 
 def budget(seed: int) -> list[Budget]:
-    """Whole euros and cents. Memberships start in April, so the cells before are empty."""
+    """Up to a fifth more or less than what will happen. Some type whole euros and some cents. Memberships start in April, so the
+    cells before are empty."""
     rng = random.Random(f"{seed} budget")
     return [
-        Budget(account, date(2026, month, 1), Decimal(rng.randrange(1_000_000, 90_000_000)) / rng.choice([100, 1]))
-        for account in ACCOUNTS
+        Budget(account, date(2026, month, 1), typed(rng, rng.randrange(PLANNED[account] * 80, PLANNED[account] * 120)))
+        for account in PLANNED
         for month in range(1, 13)
         if month >= 4 or "Memberships" not in account
     ]
 
 
+def typed(rng: random.Random, cents: int) -> Decimal:
+    return Decimal(cents // 100) if rng.random() < 0.5 else Decimal(cents) / 100
+
+
 def write_budget(path: Path, rows: list[Budget]) -> None:
     """A column per month, on the second sheet."""
     book = Workbook()
@@ -76,7 +89,7 @@ def write_budget(path: Path, rows: list[Budget]) -> None:
     sheet = book.create_sheet("Budget 2026")
     sheet.append(["Konto", *MONTHS])
     cells = {(row.account, row.month.month): row.euros for row in rows}
-    for account in ACCOUNTS:
+    for account in PLANNED:
         sheet.append([account, *(cells.get((account, month)) for month in range(1, 13))])
     book.save(path)
 
```

- [ ] **See everything pass**

Run: `./testbed test && ./testbed run`
Expected: `Ran 151 tests`, `OK`, and `Everything is right`

- [ ] **Commit**

```bash
git add docs/reports.md world && git commit -m "fix: make a budget that is near what happens"
```

### Task 3: The right answers

- [ ] **Write the tests**

`world/tests/test_service.py`:

```python
import unittest
from datetime import date, datetime, timezone

from world.company import Customer, State
from world.identity import STORE, SUPPORT
from world.service import percentile, right, working_seconds
from world.support import Message, Ticket

FRIDAY, MONDAY = date(2026, 6, 12), date(2026, 6, 15)
AT = datetime(2026, 6, 1, tzinfo=timezone.utc)
FIELDS = Customer.__dataclass_fields__


def customer(number: int, country: str) -> Customer:
    known = {"id": number, "country": country, "updated_at": AT, "created_at": AT, "deleted_at": None}
    return Customer(**{name: known.get(name) for name in FIELDS})


def ticket(*sent: datetime) -> Ticket:
    """A customer and support write in turn."""
    messages = tuple(Message(n, 1, ("customer", "agent")[n % 2], "", at) for n, at in enumerate(sent))
    return Ticket(1, "a@example.com", "Anna", "", "open", sent[0], sent[-1], messages, 1)


def found(*sent: datetime, today: date = MONDAY, homes: tuple[str, ...] = ("DE",)) -> dict[str, list[tuple]]:
    customers = {n: customer(n, country) for n, country in enumerate(homes, 1)}
    persons = {STORE + n: 1 for n in customers} | {SUPPORT + 1: 1}
    return right(today, State(customers, {}, {}, {}), {1: ticket(*sent)}, persons)


def waited(*sent: datetime, **more) -> list[tuple]:
    """Of each question its minutes and its result."""
    return [row[-2:] for row in found(*sent, **more)["fct_answers"]]


class Answers(unittest.TestCase):
    """All times are in UTC, two hours behind Berlin."""

    def test_nights_and_weekends_do_not_count(self):
        # From Friday 16:30 to Monday 9:15.
        self.assertEqual(waited(datetime(2026, 6, 12, 14, 30), datetime(2026, 6, 15, 7, 15)), [(45, "in time")])

    def test_eight_hours_are_in_time_and_a_minute_more_is_late(self):
        self.assertEqual(waited(datetime(2026, 6, 11, 12), datetime(2026, 6, 12, 12)), [(480, "in time")])
        self.assertEqual(waited(datetime(2026, 6, 11, 12), datetime(2026, 6, 12, 12, 1)), [(481, "late")])

    def test_each_question_waits_for_the_next_answer(self):
        times = [datetime(2026, 6, 12, hour) for hour in (8, 9, 10, 12)]
        self.assertEqual(waited(*times), [(60, "in time"), (120, "in time")])

    def test_without_an_answer_it_waits_until_the_end_of_the_day(self):
        self.assertEqual(waited(datetime(2026, 6, 12, 14), today=FRIDAY), [(60, "waiting")])
        self.assertEqual(waited(datetime(2026, 6, 11, 14), today=MONDAY), [(60 + 480 + 480, "late")])

    def test_holidays_are_those_of_the_customer(self):
        # 6 January 2026 is a Tuesday, and a holiday in Austria only.
        start, end = datetime(2026, 1, 6), datetime(2026, 1, 7)
        found = {home: working_seconds(start, end, home) for home in ("DE", "AT", "CH", "NL", None)}
        self.assertEqual(found, {"DE": 28800, "AT": 0, "CH": 28800, "NL": 28800, None: 28800})

    def test_the_oldest_account_says_where_a_person_lives(self):
        sent = datetime(2026, 6, 12, 8), datetime(2026, 6, 12, 9)
        self.assertEqual(found(*sent, homes=("CH", "DE"))["fct_answers"][0][2], "CH")
        self.assertEqual(found(*sent, homes=())["rep_service_level"][0][1], "unknown")


class ServiceLevel(unittest.TestCase):
    def test_who_still_waits_is_not_in_the_percentage(self):
        times = datetime(2026, 6, 12, 8), datetime(2026, 6, 12, 9), datetime(2026, 6, 12, 10)
        row = found(*times, today=FRIDAY)["rep_service_level"][0]
        self.assertEqual([str(value) for value in row[2:]], ["2", "1", "0", "1", "100.0", "60.0", "60.0"])

    def test_nobody_has_an_answer_yet(self):
        row = found(datetime(2026, 6, 12, 14), today=FRIDAY)["rep_service_level"][0]
        self.assertEqual(row[2:], (1, 0, 0, 1, None, None, None))

    def test_a_percentile_can_lie_between_two_values(self):
        self.assertEqual(str(percentile([0, 10, 20, 35], 0.5)), "15.0")
```

`world/tests/test_customers.py`:

```python
import unittest
from datetime import date, datetime
from decimal import Decimal

from world.customers import right, scored, segment
from world.identity import BILLING, STORE, SUPPORT

TODAY = date(2026, 6, 30)


def order(number: int, customer: int | None, paid: int, refunded: int = 0) -> tuple:
    return (number, customer, "paid", datetime(2026, 6, number, 22, 30), None, Decimal(paid), Decimal(refunded))


class Scores(unittest.TestCase):
    def test_five_parts_and_the_lower_ones_have_more(self):
        found = scored({person: person * 10 for person in range(1, 8)})
        self.assertEqual(list(found.values()), [1, 1, 2, 2, 3, 4, 5])

    def test_the_same_value_goes_by_the_number_of_the_person(self):
        self.assertEqual(scored({3: 1, 1: 1, 2: 1}), {1: 1, 2: 2, 3: 3})


class Segments(unittest.TestCase):
    def test_the_first_that_fits(self):
        recent, long_ago = [date(2026, 6, 1)], [date(2025, 6, 1)]
        cases = [
            ("no order", [], None, None),
            ("best", recent, 4, 4),
            ("new", recent, 5, 1),
            ("at risk", long_ago * 3, 2, 4),
            ("asleep", long_ago, 1, 3),
            ("loyal", recent * 2, 3, 3),
            ("occasional", recent * 2, 5, 2),
        ]
        for name, days, recency, frequency in cases:
            self.assertEqual(segment(TODAY, days, recency, frequency), name)

    def test_new_is_for_less_than_90_days(self):
        found = [segment(TODAY, [date(2026, 4, day)], 5, 1) for day in (1, 2)]
        self.assertEqual(found, ["occasional", "new"])


class APerson(unittest.TestCase):
    def test_a_visit_of_a_customer_whom_the_store_does_not_have_yet_is_with_nobody(self):
        models = dict.fromkeys(["fct_orders", "fct_membership_months", "stg_tickets"], [])
        models["fct_sessions"] = [("a", "v", 9, True, None, None, TODAY)]
        models["dim_person"] = [(1, "Anna", None, None, None, 1, 0, 0, 0)]
        self.assertEqual(right(TODAY, {STORE + 1: 1}, models)["rep_customers"][0][8:10], (0, None))

    def test_has_everything_from_all_systems(self):
        persons = {STORE + 1: 1, STORE + 2: 1, BILLING + 7: 1, SUPPORT + 5: 1, SUPPORT + 6: 1, STORE + 3: 3}
        models = {
            "fct_orders": [order(1, 1, 100), order(2, 2, 50), order(3, 1, 80, 80), order(4, None, 70)],
            "fct_sessions": [("a", "v", 1, True, None, None, date(2026, 6, 9)), ("b", "w", None, False, None, None, TODAY)],
            "fct_membership_months": [
                (date(2026, 5, 1), "mem_0007", "basic", Decimal("9.90")),
                (date(2026, 6, 1), "mem_0007", "basic", Decimal("4.90")),
            ],
            "stg_tickets": [(5, "", "", "", "open"), (6, "", "", "", "solved")],
            "dim_person": [(1, "Anna", "a@example.com", None, "10115", 2, 1, 0, 2), (3, "Ben", None, None, None, 1, 0, 0, 0)],
        }
        anna, ben = right(TODAY, persons, models)["rep_customers"]
        # 22:30 in UTC is the next day in Berlin.
        self.assertEqual(anna[4:8], (2, Decimal(150), date(2026, 6, 2), date(2026, 6, 3)))
        self.assertEqual(anna[8:13], (1, date(2026, 6, 9), Decimal("4.90"), 2, 1))
        self.assertEqual(ben[4:], (0, 0, None, None, 0, None, 0, 0, 0, None, None, None, "no order"))
```

`world/tests/test_planning.py`:

```python
import unittest
from datetime import date, datetime
from decimal import Decimal

from world.planning import right

JANUARY, FEBRUARY, MARCH = (date(2026, month, 1) for month in (1, 2, 3))


def posting(account: str, day: date, euros: str) -> tuple:
    return (1, "d", account, account[0], None, day, day, Decimal(euros), "EUR", Decimal(euros))


def report(today: date, account: str, *postings: tuple, sales: tuple = (), costs: tuple = ()) -> list[tuple]:
    """Of each month: actual, difference, percent, the budget and the actuals so far, and whether it is over."""
    budget = [(account, month, Decimal(100)) for month in (MARCH, JANUARY, FEBRUARY)]
    models = {"stg_budget": budget, "fct_ledger": postings, "stg_till_sales": sales, "stg_ad_costs": costs}
    return [tuple(value if value is None else str(value) for value in row[4:]) for row in right(today, models)["rep_budget"]]


class TheBudget(unittest.TestCase):
    def test_revenue_is_above_zero_and_months_to_come_are_empty(self):
        found = report(date(2026, 2, 10), "4000 Web store", posting("4000", JANUARY, "-120"), posting("4000", FEBRUARY, "-30.5"))
        self.assertEqual(found[0], ("120.00", "20.00", "120.0", "100", "120.00", "True"))
        self.assertEqual(found[1], ("30.50", "-69.50", "30.5", "200", "150.50", "False"))
        self.assertEqual(found[2], (None, None, None, "300", None, "False"))

    def test_a_month_in_which_nothing_happened_is_a_zero(self):
        self.assertEqual(report(date(2026, 1, 31), "6100 Rent")[0], ("0.00", "-100.00", "0.0", "100", "0.00", "True"))

    def test_shops_and_advertising_are_not_in_the_ledger(self):
        # Half past midnight in Berlin, so it is February.
        sale = ("BER", 1, 1, datetime(2026, 1, 31, 23, 30), "HO-0001", "", 1, Decimal(40), None)
        shops = report(date(2026, 2, 28), "4100 Shops", sales=(sale,))
        self.assertEqual([row[0] for row in shops], ["0.00", "40.00", None])
        costs = ((JANUARY, "search", "tents", Decimal("1.002")), (JANUARY, "social", "tents", Decimal("1.003")))
        self.assertEqual(report(JANUARY, "6200 Marketing", costs=costs)[0][0], "2.01")
```

`world/tests/test_shelves.py`:

```python
import unittest
from datetime import date
from decimal import Decimal

from world.catalogue import ean
from world.shelves import by_revenue, result, right

TODAY = date(2026, 6, 30)


def sold(sku: str, day: date, pieces: int, euros: int) -> tuple:
    return (1, 1, sku, pieces, day, None, Decimal(euros), Decimal(1), None, None)


class SlowStock(unittest.TestCase):
    def test_the_result_changes_after_120_and_before_14_days(self):
        found = [result(1, days) for days in (13, 14, 120, 121, None)]
        self.assertEqual(found, ["order soon", "fine", "fine", "slow", "does not sell"])
        self.assertEqual(result(0, None), "nothing there")

    def test_a_until_80_percent_and_b_until_95(self):
        found = by_revenue({name: Decimal(euros) for name, euros in dict(rope=5, tent=70, lamp=10, stove=15).items()})
        self.assertEqual(found, {"tent": "A", "stove": "A", "lamp": "B", "rope": "C"})

    def test_only_the_last_90_days_say_how_fast_it_sells(self):
        stock = [(date(2026, 6, 29), ean("HO-0001"), 99, Decimal(99))]
        stock += [(TODAY, ean(sku), 10, Decimal(50)) for sku in ("HO-0001", "HO-0002", "HO-0003")]
        lines = [
            sold("HO-0001", date(2026, 4, 2), 3, 30),  # the first of the 90 days
            sold("HO-0001", date(2026, 4, 1), 5, 50),
            sold("HO-0002", date(2026, 4, 1), 5, 50),
        ]
        rows = right({"fct_daily_stock": stock, "fct_shipped_lines": lines})["rep_slow_stock"]
        self.assertEqual([row[1:] for row in rows], [
            (10, 50, date(2026, 4, 2), 3, 30, "A", 300, "slow"),
            (10, 50, date(2026, 4, 1), 0, 0, "C", None, "does not sell"),
            (10, 50, None, 0, 0, "C", None, "does not sell"),
        ])
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.service'`, and the same for `world.customers`, `world.planning` and `world.shelves`

- [ ] **Follow the rules in Python**

`world/service.py`:

```python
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
```

`world/customers.py`:

```python
"""Everything about a person in one row, and the segment of each, by the rules in docs/reports.md."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from world.clicks import local_day
from world.identity import BILLING, STORE, SUPPORT, number

PARTS = 5
NEW = timedelta(days=90)
NOTHING = Decimal("0.00")
Models = dict[str, list[tuple]]


@dataclass
class Bought:
    days: list[date] = field(default_factory=list)
    revenue: Decimal = NOTHING


def right(today: date, persons: dict[int, int], models: Models) -> Models:
    """`persons` has the person of each record, and `models` the right rows of the models below this one."""
    bought = defaultdict(Bought)
    for _, customer, _, ordered_at, *_, paid, refunded in models["fct_orders"]:
        if customer is not None and paid > refunded:
            person = bought[persons[STORE + customer]]
            person.days.append(local_day(ordered_at))
            person.revenue += paid - refunded
    scores = [
        scored({person: rank(b) for person, b in bought.items()})
        for rank in (lambda b: max(b.days), lambda b: len(b.days), lambda b: b.revenue)
    ]
    visits = defaultdict(list)
    for _, _, customer, _, _, _, day, *_ in models["fct_sessions"]:
        # The clicks can know a customer before the store has them.
        if customer is not None and STORE + customer in persons:
            visits[persons[STORE + customer]].append(day)
    pays = defaultdict(lambda: NOTHING)
    for month, membership, *_, closing in models["fct_membership_months"]:
        if month == today.replace(day=1):
            pays[persons[BILLING + number(membership)]] += closing
    waiting = Counter(persons[SUPPORT + row[0]] for row in models["stg_tickets"] if row[4] == "open")
    rows = []
    for person, name, email, _, postcode, *_, tickets in models["dim_person"]:
        days, revenue = (bought[person].days, bought[person].revenue) if person in bought else ([], NOTHING)
        score = [of_person.get(person) for of_person in scores]
        rows.append(
            (person, name, email, postcode, len(days), revenue, min(days, default=None), max(days, default=None))
            + (len(visits[person]), max(visits[person], default=None), pays[person], tickets, waiting[person])
            + (*score, segment(today, days, *score[:2]))
        )
    return {"rep_customers": rows}


def scored(ranks: dict[int, object]) -> dict[int, int]:
    """All persons in five parts, 5 for the best. When they can't be of the same size, the lower parts have one more."""
    ordered = sorted(ranks, key=lambda person: (ranks[person], person))
    size, more = divmod(len(ordered), PARTS)
    sizes = [size + (part < more) for part in range(PARTS)]
    parts = [part for part, count in enumerate(sizes, 1) for _ in range(count)]
    return dict(zip(ordered, parts))


def segment(today: date, days: list[date], recency: int | None, frequency: int | None) -> str:
    if not days:
        return "no order"
    if recency >= 4 and frequency >= 4:
        return "best"
    if len(days) == 1 and days[0] > today - NEW:
        return "new"
    if recency <= 2:
        return "at risk" if frequency >= 4 else "asleep"
    return "loyal" if frequency >= 3 else "occasional"
```

`world/planning.py`:

```python
"""The budget against what happened, by the rules in docs/reports.md."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT
from world.clicks import local_day

Models = dict[str, list[tuple]]
REVENUE = "4"  # the ledger has it below zero
A_MONTH = timedelta(days=32)


def right(today: date, models: Models) -> Models:
    """`models` has the right rows of the models below this one. It reads the sheet as people do, an account at a time."""
    actuals = happened(models)
    plans = defaultdict(dict)
    for account, month, euros in models["stg_budget"]:
        plans[account][month] = euros
    rows = []
    for account, months in plans.items():
        key, name = account.split(" ", 1)
        planned = spent = Decimal(0)
        for month in sorted(months):
            budget = months[month]
            planned += budget
            if month > today:
                rows.append((month, key, name, budget, None, None, None, planned, None, False))
                continue
            actual = actuals[key, month].quantize(CENT, ROUND_HALF_UP)
            spent += actual
            percent = (100 * actual / budget).quantize(Decimal("0.1"), ROUND_HALF_UP)
            is_over = (month + A_MONTH).replace(day=1) <= today + timedelta(days=1)
            rows.append((month, key, name, budget, actual, actual - budget, percent, planned, spent, is_over))
    return {"rep_budget": rows}


def happened(models: Models) -> dict[tuple[str, date], Decimal]:
    """By account and month. The ledger has neither the shops nor advertising."""
    found = defaultdict(Decimal)
    for _, _, account, root, _, _, counts_on, _, _, euros in models["fct_ledger"]:
        found[account, counts_on.replace(day=1)] += -euros if root == REVENUE else euros
    for _, _, _, sold_at, _, _, _, amount, _ in models["stg_till_sales"]:
        found["4100", local_day(sold_at).replace(day=1)] += amount
    for day, _, _, euros in models["stg_ad_costs"]:
        found["6200", day.replace(day=1)] += euros
    return found
```

`world/shelves.py`:

```python
"""How long the stock of each item lasts, and how much the item matters, by the rules in docs/reports.md."""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from world.catalogue import ean

WINDOW = 90  # days
SLOW, SOON = 120, 14
NOTHING = Decimal("0.00")
Models = dict[str, list[tuple]]


def right(models: Models) -> Models:
    """`models` has the right rows of the models below this one."""
    today = max(day for day, *_ in models["fct_daily_stock"])
    first = today - timedelta(days=WINDOW - 1)
    pieces, revenue, last_sold = defaultdict(int), defaultdict(lambda: NOTHING), {}
    for _, _, sku, quantity, shipped_on, _, amount, *_ in models["fct_shipped_lines"]:
        item = ean(sku)
        last_sold[item] = max(shipped_on, last_sold.get(item, shipped_on))
        if shipped_on >= first:
            pieces[item] += quantity
            revenue[item] += amount
    stock = {item: rest for day, item, *rest in models["fct_daily_stock"] if day == today}
    classes = by_revenue({item: revenue[item] for item in stock})
    rows = []
    for item, (quantity, value) in stock.items():
        sold = pieces[item]
        days = quantity * WINDOW // sold if sold else None
        rows.append(
            (item, quantity, value, last_sold.get(item), sold, revenue[item])
            + (classes[item], days, result(quantity, days))
        )
    return {"rep_slow_stock": rows}


def by_revenue(revenue: dict[str, Decimal]) -> dict[str, str]:
    """From the best item down: A until 80% of all revenue is reached, B until 95%, and then C."""
    total, so_far, classes = sum(revenue.values()), Decimal(0), {}
    for item in sorted(revenue, key=lambda item: (-revenue[item], item)):
        classes[item] = "A" if so_far * 100 < total * 80 else "B" if so_far * 100 < total * 95 else "C"
        so_far += revenue[item]
    return classes


def result(quantity: int, days: int | None) -> str:
    if quantity == 0:
        return "nothing there"
    if days is None:
        return "does not sell"
    return "slow" if days > SLOW else "order soon" if days < SOON else "fine"
```

- [ ] **See them pass**

Run: `./testbed test`
Expected: `Ran 172 tests`, `OK`

- [ ] **Commit**

```bash
git add world && git commit -m "feat: work out the right customers, service level, budget and slow stock"
```

### Task 4: The models, compared row by row

- [ ] **Compare them first**

```diff
diff --git a/check/play.py b/check/play.py
index dfe5b66..5938b39 100644
--- a/check/play.py
+++ b/check/play.py
@@ -15,7 +15,7 @@ from pathlib import Path
 import duckdb
 import psycopg
 
-from world import company, earned, goods, identity, members, money, store, support, visits
+from world import company, customers, earned, goods, identity, members, money, planning, service, shelves, store, support, visits
 from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.billing import Billing, BillingApi
@@ -207,6 +207,8 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             right |= earned.right(today, billing.billing)
             right |= visits.right(now, payments, right["stg_clicks"], right["stg_ad_costs"])
             right |= members.right(today, billing.billing)
+            right |= service.right(today, now, desk.tickets, persons)
+            right |= customers.right(today, persons, right) | planning.right(today, right) | shelves.right(right)
             for model, rows in right.items():
                 found = from_parquet(model)
                 good &= is_right(model, rows, with_days(found, starts) if model == "dim_product" else found)
```

- [ ] **See it fail**

Run: `./testbed run`
Expected: it stops on day 0, as there is no `fct_answers.parquet`

- [ ] **Follow the rules in SQL**

`project/models/facts/fct_answers.sql`:

```sql
-- How long a customer waited for each answer, in minutes in which support works: Monday to Friday from 9 to 17 in Berlin, without
-- the holidays of the customer's country. Without an answer it is the time until the end of the last day.
WITH countries AS (
  -- A person can have several accounts: the oldest one counts.
  SELECT person_id, first_value(country ORDER BY customer_id) AS country
  FROM dim_customer
  WHERE is_current
  GROUP BY person_id
), messages AS (
  SELECT
    message_id, ticket_id, author, sent_at,
    min(CASE WHEN author = 'agent' THEN sent_at END) OVER (
      PARTITION BY ticket_id ORDER BY message_id ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING
    ) AS answered_at
  FROM stg_ticket_messages
), questions AS (
  SELECT
    m.message_id, m.ticket_id, c.country, m.sent_at AS asked_at, m.answered_at,
    CAST(m.sent_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS TIMESTAMP) AS asked,
    coalesce(
      CAST(m.answered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS TIMESTAMP),
      CAST((SELECT max(day) + 1 FROM fct_payments) AS TIMESTAMP)
    ) AS until
  FROM messages m
  JOIN customer_identity i ON i.record_id = 4000000000 + m.ticket_id
  LEFT JOIN countries c ON c.person_id = i.person_id
  WHERE m.author = 'customer'
), days AS (
  SELECT
    q.*,
    CASE q.country WHEN 'AT' THEN d.is_workday_at WHEN 'CH' THEN d.is_workday_ch ELSE d.is_workday_de END AS is_workday,
    greatest(q.asked, CAST(d.day AS TIMESTAMP) + INTERVAL '9 hours') AS from_then,
    least(q.until, CAST(d.day AS TIMESTAMP) + INTERVAL '17 hours') AS to_then
  FROM questions q
  JOIN dim_date d ON d.day BETWEEN CAST(q.asked AS DATE) AND CAST(q.until AS DATE)
), waited AS (
  SELECT
    message_id, ticket_id, country, asked_at, answered_at, CAST(asked AS DATE) AS day,
    CAST(sum(
      CASE WHEN is_workday AND to_then > from_then THEN date_part('epoch', to_then) - date_part('epoch', from_then) ELSE 0 END
    ) AS BIGINT) / 60 AS minutes
  FROM days
  GROUP BY message_id, ticket_id, country, asked_at, answered_at, CAST(asked AS DATE)
)
SELECT
  *,
  CASE WHEN minutes > 480 THEN 'late' WHEN answered_at IS NULL THEN 'waiting' ELSE 'in time' END AS result
FROM waited
```

`project/models/reports/rep_service_level.sql`:

```sql
-- How many questions support answered within 8 working hours, by the month and the country in which they were asked.
SELECT
  CAST(date_trunc('month', day) AS DATE) AS month,
  coalesce(country, 'unknown') AS country,
  count(*) AS questions,
  count(*) FILTER (WHERE result = 'in time') AS in_time,
  count(*) FILTER (WHERE result = 'late') AS late,
  count(*) FILTER (WHERE result = 'waiting') AS waiting,
  CAST(round(
    CAST(100 * count(*) FILTER (WHERE result = 'in time') AS DECIMAL(12, 2)) / nullif(count(*) FILTER (WHERE result <> 'waiting'), 0), 1
  ) AS DECIMAL(4, 1)) AS percent_in_time,
  CAST(round(percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes) FILTER (WHERE answered_at IS NOT NULL), 1) AS DECIMAL(10, 1))
    AS median_minutes,
  CAST(round(percentile_cont(0.9) WITHIN GROUP (ORDER BY minutes) FILTER (WHERE answered_at IS NOT NULL), 1) AS DECIMAL(10, 1))
    AS slowest_tenth_minutes
FROM fct_answers
GROUP BY 1, 2
```

`project/models/reports/rep_customers.sql`:

```sql
-- Everything about a person in one row, from all systems, with the segment that marketing writes to.
WITH today AS (
  SELECT max(day) AS today FROM fct_payments
), bought AS (
  SELECT
    i.person_id,
    count(*) AS orders,
    sum(o.paid - o.refunded) AS revenue,
    min(CAST(o.ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE)) AS first_order,
    max(CAST(o.ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE)) AS last_order
  FROM fct_orders o
  JOIN customer_identity i ON i.record_id = 1000000000 + o.customer_id
  WHERE o.paid > o.refunded
  GROUP BY i.person_id
), scored AS (
  SELECT
    *,
    ntile(5) OVER (ORDER BY last_order, person_id) AS recency,
    ntile(5) OVER (ORDER BY orders, person_id) AS frequency,
    ntile(5) OVER (ORDER BY revenue, person_id) AS value
  FROM bought
), visited AS (
  SELECT i.person_id, count(*) AS visits, max(s.day) AS last_visit
  FROM fct_sessions s
  JOIN customer_identity i ON i.record_id = 1000000000 + s.customer_id
  GROUP BY i.person_id
), pays AS (
  SELECT i.person_id, sum(m.closing) AS per_month
  FROM fct_membership_months m
  JOIN customer_identity i ON i.record_id = 2000000000 + CAST(substr(m.membership_id, 5) AS BIGINT)
  WHERE m.month = (SELECT date_trunc('month', today) FROM today)
  GROUP BY i.person_id
), asks AS (
  SELECT i.person_id, count(*) FILTER (WHERE t.status = 'open') AS open_tickets
  FROM stg_tickets t
  JOIN customer_identity i ON i.record_id = 4000000000 + t.ticket_id
  GROUP BY i.person_id
)
SELECT
  p.person_id, p.name, p.email, p.postcode,
  coalesce(s.orders, 0) AS orders,
  CAST(coalesce(s.revenue, 0) AS DECIMAL(14, 2)) AS revenue,
  s.first_order, s.last_order,
  coalesce(v.visits, 0) AS visits,
  v.last_visit,
  CAST(coalesce(y.per_month, 0) AS DECIMAL(12, 2)) AS pays_per_month,
  p.tickets,
  coalesce(a.open_tickets, 0) AS open_tickets,
  s.recency, s.frequency, s.value,
  CASE
    WHEN s.orders IS NULL THEN 'no order'
    WHEN s.recency >= 4 AND s.frequency >= 4 THEN 'best'
    WHEN s.orders = 1 AND s.last_order > t.today - 90 THEN 'new'
    WHEN s.recency <= 2 AND s.frequency >= 4 THEN 'at risk'
    WHEN s.recency <= 2 THEN 'asleep'
    WHEN s.frequency >= 3 THEN 'loyal'
    ELSE 'occasional'
  END AS segment
FROM dim_person p
CROSS JOIN today t
LEFT JOIN scored s ON s.person_id = p.person_id
LEFT JOIN visited v ON v.person_id = p.person_id
LEFT JOIN pays y ON y.person_id = p.person_id
LEFT JOIN asks a ON a.person_id = p.person_id
```

`project/models/reports/rep_budget.sql`:

```sql
-- The budget of 2026 against what happened. The ledger has the web store, memberships, freight and rent. The shops are only in the
-- tills, and advertising only in the platform.
WITH actuals AS (
  SELECT account, CAST(date_trunc('month', counts_on) AS DATE) AS month, sum(CASE WHEN root = '4' THEN -euros ELSE euros END) AS euros
  FROM fct_ledger
  GROUP BY 1, 2
  UNION ALL
  SELECT
    '4100' AS account,
    CAST(date_trunc('month', sold_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin') AS DATE) AS month,
    sum(amount) AS euros
  FROM stg_till_sales
  GROUP BY 2
  UNION ALL
  SELECT '6200' AS account, CAST(date_trunc('month', day) AS DATE) AS month, sum(euros) AS euros FROM stg_ad_costs GROUP BY 2
), planned AS (
  SELECT split_part(account, ' ', 1) AS account, substr(account, 6) AS name, month, euros FROM stg_budget
), last_day AS (
  SELECT max(day) AS today FROM fct_payments
), together AS (
  SELECT
    p.month, p.account, p.name,
    p.euros AS budget,
    CASE WHEN p.month <= l.today THEN CAST(round(coalesce(a.euros, 0), 2) AS DECIMAL(14, 2)) END AS actual,
    p.month + INTERVAL '1 month' <= l.today + 1 AS is_over
  FROM planned p
  CROSS JOIN last_day l
  LEFT JOIN actuals a ON a.account = p.account AND a.month = p.month
)
SELECT
  month, account, name, budget, actual,
  CAST(actual - budget AS DECIMAL(14, 2)) AS difference,
  CAST(round(100 * actual / budget, 1) AS DECIMAL(12, 1)) AS percent,
  CAST(sum(budget) OVER so_far AS DECIMAL(14, 2)) AS budget_so_far,
  CASE WHEN actual IS NOT NULL THEN CAST(sum(actual) OVER so_far AS DECIMAL(14, 2)) END AS actual_so_far,
  is_over
FROM together
WINDOW so_far AS (PARTITION BY account ORDER BY month)
```

`project/models/reports/rep_slow_stock.sql`:

```sql
-- How long the stock of each item lasts when it sells as in the last 90 days, and how much the item matters: those that bring 80% of
-- the revenue are A, the next 15% are B.
WITH last_day AS (
  SELECT max(day) AS today FROM fct_daily_stock
), stock AS (
  SELECT ean, quantity, value FROM fct_daily_stock WHERE day = (SELECT today FROM last_day)
), sold AS (
  SELECT
    v.ean,
    max(l.shipped_on) AS last_sold,
    coalesce(sum(l.quantity) FILTER (WHERE l.shipped_on > d.today - 90), 0) AS pieces,
    coalesce(sum(l.amount) FILTER (WHERE l.shipped_on > d.today - 90), 0) AS revenue
  FROM fct_shipped_lines l
  JOIN stg_product_variants v ON v.sku = l.sku
  CROSS JOIN last_day d
  GROUP BY v.ean
), ranked AS (
  SELECT
    s.ean, s.quantity, s.value, o.last_sold,
    coalesce(o.pieces, 0) AS pieces,
    coalesce(o.revenue, 0) AS revenue,
    sum(coalesce(o.revenue, 0)) OVER (ORDER BY coalesce(o.revenue, 0) DESC, s.ean ROWS UNBOUNDED PRECEDING) AS until,
    sum(coalesce(o.revenue, 0)) OVER () AS total
  FROM stock s
  LEFT JOIN sold o ON o.ean = s.ean
)
SELECT
  ean, quantity, value, last_sold,
  pieces AS sold,
  CAST(revenue AS DECIMAL(14, 2)) AS revenue,
  CASE WHEN (until - revenue) * 100 < total * 80 THEN 'A' WHEN (until - revenue) * 100 < total * 95 THEN 'B' ELSE 'C' END AS class,
  CASE WHEN pieces > 0 THEN quantity * 90 / pieces END AS lasts_days,
  CASE
    WHEN quantity = 0 THEN 'nothing there'
    WHEN pieces = 0 THEN 'does not sell'
    WHEN quantity * 90 / pieces > 120 THEN 'slow'
    WHEN quantity * 90 / pieces < 14 THEN 'order soon'
    ELSE 'fine'
  END AS result
FROM ranked
```

`project/data_tests/customers_have_all_orders.sql`:

```sql
-- What customers paid and kept paid is with a person. Guests have no person.
SELECT p.revenue, o.worth
FROM (SELECT sum(revenue) AS revenue FROM rep_customers) p
CROSS JOIN (SELECT sum(paid - refunded) AS worth FROM fct_orders WHERE customer_id IS NOT NULL) o
WHERE p.revenue IS DISTINCT FROM o.worth
```

`project/data_tests/the_budget_has_all_actuals.sql`:

```sql
-- What the ledger has on an account of the budget is in the report, also in a month without a budget.
WITH reported AS (
  SELECT account, sum(actual) AS euros FROM rep_budget GROUP BY account
), booked AS (
  SELECT account, sum(CASE WHEN root = '4' THEN -euros ELSE euros END) AS euros
  FROM fct_ledger
  WHERE date_part('year', counts_on) = 2026
  GROUP BY account
)
SELECT r.account, r.euros AS reported, b.euros AS booked
FROM reported r
JOIN booked b ON b.account = r.account
WHERE r.euros <> b.euros
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 0e7a141..2c713af 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -244,6 +244,20 @@ order_id = ["not_null", { relationships = { table = "fct_orders", column = "orde
 membership_id = ["not_null", { relationships = { table = "stg_memberships", column = "membership_id" } }]
 closing = ["not_null"]
 
+[tests.fct_answers]
+message_id = ["not_null", "unique", { relationships = { table = "stg_ticket_messages", column = "message_id" } }]
+minutes = ["not_null", { range = { min = 0 } }]
+
+[tests.rep_customers]
+person_id = ["not_null", "unique"]
+segment = ["not_null", { accepted_values = ["no order", "best", "new", "at risk", "asleep", "loyal", "occasional"] }]
+
+[tests.rep_budget]
+budget = ["not_null"]
+
+[tests.rep_slow_stock]
+ean = ["not_null", "unique"]
+
 [tests.rep_supplier_invoices]
 invoice = ["not_null", "unique"]
 
```

- [ ] **See everything pass**

Run: `./testbed run`
Expected, with exit code 0 (the times differ, and by a few also the number of requests to support):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 18615 payments, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 15642 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.7s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.5s
  ✓ python fetch_messages.py ../.work/prepared/messages  4.9s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  6.1s
    the CRM sent 4025 of 4025 contacts, billing was asked 23 times
  ✓ skipped: nothing
  ✓ pqflow test  1.8s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,418 rows, 0 different
  ✓ stg_shipments: 18,005 rows, 0 different
  ✓ stg_shipment_events: 35,918 rows, 0 different
  ✓ stg_freight_charges: 25,620 rows, 0 different
  ✓ stg_clicks: 201,554 rows, 0 different
  ✓ stg_exchange_rates: 780 rows, 0 different
  ✓ stg_ad_costs: 1,638 rows, 0 different
  ✓ stg_stock: 397 rows, 0 different
  ✓ stg_stock_movements: 49,944 rows, 0 different
  ✓ stg_receipts: 3,386 rows, 0 different
  ✓ stg_accounts: 14 rows, 0 different
  ✓ stg_cost_centres: 7 rows, 0 different
  ✓ stg_postings: 15,642 rows, 0 different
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
  ✓ stg_store_payments: 18,615 rows, 0 different
  ✓ person_records: 10,845 rows, 0 different
  ✓ customer_identity: 10,845 rows, 0 different
  ✓ dim_person: 5,229 rows, 0 different
  ✓ dim_customer: 5,000 rows, 0 different
  ✓ dim_product: 400 rows, 0 different
  ✓ dim_account: 14 rows, 0 different
  ✓ dim_date: 735 rows, 0 different
  ✓ fx_daily: 1,647 rows, 0 different
  ✓ fct_order_lines: 50,130 rows, 0 different
  ✓ fct_orders: 20,000 rows, 0 different
  ✓ fct_payments: 19,847 rows, 0 different
  ✓ fct_ledger: 15,642 rows, 0 different
  ✓ rep_net_revenue_per_day: 546 rows, 0 different
  ✓ rep_ledger_check: 1,086 rows, 0 different
  ✓ fct_stock_layers: 4,815 rows, 0 different
  ✓ fct_average_cost: 49,944 rows, 0 different
  ✓ fct_stock_movements: 49,944 rows, 0 different
  ✓ fct_daily_stock: 218,400 rows, 0 different
  ✓ fct_shipped_lines: 45,129 rows, 0 different
  ✓ rep_stock_outs: 432 rows, 0 different
  ✓ rep_gross_margin: 72 rows, 0 different
  ✓ rep_supplier_invoices: 3,386 rows, 0 different
  ✓ fct_earned_revenue: 218,712 rows, 0 different
  ✓ rep_deferred_revenue: 91 rows, 0 different
  ✓ rep_revenue_to_come: 12 rows, 0 different
  ✓ fct_sessions: 57,649 rows, 0 different
  ✓ fct_campaign_credit: 10,638 rows, 0 different
  ✓ rep_marketing_return: 90 rows, 0 different
  ✓ fct_membership_months: 1,181 rows, 0 different
  ✓ rep_membership_bridge: 3 rows, 0 different
  ✓ fct_answers: 2,183 rows, 0 different
  ✓ rep_service_level: 90 rows, 0 different
  ✓ rep_customers: 5,229 rows, 0 different
  ✓ rep_budget: 69 rows, 0 different
  ✓ rep_slow_stock: 400 rows, 0 different
  ✓ customer_identity: 8,952 pairs of the same person, 775 missed, 136 wrong
  ✓ rep_revenue_per_day: 2,701 rows, 0 different
  ✓ published: 2,701 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  3.0s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,701 rows, 0 different
Day 1: 35 customers, 65 orders, 84 order_lines, 56 payments, 7 products, 73 movements, 5 receipts, 1 items out of stock, 46 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.1s
    support was asked 9 times for 1094 tickets
  ✓ pqflow run --test --results ../.work/results.json  5.8s
    the CRM sent 31 of 4035 contacts, billing was asked 11 times
  ✓ skipped: dim_date, stg_budget, stg_plans
  ✓ pqflow test  2.0s
  ✓ stg_shops: 6 rows, 0 different
  ✓ stg_budget: 69 rows, 0 different
  ✓ stg_till_sales: 47,520 rows, 0 different
  ✓ stg_shipments: 18,034 rows, 0 different
  ✓ stg_shipment_events: 35,983 rows, 0 different
  ✓ stg_freight_charges: 27,108 rows, 0 different
  ✓ stg_clicks: 201,820 rows, 0 different
  ✓ stg_exchange_rates: 782 rows, 0 different
  ✓ stg_ad_costs: 1,641 rows, 0 different
  ✓ stg_stock: 398 rows, 0 different
  ✓ stg_stock_movements: 50,017 rows, 0 different
  ✓ stg_receipts: 3,391 rows, 0 different
  ✓ stg_accounts: 14 rows, 0 different
  ✓ stg_cost_centres: 7 rows, 0 different
  ✓ stg_postings: 15,688 rows, 0 different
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
  ✓ stg_store_payments: 18,671 rows, 0 different
  ✓ person_records: 10,875 rows, 0 different
  ✓ customer_identity: 10,875 rows, 0 different
  ✓ dim_person: 5,238 rows, 0 different
  ✓ dim_customer: 5,025 rows, 0 different
  ✓ dim_product: 410 rows, 0 different
  ✓ dim_account: 14 rows, 0 different
  ✓ dim_date: 735 rows, 0 different
  ✓ fx_daily: 1,650 rows, 0 different
  ✓ fct_order_lines: 50,214 rows, 0 different
  ✓ fct_orders: 20,040 rows, 0 different
  ✓ fct_payments: 19,922 rows, 0 different
  ✓ fct_ledger: 15,688 rows, 0 different
  ✓ rep_net_revenue_per_day: 547 rows, 0 different
  ✓ rep_ledger_check: 1,091 rows, 0 different
  ✓ fct_stock_layers: 4,827 rows, 0 different
  ✓ fct_average_cost: 50,017 rows, 0 different
  ✓ fct_stock_movements: 50,017 rows, 0 different
  ✓ fct_daily_stock: 218,800 rows, 0 different
  ✓ fct_shipped_lines: 45,190 rows, 0 different
  ✓ rep_stock_outs: 433 rows, 0 different
  ✓ rep_gross_margin: 76 rows, 0 different
  ✓ rep_supplier_invoices: 3,391 rows, 0 different
  ✓ fct_earned_revenue: 220,900 rows, 0 different
  ✓ rep_deferred_revenue: 92 rows, 0 different
  ✓ rep_revenue_to_come: 12 rows, 0 different
  ✓ fct_sessions: 57,721 rows, 0 different
  ✓ fct_campaign_credit: 10,634 rows, 0 different
  ✓ rep_marketing_return: 95 rows, 0 different
  ✓ fct_membership_months: 1,737 rows, 0 different
  ✓ rep_membership_bridge: 4 rows, 0 different
  ✓ fct_answers: 2,187 rows, 0 different
  ✓ rep_service_level: 92 rows, 0 different
  ✓ rep_customers: 5,238 rows, 0 different
  ✓ rep_budget: 69 rows, 0 different
  ✓ rep_slow_stock: 400 rows, 0 different
  ✓ customer_identity: 8,999 pairs of the same person, 777 missed, 138 wrong
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  3.1s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
Everything is right, after 72s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 2,257 rows in `fct_answers` and 5,265 in `rep_customers` at the end

- [ ] **Commit**

```bash
git add project check/play.py && git commit -m "feat: add customers, service level, budget and slow stock"
```

### Task 5: Does it notice a mistake? And the documentation

The first two are in models that don't depend on each other, so one run shows both. Run `./testbed run` after them, expect exit code 1, and undo them with `git checkout project`. Then the same with the third.

- [ ] **Austria has the holidays of Germany.** In `fct_answers.sql`, take out `WHEN 'AT' THEN d.is_workday_at`. Expected: `fct_answers: 2,183 rows, 18 different`, and `rep_service_level: 90 rows, 10 different`
- [ ] **Orders that were paid back count.** In `rep_customers.sql`, `WHERE o.paid > 0` instead of `WHERE o.paid > o.refunded`. Expected: `rep_customers: 5,229 rows, 1834 different`. The revenue is still right, so only the comparison sees it
- [ ] **What is posted late changes a month that is over.** In `rep_budget.sql`, `date_trunc('month', booked_on)` instead of `date_trunc('month', counts_on)`. Expected: pqflow itself fails on day 0, before anything is compared, as costs of December 2025 fall out of the year: `✗ sql  the_budget_has_all_actuals  1 failing row`

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index 50d9a46..42862da 100644
--- a/README.md
+++ b/README.md
@@ -4,7 +4,7 @@ A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://gith
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
 its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
-64 models, ten of them reports.
+69 models, 14 of them reports.
 
 You need Docker and nothing else:
 
@@ -52,6 +52,10 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/ads.py` | the costs that the ad platform exports, and corrects for three days |
 | `world/visits.py` | the right visits, the credit of campaigns and the return on their costs |
 | `world/members.py` | the right membership bridge, month by month |
+| `world/customers.py` | the right row of each person from all systems, and their segment |
+| `world/service.py` | the right working hours until an answer, hour by hour, and the service level |
+| `world/planning.py` | the right budget against what happened |
+| `world/shelves.py` | the right slow stock, and which items matter |
 | `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
 | `check/play.py` | plays the days and compares |
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 172 tests`, `OK`; `61 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop.** Part 3 of step 6 gets a plan of its own

```bash
git add README.md && git commit -m "docs: describe customers, service level, budget and slow stock"
```
