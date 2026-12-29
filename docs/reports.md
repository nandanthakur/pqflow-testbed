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
