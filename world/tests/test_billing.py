import json
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from world.billing import PAGE, STARTED, Billing, BillingApi
from world.company import Customer, State
from world.web import seconds

DAYS = [STARTED + timedelta(days=n) for n in range(91)]
MARCH = datetime(2026, 3, 1, tzinfo=timezone.utc)
PEOPLE = State({n: Customer(n, f"person{n}@example.com", "DE", MARCH) for n in range(1, 2_001)}, {}, {}, {})


class Memberships(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.billing = Billing(1)
        cls.billing.work(DAYS, PEOPLE)

    def test_a_person_has_one_membership_and_a_monthly_one_is_invoiced_every_30_days(self):
        emails = [membership.email for membership in self.billing.memberships.values()]
        self.assertEqual(len(emails), len(set(emails)))
        changed = {change.membership_id for change in self.billing.changes.values()}
        for membership in self.billing.memberships.values():
            if membership.plan == "plus_monthly" and membership.status == "active" and membership.id not in changed:
                start, starts = membership.started_at.date(), []
                while start <= DAYS[-1]:
                    starts.append(start)
                    start += timedelta(days=30)
                invoices = [i.period_start for i in self.billing.invoices.values() if i.membership_id == membership.id]
                self.assertEqual(invoices, starts)

    def test_some_changes_are_dated_back_but_none_before_the_start(self):
        days_back = [(change.created_at - change.effective_at).days for change in self.billing.changes.values()]
        self.assertGreater(max(days_back), 5)
        for change in self.billing.changes.values():
            self.assertGreaterEqual(change.effective_at, self.billing.memberships[change.membership_id].started_at)

    def test_nobody_gets_back_more_than_they_paid(self):
        left = Counter()
        for invoice in self.billing.invoices.values():
            left[invoice.membership_id] += invoice.cents
        for refund in self.billing.refunds.values():
            left[self.billing.invoices[refund.invoice_id].membership_id] -= refund.cents
        self.assertGreaterEqual(min(left.values()), 0)

    def test_day_by_day_brings_the_same_as_all_at_once(self):
        other = Billing(1)
        for day in DAYS:
            other.work([day], PEOPLE)
        self.assertEqual(other.right(), self.billing.right())

    def test_lists_are_paged_from_the_newest_and_can_start_at_a_time(self):
        with BillingApi(self.billing) as api:
            found, query = [], {}
            while True:
                page = get(api, "/v1/invoices", **query)
                found += page["data"]
                if not page["has_more"]:
                    break
                query = {"starting_after": found[-1]["id"]}
            self.assertEqual([row["id"] for row in found], list(reversed(self.billing.invoices)))
            self.assertGreater(len(found), PAGE)
            since = seconds(datetime(2026, 6, 30))
            recent = get(api, "/v1/invoices", **{"created[gte]": since})["data"]
            self.assertEqual(recent, [row for row in found if row["created"] >= since])

    def test_answers_nothing_while_it_is_down(self):
        with BillingApi(self.billing) as api:
            api.is_down = True
            with self.assertRaises(HTTPError) as caught:
                get(api, "/v1/refunds")
            caught.exception.close()
            self.assertEqual(caught.exception.code, 503)


def get(api: BillingApi, path: str, **query: object) -> dict:
    request = Request(f"{api.url}{path}?{urlencode(query)}", headers={"Authorization": f"Bearer {api.token}"})
    with urlopen(request) as answer:
        return json.load(answer)
