import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from world.support import LISTS_IN_A_ROW, NEW_NAME, OLD_NAME, SupportApi, tickets


class Support(unittest.TestCase):
    def test_a_conversation_goes_on_the_next_day(self):
        before, now = tickets(1, 0), tickets(1, 1)
        grown = [n for n in before if len(now[n].messages) > len(before[n].messages)]
        self.assertGreater(len(grown), 0)
        for number, ticket in before.items():
            self.assertEqual(now[number].messages[: len(ticket.messages)], ticket.messages)
            self.assertEqual(now[number].updated_at != ticket.updated_at, number in grown)

    def test_the_status_says_who_waits(self):
        found = tickets(1, 0).values()
        self.assertEqual({ticket.status for ticket in found}, {"open", "pending", "solved"})
        for ticket in found:
            if ticket.status != "solved":
                self.assertEqual(ticket.messages[-1].author, "customer" if ticket.status == "open" else "agent")

    def test_refuses_one_request_after_so_many_and_then_goes_on(self):
        api = SupportApi()
        self.addCleanup(api.server.server_close)
        statuses = [api.answer("/tickets", {})[0] for _ in range(LISTS_IN_A_ROW + 2)]
        self.assertEqual(statuses, [200] * LISTS_IN_A_ROW + [429, 200])

    def test_a_new_version_gives_the_status_another_name(self):
        api = SupportApi()
        self.addCleanup(api.server.server_close)
        api.tickets = tickets(1, 0)
        old = api.page({})["tickets"][0]
        api.status_name = NEW_NAME
        new = api.page({})["tickets"][0]
        self.assertEqual(new.pop(NEW_NAME), old.pop(OLD_NAME))
        self.assertEqual(new, old)

    def test_gives_nothing_without_the_token(self):
        with SupportApi() as api, self.assertRaises(HTTPError) as caught:
            urlopen(f"{api.url}/tickets")
        caught.exception.close()
        self.assertEqual(caught.exception.code, 401)
