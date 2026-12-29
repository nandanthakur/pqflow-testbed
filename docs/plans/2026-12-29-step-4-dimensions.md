# Step 4, part 2: how it was then

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Customers and products have a history, the accounts a tree, the company a calendar and each day an exchange rate. `./testbed run` compares all of them row by row with the right answers, and six more requirements get a measured result.

**Architecture:** Customers now move and products change their category. Two models keep what the sources forget, and `dim_customer` and `dim_product` make versions of it. The account tree, the calendar and the daily rates are built from what is there already. `world/dimensions.py` follows the same rules in plain Python: it sees the company every evening, and works out holidays from the date of Easter instead of reading the list.

**Tech stack:** as before. No new server, package or download.

**Design:** [design.md](../design.md). This is the second of the two parts of step 4, and completes it.

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 97 tests pass, and `./testbed run` takes about
40 seconds. All models are right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| Model | A row is | Rows on day 0 | On day 1 |
|---|---|---|---|
| `customer_history` | a customer as the store had them at some time: the only copy | 5,000 | 5,035 |
| `dim_customer` | a customer while they lived somewhere | 5,000 | 5,025 |
| `product_sightings` | an item as a run saw it: the only copy | 400 for each run | |
| `dim_product` | an item while it had a category and a price | 400 | 410 |
| `dim_account` | an account with its place in the tree | 13 | 13 |
| `dim_date` | a day of the company's years 2025 and 2026 | 735 | 735 |
| `fx_daily` | a currency on a day, weekends too | 1,647 | 1,650 |

On day 1, ten customers move, ten only have a new phone, which must not make a version, and a product gets another category.

## What the prototype found

- **A source without a change time (C02) has a way round after all**, so it is a workaround now and no longer a gap: keep the whole
  source at each run, and look for the changes in a second model. The price is 400 rows for each run, and a time that is that of the run.
- **A trap in that way round.** As an ordinary appended model, `--full-refresh` replaces the whole history by what is there today, without a word. With
  `keep_history` it doesn't, so the model sets that only for protection.
- **History of some columns only (C03) needs a second model.** pqflow makes a version for every new change time, also when only the phone is new.
- **Four requirements work in the obvious way**: C01, C04, C07 and D01. Of C04 nobody knew.
- **The example in pqflow's documentation loses orders** that are older than the first version of their customer: they find none. Here that would
  be 8,576 of 17,125. It is that many because the generator gives orders to customers of any age, but any history that begins with the first run has
  the problem. So the first version counts from 1900 on.
- **The second calculation found a real mistake in the first draft**: New Year 2027 was missing in the list of holidays.

## To review

| Decision | Choice | Why |
|---|---|---|
| **The published report changes** | `rep_revenue_per_day` takes the segment of the same person, and no longer of the same email address | It is what part 1 was for. On day 1, 1,275 orders fewer have the segment `unknown`: 5,574 instead of 6,849. The price: the few wrong matches count too |
| `dim_customer` has several rows for a customer | whoever wants today's asks for `is_current` | It is what step 5 needs, to know where somebody lived when they ordered |
| Holidays | a CSV file with those of the whole country, for Germany, Austria and Switzerland | It is how a project keeps such a list (B07). Those of single regions are left out |
| Calendar | two years, 2025 and 2026 | There is no data from other years. 2026 has 53 weeks, which is the hard case |
| Rates | go on for three days after the newest | A Saturday needs one before the Monday comes |
| Deleted customers | stay in `dim_customer`, marked | Their orders are still there. Erasing people is step 7 |

## Files

| File | Does |
|---|---|
| `gaps/C01.toml`, `C02`, `C03`, `C04`, `C07`, `D01` | the small cases |
| `world/company.py`, `world/catalogue.py` | people move, products change category |
| `world/dimensions.py` | the right rows of the five dimensions |
| `world/answers.py` | the segment by person |
| `project/models/conformed/`, `project/seeds/holidays.csv` | 6 new models, and a new `dim_customer` |
| `project/data_tests/` | 2 tests in SQL |
| `check/play.py` | compares them |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: Six small cases

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-4-dimensions.md && git commit -m "docs: add the plan for history, trees, the calendar and rates"
```

- [ ] **Write the cases**

`gaps/C01.toml`:

```toml
# The source has only the newest city, and says when it changed. The city before has to stay.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed
-- pqflow: unique_key=id
-- pqflow: keep_history=true
SELECT id, city, changed FROM customers
'''
right = [
  ["1", "Berlin", "2026-01-01 00:00:00", "2026-01-01 00:00:00", "2026-03-01 00:00:00"],
  ["1", "Hamburg", "2026-03-01 00:00:00", "2026-03-01 00:00:00", "NULL"],
]

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,city,changed
1,Berlin,2026-01-01T00:00:00
'''

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,city,changed
1,Hamburg,2026-03-01T00:00:00
'''
```

`gaps/C02.toml`:

```toml
# The catalogue doesn't say when a product changed, so only its values can. The right rows of the obvious way aren't here, as
# they would have the time of the run: when it stops failing, write them down.
# The detour keeps the whole catalogue of each run, and a second model drops what is the same as in the run before.
# keep_history is there only so that --full-refresh doesn't throw the earlier runs away.

[obvious]
config = '''
output_dir = "out"

[sources]
products = "data/products.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: unique_key=id
-- pqflow: keep_history=true
SELECT id, category FROM products
'''
error = "is incremental but sets no updated_at column"

[[obvious.day]]
[obvious.day.files]
"data/products.csv" = '''
id,category
1,tents
'''

[[obvious.day]]
[obvious.day.files]
"data/products.csv" = '''
id,category
1,camping
'''

[detour]
config = '''
output_dir = "out"

[sources]
products = "data/products.csv"
'''
model = '''
WITH seen AS (SELECT *, lag(category) OVER (PARTITION BY id ORDER BY seen_at) AS category_before FROM sightings)
SELECT id, category, lead(seen_at) OVER (PARTITION BY id ORDER BY seen_at) IS NULL AS is_current
FROM seen
WHERE category IS DISTINCT FROM category_before
'''
right = [
  ["1", "tents", "false"],
  ["1", "camping", "true"],
  ["2", "stoves", "true"],
]

[[detour.day]]
[detour.day.files]
"models/sightings.sql" = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=seen_at
-- pqflow: unique_key=id
-- pqflow: keep_history=true
SELECT now() AS seen_at, id, category FROM products
'''
"data/products.csv" = '''
id,category
1,tents
2,stoves
'''

[[detour.day]]
[detour.day.files]
"data/products.csv" = '''
id,category
1,camping
2,stoves
'''
```

`gaps/C03.toml`:

```toml
# The city has a history. The phone hasn't: a new one is no new version, and counts for the old versions too.
# With all columns in one model, each new phone is a version of its own. The detour is a second model that joins the versions
# with the same city, and takes the phone from the newest.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"
'''
model = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed
-- pqflow: unique_key=id
-- pqflow: keep_history=["city"]
SELECT id, city, phone, changed FROM customers
'''
error = "keep_history must be true or false"
right = [
  ["1", "Berlin", "333", "2026-01-01 00:00:00", "2026-03-01 00:00:00"],
  ["1", "Hamburg", "333", "2026-03-01 00:00:00", "NULL"],
]

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,city,phone,changed
1,Berlin,111,2026-01-01T00:00:00
'''

[detour]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"
'''
model = '''
WITH versions AS (
  SELECT *, lag(city) OVER (PARTITION BY id ORDER BY changed) AS city_before FROM history
), now AS (SELECT id, phone FROM history WHERE valid_to IS NULL)
SELECT v.id, v.city, n.phone, v.changed AS valid_from, lead(v.changed) OVER (PARTITION BY v.id ORDER BY v.changed) AS valid_to
FROM versions v JOIN now n ON n.id = v.id
WHERE v.city IS DISTINCT FROM v.city_before
'''
right = [
  ["1", "Berlin", "333", "2026-01-01 00:00:00", "2026-03-01 00:00:00"],
  ["1", "Hamburg", "333", "2026-03-01 00:00:00", "NULL"],
]

[[detour.day]]
[detour.day.files]
"models/history.sql" = '''
-- pqflow: materialized=incremental
-- pqflow: updated_at=changed
-- pqflow: unique_key=id
-- pqflow: keep_history=true
SELECT id, city, phone, changed FROM customers
'''
"data/customers.csv" = '''
id,city,phone,changed
1,Berlin,111,2026-01-01T00:00:00
'''

[[detour.day]]
[detour.day.files]
"data/customers.csv" = '''
id,city,phone,changed
1,Berlin,222,2026-02-01T00:00:00
'''

[[detour.day]]
[detour.day.files]
"data/customers.csv" = '''
id,city,phone,changed
1,Hamburg,333,2026-03-01T00:00:00
'''
```

`gaps/C04.toml`:

```toml
# An order names customer 2 before the customer is there. Until then the customer has a placeholder, which then goes away.

[obvious]
config = '''
output_dir = "out"

[sources]
customers = "data/customers.csv"
orders = "data/orders.csv"
'''
model = '''
SELECT id, city, false AS is_placeholder FROM customers
UNION ALL
SELECT DISTINCT o.customer, 'unknown', true FROM orders o LEFT ANTI JOIN customers c ON c.id = o.customer
'''
right = [
  ["1", "Berlin", "false"],
  ["2", "Hamburg", "false"],
  ["3", "unknown", "true"],
]

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,city
1,Berlin
'''
"data/orders.csv" = '''
id,customer
1,1
2,2
3,2
'''

[[obvious.day]]
[obvious.day.files]
"data/customers.csv" = '''
id,city
1,Berlin
2,Hamburg
'''
"data/orders.csv" = '''
id,customer
1,1
2,2
3,2
4,3
'''
```

`gaps/C07.toml`:

```toml
# A tent belongs to camping with 70% and to gifts with 30%. What was sold is split, and none of it is lost or counted twice.

[obvious]
config = '''
output_dir = "out"

[sources]
sales = "data/sales.csv"
categories = "data/categories.csv"
'''
model = '''
SELECT c.category, CAST(sum(CAST(s.cents AS DECIMAL(12, 0)) * CAST(c.percent AS DECIMAL(3, 0)) / 100) AS DECIMAL(12, 2)) AS cents
FROM sales s JOIN categories c ON c.product = s.product
GROUP BY c.category
'''
right = [
  ["camping", "1200.00"],
  ["gifts", "300.00"],
]

[[obvious.day]]
[obvious.day.files]
"data/sales.csv" = '''
product,cents
tent,1000
stove,500
'''
"data/categories.csv" = '''
product,category,percent
tent,camping,70
tent,gifts,30
stove,camping,100
'''
```

`gaps/D01.toml`:

```toml
# The first order was placed while the customer lived in Berlin, the second after the move, at the very time it counts from.

[obvious]
config = '''
output_dir = "out"

[sources]
orders = "data/orders.csv"
cities = "data/cities.csv"
'''
model = '''
SELECT o.id, c.city
FROM orders o
JOIN cities c ON c.customer = o.customer AND o.placed >= c.valid_from AND (o.placed < c.valid_to OR c.valid_to IS NULL)
'''
right = [
  ["1", "Berlin"],
  ["2", "Hamburg"],
]

[[obvious.day]]
[obvious.day.files]
"data/orders.csv" = '''
id,customer,placed
1,1,2026-02-28T23:59:59
2,1,2026-03-01T00:00:00
'''
"data/cities.csv" = '''
customer,city,valid_from,valid_to
1,Berlin,2026-01-01T00:00:00,2026-03-01T00:00:00
1,Hamburg,2026-03-01T00:00:00,
'''
```

```diff
diff --git a/docs/design.md b/docs/design.md
index 8854979..9547554 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -171,20 +171,20 @@ nobody knows until it is built.
 
 | ID | Requirement | Expected | How we know |
 |---|---|---|---|
-| C01 | History when the source has a change time | native: `keep_history` | docs |
-| C02 | History when it has none, by comparing values | gap | tried |
-| C03 | Some columns with history, others without | workaround: two models | docs |
-| C04 | A placeholder for a customer that comes later | open | - |
+| C01 | History when the source has a change time | native: `keep_history` | tried |
+| C02 | History when it has none, by comparing values | workaround: keep all of the source at each run, and compare in a second model. The time is that of the run | tried |
+| C03 | Some columns with history, others without | workaround: two models | tried |
+| C04 | A placeholder for a customer that comes later | native, in a model that is built whole | tried |
 | C05 | A change that arrives after a newer one | **wrong**: rows older than the newest are not read | tried |
 | C06 | Trees of uneven depth | native: `WITH RECURSIVE` | tried |
-| C07 | Several categories per product, with weights | native | open |
+| C07 | Several categories per product, with weights | native | tried |
 | C08 | Calendar with 4-4-5 months and holidays | native | tried |
 
 ### D. Facts over time
 
 | ID | Requirement | Expected | How we know |
 |---|---|---|---|
-| D01 | Facts with the dimension as it was then | native | docs |
+| D01 | Facts with the dimension as it was then | native | tried |
 | D02 | A daily picture of stock, when the source has only today's | **wrong**: a changed variable rebuilds the model whole, and the earlier days are lost | tried |
 | D03 | One row per order that fills up (ordered, sent, delivered) | open | - |
 | D04 | Late rows within some days | native: `lookback` | docs |
diff --git a/requirements.toml b/requirements.toml
index b4cf038..0d0b78b 100644
--- a/requirements.toml
+++ b/requirements.toml
@@ -157,7 +157,7 @@ expect = "native"
 
 [C02]
 title = "History when it has none, by comparing values"
-expect = "gap"
+expect = "workaround"
 
 [C03]
 title = "Some columns with history, others without"
@@ -165,7 +165,7 @@ expect = "workaround"
 
 [C04]
 title = "A placeholder for a customer that comes later"
-expect = "open"
+expect = "native"
 
 [C05]
 title = "A change that arrives after a newer one"
```

- [ ] **Measure**

Run: `./testbed gaps`
Expected: `44 measured, 0 different from requirements.toml`. It writes `gaps.md` again:

```diff
diff --git a/gaps.md b/gaps.md
index a8d56e3..6ccf36a 100644
--- a/gaps.md
+++ b/gaps.md
@@ -2,7 +2,7 @@
 
 Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.
 
-39 of 89 requirements are measured: 7 wrong, 11 gap, 11 workaround, 10 native.
+44 of 89 requirements are measured: 7 wrong, 10 gap, 13 workaround, 14 native.
 
 ## Wrong, without an error
 
@@ -29,7 +29,6 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | B11 | Pseudonyms with a secret key | Invalid function 'hmac' | - | - |
 | B13 | One rule used by many models | only supports a single SQL statement | - | - |
 | B15 | Whole-number keys that stay the same | cycle detected | - | - |
-| C02 | History when it has none, by comparing values | is incremental but sets no updated_at column | - | - |
 | D06 | Late rows **and** merging by key | sets both lookback and unique_key | - | - |
 
 ## Only with a detour
@@ -43,6 +42,8 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | B03 | Compare names without accents (`Müller`, `Muller`) | Invalid function 'unaccent' | [yes](gaps/B03.toml) | - |
 | B04 | Similar names | Invalid function 'jaro_winkler_similarity' | [yes](gaps/B04.toml) | - |
 | B07 | Small lookup tables kept with the project | table 'datafusion.public.statuses' not found | [yes](gaps/B07.toml) | - |
+| C02 | History when it has none, by comparing values | is incremental but sets no updated_at column | [yes](gaps/C02.toml) | - |
+| C03 | Some columns with history, others without | keep_history must be true or false | [yes](gaps/C03.toml) | - |
 | E07 | Months in columns to rows, and back | Unsupported ast node Pivot | [yes](gaps/E07.toml) | - |
 | E08 | A purchase path in order (view, cart, pay) | Unsupported ast node MatchRecognize | [yes](gaps/E08.toml) | - |
 | E09 | The latest three orders of each customer | OuterReferenceColumn | [yes](gaps/E09.toml) | - |
@@ -59,8 +60,12 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | B08 | Local times to UTC, also in the hour that happens twice | the right rows | - | - |
 | B09 | The last known rate for a weekend | the right rows | - | - |
 | B14 | Keys made from a hash | the right rows | - | - |
+| C01 | History when the source has a change time | the right rows | - | - |
+| C04 | A placeholder for a customer that comes later | the right rows | - | - |
 | C06 | Trees of uneven depth | the right rows | - | - |
+| C07 | Several categories per product, with weights | the right rows | - | - |
 | C08 | Calendar with 4-4-5 months and holidays | the right rows | - | - |
+| D01 | Facts with the dimension as it was then | the right rows | - | - |
 | E10 | Medians and percentiles, cohorts, segments | the right rows | - | - |
 
 ## Not measured yet
@@ -78,11 +83,6 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | A21 | Download only the new files of a folder in object storage | gap |
 | B10 | Bad rows aside, good rows on | gap |
 | B12 | Mark and mask personal data | gap |
-| C01 | History when the source has a change time | native |
-| C03 | Some columns with history, others without | workaround |
-| C04 | A placeholder for a customer that comes later | open |
-| C07 | Several categories per product, with weights | native |
-| D01 | Facts with the dimension as it was then | native |
 | D03 | One row per order that fills up (ordered, sent, delivered) | open |
 | D04 | Late rows within some days | native |
 | D05 | Late rows within weeks | native |
```

- [ ] **Commit**

```bash
git add gaps gaps.md requirements.toml docs/design.md && git commit -m "feat: measure six requirements about history and dimensions"
```

### Task 2: People move, and products change category

- [ ] **Write the tests**

```diff
diff --git a/world/tests/test_catalogue.py b/world/tests/test_catalogue.py
index ef49732..f4d9e16 100644
--- a/world/tests/test_catalogue.py
+++ b/world/tests/test_catalogue.py
@@ -28,4 +28,4 @@ class Catalogue(unittest.TestCase):
     def test_a_day_changes_a_few_products(self):
         before, now = products(1, 0), products(1, 1)
         changed = [key for key in now if now[key] != before[key]]
-        self.assertTrue(5 <= len(changed) <= 6)
+        self.assertTrue(5 <= len(changed) <= 7)
diff --git a/world/tests/test_company.py b/world/tests/test_company.py
index f1f7614..8e96759 100644
--- a/world/tests/test_company.py
+++ b/world/tests/test_company.py
@@ -23,6 +23,12 @@ class Company(unittest.TestCase):
             self.assertGreaterEqual(min(row.updated_at for row in changed), FIRST_DAY)
             self.assertLess(max(row.updated_at for row in changed), end)
 
+    def test_some_customers_move_and_some_only_have_a_new_phone(self):
+        both = [(old, self.second.customers[n]) for n, old in self.first.customers.items()]
+        moved = [new for old, new in both if (old.country, old.postcode) != (new.country, new.postcode)]
+        called = [new for old, new in both if old.phone != new.phone]
+        self.assertEqual((len(moved), len(called)), (10, 10))
+
     def test_nothing_happens_in_the_hour_that_comes_twice(self):
         start = datetime(2025, 10, 26, 0, tzinfo=timezone.utc)
         times = [order.ordered_at for order in self.second.orders.values()]
```

- [ ] **See one fail**

Run: `./testbed test`
Expected: `AssertionError: Tuples differ: (0, 0) != (10, 10)`

- [ ] **Let it happen**

```diff
diff --git a/world/catalogue.py b/world/catalogue.py
index def0458..a117b2d 100644
--- a/world/catalogue.py
+++ b/world/catalogue.py
@@ -51,7 +51,8 @@ def price(rng: random.Random) -> Decimal:
 
 
 def products(seed: int, day: int) -> dict[str, Product]:
-    """The catalogue at the end of a day of play. Each day some prices change, and a product is taken out of sale."""
+    """The catalogue at the end of a day of play. Each day some prices change, a product is taken out of sale and
+    one gets another category."""
     rng = random.Random(f"{seed} catalogue")
     found, left = {}, list(SKUS)
     while left:
@@ -80,6 +81,9 @@ def products(seed: int, day: int) -> dict[str, Product]:
             found[key] = replace(found[key], variants=(replace(first, price=price(rng)), *others))
         key = rng.choice(sorted(found))
         found[key] = replace(found[key], is_discontinued=True)
+        key = rng.choice(sorted(found))
+        category = rng.choice([category for category, *_ in KINDS if tuple(category) != found[key].category])
+        found[key] = replace(found[key], category=tuple(category))
     return found
 
 
diff --git a/world/company.py b/world/company.py
index db3dff1..b32595e 100644
--- a/world/company.py
+++ b/world/company.py
@@ -173,6 +173,16 @@ def next_state(rng: random.Random, seed: int, before: State, number: int) -> Sta
     for n in range(len(customers) + 1, len(customers) + 11):
         customers[n] = new_customer(rng, seed, n, start, end)
 
+    # Some move, and some only have a new phone. With dice of their own, so that everything else stays as it was.
+    dice = random.Random(f"{seed} moves {number}")
+    changing = dice.sample([n for n, customer in before.customers.items() if customers[n].deleted_at is None], 20)
+    for n in changing[:10]:
+        home = {"country": dice.choice(COUNTRIES), "postcode": f"{dice.randrange(1_000, 99_999):05}"}
+        customers[n] = replace(customers[n], updated_at=moment(dice, start, end), **home)
+    for n in changing[10:]:
+        phone = f"+49 1{dice.randrange(50, 80)} {dice.randrange(10**7):07}"
+        customers[n] = replace(customers[n], updated_at=moment(dice, start, end), phone=phone)
+
     for n in rng.sample(sorted(contacts), 20):
         segment = rng.choice([other for other in SEGMENTS if other != contacts[n].segment])
         contacts[n] = replace(contacts[n], segment=segment, updated_at=moment(rng, start, end))
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 89 tests`, `OK`

Run: `./testbed run`
Expected: `Everything is right`

- [ ] **Commit**

```bash
git add world && git commit -m "feat: let customers move and products change category"
```

### Task 3: The dimensions, compared row by row

- [ ] **Write the rules**

```diff
diff --git a/docs/reports.md b/docs/reports.md
index 8bd2a66..89d92b9 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -10,13 +10,12 @@ When they differ, this page decides who is wrong. If it doesn't say, the page is
 | Column | Rule |
 |---|---|
 | `day` | the date on which the order was placed, on a clock in Berlin |
-| `segment` | `guest` for an order without a customer. Otherwise the segment of the customer in the CRM, as it is **now**, also for old orders. `unknown` when the CRM doesn't have them, or when the customer was deleted in the store |
+| `segment` | `guest` for an order without a customer. Otherwise the segment of the customer in the CRM, as it is **now**, also for old orders. `unknown` when the CRM doesn't have the person, or when the customer was deleted in the store |
 | `orders` | how many orders. Cancelled ones don't count, also when they are cancelled later |
 | `revenue` | the euros of their lines: quantity × price, less the discount. **Each line** is rounded to the cent, half a cent up, and then they are added |
 
-**The same person.** A contact of the CRM belongs to a customer of the store when the email addresses are equal, without
-capitals and without spaces around them. If there are several, the one that changed last counts, and of those that
-changed at the same time the one with the higher number.
+A contact of the CRM belongs to a customer of the store when both are [the same person](#who-is-the-same-person). If there are
+several, the one that changed last counts, and of those that changed at the same time the one with the higher number.
 
 Returns, shipping, tax and other currencies follow with step 5.
 
@@ -55,6 +54,27 @@ Customers who were deleted in the store are still there: their orders are too.
 **The rules can't be perfect**, and the generator knows who everybody really is. `./testbed run` counts pairs of records: how many of the
 same person were missed, and how many that were found are wrong. It fails for more than 10% missed or 3% wrong.
 
+## How it was then: the dimensions
+
+**A history** has a row for each version. It is valid from `valid_from`, up to but not including `valid_to`, which is NULL for
+the current one. The first version counts from 1900 on, as nobody knows what was before it: so every order finds one. Only a
+change of the columns that are followed makes a new version. All others are as they are now, also in old versions.
+
+| Model | A row is | Rules |
+|---|---|---|
+| `dim_customer` | a customer of the store while they lived somewhere | It follows `country`, `postcode` and `is_deleted`. A version begins when the store changed it, in UTC. `segment` is by the same rule as in the report above |
+| `dim_product` | an item while it had a category and a price | It follows `category`, `price` and `is_discontinued`. A version begins at the time of the run that saw it first: the catalogue doesn't know a better one |
+| `dim_account` | an account | `level` is 1 at the top. `root` is the account at the top of its branch, and `path` has all names from there. A leaf has no account below it |
+| `dim_date` | a day of the years 2025 and 2026 of the company | see below |
+| `fx_daily` | a currency on a day | Units for one euro. A day without a rate has the last one before it, and `rate_day` says of which day that is. It goes on for three days after the newest rate. The euro is always 1 |
+
+**The calendar.** A year begins on the Monday of the first week that has a Thursday in the new year. Its quarters have 13 weeks, and
+their months 4, 4 and 5. In a year with 53 weeks, such as 2026, the last month has one more. A workday is Monday to
+Friday without the holidays that the whole country has: `project/seeds/holidays.csv`, for Germany, Austria and Switzerland.
+
+`customer_history` and `product_sightings` are what these histories are made from. **They are the only copy** of what the
+sources have forgotten.
+
 ## What arrives as a file, or in S3
 
 These staging models have a row for each record of their source, and no other. All times are in UTC, without a zone. The files
```

- [ ] **Write the tests**

`world/tests/test_dimensions.py`:

```python
import unittest
from datetime import date, datetime
from decimal import Decimal

from world.dimensions import ALWAYS, History, accounts, calendar, daily, easter
from world.office import Rate

MAY, JUNE, JULY = (datetime(2026, month, 1) for month in (5, 6, 7))


class Histories(unittest.TestCase):
    def test_a_version_ends_when_the_next_begins(self):
        history = History()
        for city, since in (("Berlin", MAY), ("Berlin", JUNE), ("Hamburg", JULY)):
            history.see(1, (city,), since)
        self.assertEqual(
            history.rows(), [(1, ("Berlin",), ALWAYS, JULY, False), (1, ("Hamburg",), JULY, None, True)]
        )

    def test_who_comes_back_has_a_third_version(self):
        history = History()
        for city, since in (("Berlin", MAY), ("Hamburg", JUNE), ("Berlin", JULY)):
            history.see(1, (city,), since)
        self.assertEqual(len(history.rows()), 3)


class Accounts(unittest.TestCase):
    def test_has_branches_of_different_depth(self):
        found = {row[0]: row[3:] for row in accounts()}
        self.assertEqual(found["1200"], (2, "1", "Vermögen > Forderungen", True))
        path = "Aufwand > Waren und Fracht > Wareneinkauf > Wareneinkauf Euroraum"
        self.assertEqual(found["6050"], (4, "6", path, True))
        self.assertFalse(found["605"][3])


class Calendar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days = {row[0]: row[1:] for row in calendar()}

    def test_a_year_begins_on_a_monday(self):
        self.assertEqual(self.days[date(2024, 12, 30)][:4], (2025, 1, 1, 1))
        self.assertEqual(self.days[date(2025, 12, 28)][:4], (2025, 4, 12, 52))
        self.assertEqual(self.days[date(2025, 12, 29)][:4], (2026, 1, 1, 1))

    def test_months_have_4_4_and_5_weeks_and_the_53rd_goes_to_the_last(self):
        months = {}
        for year, _, month, week, *_ in self.days.values():
            months.setdefault((year, month), set()).add(week)
        weeks = [len(months[2025, month]) for month in range(1, 13)]
        self.assertEqual(weeks, [4, 4, 5] * 4)
        self.assertEqual(len(months[2026, 12]), 6)

    def test_countries_have_their_own_holidays(self):
        self.assertEqual(self.days[date(2026, 10, 26)][5:], (True, False, True))
        self.assertEqual(self.days[date(2026, 4, 3)][5:], (False, True, True))
        self.assertEqual(self.days[date(2026, 7, 4)][5:], (False, False, False), "a Saturday")

    def test_easter(self):
        found = [easter(year) for year in (2024, 2025, 2026, 2027)]
        self.assertEqual(found, [date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5), date(2027, 3, 28)])


class Daily(unittest.TestCase):
    def test_a_weekend_has_the_rate_of_friday(self):
        friday, monday = date(2026, 1, 2), date(2026, 1, 5)
        rates = [Rate(friday, "CHF", Decimal("0.93")), Rate(monday, "CHF", Decimal("0.94"))]
        found = {row[0]: row[2:] for row in daily(rates) if row[1] == "CHF"}
        self.assertEqual(found[date(2026, 1, 4)], (Decimal("0.93"), friday))
        self.assertEqual(found[monday], (Decimal("0.94"), monday))
        self.assertEqual(max(found), date(2026, 1, 8))
```

```diff
diff --git a/world/tests/test_answers.py b/world/tests/test_answers.py
index 62ebd3b..83d3969 100644
--- a/world/tests/test_answers.py
+++ b/world/tests/test_answers.py
@@ -4,6 +4,7 @@ from decimal import Decimal
 
 from world.answers import revenue_per_day, segments
 from world.company import Contact, Customer, Line, Order, State
+from world.identity import CRM, STORE
 
 MAY = datetime(2026, 5, 1, 10, tzinfo=timezone.utc)
 JUNE = datetime(2026, 6, 1, 10, tzinfo=timezone.utc)
@@ -19,19 +20,20 @@ def state(customers=(), orders=(), lines=(), contacts=()) -> State:
 
 
 class Segments(unittest.TestCase):
+    ANNA = Customer(1, "anna@example.com", "DE", MAY)
+    # Two contacts of the same person.
+    PERSONS = {STORE + 1: STORE + 1, CRM + 1: STORE + 1, CRM + 2: STORE + 1}
+
     def test_the_contact_that_changed_last_counts(self):
-        anna = Customer(1, "anna@example.com", "DE", MAY)
-        contacts = [Contact(1, " ANNA@example.com ", "club", JUNE), Contact(2, "anna@example.com", "private", MAY)]
-        self.assertEqual(segments(state([anna], contacts=contacts)), {1: "club"})
+        contacts = [Contact(1, "a@example.com", "club", JUNE), Contact(2, "b@example.com", "private", MAY)]
+        self.assertEqual(segments(state([self.ANNA], contacts=contacts), self.PERSONS), {1: "club"})
 
     def test_of_two_that_changed_together_the_higher_number_counts(self):
-        anna = Customer(1, "anna@example.com", "DE", MAY)
-        contacts = [Contact(1, "anna@example.com", "club", MAY), Contact(2, "anna@example.com", "private", MAY)]
-        self.assertEqual(segments(state([anna], contacts=contacts)), {1: "private"})
+        contacts = [Contact(1, "a@example.com", "club", MAY), Contact(2, "b@example.com", "private", MAY)]
+        self.assertEqual(segments(state([self.ANNA], contacts=contacts), self.PERSONS), {1: "private"})
 
-    def test_a_customer_without_a_contact_is_unknown_and_a_deleted_one_is_left_out(self):
-        customers = [Customer(1, "a@example.com", "DE", MAY), Customer(2, "b@example.com", "DE", MAY, MAY)]
-        self.assertEqual(segments(state(customers)), {1: "unknown"})
+    def test_a_customer_without_a_contact_is_unknown(self):
+        self.assertEqual(segments(state([self.ANNA]), {STORE + 1: STORE + 1}), {1: "unknown"})
 
 
 class RevenuePerDay(unittest.TestCase):
@@ -40,19 +42,20 @@ class RevenuePerDay(unittest.TestCase):
         # 0.10 less 5% is 0.095, so 0.10 for each line. Rounded together it would be 0.19.
         lines = [Line(1, n, "HO-0001", 1, Decimal("0.10"), 5) for n in (1, 2)]
         lines.append(Line(2, 1, "HO-0001", 1, Decimal("9.00"), 0))
-        found = revenue_per_day(state(orders=orders, lines=lines))
+        found = revenue_per_day(state(orders=orders, lines=lines), {})
         self.assertEqual(found, {(date(2026, 5, 1), "guest"): (1, Decimal("0.20"))})
 
     def test_the_day_is_the_one_in_berlin(self):
         late = datetime(2026, 5, 1, 22, 30, tzinfo=timezone.utc)
         found = revenue_per_day(
-            state(orders=[Order(1, None, "paid", late, late)], lines=[Line(1, 1, "HO-0001", 1, Decimal("1.00"), 0)])
+            state(orders=[Order(1, None, "paid", late, late)], lines=[Line(1, 1, "HO-0001", 1, Decimal("1.00"), 0)]), {}
         )
         self.assertEqual(list(found), [(date(2026, 5, 2), "guest")])
 
     def test_an_order_of_a_deleted_customer_stays_as_unknown(self):
         gone = Customer(1, "a@example.com", "DE", JUNE, JUNE)
         found = revenue_per_day(
-            state([gone], [Order(1, 1, "paid", MAY, MAY)], [Line(1, 1, "HO-0001", 2, Decimal("3.00"), 0)])
+            state([gone], [Order(1, 1, "paid", MAY, MAY)], [Line(1, 1, "HO-0001", 2, Decimal("3.00"), 0)]),
+            {STORE + 1: STORE + 1},
         )
         self.assertEqual(found, {(date(2026, 5, 1), "unknown"): (1, Decimal("6.00"))})
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.dimensions'`, and errors in `test_answers`

- [ ] **Follow the rules in Python**

`world/dimensions.py`:

```python
"""The right rows of the dimensions, by the rules in docs/reports.md: customers and products with their history, the accounts,
the calendar and the exchange rates."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.answers import segments
from world.catalogue import Product
from world.company import State
from world.finance import ACCOUNTS
from world.identity import STORE
from world.office import Rate

ALWAYS = datetime(1900, 1, 1)
CALENDAR = date(2024, 12, 30), date(2027, 1, 3)
DAYS_AFTER = 3  # that the newest rate is good for


@dataclass
class History:
    """The versions of each key, oldest first, as (values, valid from). It sees the state of every evening."""

    versions: dict[object, list[tuple[tuple, object]]] = field(default_factory=dict)

    def see(self, key: object, values: tuple, since: object) -> None:
        known = self.versions.setdefault(key, [])
        if not known:
            known.append((values, ALWAYS))
        elif known[-1][0] != values:
            known.append((values, since))

    def rows(self) -> list[tuple]:
        """(key, values, valid from, valid to, is current)"""
        found = []
        for key, versions in self.versions.items():
            ends = [since for _, since in versions[1:]] + [None]
            found += [(key, values, since, end, end is None) for (values, since), end in zip(versions, ends)]
        return found


@dataclass
class Dimensions:
    """For products, a time is the number of the day of play: that of the run is known only to who starts it."""

    customers: History = field(default_factory=History)
    products: History = field(default_factory=History)

    def see(self, day: int, state: State, products: dict[str, Product]) -> None:
        for c in state.customers.values():
            since = c.updated_at.astimezone(timezone.utc).replace(tzinfo=None)
            self.customers.see(c.id, (c.country, c.postcode, c.deleted_at is not None), since)
        for p in products.values():
            for v in p.variants:
                self.products.see(v.sku, (" > ".join(p.category), v.price, p.is_discontinued), day)

    def right(self, state: State, persons: dict[int, int], products: dict[str, Product], rates: list[Rate]) -> dict:
        segment = segments(state, persons)
        items = {v.sku: (p.id, v.ean, p.name_de, v.colour, v.size) for p in products.values() for v in p.variants}
        return {
            "dim_customer": [
                (key, persons[STORE + key], *values, segment[key], *times) for key, values, *times in self.customers.rows()
            ],
            "dim_product": [(sku, *items[sku], *values, *times) for sku, values, *times in self.products.rows()],
            "dim_account": accounts(),
            "dim_date": calendar(),
            "fx_daily": daily(rates),
        }


def accounts() -> list[tuple]:
    names = {number: name for number, name, _ in ACCOUNTS}
    above = {number: parent for number, _, parent in ACCOUNTS}
    rows = []
    for number, name, parent in ACCOUNTS:
        branch = [number]
        while above[branch[0]]:
            branch.insert(0, above[branch[0]])
        path = " > ".join(names[account] for account in branch)
        rows.append((number, name, parent, len(branch), branch[0], path, number not in above.values()))
    return rows


def calendar() -> list[tuple]:
    first, last = CALENDAR
    rows = []
    for number in range((last - first).days + 1):
        day = first + timedelta(days=number)
        year, week, weekday = day.isocalendar()
        # The months of a year as the weeks that they have. A 53rd week goes to the last.
        months = [month for month, weeks in enumerate([4, 4, 5] * 4, start=1) for _ in range(weeks)] + [12]
        month = months[week - 1]
        works = [weekday <= 5 and day not in holidays(country, day.year) for country in ("DE", "AT", "CH")]
        rows.append((day, year, (month + 2) // 3, month, week, day - timedelta(days=weekday - 1), *works))
    return rows


def holidays(country: str, year: int) -> set[date]:
    """Those of the whole country."""
    fixed = {
        "DE": ["01-01", "05-01", "10-03", "12-25", "12-26"],
        "AT": ["01-01", "01-06", "05-01", "08-15", "10-26", "11-01", "12-08", "12-25", "12-26"],
        "CH": ["01-01", "08-01", "12-25"],
    }
    after_easter = {"DE": [-2, 1, 39, 50], "AT": [1, 39, 50, 60], "CH": [39]}
    moving = {easter(year) + timedelta(days=days) for days in after_easter[country]}
    return {date.fromisoformat(f"{year}-{day}") for day in fixed[country]} | moving


def easter(year: int) -> date:
    """By the rule of Gauss, which holds from 1900 to 2099."""
    d = (19 * (year % 19) + 24) % 30
    e = (2 * (year % 4) + 4 * (year % 7) + 6 * d + 5) % 7
    if d + e >= 35 or (d == 28 and e == 6 and year % 19 > 10):
        e -= 7
    return date(year, 3, 22) + timedelta(days=d + e)


def daily(rates: list[Rate]) -> list[tuple]:
    known = {(rate.day, rate.currency): rate.per_euro for rate in rates}
    first, last = min(rate.day for rate in rates), max(rate.day for rate in rates)
    rows, newest = [], {}
    for number in range((last - first).days + 1 + DAYS_AFTER):
        day = first + timedelta(days=number)
        for currency in {rate.currency for rate in rates}:
            if (day, currency) in known:
                newest[currency] = (known[day, currency], day)
            rows.append((day, currency, *newest[currency]))
        rows.append((day, "EUR", Decimal(1), day))
    return rows
```

```diff
diff --git a/world/answers.py b/world/answers.py
index 0b34e56..ce6e13d 100644
--- a/world/answers.py
+++ b/world/answers.py
@@ -8,25 +8,19 @@ from datetime import date
 from decimal import ROUND_HALF_UP, Decimal
 
 from world.company import BERLIN, Line, State
+from world.identity import CRM, STORE
 
 CENT = Decimal("0.01")
 Revenue = dict[tuple[date, str], tuple[int, Decimal]]
 Rows = list[tuple]
 
 
-def segments(state: State) -> dict[int, str]:
-    """The segment of each customer that isn't deleted, from the newest contact with the same address."""
+def segments(state: State, persons: dict[int, int]) -> dict[int, str]:
+    """The segment of each customer, from the newest contact of the same person. `persons` has the person of each record."""
     newest = {}
-    for contact in state.contacts.values():
-        email = contact.email.strip().lower()
-        rank = (contact.updated_at, contact.id)
-        if email not in newest or rank > newest[email][0]:
-            newest[email] = (rank, contact.segment)
-    return {
-        customer.id: newest[customer.email][1] if customer.email in newest else "unknown"
-        for customer in state.customers.values()
-        if customer.deleted_at is None
-    }
+    for contact in sorted(state.contacts.values(), key=lambda contact: (contact.updated_at, contact.id)):
+        newest[persons[CRM + contact.id]] = contact.segment
+    return {customer: newest.get(persons[STORE + customer], "unknown") for customer in state.customers}
 
 
 def euros(line: Line) -> Decimal:
@@ -35,9 +29,13 @@ def euros(line: Line) -> Decimal:
     return exact.quantize(CENT, ROUND_HALF_UP)
 
 
-def revenue_per_day(state: State) -> Revenue:
+def revenue_per_day(state: State, persons: dict[int, int]) -> Revenue:
     """(day in Berlin, segment) -> (orders, euros)."""
-    of_customer = segments(state)
+    of_customer = {
+        customer: segment
+        for customer, segment in segments(state, persons).items()
+        if state.customers[customer].deleted_at is None
+    }
     amounts = defaultdict(Decimal)
     for line in state.lines.values():
         amounts[line.order_id] += euros(line)
```

- [ ] **Follow them in SQL**

`project/models/conformed/customer_history.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=updated_at
-- pqflow: unique_key=customer_id
-- pqflow: keep_history=true
-- The store has only what is true now, so this is the only copy of what was: it must never be deleted. updated_at stays as
-- the store writes it, in Berlin and without a zone, so that Postgres can filter by it.
SELECT id AS customer_id, country, postcode, deleted_at IS NOT NULL AS is_deleted, updated_at
FROM store_customers
```

`project/models/conformed/dim_customer.sql`:

```sql
-- One row for each time that a customer lived somewhere. A version that differs only in something else, such as the phone,
-- is none of its own. What we know of the time before the first one is the first one.
WITH compared AS (
  SELECT
    *,
    row_number() OVER by_time AS number,
    (country, postcode, is_deleted) IS DISTINCT FROM lag((country, postcode, is_deleted)) OVER by_time AS is_other
  FROM customer_history
  WINDOW by_time AS (PARTITION BY customer_id ORDER BY updated_at)
), versions AS (
  SELECT
    customer_id, country, postcode, is_deleted,
    CASE
      WHEN number = 1 THEN TIMESTAMP '1900-01-01'
      ELSE CAST(updated_at AT TIME ZONE 'Europe/Berlin' AT TIME ZONE 'UTC' AS TIMESTAMP)
    END AS valid_from
  FROM compared
  WHERE number = 1 OR is_other
), newest AS (
  -- The CRM has some people more than once: the contact that changed last counts.
  SELECT i.person_id, c.segment
  FROM stg_crm_contacts c
  JOIN customer_identity i ON i.record_id = 3000000000 + c.contact_id
  QUALIFY row_number() OVER (PARTITION BY i.person_id ORDER BY c.updated_at DESC, c.contact_id DESC) = 1
)
SELECT
  v.customer_id,
  i.person_id,
  v.country,
  v.postcode,
  v.is_deleted,
  coalesce(n.segment, 'unknown') AS segment,
  v.valid_from,
  lead(v.valid_from) OVER (PARTITION BY v.customer_id ORDER BY v.valid_from) AS valid_to,
  lead(v.valid_from) OVER (PARTITION BY v.customer_id ORDER BY v.valid_from) IS NULL AS is_current
FROM versions v
JOIN customer_identity i ON i.record_id = 1000000000 + v.customer_id
LEFT JOIN newest n ON n.person_id = i.person_id
```

`project/models/conformed/product_sightings.sql`:

```sql
-- pqflow: materialized=incremental
-- pqflow: updated_at=seen_at
-- pqflow: unique_key=sku
-- pqflow: keep_history=true
-- C02: the catalogue doesn't say when a product changed, and pqflow can't compare with what it had. So each run adds the
-- whole catalogue, and dim_product looks for the changes. This is the only copy of what was. Without keep_history,
-- --full-refresh would replace it by what is there today.
SELECT now() AS seen_at, v.sku, v.product_id, p.category, v.price, p.is_discontinued
FROM stg_product_variants v
JOIN stg_products p ON p.product_id = v.product_id
```

`project/models/conformed/dim_product.sql`:

```sql
-- One row for each time that an item had a category, a price and was on sale or not. valid_from is the time of the run that
-- saw it first, as nobody knows a better one. Its name, colour and size are those of today.
WITH compared AS (
  SELECT
    *,
    row_number() OVER by_time AS number,
    (category, price, is_discontinued) IS DISTINCT FROM lag((category, price, is_discontinued)) OVER by_time AS is_other
  FROM product_sightings
  WINDOW by_time AS (PARTITION BY sku ORDER BY seen_at)
), versions AS (
  SELECT
    sku, product_id, category, price, is_discontinued,
    CASE WHEN number = 1 THEN TIMESTAMP '1900-01-01' ELSE CAST(seen_at AS TIMESTAMP) END AS valid_from
  FROM compared
  WHERE number = 1 OR is_other
)
SELECT
  s.sku,
  s.product_id,
  v.ean,
  p.name_de AS name,
  v.colour,
  v.size,
  s.category,
  s.price,
  s.is_discontinued,
  s.valid_from,
  lead(s.valid_from) OVER (PARTITION BY s.sku ORDER BY s.valid_from) AS valid_to,
  lead(s.valid_from) OVER (PARTITION BY s.sku ORDER BY s.valid_from) IS NULL AS is_current
FROM versions s
JOIN stg_product_variants v ON v.sku = s.sku
JOIN stg_products p ON p.product_id = s.product_id
```

`project/models/conformed/dim_account.sql`:

```sql
-- The branches of the tree differ in depth.
WITH RECURSIVE tree AS (
  SELECT account, name, parent, 1 AS level, account AS root, name AS path FROM stg_accounts WHERE parent IS NULL
  UNION ALL
  SELECT a.account, a.name, a.parent, t.level + 1, t.root, t.path || ' > ' || a.name
  FROM stg_accounts a
  JOIN tree t ON a.parent = t.account
)
SELECT
  account, name, parent, level, root, path,
  account NOT IN (SELECT parent FROM stg_accounts WHERE parent IS NOT NULL) AS is_leaf
FROM tree
```

`project/models/conformed/dim_date.sql`:

```sql
-- The years 2025 and 2026 of the company, which begin on the Monday of the first week with a Thursday in the new year. A quarter
-- has months of 4, 4 and 5 weeks. 2026 has 53 weeks: the last month takes the one that is left.
WITH days AS (
  SELECT CAST(unnest(generate_series(DATE '2024-12-30', DATE '2027-01-03', INTERVAL '1 day')) AS DATE) AS day
), thursdays AS (
  SELECT day, CAST(date_trunc('week', day) AS DATE) AS week_start, date_trunc('week', day) + INTERVAL '3 days' AS thursday
  FROM days
), weeks AS (
  SELECT
    day, week_start,
    CAST(date_part('year', thursday) AS INT) AS fiscal_year,
    CAST((date_part('doy', thursday) - 1) / 7 AS INT) + 1 AS week
  FROM thursdays
), quarters AS (
  SELECT *, least((week - 1) / 13, 3) + 1 AS quarter, week - least((week - 1) / 13, 3) * 13 AS week_of_quarter FROM weeks
), closed AS (
  SELECT
    day,
    bool_or(country = 'DE') AS de, bool_or(country = 'AT') AS at, bool_or(country = 'CH') AS ch
  FROM holidays
  GROUP BY day
)
SELECT
  q.day,
  q.fiscal_year,
  q.quarter AS fiscal_quarter,
  (q.quarter - 1) * 3 + CASE WHEN q.week_of_quarter <= 4 THEN 1 WHEN q.week_of_quarter <= 8 THEN 2 ELSE 3 END AS fiscal_month,
  q.week AS fiscal_week,
  q.week_start,
  date_part('dow', q.day) NOT IN (0, 6) AND NOT coalesce(c.de, false) AS is_workday_de,
  date_part('dow', q.day) NOT IN (0, 6) AND NOT coalesce(c.at, false) AS is_workday_at,
  date_part('dow', q.day) NOT IN (0, 6) AND NOT coalesce(c.ch, false) AS is_workday_ch
FROM quarters q
LEFT JOIN closed c ON c.day = q.day
```

`project/models/conformed/fx_daily.sql`:

```sql
-- A rate for every day: at a weekend that of the Friday before. It goes on for three days after the newest rate, so that a
-- weekend has one before the Monday comes. The euro is in it too, so that nobody has to treat it as something else.
WITH days AS (
  SELECT CAST(unnest(generate_series(first_day, last_day + INTERVAL '3 days', INTERVAL '1 day')) AS DATE) AS day
  FROM (SELECT min(day) AS first_day, max(day) AS last_day FROM stg_exchange_rates)
), wanted AS (
  SELECT d.day, c.currency FROM days d CROSS JOIN (SELECT DISTINCT currency FROM stg_exchange_rates) c
)
SELECT w.day, w.currency, r.per_euro, r.day AS rate_day
FROM wanted w
ASOF JOIN stg_exchange_rates r MATCH_CONDITION (w.day >= r.day) ON w.currency = r.currency
UNION ALL
SELECT day, 'EUR', CAST(1 AS DECIMAL(10, 4)), day AS rate_day FROM days
```

`project/seeds/holidays.csv`:

```text
country,day,name
DE,2025-01-01,Neujahr
DE,2025-04-18,Karfreitag
DE,2025-04-21,Ostermontag
DE,2025-05-01,Tag der Arbeit
DE,2025-05-29,Christi Himmelfahrt
DE,2025-06-09,Pfingstmontag
DE,2025-10-03,Tag der Deutschen Einheit
DE,2025-12-25,1. Weihnachtstag
DE,2025-12-26,2. Weihnachtstag
AT,2025-01-01,Neujahr
AT,2025-01-06,Heilige Drei Könige
AT,2025-04-21,Ostermontag
AT,2025-05-01,Staatsfeiertag
AT,2025-05-29,Christi Himmelfahrt
AT,2025-06-09,Pfingstmontag
AT,2025-06-19,Fronleichnam
AT,2025-08-15,Mariä Himmelfahrt
AT,2025-10-26,Nationalfeiertag
AT,2025-11-01,Allerheiligen
AT,2025-12-08,Mariä Empfängnis
AT,2025-12-25,Christtag
AT,2025-12-26,Stefanitag
CH,2025-01-01,Neujahr
CH,2025-05-29,Auffahrt
CH,2025-08-01,Bundesfeier
CH,2025-12-25,Weihnachten
DE,2026-01-01,Neujahr
DE,2026-04-03,Karfreitag
DE,2026-04-06,Ostermontag
DE,2026-05-01,Tag der Arbeit
DE,2026-05-14,Christi Himmelfahrt
DE,2026-05-25,Pfingstmontag
DE,2026-10-03,Tag der Deutschen Einheit
DE,2026-12-25,1. Weihnachtstag
DE,2026-12-26,2. Weihnachtstag
AT,2026-01-01,Neujahr
AT,2026-01-06,Heilige Drei Könige
AT,2026-04-06,Ostermontag
AT,2026-05-01,Staatsfeiertag
AT,2026-05-14,Christi Himmelfahrt
AT,2026-05-25,Pfingstmontag
AT,2026-06-04,Fronleichnam
AT,2026-08-15,Mariä Himmelfahrt
AT,2026-10-26,Nationalfeiertag
AT,2026-11-01,Allerheiligen
AT,2026-12-08,Mariä Empfängnis
AT,2026-12-25,Christtag
AT,2026-12-26,Stefanitag
CH,2026-01-01,Neujahr
CH,2026-05-14,Auffahrt
CH,2026-08-01,Bundesfeier
CH,2026-12-25,Weihnachten
DE,2027-01-01,Neujahr
AT,2027-01-01,Neujahr
CH,2027-01-01,Neujahr
```

`project/data_tests/customers_have_one_version_at_a_time.sql`:

```sql
-- Each version begins when the one before ends, so that an order finds exactly one.
SELECT customer_id, valid_from, valid_to
FROM (
  SELECT *, lead(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) AS next_from FROM dim_customer
) versions
WHERE valid_to IS DISTINCT FROM next_from OR valid_to <= valid_from
UNION ALL
SELECT customer_id, NULL, NULL FROM dim_customer GROUP BY customer_id HAVING count(*) FILTER (WHERE is_current) <> 1
```

`project/data_tests/every_account_is_in_the_tree.sql`:

```sql
-- One whose parent is missing, or is below itself, would be left out without a word.
SELECT account FROM stg_accounts WHERE account NOT IN (SELECT account FROM dim_account)
```

```diff
diff --git a/project/models/reports/rep_revenue_per_day.sql b/project/models/reports/rep_revenue_per_day.sql
index e34b3fc..a562c04 100644
--- a/project/models/reports/rep_revenue_per_day.sql
+++ b/project/models/reports/rep_revenue_per_day.sql
@@ -8,6 +8,6 @@ SELECT
   CAST(sum(a.amount) AS DECIMAL(14, 2)) AS revenue
 FROM stg_store_orders o
 JOIN amounts a ON a.order_id = o.order_id
-LEFT JOIN dim_customer c ON c.customer_id = o.customer_id
+LEFT JOIN dim_customer c ON c.customer_id = o.customer_id AND c.is_current AND NOT c.is_deleted
 WHERE o.status <> 'cancelled'
 GROUP BY 1, 2
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 4298a00..8e90722 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -31,6 +31,9 @@ budget = { path = "../.work/incoming/budget.xlsx", sheet = "Budget 2026" }
 exchange_rates = { path = "${RATES_URL}", format = "csv" }
 shops = { type = "sqlite", connection = "../.work/incoming/shops.db", table = "shops" }
 
+# Kept with the project: a file that somebody adds a year to.
+holidays = "seeds/holidays.csv"
+
 # A folder per day, dt=2026-07-01, with what the tracker received on it.
 clicks = { path = "s3://halden/clicks/", format = "json", compression = "gzip" }
 
@@ -174,7 +177,18 @@ person_id = ["not_null", "unique"]
 name = ["not_null"]
 
 [tests.dim_customer]
-customer_id = ["not_null", "unique"]
+customer_id = ["not_null", { relationships = { table = "stg_store_customers", column = "customer_id" } }]
+valid_from = ["not_null"]
+
+[tests.dim_product]
+sku = ["not_null", { relationships = { table = "stg_product_variants", column = "sku" } }]
+valid_from = ["not_null"]
+
+[tests.dim_account]
+account = ["not_null", "unique"]
+
+[tests.dim_date]
+day = ["not_null", "unique"]
 
 [tests.stg_till_sales]
 shop_id = ["not_null", { relationships = { table = "stg_shops", column = "shop_id" } }]
```

- [ ] **Compare them**

```diff
diff --git a/check/play.py b/check/play.py
index f483e8c..5dfc330 100644
--- a/check/play.py
+++ b/check/play.py
@@ -7,7 +7,9 @@ import shutil
 import subprocess
 import sys
 import time
+from bisect import bisect_right
 from collections import Counter
+from datetime import datetime, timezone
 from pathlib import Path
 
 import duckdb
@@ -18,8 +20,10 @@ from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.billing import Billing, BillingApi
 from world.crm import Crm
+from world.dimensions import ALWAYS, Dimensions
 from world.databases import Databases, connected, urls
 from world.files import Files
+from world.office import Rate
 from world.s3 import REGION, Bucket
 from world.support import SupportApi
 
@@ -43,6 +47,7 @@ READS_FILES = {
     "stg_budget",
     "stg_clicks",
     "stg_ticket_messages",
+    "dim_date",
 }
 
 
@@ -84,6 +89,15 @@ def from_postgres() -> Rows:
         return connection.execute("SELECT day, segment, orders, revenue FROM revenue_per_day").fetchall()
 
 
+def with_days(rows: Rows, starts: list[datetime]) -> Rows:
+    """The history of the products has the times of runs. Instead of each, the number of the day whose run it was."""
+
+    def day(value: object) -> object:
+        return bisect_right(starts, value) - 1 if isinstance(value, datetime) and value != ALWAYS else value
+
+    return [tuple(map(day, row)) for row in rows]
+
+
 def differences(right: Rows, found: Rows) -> list[str]:
     """Each row that is missing or too many, also when it is there but not as often as it should be."""
     wanted, there = Counter(right), Counter(found)
@@ -142,6 +156,7 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
         server.execute("CREATE DATABASE store")
         server.execute("CREATE DATABASE reports")
     bucket.create()
+    dimensions, starts = Dimensions(), []
     files = Files(WORK / "incoming", bucket.put, SEED)
     good = True
     # Nothing is prepared: the loader's temporary table has other columns each time.
@@ -158,7 +173,10 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             new = files.arrive(company.dates(day), before or now)
             bank.file = files.rates
             print(f"Day {day}: " + ", ".join(f"{count} {table}" for table, count in changed.items()))
-            report = as_rows(revenue_per_day(now))
+            persons = identity.persons(records := identity.records(now, billing.billing, desk.tickets))
+            report = as_rows(revenue_per_day(now, persons))
+            dimensions.see(day, now, databases.products)
+            starts.append(datetime.now(timezone.utc).replace(tzinfo=None))
             if before is None:
                 execute(environment, day, *CREATE_VIEWS)
             execute(environment, day, *PREPARE)
@@ -171,9 +189,11 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             good &= has_skipped(set() if day == 0 else READS_FILES - new - {"stg_ticket_messages"})
             execute(environment, day, "pqflow", "test")
             right = files.right | databases.right() | billing.billing.right() | support.right(desk.tickets)
-            records = identity.records(now, billing.billing, desk.tickets)
-            for model, rows in (right | identity.right(records)).items():
-                good &= is_right(model, rows, from_parquet(model))
+            rates = [Rate(*row) for row in files.right["stg_exchange_rates"]]
+            right |= identity.right(records) | dimensions.right(now, persons, databases.products, rates)
+            for model, rows in right.items():
+                found = from_parquet(model)
+                good &= is_right(model, rows, with_days(found, starts) if model == "dim_product" else found)
             good &= finds_the_persons(identity.truth(SEED, now, billing.billing, desk.tickets))
             good &= is_right("rep_revenue_per_day", report, from_parquet("rep_revenue_per_day"))
             good &= is_right("published", report, from_postgres())
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 97 tests`, `OK`

Run: `./testbed run`
Expected, with exit code 0 (the times differ, and by a few also the number of requests to support):

```text
Day 0: 5000 customers, 20000 orders, 50130 order_lines, 167 products, 49944 movements, 3386 receipts, 0 items out of stock, 14560 postings, 3434 purchase orders, 3386 invoices, 0 invoices paid
  ✓ python create_views.py  0.6s
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.1s
  ✓ python fetch_messages.py ../.work/prepared/messages  4.9s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  3.8s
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
  ✓ dim_customer: 5,000 rows, 0 different
  ✓ dim_product: 400 rows, 0 different
  ✓ dim_account: 13 rows, 0 different
  ✓ dim_date: 735 rows, 0 different
  ✓ fx_daily: 1,647 rows, 0 different
  ✓ customer_identity: 8,952 pairs of the same person, 775 missed, 136 wrong
  ✓ rep_revenue_per_day: 2,701 rows, 0 different
  ✓ published: 2,701 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  1.2s
  ✓ skipped: dim_date, stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,701 rows, 0 different
Day 1: 35 customers, 65 orders, 84 order_lines, 7 products, 73 movements, 5 receipts, 1 items out of stock, 40 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
    support was asked 9 times for 1094 tickets
  ✓ pqflow run --test --results ../.work/results.json  3.8s
    the CRM sent 31 of 4035 contacts, billing was asked 11 times
  ✓ skipped: dim_date, stg_budget
  ✓ pqflow test  1.6s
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
  ✓ dim_person: 5,238 rows, 0 different
  ✓ dim_customer: 5,025 rows, 0 different
  ✓ dim_product: 410 rows, 0 different
  ✓ dim_account: 13 rows, 0 different
  ✓ dim_date: 735 rows, 0 different
  ✓ fx_daily: 1,650 rows, 0 different
  ✓ customer_identity: 8,999 pairs of the same person, 777 missed, 138 wrong
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  1.3s
  ✓ skipped: dim_date, stg_budget, stg_clicks, stg_freight_charges, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
Everything is right, after 39s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 5,125 rows in `dim_customer` and 445 in `dim_product` at the end

- [ ] **Commit**

```bash
git add docs/reports.md world project check/play.py && git commit -m "feat: add history, the account tree, the calendar and daily rates"
```

### Task 4: Does it notice a mistake? And the documentation

Make each change, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **Every change is a version.** In `dim_customer.sql`, `WHERE true` instead of `WHERE number = 1 OR is_other`. Expected: on day 1 `dim_customer: 5,025 rows, 30 different`
- [ ] **A 53rd week is forgotten.** In `dim_date.sql`, `(week - 1) / 13` instead of both `least((week - 1) / 13, 3)`. Expected: `dim_date: 735 rows, 14 different`, in a month 13

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index 5a5203c..3238790 100644
--- a/README.md
+++ b/README.md
@@ -4,7 +4,7 @@ A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://gith
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
 its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
-33 models and one report.
+39 models and one report.
 
 You need Docker and nothing else:
 
@@ -45,6 +45,7 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/files.py` | lets them arrive day by day, and knows the right rows of their staging models |
 | `world/answers.py` | the right answers for the report, by the rules in [docs/reports.md](docs/reports.md) |
 | `world/identity.py` | which records are the same person, by those rules and in truth |
+| `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
 | `check/play.py` | plays the days and compares |
 
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 97 tests`, `OK`; `44 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop.** Step 4 is complete

```bash
git add README.md && git commit -m "docs: describe the dimensions"
```
