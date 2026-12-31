# The rules of the models

In words first. `world/answers.py` and `project/models/` each follow them on their own, and `./testbed run` compares the two.
When they differ, this page decides who is wrong. If it doesn't say, the page is what has to change.

## Revenue per day

`rep_revenue_per_day`, published to the table `revenue_per_day`: one row per day and segment that has an order.

| Column | Rule |
|---|---|
| `day` | the date on which the order was placed, on a clock in Berlin |
| `segment` | `guest` for an order without a customer. Otherwise the segment of the customer in the CRM, as it is **now**, also for old orders. `unknown` when the CRM doesn't have the person, or when the customer was deleted in the store |
| `orders` | how many orders. Cancelled ones don't count, also when they are cancelled later |
| `revenue` | the euros of their lines: quantity × price, less the discount. **Each line** is rounded to the cent, half a cent up, and then they are added. Less the voucher of the order |

A contact of the CRM belongs to a customer of the store when both are [the same person](#who-is-the-same-person). If there are
several, the one that changed last counts, and of those that changed at the same time the one with the higher number.

**A voucher** takes euros off a whole order. It is split over the lines by what they cost after their own discount, in the order of the lines and
to the cent, like [freight](#goods). Wherever a line has an `amount`, its share is already taken off, and `voucher` says how much that was.

This is what customers **ordered**. What they paid is in [the reports on money](#money).

## Who is the same person

The store, billing, the CRM and support each know people on their own, and nothing says that two of their records are the same
person. `person_records` has every record once, `customer_identity` says which person it is, and `dim_person` has each person once.

**In one form.** Only for comparing:

| Field | Rule |
|---|---|
| name | `Müller, Anna` is turned into `Anna Müller`. Then without capitals, accents and double spaces. `ß` is `ss`, and `ae`, `oe` and `ue` are `a`, `o` and `u`, so that `Müller`, `Mueller` and `Muller` are the same |
| email | without capitals and without spaces around it |
| phone | the last nine digits, which are the same with and without the code of the country |
| email and phone | nothing, when **more than 10 records** have the same: somebody typed `unknown@example.com` because the form wanted something |

**Two records match** when one of these is true:

1. They have the same email address.
2. They have the same phone number, and their names are at most 2 letters apart (added, removed or changed). People who live together
   share a phone.
3. They have the same name and the same postcode.

**Matches are passed on**: when A is B and B is C, then A is C.

| Column | Rule |
|---|---|
| `record_id` | the number in its system, plus 1,000,000,000 for the store, 2 for billing, 3 for the CRM and 4 for support |
| `person_id` | the lowest `record_id` of the person. It changes when a new record shows that two persons are one |
| `name`, `email`, `phone`, `postcode` of `dim_person` | from the record with the lowest `record_id` that has one, so the store counts most. The name is as it was typed |
| `accounts`, `memberships`, `contacts`, `tickets` | how many records each system has |

Customers who were deleted in the store are still there: their orders are too.

**The rules can't be perfect**, and the generator knows who everybody really is. `./testbed run` counts pairs of records: how many of the
same person were missed, and how many that were found are wrong. It fails for more than 10% missed or 3% wrong.

## How it was then: the dimensions

**A history** has a row for each version. It is valid from `valid_from`, up to but not including `valid_to`, which is NULL for
the current one. The first version counts from 1900 on, as nobody knows what was before it: so every order finds one. Only a
change of the columns that are followed makes a new version. All others are as they are now, also in old versions.

| Model | A row is | Rules |
|---|---|---|
| `dim_customer` | a customer of the store while they lived somewhere | It follows `country`, `postcode` and `is_deleted`. A version begins when the store changed it, in UTC. `segment` is by the same rule as in the report above |
| `dim_product` | an item while it had a category and a price | It follows `category`, `price` and `is_discontinued`. A version begins at the time of the run that saw it first: the catalogue doesn't know a better one |
| `dim_account` | an account | `level` is 1 at the top. `root` is the account at the top of its branch, and `path` has all names from there. A leaf has no account below it |
| `dim_date` | a day of the years 2025 and 2026 of the company | see below |
| `fx_daily` | a currency on a day | Units for one euro, as [we go by them](#a-corrected-rate). A day without a rate has the last one before it, and `rate_day` says of which day that is. It goes on for three days after the newest rate. The euro is always 1 |

**The calendar.** A year begins on the Monday of the first week that has a Thursday in the new year. Its quarters have 13 weeks, and
their months 4, 4 and 5. In a year with 53 weeks, such as 2026, the last month has one more. A workday is Monday to
Friday without the holidays that the whole country has: `project/seeds/holidays.csv`, for Germany, Austria and Switzerland.

`customer_history` (since day 11: `customer_versions`), `product_sightings` and `booking_rates` are what these histories are made from. **They are the only copy** of what the
sources have forgotten, together with `segment_sightings`. So these four folders need a backup, and nothing else does: with them, pqflow
builds all other models again from the sources, and they are the same. `./testbed run` checks that at its end.

### A corrected rate

The bank corrects a rate now and then, and its file has only the new one. A correction counts, in every report, as long as the month of its day
isn't over. Then the ledger gets the difference for the memberships of that day. The first run that
sees a rate of the next month is the last that takes a correction, and closes the month with it.

`stg_exchange_rates` has what the bank says today, `booking_rates` what we go by, and `fx_daily` is made from that.
`booking_rates` must not be built with `--full-refresh`: that writes the corrected rates over those of the closed months.

## Money

**The facts:**

| Model | A row is | Rules |
|---|---|---|
| `fct_order_lines` | a line of an order, also of a cancelled one | `day` is the date of the order in Berlin. `country` and `postcode` are those of the customer **when they ordered**, and NULL for a guest |
| `fct_orders` | an order | It fills up. Each time is NULL until it happened, in UTC. `amount` is what the lines cost, `paid` and `refunded` what was paid and paid back, 0 if nothing was |
| `fct_payments` | money from a customer, or back to one (below zero) | From the store (`sales`, `cancelled`, `returned`) and from billing (`memberships`, `membership refunds`). `euros` is at the rate of `day`, rounded to the cent, half a cent away from zero. `booked_on` and `booked_euros` are the day on which finance books it, and the euros at the rate of that day. Until that day comes it is the last known rate |
| `fct_ledger` | a posting | `euros` is at the rate of `booked_on`. `counts_on` is `booked_on`, unless that month was over when it was posted, in Berlin: then it is the day of posting. So **no posting changes a closed month**, and [no corrected rate](#a-corrected-rate) does |

The `stage` of an order is the first of these that is true: `cancelled`, `returned`, `delivered`, `sent`, `paid`, `open`.

An order is paid when it is placed, or never. It is paid back once, in full: when it is cancelled or when the parcel comes back, whichever is first.

**`rep_net_revenue_per_day`**: one row per day with a payment, and a column for each kind of money, in euros. What is paid back counts on the day it is
paid back, not on that of the order, so a day that is over keeps its number. `net` is their sum. Since the release of 11 July `refunds` has
all that was paid back: `cancelled`, `returned` and `membership_refunds`.

**`rep_ledger_check`**: the store and billing against the ledger, one row per day and kind of money, up to the last day that finance has
booked. `in_ledger` is what the documents of that day have on the account 1200. `difference` is `in_ledger` less `in_system`, and has one `reason`, the
first that fits:

| Reason | When |
|---|---|
| `agrees` | no difference, and nothing was booked on another day |
| `after 20:00` | Finance takes what billing has at 20:00 in Berlin. What comes later is booked on the next day, at its rate. That explains all of it, but for the rounding |
| `rounding` | Finance adds the francs of a day and then changes them, and we change each payment. It is at most half a cent for each payment in francs, and half a cent for the sum |
| `booked twice` | the ledger has exactly double |
| `digits swapped` | 9 divides the difference in cents, as it always does when two digits have changed places |
| `unexplained` | anything else. A test fails, and somebody has to look |

`booked twice` and `digits swapped` are guesses from the numbers. The generator knows which mistakes were really made, and `./testbed run` compares.

## Earned revenue

A membership is paid at the start and earned day by day. Until then the money is **deferred**: the company owes it in membership.

**`fct_earned_revenue`**: one row per `document` (an invoice or a refund of billing) and day that it is for, also days to come.

| What | Rule |
|---|---|
| Days | From `first_day` to the last day of the period, all alike. An invoice says from when it is: after an upgrade that is the day the upgrade counts from |
| A refund | It takes back what the days that are left would have earned, so it is spread over them, below zero. Billing doesn't say from when. After a downgrade it is the day that the change counts from, else the day of the refund, in Berlin |
| `euros` | At the rate of the day on which the document was made, also for the days after it. No cent gets lost: the sum so far is rounded, half a cent away from zero, and a day has the difference to the day before |
| Dated back | What is for days before the document was made counts on the day it was made. So **no day that is over changes** |

A monthly membership that is cancelled isn't refunded, and is earned to the end of its period.

**`rep_deferred_revenue`**: one row per day, up to the last day with a payment. `deferred` is all that was `billed` and `refunded` (below zero) so far, less
all that was `earned`.

**`rep_revenue_to_come`**: one row per month, with what the days after that will earn if nobody changes or leaves. Together it is what is `deferred` now.

## Visits and campaigns

**`fct_sessions`**: a visit of the web store.

| What | Rule |
|---|---|
| A visit | The clicks of a `visitor_id` in the order of their time. A new visit begins after **more than 30 minutes** without a click, and with each click that has a campaign. `session_id` is the `event_id` of its first click |
| `customer_id` | Who signed in first during the visit. Nobody: the next one who signs in on this device, however late. NULL if nobody does |
| `source`, `campaign` | From the first click. A campaign is compared by its letters and digits: `summersale` is `Summer Sale` and `summer_sale` |
| `day` | when it began, in Berlin |

A click can arrive three days late and somebody can sign in weeks later. So a visit can change afterwards, and so can the credit.

**`fct_campaign_credit`**: what an order brought, shared over the visits that led to it.

- An order counts when it was paid and not paid back. What it brought is `paid`.
- A visit counts when its customer placed the order, it has a campaign, and it began in the 30 days before the order (exactly 30 days is too early).
- One visit has everything, two have half each. Of three or more the first has 40%, the last 40%, and those between share 20%.
- No cent gets lost, as with [freight](#goods), in the order of the visits.

**`stg_ad_costs`**: what the ad platform says that a campaign cost on a day, in euros. It still corrects the last three days, so its whole file is new each day.

**`rep_marketing_return`**: one row per month, source and campaign. `none` is without a campaign, so that all revenue is there.

| Column | Rule |
|---|---|
| `visits` | that began in the month |
| `orders`, `revenue` | of orders placed in the month. An order counts once for each campaign that has credit. When it is paid back later, its month loses it: this report shows what a campaign was good for, not what was booked |
| `cost` | added up, then rounded to the cent |
| `per_euro` | `revenue` for a euro of `cost`, NULL when it cost nothing |

## The membership bridge

What members pay **per month**, in euros: the price in `seeds/plans.csv`, for a yearly plan divided by 12 and rounded to the cent.
A month of the report has what is true at its end, or at the end of the last day with a payment.

**`fct_membership_months`**: a member who was there at the end of the month before (`opening`) or is at the end of this one (`closing`), and what lies between:

| Column | Rule |
|---|---|
| `rates` | what the old plan is worth more or less at the new rate. `opening` is at the rate of the last day of the month before, everything else at that of the last day of this month |
| `new` | `closing` of who wasn't there before |
| `expansion`, `contraction` | the new plan less the old one, above or below zero |
| `churn` | `opening` of who left, below zero |

`opening` and the five of them make `closing`. Who joins and leaves within a month isn't there.
A change of plan counts when it was **made**, also when it is dated back, so a month that is over doesn't change.

**`rep_membership_bridge`**: one row per month with their sums, and how many members were there, came, left and are there.

## Customers

**`rep_customers`**: one row per person of `dim_person`, with what all systems know about them.

| Column | Rule |
|---|---|
| `orders`, `revenue`, `first_order`, `last_order` | An order counts when it was paid and not paid back. The date is that in Berlin. An order of a guest is with nobody |
| `visits`, `last_visit` | the visits of their accounts. The clicks can know a customer before the store has them: until then their visits are with nobody |
| `pays_per_month` | what their memberships are worth now: `closing` of this month in the bridge |
| `tickets`, `open_tickets` | all, and those in which the customer waits |
| `recency`, `frequency`, `value` | 1 to 5, from `last_order`, `orders` and `revenue`. Who has an order is put in order and cut into five parts of the same size, 5 for the best. If that doesn't come out even, the lower parts have one more. With the same value the lower `person_id` comes first. NULL without an order |

The `segment` is the first of these that is true:

| Segment | When |
|---|---|
| `no order` | no order counts |
| `best` | `recency` and `frequency` are 4 or 5 |
| `new` | one order, less than 90 days ago |
| `at risk` | `recency` is 1 or 2, `frequency` 4 or 5: they bought often and have stopped |
| `asleep` | `recency` is 1 or 2 |
| `loyal` | `frequency` is 3 or more |
| `occasional` | everybody else |

This is another one than the `segment` of the CRM, which people set by hand.

## Service level

Support works Monday to Friday from 9:00 to 17:00 in Berlin, and not on holidays **in the country of the customer**. It has to answer within
8 working hours.

**`fct_answers`**: one row per message of a customer.

| Column | Rule |
|---|---|
| `country` | Support doesn't know it. It is that of the person in the store, as it is now, and of the oldest account if they have several. NULL when they aren't in the store |
| `answered_at` | the next message of support in the ticket. NULL if there is none |
| `minutes` | whole working minutes until then. Without an answer until the end of the last day with a payment. Holidays are those of Germany, but in Austria and Switzerland their own. There is no list for the Netherlands |
| `result` | `late` when `minutes` is above 480, also without an answer. Else `waiting` without an answer, and `in time` with one |

**`rep_service_level`**: one row per month and country in which a customer asked. `percent_in_time` is without those who are `waiting`. `median_minutes`
and `slowest_tenth_minutes` (the 90th percentile) are of the questions with an answer. All three have one decimal place, and are NULL when there is nothing to count.

## Budget

**`rep_budget`**: one row per account and month of the budget of 2026.

| Column | Rule |
|---|---|
| `actual` | Accounts 4000, 4200, 6000 and 6100 from the ledger, by `counts_on`. The shops (4100) from the tills, by the date in Berlin, and advertising (6200) from the ad platform: neither is in the ledger. Revenue is above zero. 0 when nothing happened, NULL when the month hasn't begun |
| `difference`, `percent` | `actual` less the budget, and `actual` in percent of it |
| `budget_so_far`, `actual_so_far` | from January to this month |
| `is_over` | whether the month has ended. Until then `actual` is only a part of it |

The tills don't say a currency. The amounts of Zürich count as euros, as they do in `stg_till_sales`.

## What leaves the company

Everything here has the same rows as its model, after each run.

**The dashboards** read ClickHouse: `net_revenue_per_day`, `budget`, `customers` and `tickets`, from `rep_net_revenue_per_day`, `rep_budget`,
`rep_customers` and `stg_tickets`.

**`export_orders`**: a file for the tax adviser of each country, `exports/orders_AT.csv` in S3 and the same for `CH`, `DE` and `NL`, with semicolons. One
row per order that was paid and not paid back, by `order_id`. The country is that of the customer when they ordered, and `amount` is what the lines cost. An order
of a guest has no country and is in no file.

**The CRM** is told the `segment` of each contact, that of their person in `rep_customers`. It keeps it apart from its own `segment`, which people
set by hand and which `rep_revenue_per_day` goes by.

| Model | A row is | Rules |
|---|---|---|
| `segment_sightings` | a contact in a run | the only copy of what the segments were |
| `crm_segments` | a change of a contact's segment, the first one included | `changed_at` is the time of the run that saw it. It only grows, and the CRM gets only what is new |

The CRM may get a change twice, after a run that failed, and then goes by `changed_at`.

## Who asks to be erased

Nothing that pqflow writes or publishes may have their email address or phone after the next run, nor their name with one of their numbers.

| Where | What happens |
|---|---|
| store, billing, support | They keep the row and its number, as the money and the answers still count, and change the name, the address and the phone. Each row gets others, so that they aren't one person any more. In the store the customer is deleted too, and has no postcode |
| CRM | It deletes the contact, and `stg_crm_contacts` does too. `crm_segments` keeps the number and what the CRM was told |
| `customer_history` | It has no name, address or phone, **on purpose**: what a history has can't be taken out of it (D08). It keeps the country and the postcode of a number that nobody can look up any more, and so do the orders and the files for the tax adviser |

## Goods

**What a piece costs.** What the order to the supplier says, in euros at the rate of the day on which the box came, rounded to four decimals. A higher
price on the invoice doesn't change it: that is for the supplier to give back. What a customer sends back has the cost of the newest box
of the item before it.

| Model | A row is | Rules |
|---|---|---|
| `fct_stock_layers` | something that came in: a box, or what a customer sent back | `unit_cost` is by the rule above. `pieces_before` and `cost_before` are of all that came before it of the same item |
| `fct_stock_movements` | a movement of the warehouse | `cost` is **first in, first out**, `average_cost` by the moving average. Both are below zero for what went out |
| `fct_average_cost` | a movement, with the stock and its value after it | What comes in adds its pieces × `unit_cost`, rounded to the cent. What goes out takes its share of the value, by pieces, rounded to the cent |
| `fct_daily_stock` | an item at the end of a day, from its first day to the last day with a movement of any item | `value` is first in, first out |
| `fct_shipped_lines` | a line of an order that left the warehouse | `freight` is what the carrier wants for the order, split over its lines by `amount`, and NULL before the bill. `returned_on` and `returned_cost` are NULL when it didn't come back |

**No cent gets lost.** First in, first out rounds what all pieces of an item so far cost, and a movement has the difference between two such sums. So an
empty shelf is worth exactly nothing. Freight is split in the same way, in the order of the lines.

The order of the movements is that of their numbers, not of their times: a box that is fetched in a hurry is noted with the time of the morning.
When an order has the same item in two lines, the first movement belongs to the first line.

**`rep_stock_outs`**: one row for days in a row on whose end nothing of an item was there. `is_still_out` when the last of them is the last day.

**`rep_slow_stock`**: one row per item, on the last day with a movement of any item.

| Column | Rule |
|---|---|
| `last_sold` | when it was last sent to a customer, NULL if never |
| `sold`, `revenue` | what was sent in the last 90 days, the last one included. What came back isn't taken off |
| `class` | The items by `revenue`, the best first, and with the same revenue by `ean`. `A` until 80% of all revenue is reached, `B` until 95%, then `C`. The item that reaches the limit still belongs to the better class |
| `lasts_days` | `quantity` × 90 / `sold`, rounded down. NULL when nothing was sold |
| `result` | the first that fits: `nothing there`, `does not sell`, `slow` when it lasts more than 90 days (120 until the release of 11 July), `order soon` when less than 14, `fine` |

**`rep_gross_margin`**: one row per month and category, as the product has it **today**. `margin` is `revenue` less `cost` and `freight`.

| What | Counts on the day |
|---|---|
| the amount, the cost and the freight of a line | it was sent |
| the amount again, below zero | the order was paid back, also when it was cancelled after it was sent |
| the cost again, below zero | the goods came back |

An order that was never sent isn't there. `has_freight` says whether the carrier has sent the bill for that month. Until then the margin is too high.

**`rep_supplier_invoices`**: every invoice with what was ordered and what came.

| Column | Rule |
|---|---|
| `missing` | the pieces that are on the invoice but didn't come, at the price of the order, in the currency of the supplier |
| `overcharged` | the total less what the pieces on the invoice cost by the order |
| `result` | `pieces missing` when `missing` is above 50. `price too high` when `overcharged` is above 5 **and** above 2% of what was agreed. `both`, or `fine` |

An invoice that isn't `fine` and still `open` should not be paid.

## What arrives as a file, or in S3

These staging models have a row for each record of their source, and no other. All times are in UTC, without a zone. The files
say the time in Berlin.

| Model | A row is | Rules |
|---|---|---|
| `stg_till_sales` | a line of a receipt that can be read | A file can come again, and then the new one counts. The lines above the header, the header and the total aren't sales. `1.234,56` is 1234.56. What was brought back has a quantity and an amount below zero. A postcode is text (`01067`), and NULL when the customer didn't say |
| `rejected_till_sales` | a line of a receipt that can't be read | with its `text` as it is in the file and the `reason`, the first of `time`, `quantity` and `amount` that isn't one. It is in no report until the shop sends the file again. A test fails when it is more than one line in twenty on a day |
| `stg_shops` | a shop | - |
| `stg_shipments` | a parcel that the carrier picked up | the records with `S` |
| `stg_shipment_events` | something that happened to a parcel | the records with `E`. `PUP` is picked up, `DLV` delivered, `RET` brought back |
| `stg_freight_charges` | an amount on a bill | a parcel can have several |
| `stg_budget` | an account in a month | an empty cell is no row, not a zero |
| `stg_clicks` | a page that a visitor opened | Once, also when the tracker sent it twice: the copy that was received first counts. Late ones are there too. The path has no address and no tags. The campaign is on the first page of a visit only, and NULL without one. `device` is NULL before March 2026. `day` is the date of `occurred_at` in UTC |
| `stg_exchange_rates` | a currency on a day | units for one euro. No row for a weekend |

Two more things have to agree: the lines of each till file with the total at its end, if none of them was rejected, and the records of the carrier with the
numbers at the end of its files.

## What is in the warehouse, in finance and in the catalogue

These staging models, and `stg_store_payments` of the store, have a row for each row of their table, as it is now, unless a rule says something else. All times are in UTC,
without a zone.

| Model | A row is | Rules |
|---|---|---|
| `stg_stock` | an item that is in stock | an item that is out of stock has no row |
| `stg_stock_movements` | something that came in (`receive`, `return`) or went out (`ship`) | what went out has a quantity below zero. They add up to the stock. One that the warehouse deletes, as it was noted by mistake, goes away here too |
| `stg_receipts` | a box from a supplier | it can have fewer than were ordered |
| `stg_accounts` | an account | `parent` is the account above it, and NULL at the top. The branches differ in depth |
| `stg_cost_centres` | a cost centre | - |
| `stg_postings` | one side of a booking | those of a document add up to zero. `booked_on` says to which month it belongs, which can be over when it is posted |
| `stg_purchase_orders` | an item ordered from a supplier | the cost has four decimals, in the currency of the supplier |
| `stg_supplier_invoices` | an invoice of a supplier | as it is now: `open`, and `paid` once it is due. Since 13 July not those of Zeltwerk Müller and Nähhaus Süd |
| `stg_electronic_invoices` | an invoice that these two sent as XML | `quantity` is that of all its lines. `total` is without the tax, as in finance. In the report it is `open`, as none is due before August |
| `stg_products` | a product | the weight is in grams, whether it was typed as `300 g` or as `2.5`, which means kilograms. The categories are joined with ` > `, the widest first. Without a word about it, a product is on sale |
| `stg_product_variants` | an item | `ean` is the code on its box, a text with a zero in front, and the only name that the warehouse knows |

## What billing and support say

Again a row for each thing that they have, times in UTC without a zone, and amounts in whole units of the currency, not in cents.

| Model | A row is | Rules |
|---|---|---|
| `stg_memberships` | a membership | as it is now. `ended_at` is NULL while it is `active` |
| `stg_plan_changes` | a change to another plan | `effective_at` is when it counts from, which can be days before `created_at` |
| `stg_membership_invoices` | a charge | for a period, or for the rest of one after an upgrade. `period_end` is the first day after it |
| `stg_refunds` | money paid back | for the rest of a period, after a downgrade or when a yearly membership ends. A membership never gets back more than it paid |
| `stg_tickets` | a ticket | as it is now: `open` when the customer waits, `pending` when support does, `solved` |
| `stg_ticket_messages` | a message | its text as it was written, with its line breaks |

`created` is `created_at` in seconds since 1970, as billing has it. pqflow asks for new rows by it.
