# The rules of the models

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

## What arrives as a file, or in S3

These staging models have a row for each record of their source, and no other. All times are in UTC, without a zone. The files
say the time in Berlin.

| Model | A row is | Rules |
|---|---|---|
| `stg_till_sales` | a line of a receipt | The lines above the header, the header and the total aren't sales. `1.234,56` is 1234.56. What was brought back has a quantity and an amount below zero. A postcode is text (`01067`), and NULL when the customer didn't say |
| `stg_shops` | a shop | - |
| `stg_shipments` | a parcel that the carrier picked up | the records with `S` |
| `stg_shipment_events` | something that happened to a parcel | the records with `E`. `PUP` is picked up, `DLV` delivered, `RET` brought back |
| `stg_freight_charges` | an amount on a bill | a parcel can have several |
| `stg_budget` | an account in a month | an empty cell is no row, not a zero |
| `stg_clicks` | a page that a visitor opened | Once, also when the tracker sent it twice: the copy that was received first counts. Late ones are there too. The path has no address and no tags. The campaign is on the first page of a visit only, and NULL without one. `device` is NULL before March 2026. `day` is the date of `occurred_at` in UTC |
| `stg_exchange_rates` | a currency on a day | units for one euro. No row for a weekend |

Two more things have to agree: the lines of each till file with the total at its end, and the records of the carrier with the
numbers at the end of its files.

## What is in the warehouse, in finance and in the catalogue

These staging models have a row for each row of their table, as it is now, unless a rule says something else. All times are in UTC,
without a zone.

| Model | A row is | Rules |
|---|---|---|
| `stg_stock` | an item that is in stock | an item that is out of stock has no row |
| `stg_stock_movements` | something that came in (`receive`, `return`) or went out (`ship`) | what went out has a quantity below zero. They add up to the stock |
| `stg_receipts` | a box from a supplier | it can have fewer than were ordered |
| `stg_accounts` | an account | `parent` is the account above it, and NULL at the top. The branches differ in depth |
| `stg_cost_centres` | a cost centre | - |
| `stg_postings` | one side of a booking | those of a document add up to zero. `booked_on` says to which month it belongs, which can be over when it is posted |
| `stg_purchase_orders` | an item ordered from a supplier | the cost has four decimals, in the currency of the supplier |
| `stg_supplier_invoices` | an invoice of a supplier | as it is now: `open`, and `paid` once it is due |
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
