import json
import unittest
from datetime import datetime, timedelta, timezone
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from world.company import Contact
from world.crm import PAGE, REQUESTS_PER_TOKEN, Crm

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


class Api(unittest.TestCase):
    def setUp(self):
        self.crm = self.enterContext(Crm())
        self.crm.contacts = {
            n: Contact(n, "a@example.com", "club", START + timedelta(minutes=n)) for n in range(1, PAGE + 11)
        }

    def token(self, secret: str | None = None) -> str:
        form = {
            "grant_type": "client_credentials",
            "client_id": self.crm.client_id,
            "client_secret": secret or self.crm.client_secret,
        }
        with urlopen(f"{self.crm.url}/token", urlencode(form).encode()) as answer:
            return json.load(answer)["access_token"]

    def get(self, token: str, **query: object) -> dict:
        request = Request(f"{self.crm.url}/contacts?{urlencode(query)}", headers={"Authorization": f"Bearer {token}"})
        with urlopen(request) as answer:
            return json.load(answer)

    def assert_refused(self, call, *arguments):
        with self.assertRaises(HTTPError) as caught:
            call(*arguments)
        caught.exception.close()
        self.assertEqual(caught.exception.code, 401)

    def test_two_pages_have_every_contact_once(self):
        token = self.token()
        first = self.get(token)
        second = self.get(token, after=first["paging"]["after"])
        ids = [row["id"] for row in first["data"] + second["data"]]
        self.assertEqual(ids, list(range(1, PAGE + 11)))
        self.assertIsNone(second["paging"]["after"])
        self.assertEqual(self.crm.sent, PAGE + 10)

    def tell(self, *rows: tuple, token: str | None = None) -> None:
        body = json.dumps([dict(zip(("contact_id", "segment", "changed_at"), row)) for row in rows]).encode()
        headers = {"Authorization": f"Bearer {token or self.token()}"}
        urlopen(Request(f"{self.crm.url}/segments", body, headers)).close()

    def test_keeps_the_newest_segment_in_whatever_order_they_come(self):
        self.tell((1, "loyal", "2026-07-02"), (1, "new", "2026-07-01"), (2, "best", "2026-07-01"))
        self.assertEqual({key: segment for key, (segment, _) in self.crm.segments.items()}, {1: "loyal", 2: "best"})
        self.assertEqual(self.crm.received, 3)

    def test_takes_nothing_with_a_token_that_ran_out_or_when_it_is_busy(self):
        token = self.token()
        for _ in range(REQUESTS_PER_TOKEN):
            self.tell(token=token)
        self.assert_refused(lambda: self.tell((1, "new", ""), token=token))
        self.crm.is_busy = True
        with self.assertRaises(HTTPError) as caught:
            self.tell((1, "new", ""))
        caught.exception.close()
        self.assertEqual((caught.exception.code, self.crm.received), (429, 0))
        self.tell((1, "new", ""))
        self.assertEqual(self.crm.received, 1)

    def test_can_take_segments_and_not_say_so(self):
        self.crm.answers.clear()
        teller = Thread(target=self.tell, args=[(1, "new", "")])
        teller.start()
        teller.join(0.2)
        self.assertTrue(teller.is_alive())
        self.assertEqual(self.crm.received, 1)
        self.crm.answers.set()
        teller.join(5)
        self.assertFalse(teller.is_alive())

    def test_sends_only_what_changed_since_a_time(self):
        since = (START + timedelta(minutes=PAGE + 9)).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = self.get(self.token(), updated_since=since)["data"]
        self.assertEqual([row["id"] for row in rows], [PAGE + 9, PAGE + 10])

    def test_says_of_a_deleted_contact_only_that_it_is_gone(self):
        del self.crm.contacts[1]
        self.crm.segments = {1: ("loyal", "2026-01-01"), 2: ("best", "2026-01-01")}
        self.crm.delete([1], START + timedelta(days=1))
        self.assertEqual(list(self.crm.segments), [2])
        self.tell((1, "best", "2026-01-03"))
        self.assertEqual(list(self.crm.segments), [2])
        rows = self.get(self.token(), updated_since="2026-01-02T00:00:00Z")["data"]
        self.assertEqual(rows, [{"id": 1, "deleted": True, "updated_at": "2026-01-02T00:00:00Z"}])

    def test_refuses_a_wrong_login_and_a_token_that_ran_out(self):
        self.assert_refused(self.token, "wrong")
        self.assert_refused(self.get, "made-up")
        token = self.token()
        for _ in range(REQUESTS_PER_TOKEN):
            self.get(token)
        self.assert_refused(self.get, token)
