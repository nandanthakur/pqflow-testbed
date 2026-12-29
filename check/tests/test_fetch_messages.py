import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from project import fetch_messages
from world import support


class Messages(unittest.TestCase):
    def setUp(self):
        self.api = self.enterContext(support.SupportApi())
        self.api.tickets = support.tickets(1, 0)
        self.enterContext(patch.dict("os.environ", SUPPORT_URL=self.api.url, SUPPORT_TOKEN=self.api.token))
        self.sleep = self.enterContext(patch("project.fetch_messages.time.sleep"))
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "messages"

    def ids(self) -> list[int]:
        lines = [line for file in self.folder.glob("*.json") for line in file.read_text(encoding="utf-8").splitlines()]
        return sorted(json.loads(line)["id"] for line in lines)

    def right(self) -> list[int]:
        return sorted(message.id for ticket in self.api.tickets.values() for message in ticket.messages)

    def test_brings_every_message_and_waits_when_it_is_told_to(self):
        self.assertEqual(fetch_messages.fetch(self.folder), len(self.api.tickets))
        self.assertEqual(self.ids(), self.right())
        self.sleep.assert_called_with(1)

    def test_asks_only_for_tickets_that_changed_and_writes_nothing_twice(self):
        fetch_messages.fetch(self.folder)
        self.api.requests = 0
        self.assertEqual(fetch_messages.fetch(self.folder), 0)
        self.assertLess(self.api.requests, 5)
        self.api.tickets = support.tickets(1, 1)
        self.assertLess(fetch_messages.fetch(self.folder), 30)
        self.assertEqual(self.ids(), self.right())
