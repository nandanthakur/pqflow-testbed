# Step 5, part 3: earned revenue, and vouchers split over the lines

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Memberships that are paid at once are earned day by day, with upgrades, downgrades and refunds, and the company knows on every day what it still owes. A voucher for a whole order is split over its lines to the cent, and every report on sales follows. This completes step 5.

**Architecture:** Billing has everything already. A fact spreads each invoice and refund over its days, and two reports add up what is deferred and when it will be earned. `world/earned.py` follows the same rules in another way: it goes through the calendar and keeps what each document has earned so far. For the vouchers the store gets a column, and the split is in one staging model, so that no model after it has to know about it.

**Tech stack:** as before. No new server, package or download.

**Design:** [design.md](../design.md). This is the last of the three parts of step 5. Step 6 is next: growth, and more destinations.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 129 tests pass, and `./testbed run` takes about
a minute. All models are right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| Model | A row is | Rows on day 0 | On day 1 |
|---|---|---|---|
| `fct_earned_revenue` | a day of an invoice or a refund, also a day to come | 218,712 | 220,900 |
| `rep_deferred_revenue` | a day: billed, refunded, earned, and what is deferred at its end | 91 | 92 |
| `rep_revenue_to_come` | a month in which deferred revenue will be earned | 12 | 12 |

After day 1:

| | |
|---|---|
| Memberships billed | 35,406.87 €, in 1,076 invoices |
| Refunded | 9,010.42 €, in 175 refunds |
| Earned | 6,211.85 € |
| Deferred | 20,184.60 €, and the 12 months to come have exactly that |
| Dated back | 172 of the 1,251 documents are for days before they were made |
| Vouchers | 2,456 orders have one, 28,340.00 € in all |

## What the prototype found

- **Another query that pqflow refuses (E17).** Two models below each other with `UNION ALL`, each filling a column of its own: `SELECT day, euros, 0 AS earned FROM paid UNION ALL SELECT day, 0, euros FROM earned`
  stops with "Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous". The 0 takes the name `euros` from the first part and collides with the real one.
  The way around it is to name the columns of the second part too. The message doesn't say so. I found no issue about it, neither in pqflow nor in DataFusion.
- **Earning by the day works (E04).** `generate_series` makes the days, and rounding the sum so far keeps every cent. So it is `native`, as expected.
- **The first right answers were wrong.** The Python calculation divided before it multiplied, which made half a cent a bit less than half: 12 of 218,712 rows had another cent than the SQL. Whole numbers showed that the SQL was right. A test has such a case now.
- **Vouchers need the rule for splitting.** If each line's share is rounded on its own, the shares of 331 of the 2,456 orders don't add up to the voucher.
- **A number in the plan of part 2 is wrong.** It says that the freight of 5,084 orders wouldn't add up if each share were rounded on its own. It is 2,656: I had added the shares as `DOUBLE`. Task 1 corrects it. No model and no test used that number.
- **A refund doesn't say from when it counts.** Billing has the day only in the change of plan that was made in the same second. The generator knows it, so `./testbed run` notices if the model finds the wrong one.

## To review

| Decision | Choice | Why |
|---|---|---|
| What is dated back | counts on the day the document was made, all of it | Then no day that is over changes. The other way, on the days it is for, would change months that are closed |
| Rate for francs | that of the day of the invoice, for all its days | The money came at that rate. So what is deferred never changes with the rate, and is zero in the end |
| Refund | takes back the days that are left, one by one | The invoice itself stays as it is, and goes on being earned. Together they are zero (or the cheaper plan) on each day |
| Days to come | are rows of `fct_earned_revenue` | They are known already, and `rep_revenue_to_come` is their sum. The price: a yearly invoice makes 365 rows at once |
| The ledger | doesn't know about earning | Finance books memberships when they are billed (part 1). Postings that move them month by month would be one more system to compare; tell me if you want them |
| Voucher | one order in eight, 5, 10 or 20 €, only from four times its value | Made up. No line gets below zero, and no order is free |
| `amount` of a line | is after the voucher, everywhere | Revenue, payments, freight, margin and the ledger need what was really paid. `voucher` has the share. So the amounts of all sales change, but no other data does: the vouchers have dice of their own |

## Files

| File | Does |
|---|---|
| `gaps/E04.toml`, `gaps/E17.toml` | the small cases. E17 is a new requirement |
| `world/company.py`, `store.py` | give orders a voucher |
| `world/answers.py` | splits it. `split` moves here from `goods.py` |
| `world/billing.py` | remembers from which day a refund counts |
| `world/earned.py` | the right rows of the three new models |
| `project/models/` | 1 fact and 2 reports, and the split in `stg_store_order_lines` |
| `project/data_tests/` | 3 tests in SQL |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: Two small cases

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-5-earned.md && git commit -m "docs: add the plan for earned revenue and vouchers"
```

- [ ] **Correct a number in the plan of part 2**

```diff
diff --git a/docs/plans/2026-12-29-step-5-goods.md b/docs/plans/2026-12-29-step-5-goods.md
index 87fd211..5feb536 100644
--- a/docs/plans/2026-12-29-step-5-goods.md
+++ b/docs/plans/2026-12-29-step-5-goods.md
@@ -49,7 +49,7 @@ After day 1:
 - **The hard calculations work.** First in first out needs no trick of its own, so E05 is `native` and not a workaround as expected. The moving average (E06) goes through
   50,017 movements of 400 items in about a second with `WITH RECURSIVE`, of the four that the whole run takes. That grows with the longest history of an item, here 161 movements.
 - **The daily stock can be had without a picture of each day** (D02), as the warehouse keeps its movements. A company whose warehouse doesn't is still stuck.
-- **Rounding needs a rule.** If each line's share of the freight is rounded on its own, the shares of 5,084 orders don't add up.
+- **Rounding needs a rule.** If each line's share of the freight is rounded on its own, the shares of 2,656 orders don't add up.
 
 ## To review
 
```

```bash
git add docs/plans/2026-12-29-step-5-goods.md && git commit -m "docs: correct how many orders lose a cent of freight"
```

- [ ] **Write the cases**

`gaps/E04.toml`:

```toml
# Ten euros for three days are 3.33, 3.34 and 3.33: the sum so far is rounded, not each day. After the first day the customer
# leaves and gets 6.67 back. Spread over the two days that are left, it takes back exactly what they would have earned.

[obvious]
config = '''
output_dir = "out"

[sources]
documents = "data/documents.csv"
'''
model = '''
WITH spread AS (
  SELECT
    id, first_day, amount, period_end - first_day AS days,
    CAST(unnest(generate_series(first_day, period_end - 1, INTERVAL '1 day')) AS DATE) AS day
  FROM (SELECT id, first_day, period_end, CAST(amount AS DECIMAL(6, 2)) AS amount FROM documents) d
), earned AS (
  SELECT day, round(amount * (day - first_day + 1) / days, 2) - round(amount * (day - first_day) / days, 2) AS euros
  FROM spread
)
SELECT day, CAST(sum(euros) AS DECIMAL(6, 2)) AS euros FROM earned GROUP BY day
'''
right = [
  ["2026-06-01", "3.33"],
  ["2026-06-02", "0.00"],
  ["2026-06-03", "0.00"],
]

[[obvious.day]]
[obvious.day.files]
"data/documents.csv" = '''
id,first_day,period_end,amount
invoice,2026-06-01,2026-06-04,10.00
refund,2026-06-02,2026-06-04,-6.67
'''
```

`gaps/E17.toml`:

```toml
# What was paid and what was earned, one below the other: each part fills one column and puts a 0 into the other. In the second
# part the 0 gets the name of the first part's column, `euros`, and collides with the real `euros` beside it.
# The detour gives the columns of the second part the names of the first.

[obvious]
config = '''
output_dir = "out"

[sources]
paid = "data/paid.csv"
earned = "data/earned.csv"
'''
model = "SELECT day, euros, 0 AS earned FROM paid UNION ALL SELECT day, 0, euros FROM earned"
right = [["1", "30", "0"], ["2", "0", "10"]]
error = "Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous"

[[obvious.day]]
[obvious.day.files]
"data/paid.csv" = '''
day,euros
1,30
'''
"data/earned.csv" = '''
day,euros
2,10
'''

[detour]
config = '''
output_dir = "out"

[sources]
paid = "data/paid.csv"
earned = "data/earned.csv"
'''
model = "SELECT day, euros, 0 AS earned FROM paid UNION ALL SELECT day, 0 AS euros, euros AS earned FROM earned"
right = [["1", "30", "0"], ["2", "0", "10"]]

[[detour.day]]
[detour.day.files]
"data/paid.csv" = '''
day,euros
1,30
'''
"data/earned.csv" = '''
day,euros
2,10
'''
```

```diff
diff --git a/docs/design.md b/docs/design.md
index 2becdbf..1148daf 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -202,7 +202,7 @@ nobody knows until it is built.
 | E01 | Sessions from clicks | native | open |
 | E02 | Credit shared over several campaigns | native | open |
 | E03 | Membership revenue bridge | native | open |
-| E04 | Revenue earned per day, exact to the cent | native | open |
+| E04 | Revenue earned per day, exact to the cent | native: a row per day with `generate_series`, and round the sum so far | tried |
 | E05 | Cost first in, first out | native: number the pieces as they came and as they went | tried |
 | E06 | Moving average cost, where each row needs the one before | native: `WITH RECURSIVE`; 50,000 movements of 400 items take about a second | tried |
 | E07 | Months in columns to rows, and back | workaround: `UNION ALL` and `FILTER`; `PIVOT` and `UNPIVOT` aren't there | tried |
@@ -215,6 +215,7 @@ nobody knows until it is built.
 | E14 | A forecast or a score from a model in Python | gap; proposed not to do in issue 277 | docs |
 | E15 | An amount split over rows, with no cent lost | native: round the sum so far, not each share | tried |
 | E16 | Tax on an amount, exact to the cent | **wrong**: `1.19` is a `DOUBLE`, so 2.50 with 19% tax is 2.97 instead of 2.98 | tried |
+| E17 | Amounts of two models below each other, each in a column of its own | workaround: a `UNION ALL` fails when a 0 takes the name of a column beside it; name the columns of the second part too | tried |
 
 ### F. Quality
 
diff --git a/requirements.toml b/requirements.toml
index 49725c8..7a8a7f0 100644
--- a/requirements.toml
+++ b/requirements.toml
@@ -291,6 +291,10 @@ title = "Tax on an amount, exact to the cent"
 expect = "wrong"
 issue = "nandanthakur/pqflow#334"
 
+[E17]
+title = "Amounts of two models below each other, each in a column of its own"
+expect = "workaround"
+
 [F01]
 title = "Checks of columns, relations and types"
 expect = "native"
```

- [ ] **Measure**

Run: `./testbed gaps`
Expected: `56 measured, 0 different from requirements.toml`. It writes `gaps.md` again:

```diff
diff --git a/gaps.md b/gaps.md
index 59134b5..2f2ea30 100644
--- a/gaps.md
+++ b/gaps.md
@@ -2,7 +2,7 @@
 
 Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.
 
-54 of 91 requirements are measured: 8 wrong, 10 gap, 14 workaround, 22 native.
+56 of 92 requirements are measured: 8 wrong, 10 gap, 15 workaround, 23 native.
 
 ## Wrong, without an error
 
@@ -49,6 +49,7 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | E08 | A purchase path in order (view, cart, pay) | Unsupported ast node MatchRecognize | [yes](gaps/E08.toml) | - |
 | E09 | The latest three orders of each customer | OuterReferenceColumn | [yes](gaps/E09.toml) | - |
 | E11 | The nearest shop | Invalid function 'st_distance' | [yes](gaps/E11.toml) | - |
+| E17 | Amounts of two models below each other, each in a column of its own | Schema contains qualified field name earned.euros and unqualified field name euros which would be ambiguous | [yes](gaps/E17.toml) | - |
 | F03 | Fail only when more than 1% is bad | error_if | [yes](gaps/F03.toml) | - |
 
 ## Works
@@ -70,6 +71,7 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | D01 | Facts with the dimension as it was then | the right rows | - | - |
 | D03 | One row per order that fills up (ordered, sent, delivered) | the right rows | - | - |
 | D07 | A closed month that never changes, corrections in the next | the right rows | - | - |
+| E04 | Revenue earned per day, exact to the cent | the right rows | - | - |
 | E05 | Cost first in, first out | the right rows | - | - |
 | E06 | Moving average cost, where each row needs the one before | the right rows | - | - |
 | E10 | Medians and percentiles, cohorts, segments | the right rows | - | - |
@@ -100,7 +102,6 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | E01 | Sessions from clicks | native |
 | E02 | Credit shared over several campaigns | native |
 | E03 | Membership revenue bridge | native |
-| E04 | Revenue earned per day, exact to the cent | native |
 | E14 | A forecast or a score from a model in Python | gap |
 | F01 | Checks of columns, relations and types | native |
 | F04 | Far fewer rows than on other days | gap |
```

- [ ] **Commit**

```bash
git add gaps gaps.md requirements.toml docs/design.md && git commit -m "feat: measure earned revenue and a union of two amounts"
```

### Task 2: Vouchers for whole orders

- [ ] **Write the rule**

```diff
diff --git a/docs/reports.md b/docs/reports.md
index f34134f..5c1ca00 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -12,11 +12,14 @@ When they differ, this page decides who is wrong. If it doesn't say, the page is
 | `day` | the date on which the order was placed, on a clock in Berlin |
 | `segment` | `guest` for an order without a customer. Otherwise the segment of the customer in the CRM, as it is **now**, also for old orders. `unknown` when the CRM doesn't have the person, or when the customer was deleted in the store |
 | `orders` | how many orders. Cancelled ones don't count, also when they are cancelled later |
-| `revenue` | the euros of their lines: quantity × price, less the discount. **Each line** is rounded to the cent, half a cent up, and then they are added |
+| `revenue` | the euros of their lines: quantity × price, less the discount. **Each line** is rounded to the cent, half a cent up, and then they are added. Less the voucher of the order |
 
 A contact of the CRM belongs to a customer of the store when both are [the same person](#who-is-the-same-person). If there are
 several, the one that changed last counts, and of those that changed at the same time the one with the higher number.
 
+**A voucher** takes euros off a whole order. It is split over the lines by what they cost after their own discount, in the order of the lines and
+to the cent, like [freight](#goods). Wherever a line has an `amount`, its share is already taken off, and `voucher` says how much that was.
+
 This is what customers **ordered**. What they paid is in [the reports on money](#money).
 
 ## Who is the same person
```

- [ ] **Write the tests**

```diff
diff --git a/world/tests/test_answers.py b/world/tests/test_answers.py
index 83d3969..43162af 100644
--- a/world/tests/test_answers.py
+++ b/world/tests/test_answers.py
@@ -2,7 +2,7 @@ import unittest
 from datetime import date, datetime, timezone
 from decimal import Decimal
 
-from world.answers import revenue_per_day, segments
+from world.answers import euros, revenue_per_day, segments
 from world.company import Contact, Customer, Line, Order, State
 from world.identity import CRM, STORE
 
@@ -45,6 +45,14 @@ class RevenuePerDay(unittest.TestCase):
         found = revenue_per_day(state(orders=orders, lines=lines), {})
         self.assertEqual(found, {(date(2026, 5, 1), "guest"): (1, Decimal("0.20"))})
 
+    def test_a_voucher_is_split_over_the_lines_by_what_they_cost(self):
+        order = Order(1, None, "paid", MAY, MAY, Decimal(5))
+        lines = [Line(1, 1, "A", 1, Decimal(20), 50), Line(1, 2, "B", 1, Decimal(10), 0), Line(1, 3, "C", 1, Decimal(10), 0)]
+        found = euros(state(orders=[order], lines=lines))
+        # Of 1.666... each, the sums so far are 1.67, 3.33 and 5.
+        self.assertEqual([share for _, share in found.values()], [Decimal("1.67"), Decimal("1.66"), Decimal("1.67")])
+        self.assertEqual([amount for amount, _ in found.values()], [Decimal("8.33"), Decimal("8.34"), Decimal("8.33")])
+
     def test_the_day_is_the_one_in_berlin(self):
         late = datetime(2026, 5, 1, 22, 30, tzinfo=timezone.utc)
         found = revenue_per_day(
diff --git a/world/tests/test_company.py b/world/tests/test_company.py
index 8e96759..2d3c078 100644
--- a/world/tests/test_company.py
+++ b/world/tests/test_company.py
@@ -1,4 +1,5 @@
 import unittest
+from collections import Counter
 from datetime import datetime, timedelta, timezone
 
 from world.company import BERLIN, FIRST_DAY, days
@@ -44,6 +45,14 @@ class Company(unittest.TestCase):
         old = [o for o in now.orders.values() if o != self.first.orders.get(o.id) and o.ordered_at < FIRST_DAY]
         self.assertEqual(len(old), 25, "orders of earlier days that were cancelled")
 
+    def test_some_orders_have_a_voucher_and_none_is_free(self):
+        costs = Counter()
+        for line in self.second.lines.values():
+            costs[line.order_id] += line.quantity * line.unit_price
+        vouchers = {n: order.voucher for n, order in self.second.orders.items() if order.voucher}
+        self.assertGreater(len(vouchers), len(self.second.orders) / 20)
+        self.assertTrue(all(costs[n] >= 4 * voucher for n, voucher in vouchers.items()))
+
     def test_some_orders_have_another_date_in_utc(self):
         orders = self.second.orders.values()
         self.assertTrue([o for o in orders if o.ordered_at.date() != o.ordered_at.astimezone(BERLIN).date()])
diff --git a/world/tests/test_goods.py b/world/tests/test_goods.py
index 336a35c..6ef462c 100644
--- a/world/tests/test_goods.py
+++ b/world/tests/test_goods.py
@@ -2,10 +2,11 @@ import unittest
 from datetime import date, datetime, timedelta, timezone
 from decimal import Decimal
 
+from world.answers import split
 from world.catalogue import Product, Variant, ean
 from world.company import Line, Order, State
 from world.finance import Finance
-from world.goods import Shelf, costed, gross_margin, shipped_lines, split, stock_outs, supplier_invoices
+from world.goods import Shelf, costed, gross_margin, shipped_lines, stock_outs, supplier_invoices
 from world.payments import Payment, Payments
 from world.warehouse import Movement, Purchase, Receipt, Warehouse
 
diff --git a/world/tests/test_money.py b/world/tests/test_money.py
index b5a18c0..d7b141d 100644
--- a/world/tests/test_money.py
+++ b/world/tests/test_money.py
@@ -42,7 +42,8 @@ class OrderLines(unittest.TestCase):
         dimensions, here = Dimensions(), Customer(7, "a@example.com", "DE", zoned(NOON), postcode="10115")
         for customer in (here, Customer(7, "a@example.com", "AT", zoned(EVENING), postcode="1010")):
             dimensions.see(0, State({7: customer}, {}, {}, {}), {})
-        self.assertEqual(order_lines(bought(), dimensions), [(1, 1, DAY, 7, "DE", "10115", "HO-0001", 1, Decimal(20))])
+        right = [(1, 1, DAY, 7, "DE", "10115", "HO-0001", 1, Decimal(20), Decimal(0))]
+        self.assertEqual(order_lines(bought(), dimensions), right)
 
 
 class TheLifeOfAnOrder(unittest.TestCase):
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ImportError: cannot import name 'split' from 'world.answers'`

- [ ] **Give orders a voucher, and split it**

```diff
diff --git a/world/answers.py b/world/answers.py
index ce6e13d..ab2fa39 100644
--- a/world/answers.py
+++ b/world/answers.py
@@ -4,6 +4,7 @@ The rules are in docs/reports.md. Change them there first, then here and in proj
 """
 
 from collections import defaultdict
+from collections.abc import Iterable
 from datetime import date
 from decimal import ROUND_HALF_UP, Decimal
 
@@ -23,12 +24,45 @@ def segments(state: State, persons: dict[int, int]) -> dict[int, str]:
     return {customer: newest.get(persons[STORE + customer], "unknown") for customer in state.customers}
 
 
-def euros(line: Line) -> Decimal:
-    """What the line costs, less its discount, rounded to the cent."""
+def before_voucher(line: Line) -> Decimal:
+    """What the line costs, less its own discount, rounded to the cent."""
     exact = line.quantity * line.unit_price * (100 - line.discount_percent) / 100
     return exact.quantize(CENT, ROUND_HALF_UP)
 
 
+def split(total: Decimal, shares: Iterable[Decimal]) -> list[Decimal]:
+    """In proportion to the shares, to the cent, with nothing left over."""
+    shares = list(shares)
+    whole, until, parts = sum(shares), Decimal(0), []
+    for share in shares:
+        before = (total * until / whole).quantize(CENT, ROUND_HALF_UP)
+        until += share
+        parts.append((total * until / whole).quantize(CENT, ROUND_HALF_UP) - before)
+    return parts
+
+
+def euros(state: State) -> dict[tuple[int, int], tuple[Decimal, Decimal]]:
+    """What the customer pays for each line, and its share of the voucher, which is already taken off."""
+    of_order = defaultdict(list)
+    for line in state.lines.values():
+        of_order[line.order_id].append(line)
+    found = {}
+    for number, lines in of_order.items():
+        lines.sort(key=lambda line: line.line)
+        costs = [before_voucher(line) for line in lines]
+        for line, cost, share in zip(lines, costs, split(state.orders[number].voucher, costs)):
+            found[number, line.line] = cost - share, share
+    return found
+
+
+def of_orders(state: State) -> dict[int, Decimal]:
+    """What the customer pays for each order."""
+    amounts = defaultdict(Decimal)
+    for (number, _), (amount, _) in euros(state).items():
+        amounts[number] += amount
+    return amounts
+
+
 def revenue_per_day(state: State, persons: dict[int, int]) -> Revenue:
     """(day in Berlin, segment) -> (orders, euros)."""
     of_customer = {
@@ -36,9 +70,7 @@ def revenue_per_day(state: State, persons: dict[int, int]) -> Revenue:
         for customer, segment in segments(state, persons).items()
         if state.customers[customer].deleted_at is None
     }
-    amounts = defaultdict(Decimal)
-    for line in state.lines.values():
-        amounts[line.order_id] += euros(line)
+    amounts = of_orders(state)
     counts, revenue = defaultdict(int), defaultdict(Decimal)
     for order in state.orders.values():
         if order.status == "cancelled":
diff --git a/world/company.py b/world/company.py
index b32595e..7082b70 100644
--- a/world/company.py
+++ b/world/company.py
@@ -18,6 +18,7 @@ FIRST_DAY = datetime(2026, 7, 1, tzinfo=BERLIN)
 
 CUSTOMERS, ORDERS = 5_000, 20_000
 COUNTRIES = ["DE", "DE", "DE", "AT", "CH", "NL"]
+VOUCHERS = [Decimal(5), Decimal(10), Decimal(20)]
 SEGMENTS = ["private", "private", "private", "business", "club"]
 
 
@@ -40,6 +41,7 @@ class Order:
     status: str
     ordered_at: datetime
     updated_at: datetime
+    voucher: Decimal = Decimal(0)  # euros less for the whole order
 
 
 @dataclass(frozen=True)
@@ -126,7 +128,7 @@ def new_contact(
 
 
 def new_order(
-    rng: random.Random, number: int, customers: list[int], start: datetime, end: datetime
+    rng: random.Random, seed: int, number: int, customers: list[int], start: datetime, end: datetime
 ) -> tuple[Order, list[Line]]:
     customer = None if rng.random() < 0.15 else rng.choice(customers)
     ordered_at = moment(rng, start, end)
@@ -142,7 +144,14 @@ def new_order(
         )
         for line in range(1, rng.randint(1, 4) + 1)
     ]
-    return Order(number, customer, status, ordered_at, ordered_at), lines
+    return Order(number, customer, status, ordered_at, ordered_at, voucher(seed, number, lines)), lines
+
+
+def voucher(seed: int, number: int, lines: list[Line]) -> Decimal:
+    """One order in eight has one. It needs an order of four times its value, so nothing is ever free."""
+    dice = random.Random(f"{seed} voucher {number}")
+    value = dice.choice(VOUCHERS) if dice.random() < 0.125 else Decimal(0)
+    return value if sum(line.quantity * line.unit_price for line in lines) >= 4 * value else Decimal(0)
 
 
 def first_state(rng: random.Random, seed: int) -> State:
@@ -156,7 +165,7 @@ def first_state(rng: random.Random, seed: int) -> State:
     contacts = {n: new_contact(rng, seed, n, customers[c], OPENED, FIRST_DAY) for n, c in about.items()}
     orders, lines = {}, {}
     for n in range(1, ORDERS + 1):
-        add_order(orders, lines, new_order(rng, n, list(customers), OPENED, FIRST_DAY))
+        add_order(orders, lines, new_order(rng, seed, n, list(customers), OPENED, FIRST_DAY))
     return State(customers, orders, lines, contacts, about)
 
 
@@ -194,7 +203,7 @@ def next_state(rng: random.Random, seed: int, before: State, number: int) -> Sta
     for n in rng.sample([n for n, order in orders.items() if order.status != "cancelled"], 25):
         orders[n] = replace(orders[n], status="cancelled", updated_at=moment(rng, start, end))
     for n in range(len(orders) + 1, len(orders) + 41):
-        add_order(orders, lines, new_order(rng, n, list(customers), start, end))
+        add_order(orders, lines, new_order(rng, seed, n, list(customers), start, end))
     return State(customers, orders, lines, contacts, about)
 
 
diff --git a/world/goods.py b/world/goods.py
index 1549079..78d49fa 100644
--- a/world/goods.py
+++ b/world/goods.py
@@ -4,12 +4,11 @@ By the rules in docs/reports.md, but piece by piece and day by day, where the mo
 """
 
 from collections import defaultdict, deque
-from collections.abc import Iterable
 from dataclasses import dataclass, field
 from datetime import date, datetime, timedelta, timezone
 from decimal import ROUND_HALF_UP, Decimal
 
-from world.answers import CENT, euros
+from world.answers import CENT, euros, split
 from world.catalogue import Product, ean
 from world.company import BERLIN, State
 from world.finance import Finance, rate
@@ -161,17 +160,6 @@ def stock_outs(stock: list[tuple]) -> list[tuple]:
     return rows + [(item, first, last, (last - first).days + 1, True) for item, first in open_runs.items()]
 
 
-def split(total: Decimal, shares: Iterable[Decimal]) -> list[Decimal]:
-    """In proportion to the shares, to the cent, with nothing left over."""
-    shares = list(shares)
-    whole, until, parts = sum(shares), Decimal(0), []
-    for share in shares:
-        before = cents(total * until / whole)
-        until += share
-        parts.append(cents(total * until / whole) - before)
-    return parts
-
-
 def shipped_lines(state: State, movements: list[Costed], freight: list[tuple]) -> list[tuple]:
     of_order = defaultdict(list)
     for line in state.lines.values():
@@ -183,12 +171,12 @@ def shipped_lines(state: State, movements: list[Costed], freight: list[tuple]) -
     charged = defaultdict(Decimal)
     for _, tracking, _, amount in freight:
         charged[int(tracking[1:])] += amount
-    rows = []
+    rows, paid = [], euros(state)
     for number, lines in of_order.items():
         lines.sort(key=lambda line: line.line)
         if not moved[number, ean(lines[0].sku), "ship"]:
             continue
-        amounts = [euros(line) for line in lines]
+        amounts = [paid[number, line.line][0] for line in lines]
         parts = split(charged[number], amounts) if number in charged else [None] * len(lines)
         for line, amount, part in zip(lines, amounts, parts):
             out = moved[number, ean(line.sku), "ship"].popleft()
diff --git a/world/money.py b/world/money.py
index c2fbb6f..a36e2e5 100644
--- a/world/money.py
+++ b/world/money.py
@@ -5,7 +5,7 @@ from dataclasses import dataclass
 from datetime import date, datetime, timezone
 from decimal import ROUND_HALF_UP, Decimal
 
-from world.answers import CENT, euros
+from world.answers import CENT, euros, of_orders
 from world.billing import Billing
 from world.company import BERLIN, State
 from world.dimensions import ALWAYS, Dimensions, accounts
@@ -57,14 +57,17 @@ def order_lines(state: State, dimensions: Dimensions) -> list[tuple]:
     homes = defaultdict(list)
     for customer, (country, postcode, _), since, *_ in dimensions.customers.rows():
         homes[customer].append((since, country, postcode))
-    rows = []
+    rows, amounts = [], euros(state)
     for line in state.lines.values():
         order = state.orders[line.order_id]
         then = in_utc(order.ordered_at)
         lived = [home for home in homes[order.customer_id] if home[0] <= then] or [(ALWAYS, None, None)]
         _, country, postcode = max(lived, key=lambda home: home[0])
         day = order.ordered_at.astimezone(BERLIN).date()
-        rows.append((order.id, line.line, day, order.customer_id, country, postcode, line.sku, line.quantity, euros(line)))
+        rows.append(
+            (order.id, line.line, day, order.customer_id, country, postcode, line.sku, line.quantity)
+            + amounts[order.id, line.line]
+        )
     return rows
 
 
@@ -72,9 +75,7 @@ def orders(state: State, payments: Payments, events: list[tuple]) -> list[tuple]
     """`events` are those of the carrier. The number of a parcel has that of its order."""
     happened = {(int(tracking[1:]), code): time for tracking, time, code in events}
     paid = {(payment.order_id, payment.kind): payment for payment in payments.all}
-    amounts = defaultdict(Decimal)
-    for line in state.lines.values():
-        amounts[line.order_id] += euros(line)
+    amounts = of_orders(state)
     rows = []
     for order in state.orders.values():
         sent, delivered, returned = (happened.get((order.id, code)) for code in ("PUP", "DLV", "RET"))
diff --git a/world/payments.py b/world/payments.py
index b760e29..331610a 100644
--- a/world/payments.py
+++ b/world/payments.py
@@ -1,11 +1,10 @@
 """The money of the store: what customers paid, and what they got back."""
 
-from collections import defaultdict
 from dataclasses import astuple, dataclass, field
 from datetime import date, datetime, timezone
 from decimal import Decimal
 
-from world.answers import euros
+from world.answers import of_orders
 from world.carrier import journey
 from world.company import BERLIN, State
 
@@ -27,9 +26,7 @@ class Payments:
 
     def work(self, days: list[date], before: State | None, now: State) -> list[Payment]:
         """What was paid on these days. An order is paid back once, for what happened first."""
-        amounts = defaultdict(Decimal)
-        for line in now.lines.values():
-            amounts[line.order_id] += euros(line)
+        amounts = of_orders(now)
         old, wanted = before.orders if before else {}, set(days)
         sales, refunds = [], []
         for order in now.orders.values():
diff --git a/world/store.py b/world/store.py
index afc36dd..febc04e 100644
--- a/world/store.py
+++ b/world/store.py
@@ -16,7 +16,7 @@ CREATE TABLE customers (
 );
 CREATE TABLE orders (
   id bigint PRIMARY KEY, customer_id bigint, status text NOT NULL,
-  ordered_at timestamp NOT NULL, updated_at timestamp NOT NULL
+  ordered_at timestamp NOT NULL, updated_at timestamp NOT NULL, voucher numeric(10, 2) NOT NULL
 );
 CREATE TABLE order_lines (
   order_id bigint, line integer, sku text NOT NULL, quantity integer NOT NULL,
```

- [ ] **See them pass, but not the models**

Run: `./testbed test`
Expected: `Ran 123 tests`, `OK`

Run: `./testbed run`
Expected: exit code 1. pqflow itself fails on day 0, as the models don't know the voucher: `✗ sql  orders_are_paid_and_refunded_once  2225 failing rows`

- [ ] **Split it in SQL**

`project/models/staging/stg_store_order_lines.sql`:

```sql
-- What the customer pays for a line: less its own discount, and less its share of the voucher for the whole order. Rounding the
-- sum so far, and not each share, uses up the voucher to the cent.
WITH lines AS (
  SELECT
    order_id, line, sku, quantity,
    CAST(round(quantity * unit_price * (100 - discount_percent) / 100, 2) AS DECIMAL(12, 2)) AS cost
  FROM store_order_lines
), summed AS (
  SELECT
    l.*, o.voucher,
    sum(l.cost) OVER (PARTITION BY l.order_id ORDER BY l.line) AS until,
    sum(l.cost) OVER (PARTITION BY l.order_id) AS total
  FROM lines l
  JOIN store_orders o ON o.id = l.order_id
), shared AS (
  SELECT
    *,
    CAST(round(voucher * until / total, 2) - round(voucher * (until - cost) / total, 2) AS DECIMAL(12, 2)) AS share
  FROM summed
)
SELECT order_id, line, sku, quantity, CAST(cost - share AS DECIMAL(12, 2)) AS amount, share AS voucher FROM shared
```

```diff
diff --git a/project/models/facts/fct_order_lines.sql b/project/models/facts/fct_order_lines.sql
index 31021e4..9b86d12 100644
--- a/project/models/facts/fct_order_lines.sql
+++ b/project/models/facts/fct_order_lines.sql
@@ -7,7 +7,7 @@ WITH orders AS (
     CAST(ordered_at AT TIME ZONE 'Europe/Berlin' AS DATE) AS day
   FROM stg_store_orders
 )
-SELECT l.order_id, l.line, o.day, o.customer_id, c.country, c.postcode, l.sku, l.quantity, l.amount
+SELECT l.order_id, l.line, o.day, o.customer_id, c.country, c.postcode, l.sku, l.quantity, l.amount, l.voucher
 FROM stg_store_order_lines l
 JOIN orders o ON o.order_id = l.order_id
 LEFT JOIN dim_customer c
```

`project/data_tests/vouchers_are_used_up.sql`:

```sql
-- The shares of the lines are the voucher, to the cent.
SELECT o.id, o.voucher, l.voucher AS shared
FROM store_orders o
JOIN (SELECT order_id, sum(voucher) AS voucher FROM stg_store_order_lines GROUP BY order_id) l ON l.order_id = o.id
WHERE l.voucher <> o.voucher
```

- [ ] **See everything pass**

Run: `./testbed run`
Expected: `Everything is right`

- [ ] **Commit**

```bash
git add docs/reports.md world project && git commit -m "feat: add vouchers, split over the lines of an order to the cent"
```

### Task 3: The rules of earning, and the right answers

- [ ] **Write the rules**

```diff
diff --git a/docs/reports.md b/docs/reports.md
index f34134f..5c1ca00 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -108,6 +111,26 @@ first that fits:
 
 `booked twice` and `digits swapped` are guesses from the numbers. The generator knows which mistakes were really made, and `./testbed run` compares.
 
+## Earned revenue
+
+A membership is paid at the start and earned day by day. Until then the money is **deferred**: the company owes it in membership.
+
+**`fct_earned_revenue`**: one row per `document` (an invoice or a refund of billing) and day that it is for, also days to come.
+
+| What | Rule |
+|---|---|
+| Days | From `first_day` to the last day of the period, all alike. An invoice says from when it is: after an upgrade that is the day the upgrade counts from |
+| A refund | It takes back what the days that are left would have earned, so it is spread over them, below zero. Billing doesn't say from when. After a downgrade it is the day that the change counts from, else the day of the refund, in Berlin |
+| `euros` | At the rate of the day on which the document was made, also for the days after it. No cent gets lost: the sum so far is rounded, half a cent away from zero, and a day has the difference to the day before |
+| Dated back | What is for days before the document was made counts on the day it was made. So **no day that is over changes** |
+
+A monthly membership that is cancelled isn't refunded, and is earned to the end of its period.
+
+**`rep_deferred_revenue`**: one row per day, up to the last day with a payment. `deferred` is all that was `billed` and `refunded` (below zero) so far, less
+all that was `earned`.
+
+**`rep_revenue_to_come`**: one row per month, with what the days after that will earn if nobody changes or leaves. Together it is what is `deferred` now.
+
 ## Goods
 
 **What a piece costs.** What the order to the supplier says, in euros at the rate of the day on which the box came, rounded to four decimals. A higher
```

- [ ] **Write the tests**

`world/tests/test_earned.py`:

```python
import unittest
from datetime import date, datetime
from decimal import Decimal

from world.billing import Billing, Invoice, Refund
from world.earned import right

MARCH, LAST = date(2026, 3, 10), date(2026, 3, 11)


def billing(*documents: Invoice | Refund, since: date = LAST) -> Billing:
    found = Billing(1)
    for document in documents:
        if isinstance(document, Invoice):
            found.invoices[document.id] = document
        else:
            found.refunds[document.id], found.refunded_from[document.id] = document, since
    return found


def invoice(cents: int = 1000, made: date = MARCH, start: date = MARCH, end: date = date(2026, 3, 13)) -> Invoice:
    return Invoice("in_1", "mem_1", cents, "EUR", start, end, datetime(made.year, made.month, made.day, 10))


def refund(cents: int) -> Refund:
    return Refund("re_1", "in_1", cents, "cancelled", datetime(2026, 3, 11, 10))


def per_day(found: dict[str, list[tuple]]) -> list[Decimal]:
    return [euros for *_, euros in found["fct_earned_revenue"]]


class EarnedRevenue(unittest.TestCase):
    def test_a_period_is_earned_to_the_cent(self):
        self.assertEqual(per_day(right(LAST, billing(invoice()))), [Decimal("3.33"), Decimal("3.34"), Decimal("3.33")])

    def test_half_a_cent_is_rounded_up(self):
        found = per_day(right(LAST, billing(invoice(162, end=date(2026, 3, 22)))))
        # 0.81 after six days, and 0.945 after seven.
        self.assertEqual((sum(found[:6]), sum(found[:7])), (Decimal("0.81"), Decimal("0.95")))

    def test_what_is_dated_back_is_made_up_for_on_the_day_it_was_made(self):
        found = right(LAST, billing(invoice(start=date(2026, 3, 8), end=date(2026, 3, 12))))
        self.assertEqual(per_day(found), [Decimal("7.50"), Decimal("2.50")])

    def test_what_is_made_after_its_period_is_earned_at_once(self):
        found = right(LAST, billing(invoice(start=date(2026, 3, 1), end=date(2026, 3, 5))))
        self.assertEqual(per_day(found), [Decimal(10)])

    def test_after_a_refund_of_the_rest_nothing_is_deferred(self):
        found = right(LAST, billing(invoice(), refund(667)))
        self.assertEqual(
            found["rep_deferred_revenue"],
            [
                (MARCH, Decimal(10), Decimal(0), Decimal("3.33"), Decimal("6.67")),
                (LAST, Decimal(0), Decimal("-6.67"), Decimal(0), Decimal(0)),
            ],
        )
        self.assertEqual(found["rep_revenue_to_come"], [(date(2026, 3, 1), Decimal(0))])

    def test_what_is_deferred_is_still_to_come(self):
        found = right(LAST, billing(invoice()))
        self.assertEqual(found["rep_deferred_revenue"][-1][-1], Decimal("3.33"))
        self.assertEqual(found["rep_revenue_to_come"], [(date(2026, 3, 1), Decimal("3.33"))])
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.earned'`

- [ ] **Follow the rules in Python**

```diff
diff --git a/world/billing.py b/world/billing.py
index c9d2202..12524f3 100644
--- a/world/billing.py
+++ b/world/billing.py
@@ -68,6 +68,7 @@ class Billing:
     invoices: dict[str, Invoice] = field(default_factory=dict)
     refunds: dict[str, Refund] = field(default_factory=dict)
     about: dict[str, int] = field(default_factory=dict)  # the customer of a membership, which billing doesn't know
+    refunded_from: dict[str, date] = field(default_factory=dict)  # by refund, which day it counts from. Billing doesn't say
     last_invoice: dict[str, Invoice] = field(default_factory=dict)  # by membership, for a whole period
 
     def work(self, days: list[date], now: State) -> None:
@@ -130,7 +131,7 @@ class Billing:
         if difference > 0:
             self.charge(membership, difference, since, invoice.period_end, created_at)
         elif difference < 0:
-            self.refund(invoice, -difference, "downgrade", created_at)
+            self.refund(invoice, -difference, "downgrade", since, created_at)
 
     def leave(self, rng: random.Random, membership: Membership, day: date) -> None:
         """Who paid for a year gets the rest back."""
@@ -139,10 +140,11 @@ class Billing:
         invoice = self.last_invoice[membership.id]
         rest = part(PLANS[membership.plan][0], day, invoice)
         if membership.plan.endswith("yearly") and rest > 0:
-            self.refund(invoice, rest, "cancelled", ended_at)
+            self.refund(invoice, rest, "cancelled", day, ended_at)
 
-    def refund(self, invoice: Invoice, cents: int, reason: str, created_at: datetime) -> None:
+    def refund(self, invoice: Invoice, cents: int, reason: str, since: date, created_at: datetime) -> None:
         key = f"re_{len(self.refunds) + 1:05}"
+        self.refunded_from[key] = since
         self.refunds[key] = Refund(key, invoice.id, cents, reason, created_at)
 
     def right(self) -> dict[str, list[tuple]]:
```

`world/earned.py`:

```python
"""The right rows about memberships that are paid at once and earned day by day, by the rules in docs/reports.md.

It goes through the calendar and keeps what is still owed for each document, where the model spreads each document at once.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT
from world.billing import Billing
from world.company import BERLIN
from world.money import in_euro

NOTHING = Decimal("0.00")


@dataclass
class Document:
    """An invoice, or a refund with an amount below zero."""

    id: str
    membership_id: str
    made_on: date
    first_day: date
    period_end: date  # the first day after it
    euros: Decimal
    earned: Decimal = NOTHING

    def earn(self, day: date) -> Decimal:
        """What counts on this day: all that should be earned by its end, less what was earned before."""
        until, whole = (day - self.first_day).days + 1, (self.period_end - self.first_day).days
        # Divided last: a third times three is less than one, and half a cent would be rounded down.
        due = (self.euros * min(until, whole) / whole).quantize(CENT, ROUND_HALF_UP)
        earned, self.earned = due - self.earned, due
        return earned


def right(today: date, billing: Billing) -> dict[str, list[tuple]]:
    found = documents(billing)
    rows = earned(found)
    return {
        "fct_earned_revenue": rows,
        "rep_deferred_revenue": deferred(today, found, rows),
        "rep_revenue_to_come": to_come(today, rows),
    }


def documents(billing: Billing) -> list[Document]:
    """The generator knows from when a refund counts. The model has to find it out."""
    found = []
    for i in billing.invoices.values():
        found.append((i.id, i.membership_id, i.created_at, i.period_start, i.period_end, i.cents, i.currency))
    for r in billing.refunds.values():
        i = billing.invoices[r.invoice_id]
        found.append((r.id, i.membership_id, r.created_at, billing.refunded_from[r.id], i.period_end, -r.cents, i.currency))
    made = []
    for key, membership, created_at, first_day, period_end, cents, currency in found:
        day = created_at.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()
        euros = in_euro(billing.seed, day, Decimal(cents) / 100, currency)
        made.append(Document(key, membership, day, first_day, period_end, euros))
    return made


def earned(found: list[Document]) -> list[tuple]:
    """Up to the last day of every period, also those to come."""
    starting = defaultdict(list)
    for document in found:
        starting[max(document.first_day, document.made_on)].append(document)
    rows, running, day = [], [], min(starting)
    while running or day <= max(starting):
        # What was made after its period counts on that one day.
        running = [document for document in running if document.period_end > day] + starting[day]
        rows += [(d.id, d.membership_id, d.first_day, day, d.earn(day)) for d in running]
        day += timedelta(days=1)
    return rows


def deferred(today: date, found: list[Document], rows: list[tuple]) -> list[tuple]:
    days = defaultdict(lambda: [NOTHING] * 3)
    for document in found:
        days[document.made_on][document.euros < 0] += document.euros
    for *_, day, euros in rows:
        if day <= today:
            days[day][2] += euros
    result, owed = [], NOTHING
    for day, (billed, refunded, of_day) in sorted(days.items()):
        owed += billed + refunded - of_day
        result.append((day, billed, refunded, of_day, owed))
    return result


def to_come(today: date, rows: list[tuple]) -> list[tuple]:
    months = defaultdict(Decimal)
    for *_, day, euros in rows:
        if day > today:
            months[day.replace(day=1)] += euros
    return list(months.items())
```

- [ ] **See them pass**

Run: `./testbed test`
Expected: `Ran 129 tests`, `OK`

- [ ] **Commit**

```bash
git add docs/reports.md world && git commit -m "feat: work out the right earned and deferred revenue"
```

### Task 4: The models, compared row by row

- [ ] **Compare them first**

```diff
diff --git a/check/play.py b/check/play.py
index 45a5660..4c44d0d 100644
--- a/check/play.py
+++ b/check/play.py
@@ -15,7 +15,7 @@ from pathlib import Path
 import duckdb
 import psycopg
 
-from world import company, goods, identity, money, store, support
+from world import company, earned, goods, identity, money, store, support
 from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.billing import Billing, BillingApi
@@ -198,6 +198,7 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             right |= money.right(today, now, dimensions, payments, events, billing.billing, ledger)
             freight = files.right["stg_freight_charges"]
             right |= goods.right(now, databases.warehouse, ledger, payments, freight, databases.products)
+            right |= earned.right(today, billing.billing)
             for model, rows in right.items():
                 found = from_parquet(model)
                 good &= is_right(model, rows, with_days(found, starts) if model == "dim_product" else found)
```

- [ ] **See it fail**

Run: `./testbed run`
Expected: it stops on day 0, as there is no `fct_earned_revenue.parquet`

- [ ] **Follow the rules in SQL**

`project/models/facts/fct_earned_revenue.sql`:

```sql
-- Memberships are paid at the start and earned day by day. Every invoice and every refund is spread over the days that it is for,
-- in euros at the rate of the day it was made. What is for days before that counts on that day, so no day that is over changes.
WITH documents AS (
  SELECT invoice_id AS document, membership_id, period_start AS first_day, period_end FROM stg_membership_invoices
  UNION ALL
  -- A refund doesn't say from when it counts. After a downgrade that is in the change made at the same second.
  SELECT
    r.refund_id,
    i.membership_id,
    CAST(coalesce(c.effective_at, r.created_at) AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE),
    i.period_end
  FROM stg_refunds r
  JOIN stg_membership_invoices i ON i.invoice_id = r.invoice_id
  LEFT JOIN stg_plan_changes c
    ON r.reason = 'downgrade' AND c.membership_id = i.membership_id AND c.created_at = r.created_at
), priced AS (
  SELECT d.*, p.day AS made_on, p.euros, d.period_end - d.first_day AS days
  FROM documents d
  JOIN fct_payments p ON p.payment_id = d.document AND p.system = 'billing'
), spread AS (
  SELECT
    document, membership_id, first_day, days, euros,
    CAST(unnest(generate_series(
      greatest(first_day, made_on), greatest(period_end - 1, made_on), INTERVAL '1 day'
    )) AS DATE) AS day
  FROM priced
), earned AS (
  SELECT
    *,
    round(euros * least(day - first_day + 1, days) / days, 2) AS until
  FROM spread
)
SELECT
  document, membership_id, first_day, day,
  CAST(until - coalesce(lag(until) OVER (PARTITION BY document ORDER BY day), 0) AS DECIMAL(12, 2)) AS euros
FROM earned
```

`project/models/reports/rep_deferred_revenue.sql`:

```sql
-- What members paid, what of it was earned, and what the company still owes them in membership.
-- The names in the second part look useless, but pqflow stops without them: case E17.
WITH amounts AS (
  SELECT day, kind, euros, 0 AS earned FROM fct_payments WHERE system = 'billing'
  UNION ALL
  SELECT day, 'earned' AS kind, 0 AS euros, euros AS earned FROM fct_earned_revenue WHERE day <= (SELECT max(day) FROM fct_payments)
), days AS (
  SELECT
    day,
    CAST(coalesce(sum(euros) FILTER (WHERE kind = 'memberships'), 0) AS DECIMAL(14, 2)) AS billed,
    CAST(coalesce(sum(euros) FILTER (WHERE kind = 'membership refunds'), 0) AS DECIMAL(14, 2)) AS refunded,
    CAST(sum(earned) AS DECIMAL(14, 2)) AS earned
  FROM amounts
  GROUP BY day
)
SELECT
  day, billed, refunded, earned,
  CAST(sum(billed + refunded - earned) OVER (ORDER BY day) AS DECIMAL(14, 2)) AS deferred
FROM days
```

`project/models/reports/rep_revenue_to_come.sql`:

```sql
-- When the deferred revenue will be earned, if nobody changes or leaves.
SELECT CAST(date_trunc('month', day) AS DATE) AS month, CAST(sum(euros) AS DECIMAL(14, 2)) AS euros
FROM fct_earned_revenue
WHERE day > (SELECT max(day) FROM fct_payments)
GROUP BY 1
```

`project/data_tests/every_membership_is_earned_to_the_cent.sql`:

```sql
-- Each invoice and refund is spread whole, over all its days.
SELECT p.payment_id, p.euros, e.euros AS earned
FROM fct_payments p
LEFT JOIN (SELECT document, sum(euros) AS euros FROM fct_earned_revenue GROUP BY document) e ON e.document = p.payment_id
WHERE p.system = 'billing' AND e.euros IS DISTINCT FROM p.euros
```

`project/data_tests/deferred_revenue_will_be_earned.sql`:

```sql
-- What is deferred at the end of the last day is what the months to come have.
SELECT *
FROM (SELECT deferred FROM rep_deferred_revenue ORDER BY day DESC LIMIT 1) d
CROSS JOIN (SELECT sum(euros) AS to_come FROM rep_revenue_to_come) c
WHERE d.deferred IS DISTINCT FROM c.to_come
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index f4145a2..6607e12 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -221,6 +221,11 @@ average_cost = ["not_null"]
 [tests.fct_daily_stock]
 quantity = [{ range = { min = 0 } }]
 
+[tests.fct_earned_revenue]
+document = ["not_null"]
+first_day = ["not_null"]
+euros = ["not_null"]
+
 [tests.rep_supplier_invoices]
 invoice = ["not_null", "unique"]
 
```

- [ ] **See everything pass**

Run: `./testbed run`
Expected, with exit code 0 (the times differ, and by a few also the number of requests to support):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 18615 payments, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 15642 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.6s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.1s
  ✓ python fetch_messages.py ../.work/prepared/messages  4.9s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  4.6s
    the CRM sent 4025 of 4025 contacts, billing was asked 23 times
  ✓ skipped: nothing
  ✓ pqflow test  1.7s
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
  ✓ customer_identity: 8,952 pairs of the same person, 775 missed, 136 wrong
  ✓ rep_revenue_per_day: 2,701 rows, 0 different
  ✓ published: 2,701 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  2.3s
  ✓ skipped: dim_date, stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,701 rows, 0 different
Day 1: 35 customers, 65 orders, 84 order_lines, 56 payments, 7 products, 73 movements, 5 receipts, 1 items out of stock, 46 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
    support was asked 9 times for 1094 tickets
  ✓ pqflow run --test --results ../.work/results.json  4.4s
    the CRM sent 31 of 4035 contacts, billing was asked 11 times
  ✓ skipped: dim_date, stg_budget
  ✓ pqflow test  1.7s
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
  ✓ customer_identity: 8,999 pairs of the same person, 777 missed, 138 wrong
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  2.5s
  ✓ skipped: dim_date, stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
Everything is right, after 56s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 224,641 rows in `fct_earned_revenue` and 13 in `rep_revenue_to_come` at the end

- [ ] **Commit**

```bash
git add project check/play.py && git commit -m "feat: add earned and deferred revenue of memberships"
```

### Task 5: Does it notice a mistake? And the documentation

Make each change, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **Each share of a voucher is rounded on its own.** In `stg_store_order_lines.sql`, `CAST(round(voucher * cost / total, 2) AS DECIMAL(12, 2)) AS share`. Expected: pqflow itself fails on day 0, before anything is compared: `✗ sql  vouchers_are_used_up  331 failing rows`
- [ ] **A refund counts from the day it was made, also after a downgrade that is dated back.** In `fct_earned_revenue.sql`, `r.created_at` instead of `coalesce(c.effective_at, r.created_at)`. Expected: `fct_earned_revenue: 218,712 rows, 31078 different`, and more in the two reports
- [ ] **What is dated back changes days that are over.** In `fct_earned_revenue.sql`, `first_day, greatest(period_end - 1, made_on)` instead of `greatest(first_day, made_on), greatest(period_end - 1, made_on)`. Expected: `fct_earned_revenue: 218,712 rows, 1552 different`

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index 3a61a1f..4081094 100644
--- a/README.md
+++ b/README.md
@@ -4,7 +4,7 @@ A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://gith
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
 its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
-54 models, six of them reports.
+57 models, eight of them reports.
 
 You need Docker and nothing else:
 
@@ -47,6 +47,7 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/identity.py` | which records are the same person, by those rules and in truth |
 | `world/payments.py` | what customers paid the store, and what they got back |
 | `world/money.py` | the right facts about orders, payments and the ledger, and the two reports on them |
+| `world/earned.py` | the right earned and deferred revenue of the memberships, day by day |
 | `world/goods.py` | the right costs, stock, margin and supplier invoices, piece by piece and day by day |
 | `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 129 tests`, `OK`; `56 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop.** Step 5 is complete. Step 6 gets a plan of its own

```bash
git add README.md && git commit -m "docs: describe the vouchers and the earned revenue"
```
