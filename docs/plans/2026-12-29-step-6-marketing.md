# Step 6, part 1: visits, campaigns and the membership bridge

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The clicks become visits, the campaigns that led to an order share its revenue to the cent, and marketing sees what each euro of advertising brought. The membership bridge says why the members pay more per month than a month ago. `./testbed run` compares seven new models row by row, and E01, E02 and E03 get a measured result.

**Architecture:** Until now the clicks had nothing to do with the orders. The generator lets customers look around before they order, and an ad platform exports its costs. The models use window functions, whole-number weights and a full join of each month with the one before. The right answers work in another way: `world/visits.py` plays all clicks in the order of their time, and `world/members.py` plays everything that happened to the members and looks at who is there at the end of each month.

**Tech stack:** as before. No new server, package or download.

**Design:** [design.md](../design.md). Step 6 is split into three parts:

1. **Marketing and memberships**: this plan.
2. **Customers and service**: customer 360 and segments, the service level of support, budget against actuals, slow stock.
3. **Destinations**: ClickHouse, files in S3 and the CRM, with only the changed and deleted rows (G01), one model to two destinations (G02), tables that change together (G03), a file per country (G04), and lists to a database (G05).

---

**All code below was run** on 29 December 2026 as a prototype outside this repository: 150 tests pass, and `./testbed run` takes about
65 seconds. All models are right on both days, and on six days with seed 2. Copy the files as they are.

## What it builds

| Model | A row is | Rows on day 0 | On day 1 |
|---|---|---|---|
| `stg_ad_costs` | what a campaign cost on a day | 1,638 | 1,641 |
| `stg_plans` | a plan with its price, from `seeds/plans.csv` | 4 | 4 |
| `fct_sessions` | a visit | 57,649 | 57,721 |
| `fct_campaign_credit` | a visit that led to an order, with its share | 10,638 | 10,634 |
| `fct_membership_months` | a member in a month | 1,181 | 1,737 |
| `rep_marketing_return` | a month and a campaign | 90 | 95 |
| `rep_membership_bridge` | a month | 3 | 4 |

The credit has fewer rows after day 1, as some orders were paid back.

After day 1, over all months:

| Campaign | Visits | Orders | Revenue | Cost |
|---|---|---|---|---|
| newsletter, summer sale | 6,311 | 2,336 | 1,470,639.41 € | nothing |
| partner, Alps 2026 | 6,350 | 2,326 | 1,529,508.98 € | 18,874.66 € |
| search, tents | 6,417 | 2,361 | 1,523,786.30 € | 18,765.90 € |
| social, summer sale | 6,539 | 2,368 | 1,533,562.56 € | 18,566.37 € |
| none | 32,104 | 10,779 | 9,855,467.63 € | |

| Members pay per month | Opening | Rates | New | More | Less | Left | Closing |
|---|---|---|---|---|---|---|---|
| April | 0.00 | 0.00 | 1,245.95 | 0.00 | 0.00 | 0.00 | 1,245.95 |
| May | 1,245.95 | 1.18 | 1,472.27 | 56.51 | -44.36 | -250.06 | 2,481.49 |
| June | 2,481.49 | -14.60 | 1,578.10 | 97.12 | -78.60 | -334.24 | 3,729.27 |
| July, one day | 3,729.27 | -6.47 | 41.07 | 4.17 | -5.00 | -14.80 | 3,748.24 |

## What the prototype found

- **No new gap.** E01, E02 and E03 all work in the obvious way, as expected, and the SQL agreed with the Python on every number the first time they were compared. The only difference was a month that was a time instead of a date: `date_trunc` of a date gives a time.
- **Visits can't be built bit by bit.** A click that comes three days late can join two visits, and somebody who signs in weeks later gives earlier visits a customer. `lookback` covers only the first. So `fct_sessions` is built whole, which takes 0.4 seconds for 200,000 clicks. That is a question for the 50 million of step 8.
- **Names differ here too.** The ad platform says `Summer Sale` where the links say `summer_sale`. Without one form for both, costs and revenue would be in different rows.
- **What isn't signed in matters.** 12,347 visits have a customer only because somebody signed in later on the same device, and 3,119 of the 10,634 shares belong to such visits.

## To review

| Decision | Choice | Why |
|---|---|---|
| Sharing the credit | 40% for the first visit, 40% for the last, 20% for those between | The usual "position-based" rule. "Last click" would need no splitting. The weights are in one place in the SQL |
| How far back | 30 days | Usual too. The generator lets people look around up to 45 days before, so the limit is tested |
| An order that is paid back later | loses its credit, also in a month that is over | The report says what a campaign was good for. It isn't bookkeeping: `rep_net_revenue_per_day` is, and it doesn't change |
| Who isn't signed in | is the next one who signs in on the device | Two people who share a device are mixed up. The other way, leaving them out, would lose 3,119 of the 10,634 shares |
| A change of plan that is dated back | counts in the month in which it was made | As for the earned revenue in step 5: a month that is over doesn't change |
| Exchange rates | a column of their own in the bridge | Otherwise a better franc would look like members who took a dearer plan |
| Prices | a list in `seeds/plans.csv` | Billing has them only in its invoices, which are for parts of a period too |
| Visits before orders of tomorrow | the generator knows all orders of the days it plays | So day 0 has a few more clicks when more days are played. They are the same for the same seed and days |
| Costs of advertising | made up, 8 to 60 € a day for a campaign | So 80 € of revenue for each euro says nothing about real campaigns |

## Files

| File | Does |
|---|---|
| `gaps/E01.toml`, `E02`, `E03` | the small cases |
| `world/clicks.py` | the visits that lead to an order |
| `world/ads.py`, `world/files.py` | the file of the ad platform |
| `world/visits.py` | the right visits, credit and return |
| `world/members.py` | the right membership bridge |
| `project/models/` | 2 staging models, 3 facts and 2 reports |
| `project/seeds/plans.csv` | the price list |
| `project/data_tests/` | 2 tests in SQL |

Rules for every task: work in `~/projects/pqflow-testbed`; nothing is pushed; commit messages are `<type>: <what it does>`.

### Task 1: Three small cases

- [ ] **Commit this plan first**

```bash
git add docs/plans/2026-12-29-step-6-marketing.md && git commit -m "docs: add the plan for visits, campaigns and the membership bridge"
```

- [ ] **Write the cases**

`gaps/E01.toml`:

```toml
# A visit ends after more than 30 minutes without a click. Between 10:00 and 10:30 there are exactly 30, so that is one visit.

[obvious]
config = '''
output_dir = "out"

[sources]
clicks = "data/clicks.csv"
'''
model = '''
WITH marked AS (
  SELECT
    *,
    CASE WHEN at <= lag(at) OVER (PARTITION BY visitor ORDER BY at) + INTERVAL '30 minutes' THEN 0 ELSE 1 END AS begins
  FROM clicks
), numbered AS (
  SELECT *, sum(begins) OVER (PARTITION BY visitor ORDER BY at) AS visit FROM marked
)
SELECT visitor, visit, count(*) AS pages FROM numbered GROUP BY visitor, visit
'''
right = [
  ["a", "1", "2"],
  ["a", "2", "1"],
  ["b", "1", "1"],
]

[[obvious.day]]
[obvious.day.files]
"data/clicks.csv" = '''
visitor,at
a,2026-06-01T10:00:00
a,2026-06-01T10:30:00
a,2026-06-01T11:00:01
b,2026-06-01T10:10:00
'''
```

`gaps/E02.toml`:

```toml
# Four visits by a campaign led to an order of 10.01 euros. The first and the last have 40% each, and the two between share 20%:
# as whole numbers 4, 1, 1 and 4 of 10. The sums so far are 4.00, 5.01 (5.005), 6.01 (6.006) and 10.01.

[obvious]
config = '''
output_dir = "out"

[sources]
touches = "data/touches.csv"
'''
model = '''
WITH weighted AS (
  SELECT *, CASE WHEN touch IN (1, count(*) OVER ()) THEN 2 * (count(*) OVER () - 2) ELSE 1 END AS weight FROM touches
), summed AS (
  SELECT *, CAST(10.01 AS DECIMAL(6, 2)) AS euros, sum(weight) OVER (ORDER BY touch) AS until, sum(weight) OVER () AS whole FROM weighted
)
SELECT campaign, CAST(round(euros * until / whole, 2) - round(euros * (until - weight) / whole, 2) AS DECIMAL(6, 2)) AS euros
FROM summed
'''
right = [
  ["alps", "4.00"],
  ["news", "1.01"],
  ["sale", "4.00"],
  ["tents", "1.00"],
]

[[obvious.day]]
[obvious.day.files]
"data/touches.csv" = '''
touch,campaign
1,alps
2,news
3,tents
4,sale
'''
```

`gaps/E03.toml`:

```toml
# From what members paid in May to what they pay in June: one stays, one takes a dearer plan, one leaves and one comes.
# 30 + 10 (new) + 5 (more) - 10 (left) = 35.

[obvious]
config = '''
output_dir = "out"

[sources]
members = "data/members.csv"
'''
model = '''
WITH pairs AS (
  SELECT coalesce(o.euros, 0) AS opening, coalesce(c.euros, 0) AS closing
  FROM (SELECT * FROM members WHERE month = 5) o
  FULL JOIN (SELECT * FROM members WHERE month = 6) c ON c.member = o.member
)
SELECT
  sum(opening) AS opening,
  sum(closing) FILTER (WHERE opening = 0) AS new,
  sum(closing - opening) FILTER (WHERE opening > 0 AND closing > 0) AS more,
  sum(-opening) FILTER (WHERE closing = 0) AS churn,
  sum(closing) AS closing
FROM pairs
'''
right = [["30", "10", "5", "-10", "35"]]

[[obvious.day]]
[obvious.day.files]
"data/members.csv" = '''
month,member,euros
5,anna,10
5,ben,10
5,carla,10
6,anna,10
6,ben,15
6,dora,10
'''
```

```diff
diff --git a/docs/design.md b/docs/design.md
index 1148daf..7b20a42 100644
--- a/docs/design.md
+++ b/docs/design.md
@@ -199,9 +199,9 @@ nobody knows until it is built.
 
 | ID | Requirement | Expected | How we know |
 |---|---|---|---|
-| E01 | Sessions from clicks | native | open |
-| E02 | Credit shared over several campaigns | native | open |
-| E03 | Membership revenue bridge | native | open |
+| E01 | Sessions from clicks | native: mark where a visit begins, and add up the marks | tried |
+| E02 | Credit shared over several campaigns | native: weights in whole numbers, and round the sum so far | tried |
+| E03 | Membership revenue bridge | native: a full join of each month with the one before | tried |
 | E04 | Revenue earned per day, exact to the cent | native: a row per day with `generate_series`, and round the sum so far | tried |
 | E05 | Cost first in, first out | native: number the pieces as they came and as they went | tried |
 | E06 | Moving average cost, where each row needs the one before | native: `WITH RECURSIVE`; 50,000 movements of 400 items take about a second | tried |
@@ -319,7 +319,7 @@ Each is one pull request, and useful even if the next never comes. Gaps come ear
 | 3 | **All systems** with their planted problems, and `staging/`, in four parts: files, the click stream in S3, the three databases, the two other APIs | every source is read, or its gap is measured |
 | 4 | **`conformed/`**, in two parts: identity; then history, trees, the calendar and rates | matches are compared with the true persons: how many were missed, how many wrong |
 | 5 | **Money**, in three parts: sales, and three systems that have to agree; goods, their cost and their suppliers; earned revenue | the three systems agree to the cent |
-| 6 | **Growth**: sessions, campaigns, membership, segments, and all destinations | all reports are right on day 0 |
+| 6 | **Growth**, in three parts: visits, campaigns and the membership bridge; customers, service and budget; all destinations | all reports are right on day 0 |
 | 7 | **Days 1 to 10**, failures included, and the comparison with a build from scratch | every requirement has a measured result |
 | 8 | **`large`**, and the weekly run in CI | time and memory of each model are in `gaps.md` |
 
```

- [ ] **Measure**

Run: `./testbed gaps`
Expected: `59 measured, 0 different from requirements.toml`. It writes `gaps.md` again:

```diff
diff --git a/gaps.md b/gaps.md
index 1b118f5..0c7c076 100644
--- a/gaps.md
+++ b/gaps.md
@@ -2,7 +2,7 @@
 
 Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3e7bcbd6f9fcf03e0d0c`. Don't edit it.
 
-56 of 92 requirements are measured: 8 wrong, 10 gap, 15 workaround, 23 native.
+59 of 92 requirements are measured: 8 wrong, 10 gap, 15 workaround, 26 native.
 
 ## Wrong, without an error
 
@@ -71,6 +71,9 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | D01 | Facts with the dimension as it was then | the right rows | - | - |
 | D03 | One row per order that fills up (ordered, sent, delivered) | the right rows | - | - |
 | D07 | A closed month that never changes, corrections in the next | the right rows | - | - |
+| E01 | Sessions from clicks | the right rows | - | - |
+| E02 | Credit shared over several campaigns | the right rows | - | - |
+| E03 | Membership revenue bridge | the right rows | - | - |
 | E04 | Revenue earned per day, exact to the cent | the right rows | - | - |
 | E05 | Cost first in, first out | the right rows | - | - |
 | E06 | Moving average cost, where each row needs the one before | the right rows | - | - |
@@ -99,9 +102,6 @@ Made by `./testbed gaps` with `ghcr.io/nandanthakur/pqflow:0f788e2d925586f4329a3
 | D05 | Late rows within weeks | native |
 | D08 | Erase a person everywhere, also in history, snapshots and published copies | gap |
 | D10 | Run again for some past days only | open |
-| E01 | Sessions from clicks | native |
-| E02 | Credit shared over several campaigns | native |
-| E03 | Membership revenue bridge | native |
 | E14 | A forecast or a score from a model in Python | gap |
 | F01 | Checks of columns, relations and types | native |
 | F04 | Far fewer rows than on other days | gap |
```

- [ ] **Commit**

```bash
git add gaps gaps.md docs/design.md && git commit -m "feat: measure visits, shared credit and the membership bridge"
```

### Task 2: Visits that lead to orders, and what advertising costs

- [ ] **Write the rules**, also those for the next tasks

```diff
diff --git a/docs/reports.md b/docs/reports.md
index 5c1ca00..1dd9f68 100644
--- a/docs/reports.md
+++ b/docs/reports.md
@@ -131,6 +131,56 @@ all that was `earned`.
 
 **`rep_revenue_to_come`**: one row per month, with what the days after that will earn if nobody changes or leaves. Together it is what is `deferred` now.
 
+## Visits and campaigns
+
+**`fct_sessions`**: a visit of the web store.
+
+| What | Rule |
+|---|---|
+| A visit | The clicks of a `visitor_id` in the order of their time. A new visit begins after **more than 30 minutes** without a click, and with each click that has a campaign. `session_id` is the `event_id` of its first click |
+| `customer_id` | Who signed in first during the visit. Nobody: the next one who signs in on this device, however late. NULL if nobody does |
+| `source`, `campaign` | From the first click. A campaign is compared by its letters and digits: `summersale` is `Summer Sale` and `summer_sale` |
+| `day` | when it began, in Berlin |
+
+A click can arrive three days late and somebody can sign in weeks later. So a visit can change afterwards, and so can the credit.
+
+**`fct_campaign_credit`**: what an order brought, shared over the visits that led to it.
+
+- An order counts when it was paid and not paid back. What it brought is `paid`.
+- A visit counts when its customer placed the order, it has a campaign, and it began in the 30 days before the order (exactly 30 days is too early).
+- One visit has everything, two have half each. Of three or more the first has 40%, the last 40%, and those between share 20%.
+- No cent gets lost, as with [freight](#goods), in the order of the visits.
+
+**`stg_ad_costs`**: what the ad platform says that a campaign cost on a day, in euros. It still corrects the last three days, so its whole file is new each day.
+
+**`rep_marketing_return`**: one row per month, source and campaign. `none` is without a campaign, so that all revenue is there.
+
+| Column | Rule |
+|---|---|
+| `visits` | that began in the month |
+| `orders`, `revenue` | of orders placed in the month. An order counts once for each campaign that has credit. When it is paid back later, its month loses it: this report shows what a campaign was good for, not what was booked |
+| `cost` | added up, then rounded to the cent |
+| `per_euro` | `revenue` for a euro of `cost`, NULL when it cost nothing |
+
+## The membership bridge
+
+What members pay **per month**, in euros: the price in `seeds/plans.csv`, for a yearly plan divided by 12 and rounded to the cent.
+A month of the report has what is true at its end, or at the end of the last day with a payment.
+
+**`fct_membership_months`**: a member who was there at the end of the month before (`opening`) or is at the end of this one (`closing`), and what lies between:
+
+| Column | Rule |
+|---|---|
+| `rates` | what the old plan is worth more or less at the new rate. `opening` is at the rate of the last day of the month before, everything else at that of the last day of this month |
+| `new` | `closing` of who wasn't there before |
+| `expansion`, `contraction` | the new plan less the old one, above or below zero |
+| `churn` | `opening` of who left, below zero |
+
+`opening` and the five of them make `closing`. Who joins and leaves within a month isn't there.
+A change of plan counts when it was **made**, also when it is dated back, so a month that is over doesn't change.
+
+**`rep_membership_bridge`**: one row per month with their sums, and how many members were there, came, left and are there.
+
 ## Goods
 
 **What a piece costs.** What the order to the supplier says, in euros at the rate of the day on which the box came, rounded to four decimals. A higher
```

- [ ] **Write the tests**

`world/tests/test_ads.py`:

```python
import unittest
from datetime import date
from decimal import Decimal

from world.ads import AdCost, ad_costs, campaign_key, staged
from world.clicks import CAMPAIGNS

JUNE, JULY = date(2026, 6, 30), date(2026, 7, 1)


class AdCosts(unittest.TestCase):
    def test_only_the_last_three_days_still_change(self):
        before, after = ({(r.day, r.channel): r.micros for r in ad_costs(1, today)} for today in (JUNE, JULY))
        changed = {day for (day, channel), micros in before.items() if after[day, channel] != micros}
        self.assertEqual(changed, {date(2026, 6, 28)})
        self.assertEqual(after.keys() - before.keys(), {(JULY, channel) for channel in ("Search", "Social", "Partner")})

    def test_the_platform_and_the_links_mean_the_same_campaigns(self):
        linked = {(source, campaign_key(name)) for source, name in CAMPAIGNS}
        self.assertEqual({(source, campaign) for _, source, campaign, _ in staged(ad_costs(1, JUNE))} - linked, set())

    def test_millionths_become_euros(self):
        row = AdCost(JUNE, "Social", "Summer Sale", 12_345_678)
        self.assertEqual(staged([row]), [(JUNE, "social", "summersale", Decimal("12.345678"))])
```

```diff
diff --git a/world/tests/test_clicks.py b/world/tests/test_clicks.py
index d67f585..ad4052e 100644
--- a/world/tests/test_clicks.py
+++ b/world/tests/test_clicks.py
@@ -1,9 +1,10 @@
 import gzip
 import json
 import unittest
-from datetime import date, datetime, timedelta
+from datetime import date, datetime, timedelta, timezone
 
-from world.clicks import MOST_DAYS_LATE, Click, Delivery, as_event, deliver, local_day
+from world.clicks import MOST_DAYS_LATE, Click, Delivery, as_event, deliver, local_day, shopping
+from world.company import Order
 
 JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
 FIRST_OF_JULY = [date(2026, 7, 1)]
@@ -58,5 +59,29 @@ class Clicks(unittest.TestCase):
         self.assertEqual((sent["campaign"], sent["device"]), ({"source": "search", "name": "tents"}, "phone"))
 
 
+class Shopping(unittest.TestCase):
+    AT = datetime(2026, 7, 1, 10, tzinfo=timezone.utc)
+
+    def setUp(self):
+        self.orders = [Order(n, 1_000 + n, "paid", self.AT, self.AT) for n in range(200)]
+
+    def test_who_orders_was_there_just_before_and_signed_in(self):
+        found = [shopping(1, order) for order in self.orders]
+        self.assertTrue(60 < sum(map(bool, found)) < 140)
+        for order, deliveries in zip(self.orders, found):
+            if deliveries:
+                click = deliveries[0].click
+                self.assertEqual(click.customer_id, order.customer_id)
+                self.assertLess(click.occurred_at, self.AT.replace(tzinfo=None))
+        self.assertIn(None, {delivery.click.customer_id for deliveries in found for delivery in deliveries})
+
+    def test_a_guest_leaves_no_trace(self):
+        self.assertEqual([shopping(1, Order(n, None, "paid", self.AT, self.AT)) for n in range(50)], [[]] * 50)
+
+    def test_the_visits_before_an_order_of_tomorrow_are_in_the_files_of_today(self):
+        clicks = deliver({}.__setitem__, 1, JUNE, self.orders)
+        self.assertTrue(any(click.event_id.startswith("o") for click in clicks))
+
+
 def day_of(text: str) -> date:
     return local_day(datetime.fromisoformat(text.removesuffix("Z")))
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.ads'` and `ImportError: cannot import name 'shopping' from 'world.clicks'`

- [ ] **Let customers look around, and export the costs**

`world/ads.py`:

```python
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
```

```diff
diff --git a/world/clicks.py b/world/clicks.py
index 7c3e329..426bc45 100644
--- a/world/clicks.py
+++ b/world/clicks.py
@@ -4,15 +4,16 @@ import gzip
 import json
 import random
 from collections import defaultdict
-from collections.abc import Callable
+from collections.abc import Callable, Iterable
 from dataclasses import astuple, dataclass
 from datetime import date, datetime, time, timedelta, timezone
 
-from world.company import BERLIN, CUSTOMERS, OPENED, moment
+from world.company import BERLIN, CUSTOMERS, OPENED, Order, moment
 
 VISITS = 60  # a day
 MOST_DAYS_LATE = 3
 LATE, TWICE = 0.04, 0.03
+MOST_DAYS_BEFORE = 45  # of an order, on which its customer looked around
 # From this day on, the tracker sends the campaign and the device as fields. Before, a campaign was only in the address.
 NEW_TRACKER = date(2026, 3, 1)
 CAMPAIGNS = [("newsletter", "summer_sale"), ("search", "tents"), ("social", "summer_sale"), ("partner", "alps-2026")]
@@ -63,28 +64,60 @@ def visits(seed: int, day: date) -> list[Delivery]:
         customer = rng.randint(1, CUSTOMERS) if rng.random() < 0.3 else None
         source, name = rng.choice(CAMPAIGNS) if rng.random() < 0.4 else (None, None)
         device = rng.choice(["phone", "tablet", "desktop"])
-        for page in range(rng.randint(1, 6)):
-            path = rng.choice([*PAGES, f"/p/HO-{rng.randrange(400):04}"])
-            days_late = rng.randint(1, MOST_DAYS_LATE) if rng.random() < LATE else 0
-            received = later(rng, at, days_late) if days_late else at + timedelta(milliseconds=rng.randrange(50, 3000))
-            click = Click(
-                f"{day:%Y%m%d}-{visit}-{page}",
-                visitor,
-                customer,
-                at,
-                received,
-                path,
-                # Only the first page of a visit has the tags of the campaign.
-                source if page == 0 else None,
-                name if page == 0 else None,
-                device if day >= NEW_TRACKER else None,
-                at.date(),
-            )
-            deliveries.append(Delivery(received, click, True))
-            if days_late < MOST_DAYS_LATE and rng.random() < TWICE:
-                again = later(rng, at, rng.randint(days_late + 1, MOST_DAYS_LATE))
-                deliveries.append(Delivery(again, click, False))
-            at += timedelta(seconds=rng.randrange(5, 900), milliseconds=rng.randrange(1000))
+        deliveries += pages(rng, f"{day:%Y%m%d}-{visit}", visitor, customer, at, (source, name), device)
+    return deliveries
+
+
+def pages(
+    rng: random.Random,
+    visit: str,
+    visitor: str,
+    customer: int | None,
+    at: datetime,
+    campaign: tuple[str | None, str | None],
+    device: str,
+) -> list[Delivery]:
+    deliveries, day = [], local_day(at)
+    for page in range(rng.randint(1, 6)):
+        path = rng.choice([*PAGES, f"/p/HO-{rng.randrange(400):04}"])
+        days_late = rng.randint(1, MOST_DAYS_LATE) if rng.random() < LATE else 0
+        received = later(rng, at, days_late) if days_late else at + timedelta(milliseconds=rng.randrange(50, 3000))
+        click = Click(
+            f"{visit}-{page}",
+            visitor,
+            customer,
+            at,
+            received,
+            path,
+            # Only the first page of a visit has the tags of the campaign.
+            *(campaign if page == 0 else (None, None)),
+            device if day >= NEW_TRACKER else None,
+            at.date(),
+        )
+        deliveries.append(Delivery(received, click, True))
+        if days_late < MOST_DAYS_LATE and rng.random() < TWICE:
+            again = later(rng, at, rng.randint(days_late + 1, MOST_DAYS_LATE))
+            deliveries.append(Delivery(again, click, False))
+        at += timedelta(seconds=rng.randrange(5, 900), milliseconds=rng.randrange(1000))
+    return deliveries
+
+
+def shopping(seed: int, order: Order) -> list[Delivery]:
+    """The visits that led to an order: one just before it, signed in, and some in the weeks before, often not signed in or on
+    another device. Of every second order the tracker saw nothing."""
+    rng = random.Random(f"{seed} shopping {order.id}")
+    if order.customer_id is None or rng.random() < 0.5:
+        return []
+    ordered_at = order.ordered_at.astimezone(timezone.utc).replace(tzinfo=None)
+    minutes_before = [rng.randint(3, 20)]
+    minutes_before += [rng.randint(24 * 60, MOST_DAYS_BEFORE * 24 * 60) for _ in range(rng.randint(0, 4))]
+    deliveries = []
+    for visit, minutes in enumerate(minutes_before):
+        device = rng.choice(["phone", "desktop"])
+        customer = order.customer_id if visit == 0 or rng.random() < 0.4 else None
+        campaign = rng.choice(CAMPAIGNS) if rng.random() < 0.5 else (None, None)
+        at = ordered_at - timedelta(minutes=minutes)
+        deliveries += pages(rng, f"o{order.id}-{visit}", f"c{order.customer_id}-{device}", customer, at, campaign, device)
     return deliveries
 
 
@@ -113,14 +146,23 @@ def as_text(utc: datetime) -> str:
     return f"{utc.isoformat(timespec='milliseconds')}Z"
 
 
-def deliver(put: Callable[[str, bytes], None], seed: int, days: list[date]) -> list[Click]:
-    """Put the files of these days into the bucket. Returns the events that came for the first time."""
+def deliver(
+    put: Callable[[str, bytes], None], seed: int, days: list[date], orders: Iterable[Order] = ()
+) -> list[Click]:
+    """Put the files of these days into the bucket. Returns the events that came for the first time.
+
+    `orders` are all that there will ever be: who orders tomorrow has looked around today.
+    """
     received = defaultdict(list)
     # A visit can go on after midnight, so its last events are received a day later still.
     first = max(days[0] - timedelta(days=MOST_DAYS_LATE + 1), OPENED.date())
     for number in range((days[-1] - first).days + 1):
         for delivery in visits(seed, first + timedelta(days=number)):
             received[local_day(delivery.received_at)].append(delivery)
+    for order in orders:
+        for delivery in shopping(seed, order):
+            if delivery.click.occurred_at.replace(tzinfo=timezone.utc) >= OPENED:
+                received[local_day(delivery.received_at)].append(delivery)
     clicks = []
     for day in days:
         of_day = sorted(received[day], key=lambda delivery: (delivery.received_at, delivery.click.event_id))
diff --git a/world/files.py b/world/files.py
index a4dd3c6..9115934 100644
--- a/world/files.py
+++ b/world/files.py
@@ -1,12 +1,12 @@
 """Everything that arrives as a file, in S3 or from the bank, day after day, and what the staging models should make of it."""
 
-from collections.abc import Callable
+from collections.abc import Callable, Iterable
 from dataclasses import astuple, dataclass, field
 from datetime import date
 from pathlib import Path
 
-from world import carrier, clicks, office, tills
-from world.company import State
+from world import ads, carrier, clicks, office, tills
+from world.company import Order, State
 
 
 @dataclass
@@ -16,6 +16,7 @@ class Files:
     folder: Path
     put: Callable[[str, bytes], None]  # a file into the bucket
     seed: int
+    orders: Iterable[Order] = ()  # all until the last day, for the visits that lead to them
     right: dict[str, list[tuple]] = field(default_factory=dict)
     rates: bytes = b""
 
@@ -34,10 +35,15 @@ class Files:
             "stg_shipments": from_carrier.shipments,
             "stg_shipment_events": from_carrier.events,
             "stg_freight_charges": from_carrier.charges,
-            "stg_clicks": clicks.deliver(self.put, self.seed, days),
+            "stg_clicks": clicks.deliver(self.put, self.seed, days, self.orders),
             "stg_exchange_rates": office.rates(self.seed, days),
         }
         for model, rows in new.items():
             self.right.setdefault(model, []).extend(astuple(row) for row in rows)
         self.rates = office.rates_as_csv([office.Rate(*row) for row in self.right["stg_exchange_rates"]])
+        # The whole file is new each day, as the platform still corrects the last ones.
+        costs = ads.ad_costs(self.seed, days[-1])
+        ads.write_ad_costs(self.folder / "ad_costs.csv", costs)
+        self.right["stg_ad_costs"] = ads.staged(costs)
+        new["stg_ad_costs"] = costs
         return {model for model, rows in new.items() if rows}
```

- [ ] **Read the costs, and compare them**

`project/models/staging/stg_ad_costs.sql`:

```sql
-- What the platform counts in millionths of a euro. It writes `Summer Sale` where our links say `summer_sale`: only letters and
-- digits are compared.
SELECT
  CAST(day AS DATE) AS day,
  lower(channel) AS source,
  regexp_replace(lower(campaign), '[^a-z0-9]', '', 'g') AS campaign,
  CAST(CAST(cost_micros AS DECIMAL(20, 6)) / 1000000 AS DECIMAL(14, 6)) AS euros
FROM ad_costs
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 6607e12..0fdc8d9 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -29,6 +29,7 @@ till_lines = { path = "../.work/prepared/tills", format = "csv", has_header = fa
 carrier_lines = { path = "../.work/prepared/tracking", format = "csv", has_header = false, delimiter = "~" }
 carrier_charges = { path = "../.work/prepared/bills", format = "csv" }
 budget = { path = "../.work/incoming/budget.xlsx", sheet = "Budget 2026" }
+ad_costs = { path = "../.work/incoming/ad_costs.csv", format = "csv" }
 exchange_rates = { path = "${RATES_URL}", format = "csv" }
 shops = { type = "sqlite", connection = "../.work/incoming/shops.db", table = "shops" }
 
@@ -226,6 +227,10 @@ document = ["not_null"]
 first_day = ["not_null"]
 euros = ["not_null"]
 
+[tests.stg_ad_costs]
+source = ["not_null"]
+euros = ["not_null"]
+
 [tests.rep_supplier_invoices]
 invoice = ["not_null", "unique"]
 
```

```diff
diff --git a/check/play.py b/check/play.py
index 4c44d0d..9ddfe7a 100644
--- a/check/play.py
+++ b/check/play.py
@@ -46,6 +46,7 @@ READS_FILES = {
     "stg_shipment_events",
     "stg_freight_charges",
     "stg_budget",
+    "stg_ad_costs",
     "stg_clicks",
     "stg_ticket_messages",
     "dim_date",
@@ -158,13 +159,14 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
         server.execute("CREATE DATABASE reports")
     bucket.create()
     dimensions, starts = Dimensions(), []
-    files, payments = Files(WORK / "incoming", bucket.put, SEED), Payments(SEED)
+    states, payments = company.days(SEED, LAST_DAY), Payments(SEED)
+    files = Files(WORK / "incoming", bucket.put, SEED, list(states[-1].orders.values()))
     good = True
     # Nothing is prepared: the loader's temporary table has other columns each time.
     with psycopg.connect(f"{SERVER}/store", autocommit=True, prepare_threshold=None) as connection:
         store.create(connection)
         before = None
-        for day, now in enumerate(company.days(SEED, LAST_DAY)):
+        for day, now in enumerate(states):
             paid = payments.work(company.dates(day), before, now)
             billing.billing.work(company.dates(day), now)
             changed = store.load(connection, before, now, paid)
```

- [ ] **See everything pass**

Run: `./testbed test`
Expected: `Ran 135 tests`, `OK`

Run: `./testbed run`
Expected: `Everything is right`, with 201,554 rows in `stg_clicks` and 1,638 in `stg_ad_costs` on day 0

- [ ] **Commit**

```bash
git add docs/reports.md world project check/play.py && git commit -m "feat: add visits that lead to orders, and the costs of advertising"
```

### Task 3: The right answers

- [ ] **Write the tests**

`world/tests/test_visits.py`:

```python
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.company import Order, State
from world.payments import Payment, Payments
from world.visits import right, shares

NOON = datetime(2026, 6, 10, 12)
COSTS = [(date(2026, 6, 1), "search", "tents", Decimal("4.005")), (date(2026, 6, 2), "search", "tents", Decimal("4.001"))]


def click(name: str, minutes: float, customer: int | None = None, campaign: str | None = None, visitor: str = "v") -> tuple:
    at = NOON + timedelta(minutes=minutes)
    return (name, visitor, customer, at, at, "/", campaign and "search", campaign, "phone", at.date())


def found(clicks: list[tuple], paid: int = 100, back: int = 0) -> dict[str, list[tuple]]:
    at = NOON.replace(tzinfo=timezone.utc)
    money = [Payment(1, 1, "sales", Decimal(paid), at)]
    if back:
        money.append(Payment(2, 1, "returned", Decimal(-back), at))
    return right(State({}, {1: Order(1, 7, "paid", at, at)}, {}, {}), Payments(1, money), clicks, COSTS)


def sessions(*clicks: tuple) -> list[tuple]:
    """Of each visit its first click, its customer and its pages."""
    return [(row[0], row[2], row[7]) for row in found(list(clicks))["fct_sessions"]]


def credit(*clicks: tuple) -> dict[str, Decimal]:
    return {row[1]: row[-1] for row in found(list(clicks))["fct_campaign_credit"]}


class Visits(unittest.TestCase):
    def test_a_visit_ends_after_more_than_30_minutes(self):
        self.assertEqual(sessions(click("a", 0), click("b", 30), click("c", 60.1)), [("a", None, 2), ("c", None, 1)])

    def test_a_campaign_begins_a_new_one(self):
        self.assertEqual(sessions(click("a", 0), click("b", 1, campaign="tents")), [("a", None, 1), ("b", None, 1)])

    def test_who_signs_in_later_was_there_before(self):
        clicks = [click("a", 0), click("b", 100, 7), click("c", 200), click("d", 300, 8), click("e", 400)]
        customers = [customer for _, customer, _ in sessions(*clicks)]
        self.assertEqual(customers, [7, 7, 8, 8, None])


class Credit(unittest.TestCase):
    def test_the_first_and_the_last_have_40_percent_each(self):
        self.assertEqual([share / sum(shares(5)) * 100 for share in shares(5)], [40, *[Decimal(20) / 3] * 3, 40])
        clicks = [click(str(n), n * 60 - 300, 7, "tents") for n in range(4)]
        self.assertEqual(credit(*clicks), {"0": Decimal(40), "1": Decimal(10), "2": Decimal(10), "3": Decimal(40)})

    def test_two_have_half_each_to_the_cent(self):
        clicks = [click("a", -90, 7, "tents"), click("b", -10, 7, "tents")]
        rows = found(clicks, paid=1)["fct_campaign_credit"]
        self.assertEqual([row[-1] for row in rows], [Decimal("0.50"), Decimal("0.50")])

    def test_only_visits_of_the_customer_in_the_30_days_before(self):
        month = 30 * 24 * 60
        clicks = [
            click("too early", -month, 7, "tents"),
            click("just right", 1 - month, 7, "tents"),
            click("after it", 1, 7, "tents"),
            click("no campaign", -100, 7, visitor="w"),
            click("somebody else", -100, 8, "tents", visitor="x"),
        ]
        self.assertEqual(credit(*clicks), {"just right": Decimal(100)})

    def test_what_is_paid_back_was_worth_nothing(self):
        self.assertEqual(found([click("a", -9, 7, "tents")], back=100)["fct_campaign_credit"], [])


class TheReturn(unittest.TestCase):
    JUNE = date(2026, 6, 1)

    def test_is_revenue_for_each_euro(self):
        rows = found([click("a", -9, 7, "tents"), click("b", 100)])["rep_marketing_return"]
        # The costs are added before they are rounded: 8.006.
        campaign = (self.JUNE, "search", "tents", 1, 1, Decimal(100), Decimal("8.01"), Decimal("12.48"))
        self.assertEqual(sorted(rows), [(self.JUNE, "none", "none", 1, 0, Decimal(0), Decimal(0), None), campaign])

    def test_an_order_without_a_campaign_is_with_none(self):
        rows = {row[1]: row[4:6] for row in found([])["rep_marketing_return"]}
        self.assertEqual(rows, {"none": (1, Decimal(100)), "search": (0, Decimal(0))})
```

`world/tests/test_members.py`:

```python
import unittest
from datetime import date, datetime
from decimal import Decimal

from world.billing import Billing, Membership, PlanChange
from world.members import per_month, right

APRIL, MAY, JUNE = (date(2026, month, 1) for month in (4, 5, 6))
END = date(2026, 6, 10)


def member(key: str, plan: str, start: datetime, end: datetime | None = None, currency: str = "EUR") -> Membership:
    status = "cancelled" if end else "active"
    return Membership(key, "a@example.com", "Anna", "10115", plan, status, currency, start, end)


def billing(*members: Membership, changes: tuple[PlanChange, ...] = ()) -> Billing:
    return Billing(1, {m.id: m for m in members}, {change.id: change for change in changes})


def months(found: Billing) -> dict[date, tuple]:
    """Of one member: opening, rates, new, expansion, contraction, churn, closing."""
    return {row[0]: row[3:] for row in right(END, found)["fct_membership_months"]}


def euros(*amounts: str) -> tuple[Decimal, ...]:
    return tuple(map(Decimal, amounts))


class TheBridge(unittest.TestCase):
    def test_a_yearly_plan_counts_by_the_month(self):
        self.assertEqual([per_month(plan) for plan in ("basic_monthly", "basic_yearly")], [Decimal("4.90"), Decimal("4.08")])

    def test_who_comes_stays_and_leaves(self):
        found = months(billing(member("1", "basic_monthly", datetime(2026, 4, 3), datetime(2026, 6, 2))))
        self.assertEqual(found[APRIL], euros("0", "0", "4.90", "0", "0", "0", "4.90"))
        self.assertEqual(found[MAY], euros("4.90", "0", "0", "0", "0", "0", "4.90"))
        self.assertEqual(found[JUNE], euros("4.90", "0", "0", "0", "0", "-4.90", "0"))

    def test_a_change_counts_when_it_was_made(self):
        change = PlanChange("c", "1", "basic_monthly", "plus_monthly", datetime(2026, 4, 28), datetime(2026, 5, 4))
        found = months(billing(member("1", "plus_monthly", datetime(2026, 4, 3)), changes=(change,)))
        self.assertEqual(found[APRIL], euros("0", "0", "4.90", "0", "0", "0", "4.90"))
        self.assertEqual(found[MAY], euros("4.90", "0", "0", "5.00", "0", "0", "9.90"))

    def test_the_month_ends_at_midnight_in_berlin(self):
        # 22:30 in UTC is half past midnight.
        found = months(billing(member("1", "basic_monthly", datetime(2026, 4, 30, 22, 30))))
        self.assertEqual(min(month for month, row in found.items() if row[-1]), MAY)

    def test_another_rate_is_neither_more_nor_less_of_a_plan(self):
        opening, rates, *others, closing = months(billing(member("1", "plus_monthly", datetime(2026, 4, 3), currency="CHF")))[MAY]
        self.assertEqual((opening + rates, set(others)), (closing, {Decimal(0)}))
        self.assertNotEqual(rates, 0)

    def test_the_report_counts_the_members(self):
        found = billing(
            member("1", "basic_monthly", datetime(2026, 4, 3)),
            member("2", "plus_monthly", datetime(2026, 4, 3), datetime(2026, 5, 9)),
            member("3", "plus_monthly", datetime(2026, 5, 3)),
            member("gone at once", "plus_monthly", datetime(2026, 5, 3), datetime(2026, 5, 4)),
        )
        report = {row[0]: row[1:] for row in right(END, found)["rep_membership_bridge"]}
        self.assertEqual(report[MAY], (2, 1, 1, 2, *euros("14.80", "0", "9.90", "0", "0", "-9.90", "14.80")))
```

- [ ] **See them fail**

Run: `./testbed test`
Expected: `ModuleNotFoundError: No module named 'world.visits'`, and the same for `world.members`

- [ ] **Follow the rules in Python**

`world/visits.py`:

```python
"""The right visits, the credit of campaigns and the return on their costs, by the rules in docs/reports.md."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from world.ads import campaign_key
from world.answers import CENT, split
from world.clicks import Click, local_day
from world.company import State
from world.payments import Payments, in_utc

BREAK, WINDOW = timedelta(minutes=30), timedelta(days=30)
NONE = ("none", "none")


@dataclass
class Visit:
    """It grows with each click."""

    id: str
    visitor_id: str
    started_at: datetime
    ended_at: datetime
    source: str | None
    campaign: str | None
    device: str | None
    customer_id: int | None = None
    is_signed_in: bool = False
    pages: int = 0

    @property
    def row(self) -> tuple:
        who = (self.id, self.visitor_id, self.customer_id, self.is_signed_in)
        when = (self.started_at, self.ended_at, local_day(self.started_at))
        return (*who, *when, self.pages, self.source, self.campaign, self.device)


@dataclass(frozen=True)
class Credit:
    order_id: int
    session_id: str
    day: date  # of the order
    source: str
    campaign: str
    touch: int
    touches: int
    euros: Decimal


def right(state: State, payments: Payments, clicks: list[tuple], costs: list[tuple]) -> dict[str, list[tuple]]:
    found = visits([Click(*click) for click in clicks])
    worth = defaultdict(Decimal)
    for payment in payments.all:
        worth[payment.order_id] += payment.amount
    worth = {order: euros for order, euros in worth.items() if euros > 0}
    credits = credit(state, worth, found)
    return {
        "fct_sessions": [visit.row for visit in found],
        "fct_campaign_credit": [tuple(vars(row).values()) for row in credits],
        "rep_marketing_return": marketing_return(state, worth, found, credits, costs),
    }


def visits(clicks: list[Click]) -> list[Visit]:
    """All clicks of all visitors in the order in which they happened, each added to the open visit of its visitor."""
    found, now = [], {}
    for click in sorted(clicks, key=lambda click: (click.occurred_at, click.event_id)):
        visit = now.get(click.visitor_id)
        if visit is None or click.campaign_source or click.occurred_at - visit.ended_at > BREAK:
            campaign = click.campaign_name and campaign_key(click.campaign_name)
            at = click.occurred_at
            visit = Visit(click.event_id, click.visitor_id, at, at, click.campaign_source, campaign, click.device)
            now[click.visitor_id] = visit
            found.append(visit)
        visit.ended_at = click.occurred_at
        visit.pages += 1
        if click.customer_id and not visit.is_signed_in:
            visit.customer_id, visit.is_signed_in = click.customer_id, True
    following = {}
    for visit in reversed(found):
        if visit.is_signed_in:
            following[visit.visitor_id] = visit.customer_id
        else:
            visit.customer_id = following.get(visit.visitor_id)
    return found


def credit(state: State, worth: dict[int, Decimal], found: list[Visit]) -> list[Credit]:
    of_customer = defaultdict(list)
    for visit in found:
        if visit.source and visit.customer_id:
            of_customer[visit.customer_id].append(visit)
    rows = []
    for number, euros in worth.items():
        order = state.orders[number]
        at = in_utc(order.ordered_at)
        touches = [v for v in of_customer[order.customer_id] if at - WINDOW < v.started_at <= at]
        touches.sort(key=lambda visit: (visit.started_at, visit.id))
        for touch, (visit, share) in enumerate(zip(touches, split(euros, shares(len(touches)))), 1):
            row = (number, visit.id, local_day(at), visit.source, visit.campaign, touch, len(touches), share)
            rows.append(Credit(*row))
    return rows


def shares(touches: int) -> list[Decimal]:
    """In percent."""
    if touches <= 2:
        return [Decimal(1)] * touches
    # Times the number in the middle, so that they stay whole.
    middle = touches - 2
    return [Decimal(40 * middle), *[Decimal(20)] * middle, Decimal(40 * middle)]


def marketing_return(
    state: State, worth: dict[int, Decimal], found: list[Visit], credits: list[Credit], costs: list[tuple]
) -> list[tuple]:
    counts, revenue = defaultdict(int), defaultdict(Decimal)
    spent, orders = defaultdict(Decimal), defaultdict(set)
    for visit in found:
        key = (visit.source, visit.campaign) if visit.source else NONE
        counts[local_day(visit.started_at).replace(day=1), *key] += 1
    for row in credits:
        key = (row.day.replace(day=1), row.source, row.campaign)
        orders[key].add(row.order_id)
        revenue[key] += row.euros
    for number in worth.keys() - {row.order_id for row in credits}:
        key = (local_day(in_utc(state.orders[number].ordered_at)).replace(day=1), *NONE)
        orders[key].add(number)
        revenue[key] += worth[number]
    for day, source, campaign, euros in costs:
        spent[day.replace(day=1), source, campaign] += euros
    rows = []
    for key in counts.keys() | orders.keys() | spent.keys():
        cost = spent[key].quantize(CENT, ROUND_HALF_UP)
        per_euro = (revenue[key] / cost).quantize(CENT, ROUND_HALF_UP) if cost else None
        rows.append((*key, counts[key], len(orders[key]), revenue[key], cost, per_euro))
    return rows
```

`world/members.py`:

```python
"""The right membership bridge, by the rules in docs/reports.md.

It plays everything that happened to the members in its order and looks at who is there at the end of each month.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT
from world.billing import PLANS, Billing
from world.carrier import in_utc
from world.company import BERLIN
from world.money import in_euro

NOTHING = Decimal("0.00")
YEAR = 365


def right(today: date, billing: Billing) -> dict[str, list[tuple]]:
    rows = months(today, billing)
    return {"fct_membership_months": rows, "rep_membership_bridge": bridge(rows)}


def happened(billing: Billing) -> list[tuple[datetime, str, str | None]]:
    """When, to which membership, and the plan that it has since then: None when it ended."""
    first = {}
    for change in sorted(billing.changes.values(), key=lambda change: change.created_at):
        first.setdefault(change.membership_id, change.from_plan)
    events = [(m.started_at, m.id, first.get(m.id, m.plan)) for m in billing.memberships.values()]
    events += [(change.created_at, change.membership_id, change.to_plan) for change in billing.changes.values()]
    events += [(m.ended_at, m.id, None) for m in billing.memberships.values() if m.ended_at]
    return sorted(events, key=lambda event: event[0])


def months(today: date, billing: Billing) -> list[tuple]:
    events, rows, before, last_day = happened(billing), [], {}, None
    month, plans = events[0][0].date().replace(day=1), {}
    while month <= today:
        end = min(month.replace(day=monthrange(month.year, month.month)[1]), today)
        midnight = in_utc(datetime.combine(end + timedelta(days=1), datetime.min.time(), BERLIN))
        while events and events[0][0] < midnight:
            _, key, plan = events.pop(0)
            plans = {**plans, key: plan}
        now = {key: plan for key, plan in plans.items() if plan}
        for key in before.keys() | now.keys():
            old, new = before.get(key), now.get(key)
            currency = billing.memberships[key].currency

            def euros(plan: str, day: date) -> Decimal:
                return in_euro(billing.seed, day, per_month(plan), currency)

            opening = euros(old, last_day) if old else NOTHING
            closing = euros(new, end) if new else NOTHING
            moves = dict.fromkeys(["rates", "new", "expansion", "contraction", "churn"], NOTHING)
            if not old:
                moves["new"] = closing
            elif not new:
                moves["churn"] = -opening
            else:
                moves["rates"] = euros(old, end) - opening
                change = closing - euros(old, end)
                moves["expansion" if change > 0 else "contraction"] = change
            rows.append((month, key, new, opening, *moves.values(), closing))
        before, last_day = now, end
        month = (month + timedelta(days=32)).replace(day=1)
    return rows


def per_month(plan: str) -> Decimal:
    cents, days = PLANS[plan]
    return (Decimal(cents) / 100 / (12 if days == YEAR else 1)).quantize(CENT, ROUND_HALF_UP)


def bridge(rows: list[tuple]) -> list[tuple]:
    found = defaultdict(lambda: [0, 0, 0, 0, *[NOTHING] * 7])
    for month, _, plan, *amounts in rows:
        opening, closing = amounts[0], amounts[-1]
        sums = found[month]
        for place, counts in enumerate((opening > 0, not opening, not closing, closing > 0)):
            sums[place] += counts
        for place, amount in enumerate(amounts, 4):
            sums[place] += amount
    return [(month, *sums) for month, sums in found.items()]
```

- [ ] **See them pass**

Run: `./testbed test`
Expected: `Ran 150 tests`, `OK`

- [ ] **Commit**

```bash
git add world && git commit -m "feat: work out the right visits, campaign credit and membership bridge"
```

### Task 4: The models, compared row by row

- [ ] **Compare them first**

```diff
diff --git a/check/play.py b/check/play.py
index 9ddfe7a..dfe5b66 100644
--- a/check/play.py
+++ b/check/play.py
@@ -15,7 +15,7 @@ from pathlib import Path
 import duckdb
 import psycopg
 
-from world import company, earned, goods, identity, money, store, support
+from world import company, earned, goods, identity, members, money, store, support, visits
 from world.answers import Rows, as_rows, revenue_per_day
 from world.bank import Bank
 from world.billing import Billing, BillingApi
@@ -49,7 +49,9 @@ READS_FILES = {
     "stg_ad_costs",
     "stg_clicks",
     "stg_ticket_messages",
+    "stg_plans",
     "dim_date",
+    "fct_sessions",
 }
 
 
@@ -175,6 +177,8 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             desk.tickets, desk.requests = support.tickets(SEED, day), 0
             # The carrier has what was paid by the evening before.
             new = files.arrive(company.dates(day), before or now)
+            if "stg_clicks" in new:
+                new.add("fct_sessions")
             bank.file = files.rates
             print(f"Day {day}: " + ", ".join(f"{count} {table}" for table, count in changed.items()))
             persons = identity.persons(records := identity.records(now, billing.billing, desk.tickets))
@@ -201,6 +205,8 @@ def play(crm: Crm, bank: Bank, billing: BillingApi, desk: SupportApi, bucket: Bu
             freight = files.right["stg_freight_charges"]
             right |= goods.right(now, databases.warehouse, ledger, payments, freight, databases.products)
             right |= earned.right(today, billing.billing)
+            right |= visits.right(now, payments, right["stg_clicks"], right["stg_ad_costs"])
+            right |= members.right(today, billing.billing)
             for model, rows in right.items():
                 found = from_parquet(model)
                 good &= is_right(model, rows, with_days(found, starts) if model == "dim_product" else found)
```

- [ ] **See it fail**

Run: `./testbed run`
Expected: it stops on day 0, as there is no `fct_sessions.parquet`

- [ ] **Follow the rules in SQL**

`project/seeds/plans.csv`:

```text
plan,price,months
basic_monthly,4.90,1
plus_monthly,9.90,1
basic_yearly,49.00,12
plus_yearly,99.00,12
```

`project/models/staging/stg_plans.sql`:

```sql
-- The price list. A plan costs the same number of euros and of francs.
SELECT plan, CAST(price AS DECIMAL(10, 2)) AS price, CAST(months AS BIGINT) AS months FROM plans
```

`project/models/facts/fct_sessions.sql`:

```sql
-- A visit: the clicks of a visitor without a break of more than 30 minutes. Who comes by a campaign begins a new one. Clicks
-- that arrive late can join two visits, so the model is built whole.
WITH marked AS (
  SELECT
    *,
    CASE
      WHEN campaign_source IS NULL AND occurred_at <= lag(occurred_at) OVER clicks + INTERVAL '30 minutes' THEN 0
      ELSE 1
    END AS begins
  FROM stg_clicks
  WINDOW clicks AS (PARTITION BY visitor_id ORDER BY occurred_at, event_id)
), numbered AS (
  SELECT *, sum(begins) OVER (PARTITION BY visitor_id ORDER BY occurred_at, event_id) AS visit FROM marked
), visits AS (
  SELECT
    visitor_id, visit,
    first_value(event_id ORDER BY occurred_at, event_id) AS session_id,
    first_value(customer_id ORDER BY occurred_at, event_id) FILTER (WHERE customer_id IS NOT NULL) AS signed_in,
    min(occurred_at) AS started_at,
    max(occurred_at) AS ended_at,
    count(*) AS pages,
    max(campaign_source) AS source,
    regexp_replace(lower(max(campaign_name)), '[^a-z0-9]', '', 'g') AS campaign,
    first_value(device ORDER BY occurred_at, event_id) AS device
  FROM numbered
  GROUP BY visitor_id, visit
)
SELECT
  session_id,
  visitor_id,
  -- Nobody signed in: the next one who does on this device.
  first_value(signed_in) IGNORE NULLS OVER (
    PARTITION BY visitor_id ORDER BY visit ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
  ) AS customer_id,
  signed_in IS NOT NULL AS is_signed_in,
  started_at,
  ended_at,
  CAST(started_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
  pages, source, campaign, device
FROM visits
```

`project/models/facts/fct_campaign_credit.sql`:

```sql
-- What an order brought, shared over the visits by a campaign in the 30 days before it: 40% for the first, 40% for the last and
-- 20% for all between them. The shares are in whole numbers, and the sum so far is rounded, so no cent gets lost.
WITH touches AS (
  SELECT
    o.order_id, s.session_id, o.paid - o.refunded AS worth, s.source, s.campaign,
    CAST(o.ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day,
    row_number() OVER (PARTITION BY o.order_id ORDER BY s.started_at, s.session_id) AS touch,
    count(*) OVER (PARTITION BY o.order_id) AS touches
  FROM fct_orders o
  JOIN fct_sessions s ON s.customer_id = o.customer_id
  WHERE s.source IS NOT NULL AND o.paid > o.refunded
    AND s.started_at <= o.ordered_at AND s.started_at > o.ordered_at - INTERVAL '30 days'
), weighted AS (
  SELECT
    *,
    CASE
      WHEN touches <= 2 THEN 1
      WHEN touch IN (1, touches) THEN 2 * (touches - 2)
      ELSE 1
    END AS weight
  FROM touches
), summed AS (
  SELECT
    *,
    sum(weight) OVER (PARTITION BY order_id ORDER BY touch) AS until,
    sum(weight) OVER (PARTITION BY order_id) AS whole
  FROM weighted
)
SELECT
  order_id, session_id, day, source, campaign, touch, touches,
  CAST(round(worth * until / whole, 2) - round(worth * (until - weight) / whole, 2) AS DECIMAL(12, 2)) AS euros
FROM summed
```

`project/models/facts/fct_membership_months.sql`:

```sql
-- What a member pays per month, and how that changed since the end of the month before. A change of plan counts when it was
-- made, also when it is dated back, so no month that is over changes.
WITH versions AS (
  SELECT
    m.membership_id,
    coalesce(first_value(c.from_plan) OVER (PARTITION BY m.membership_id ORDER BY c.created_at), m.plan) AS plan,
    m.started_at AS valid_from
  FROM stg_memberships m
  LEFT JOIN stg_plan_changes c ON c.membership_id = m.membership_id
  QUALIFY row_number() OVER (PARTITION BY m.membership_id ORDER BY c.created_at) = 1
  UNION ALL
  SELECT membership_id, to_plan AS plan, created_at AS valid_from FROM stg_plan_changes
), plans_then AS (
  SELECT
    v.membership_id, v.plan, m.currency, v.valid_from,
    coalesce(lead(v.valid_from) OVER (PARTITION BY v.membership_id ORDER BY v.valid_from), m.ended_at) AS valid_to
  FROM versions v
  JOIN stg_memberships m ON m.membership_id = v.membership_id
), last_day AS (
  SELECT max(day) AS today FROM fct_payments
), months AS (
  SELECT
    CAST(date_trunc('month', d.day) AS DATE) AS month,
    max(d.day) AS last_day,
    CAST(max(d.day) + 1 AS TIMESTAMP) AT TIME ZONE 'Europe/Berlin' AS ends_at
  FROM dim_date d
  CROSS JOIN last_day l
  WHERE d.day <= l.today AND d.day >= (SELECT date_trunc('month', min(started_at)) FROM stg_memberships)
  GROUP BY 1
), members AS (
  SELECT m.month, p.membership_id, p.plan, p.currency
  FROM months m
  JOIN plans_then p ON p.valid_from < m.ends_at AND (p.valid_to IS NULL OR p.valid_to >= m.ends_at)
), pairs AS (
  SELECT
    coalesce(n.month, CAST(o.month + INTERVAL '1 month' AS DATE)) AS month,
    coalesce(n.membership_id, o.membership_id) AS membership_id,
    coalesce(n.currency, o.currency) AS currency,
    o.plan AS old_plan,
    n.plan AS new_plan
  FROM members n
  FULL JOIN members o ON o.membership_id = n.membership_id AND n.month = CAST(o.month + INTERVAL '1 month' AS DATE)
), priced AS (
  SELECT
    p.*,
    round(round(old.price / old.months, 2) / before.per_euro, 2) AS opening,
    round(round(old.price / old.months, 2) / now.per_euro, 2) AS old_now,
    round(round(new.price / new.months, 2) / now.per_euro, 2) AS closing
  FROM pairs p
  JOIN months m ON m.month = p.month
  LEFT JOIN months b ON b.month = CAST(p.month - INTERVAL '1 month' AS DATE)
  JOIN fx_daily now ON now.day = m.last_day AND now.currency = p.currency
  LEFT JOIN fx_daily before ON before.day = b.last_day AND before.currency = p.currency
  LEFT JOIN stg_plans old ON old.plan = p.old_plan
  LEFT JOIN stg_plans new ON new.plan = p.new_plan
)
SELECT
  month,
  membership_id,
  new_plan AS plan,
  CAST(coalesce(opening, 0) AS DECIMAL(12, 2)) AS opening,
  CAST(CASE WHEN closing IS NULL OR opening IS NULL THEN 0 ELSE old_now - opening END AS DECIMAL(12, 2)) AS rates,
  CAST(CASE WHEN opening IS NULL THEN closing ELSE 0 END AS DECIMAL(12, 2)) AS new,
  CAST(coalesce(greatest(closing - old_now, 0), 0) AS DECIMAL(12, 2)) AS expansion,
  CAST(coalesce(least(closing - old_now, 0), 0) AS DECIMAL(12, 2)) AS contraction,
  CAST(CASE WHEN closing IS NULL THEN -opening ELSE 0 END AS DECIMAL(12, 2)) AS churn,
  CAST(coalesce(closing, 0) AS DECIMAL(12, 2)) AS closing
FROM priced
```

`project/models/reports/rep_marketing_return.sql`:

```sql
-- What each campaign brought and what it cost, by month. `none` has the visits without a campaign, and the orders that no
-- campaign led to, so that the revenue is complete.
WITH worth AS (
  SELECT
    order_id, paid - refunded AS euros,
    CAST(ordered_at AT TIME ZONE 'UTC' AT TIME ZONE 'Europe/Berlin' AS DATE) AS day
  FROM fct_orders
  WHERE paid > refunded
), parts AS (
  SELECT day, coalesce(source, 'none') AS source, coalesce(campaign, 'none') AS campaign, session_id, NULL AS order_id, 0 AS revenue, 0 AS cost
  FROM fct_sessions
  UNION ALL
  SELECT day, source, campaign, NULL AS session_id, order_id, euros AS revenue, 0 AS cost FROM fct_campaign_credit
  UNION ALL
  SELECT day, 'none' AS source, 'none' AS campaign, NULL AS session_id, order_id, euros AS revenue, 0 AS cost
  FROM worth WHERE order_id NOT IN (SELECT order_id FROM fct_campaign_credit)
  UNION ALL
  SELECT day, source, campaign, NULL AS session_id, NULL AS order_id, 0 AS revenue, euros AS cost FROM stg_ad_costs
), months AS (
  SELECT
    CAST(date_trunc('month', day) AS DATE) AS month, source, campaign,
    count(session_id) AS visits,
    count(DISTINCT order_id) AS orders,
    CAST(sum(revenue) AS DECIMAL(14, 2)) AS revenue,
    CAST(round(sum(cost), 2) AS DECIMAL(14, 2)) AS cost
  FROM parts
  GROUP BY 1, 2, 3
)
SELECT *, CAST(round(revenue / nullif(cost, 0), 2) AS DECIMAL(14, 2)) AS per_euro FROM months
```

`project/models/reports/rep_membership_bridge.sql`:

```sql
-- From what members paid per month at the end of the last month to what they pay at the end of this one, and why.
SELECT
  month,
  count(*) FILTER (WHERE opening > 0) AS members_opening,
  count(*) FILTER (WHERE opening = 0) AS members_new,
  count(*) FILTER (WHERE closing = 0) AS members_lost,
  count(*) FILTER (WHERE closing > 0) AS members_closing,
  sum(opening) AS opening,
  sum(rates) AS rates,
  sum(new) AS new,
  sum(expansion) AS expansion,
  sum(contraction) AS contraction,
  sum(churn) AS churn,
  sum(closing) AS closing
FROM fct_membership_months
GROUP BY month
```

`project/data_tests/marketing_has_all_revenue.sql`:

```sql
-- Each euro that customers paid and kept paid is with a campaign or with `none`.
SELECT r.revenue, o.worth
FROM (SELECT sum(revenue) AS revenue FROM rep_marketing_return) r
CROSS JOIN (SELECT sum(paid - refunded) AS worth FROM fct_orders) o
WHERE r.revenue IS DISTINCT FROM o.worth
```

`project/data_tests/the_bridge_has_no_hole.sql`:

```sql
-- The steps lead from the opening to the closing, which is the opening of the next month.
SELECT month, opening, closing
FROM (SELECT *, lag(closing) OVER (ORDER BY month) AS before FROM rep_membership_bridge) b
WHERE opening + rates + new + expansion + contraction + churn <> closing OR opening <> coalesce(before, 0)
```

```diff
diff --git a/project/pqflow.toml b/project/pqflow.toml
index 0fdc8d9..0e7a141 100644
--- a/project/pqflow.toml
+++ b/project/pqflow.toml
@@ -35,6 +35,7 @@ shops = { type = "sqlite", connection = "../.work/incoming/shops.db", table = "s
 
 # Kept with the project: a file that somebody adds a year to.
 holidays = "seeds/holidays.csv"
+plans = "seeds/plans.csv"
 
 # A folder per day, dt=2026-07-01, with what the tracker received on it.
 clicks = { path = "s3://halden/clicks/", format = "json", compression = "gzip" }
@@ -231,6 +232,18 @@ euros = ["not_null"]
 source = ["not_null"]
 euros = ["not_null"]
 
+[tests.fct_sessions]
+session_id = ["not_null", "unique"]
+started_at = ["not_null"]
+
+[tests.fct_campaign_credit]
+session_id = ["not_null", { relationships = { table = "fct_sessions", column = "session_id" } }]
+order_id = ["not_null", { relationships = { table = "fct_orders", column = "order_id" } }]
+
+[tests.fct_membership_months]
+membership_id = ["not_null", { relationships = { table = "stg_memberships", column = "membership_id" } }]
+closing = ["not_null"]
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
  ✓ python prepare.py ../.work/incoming ../.work/prepared  2.1s
  ✓ python fetch_messages.py ../.work/prepared/messages  4.9s
    support was asked 1107 times for 1092 tickets
  ✓ pqflow run --test --results ../.work/results.json  5.4s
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
  ✓ customer_identity: 8,952 pairs of the same person, 775 missed, 136 wrong
  ✓ rep_revenue_per_day: 2,701 rows, 0 different
  ✓ published: 2,701 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  2.7s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,701 rows, 0 different
Day 1: 35 customers, 65 orders, 84 order_lines, 56 payments, 7 products, 73 movements, 5 receipts, 1 items out of stock, 46 postings, 3 purchase orders, 5 invoices, 6 invoices paid
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
    support was asked 9 times for 1094 tickets
  ✓ pqflow run --test --results ../.work/results.json  5.1s
    the CRM sent 31 of 4035 contacts, billing was asked 11 times
  ✓ skipped: dim_date, stg_budget, stg_plans
  ✓ pqflow test  1.7s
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
  ✓ customer_identity: 8,999 pairs of the same person, 777 missed, 138 wrong
  ✓ rep_revenue_per_day: 2,707 rows, 0 different
  ✓ published: 2,707 rows, 0 different
  ✓ python prepare.py ../.work/incoming ../.work/prepared  0.2s
  ✓ python fetch_messages.py ../.work/prepared/messages  0.0s
  ✓ pqflow run --results ../.work/results.json  2.7s
  ✓ skipped: dim_date, fct_sessions, stg_ad_costs, stg_budget, stg_clicks, stg_freight_charges, stg_plans, stg_shipment_events, stg_shipments, stg_ticket_messages, stg_till_sales
  ✓ published, after a second run: 2,707 rows, 0 different
Everything is right, after 65s
```

- [ ] **Play six days once**, with `SEED, LAST_DAY = 2, 5` in `check/play.py`, and set it back. Expected: `Everything is right`, with 57,898 rows in `fct_sessions` and 1,768 in `fct_membership_months` at the end

- [ ] **Commit**

```bash
git add project check/play.py && git commit -m "feat: add visits, campaign credit, marketing return and the membership bridge"
```

### Task 5: Does it notice a mistake? And the documentation

Make each change, run `./testbed run`, expect exit code 1, and undo it with `git checkout project`.

- [ ] **Who isn't signed in stays unknown.** In `fct_sessions.sql`, `signed_in AS customer_id` instead of `first_value(signed_in) IGNORE NULLS OVER (…) AS customer_id`. Expected: `fct_sessions: 57,649 rows, 24654 different`, and more in the two models after it
- [ ] **All visits have the same share.** In `fct_campaign_credit.sql`, `THEN 1` instead of `THEN 2 * (touches - 2)`. Expected: `fct_campaign_credit: 10,638 rows, 5718 different`. No cent is lost, so only the comparison sees it
- [ ] **A change of plan counts from the day it is dated back to.** In `fct_membership_months.sql`, `effective_at AS valid_from` instead of `created_at AS valid_from`. Expected: pqflow itself fails on day 0, before anything is compared: `✗ sql  the_bridge_has_no_hole  2 failing rows`

- [ ] **Describe it**

```diff
diff --git a/README.md b/README.md
index 4081094..50d9a46 100644
--- a/README.md
+++ b/README.md
@@ -4,7 +4,7 @@ A made-up company, Halden Outdoor, whose whole ETL runs on [pqflow](https://gith
 pqflow can't do yet. [gaps.md](gaps.md) has the results, and [docs/design.md](docs/design.md) the plan. So far there are
 the small cases for single requirements, and a part of the company: its store, its CRM,
 its warehouse, finance and catalogue, billing and support, everything that arrives as a file and the click stream in S3, with
-57 models, eight of them reports.
+64 models, ten of them reports.
 
 You need Docker and nothing else:
 
@@ -49,6 +49,9 @@ minutes and needs the internet: there are no images of it any more. It also star
 | `world/money.py` | the right facts about orders, payments and the ledger, and the two reports on them |
 | `world/earned.py` | the right earned and deferred revenue of the memberships, day by day |
 | `world/goods.py` | the right costs, stock, margin and supplier invoices, piece by piece and day by day |
+| `world/ads.py` | the costs that the ad platform exports, and corrects for three days |
+| `world/visits.py` | the right visits, the credit of campaigns and the return on their costs |
+| `world/members.py` | the right membership bridge, month by month |
 | `world/dimensions.py` | the right history of customers and products, the tree of accounts, the calendar and the daily rates |
 | `project/` | the pqflow project. `prepare.py` runs before pqflow and converts what it can't read yet; each part names its requirement. `create_views.py` makes the views in MongoDB, `fetch_messages.py` gets the messages of support |
 | `check/play.py` | plays the days and compares |
```

- [ ] **Run everything once more**

Run: `git status --short project && ./testbed test && ./testbed gaps && ./testbed run`
Expected: no changed file in `project`; `Ran 150 tests`, `OK`; `59 measured, 0 different from requirements.toml`; `Everything is right`

- [ ] **Commit, and stop.** Part 2 of step 6 gets a plan of its own

```bash
git add README.md && git commit -m "docs: describe the visits, the campaigns and the membership bridge"
```
