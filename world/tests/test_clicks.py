import gzip
import json
import unittest
from datetime import date, datetime, timedelta, timezone

from world.clicks import (
    DOWN_DAYS, DOWN_SINCE, DOWN_UNTIL, MOST_DAYS_LATE, Click, Delivery, as_event, deliver, local_day, shopping,
)
from world.company import Order

JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
FIRST_OF_JULY = [date(2026, 7, 1)]


def events_of(days: list[date]) -> tuple[dict[str, list[dict]], list[Click]]:
    files = {}
    clicks = deliver(files.__setitem__, 1, days)
    return {
        path: [json.loads(line) for line in gzip.decompress(body).splitlines()] for path, body in files.items()
    }, clicks


class Clicks(unittest.TestCase):
    def test_a_file_has_what_was_received_on_its_day_and_some_of_it_is_late_and_repeated(self):
        files, clicks = events_of(JUNE)
        self.assertEqual(len(files), 30)
        for path, events in files.items():
            for event in events:
                self.assertEqual(path, f"clicks/dt={day_of(event['received_at'])}/events.json.gz")
        sent = [event for events in files.values() for event in events]
        days_late = {(day_of(event["received_at"]) - day_of(event["occurred_at"])).days for event in sent}
        self.assertEqual(days_late, set(range(MOST_DAYS_LATE + 1)))
        ids = [event["event_id"] for event in sent]
        self.assertGreater(len(ids), len(set(ids)))
        self.assertEqual(len(clicks), len({click.event_id for click in clicks}))
        # The rest are second copies of what came in May.
        self.assertLessEqual({click.event_id for click in clicks}, set(ids))

    def test_day_by_day_brings_the_same_as_all_at_once(self):
        apart = events_of(JUNE)[1] + events_of(FIRST_OF_JULY)[1]
        self.assertEqual(apart, events_of(JUNE + FIRST_OF_JULY)[1])
        self.assertEqual(len(apart), len({click.event_id for click in apart}))

    def test_the_first_copy_counts(self):
        files, clicks = events_of(JUNE)
        first = {}
        for event in (event for events in files.values() for event in events):
            first[event["event_id"]] = min(event["received_at"], first.get(event["event_id"], "9"))
        for click in clicks:
            self.assertEqual(first[click.event_id], f"{click.received_at.isoformat(timespec='milliseconds')}Z")

    def test_the_new_tracker_sends_the_campaign_and_the_device_as_fields(self):
        noon = datetime(2026, 7, 1, 10)
        old = Click("1", "v1", None, noon, noon, "/sale", "search", "tents", None, noon.date())
        new = Click("1", "v1", None, noon, noon, "/sale", "search", "tents", "phone", noon.date())
        sent = as_event(Delivery(noon, old, True))
        self.assertEqual(sent["page"]["url"], "https://www.halden.example/sale?utm_source=search&utm_campaign=tents")
        self.assertNotIn("campaign", sent)
        sent = as_event(Delivery(noon, new, True))
        self.assertEqual(sent["page"]["url"], "https://www.halden.example/sale")
        self.assertEqual((sent["campaign"], sent["device"]), ({"source": "search", "name": "tents"}, "phone"))


    def test_what_happened_while_the_tracker_was_down_comes_two_days_later(self):
        clicks = events_of([DOWN_SINCE.date() + timedelta(days=n) for n in range(MOST_DAYS_LATE + 1)])[1]
        late = [local_day(c.received_at) - DOWN_SINCE.date() for c in clicks if DOWN_SINCE <= c.occurred_at < DOWN_UNTIL]
        self.assertGreater(len(late), 30)
        self.assertGreaterEqual(min(late), timedelta(days=DOWN_DAYS))

    def test_the_newest_tracker_sends_fields_that_nobody_uses_yet(self):
        for day, is_new in ((4, False), (5, True)):
            noon = datetime(2026, 7, day, 10)
            sent = as_event(Delivery(noon, Click("1", "v1", None, noon, noon, "/", None, None, "phone", noon.date()), True))
            self.assertEqual(("app" in sent, "title" in sent["page"]), (is_new, is_new))


class Shopping(unittest.TestCase):
    AT = datetime(2026, 7, 1, 10, tzinfo=timezone.utc)

    def setUp(self):
        self.orders = [Order(n, 1_000 + n, "paid", self.AT, self.AT) for n in range(200)]

    def test_who_orders_was_there_just_before_and_signed_in(self):
        found = [shopping(1, order) for order in self.orders]
        self.assertTrue(60 < sum(map(bool, found)) < 140)
        for order, deliveries in zip(self.orders, found):
            if deliveries:
                click = deliveries[0].click
                self.assertEqual(click.customer_id, order.customer_id)
                self.assertLess(click.occurred_at, self.AT.replace(tzinfo=None))
        self.assertIn(None, {delivery.click.customer_id for deliveries in found for delivery in deliveries})

    def test_a_guest_leaves_no_trace(self):
        self.assertEqual([shopping(1, Order(n, None, "paid", self.AT, self.AT)) for n in range(50)], [[]] * 50)

    def test_the_visits_before_an_order_of_tomorrow_are_in_the_files_of_today(self):
        clicks = deliver({}.__setitem__, 1, JUNE, self.orders)
        self.assertTrue(any(click.event_id.startswith("o") for click in clicks))


def day_of(text: str) -> date:
    return local_day(datetime.fromisoformat(text.removesuffix("Z")))
