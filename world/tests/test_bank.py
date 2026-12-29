import unittest
from urllib.request import Request, urlopen

from world.bank import Bank


class Web(unittest.TestCase):
    def setUp(self):
        self.bank = self.enterContext(Bank())
        self.bank.file = b"0123456789"

    def get(self, method: str = "GET", **headers: str) -> tuple[int, bytes, str]:
        with urlopen(Request(self.bank.url, headers=headers, method=method)) as answer:
            return answer.status, answer.read(), answer.headers["Content-Length"]

    def test_says_how_large_the_file_is(self):
        self.assertEqual(self.get("HEAD"), (200, b"", "10"))

    def test_sends_all_or_a_part(self):
        self.assertEqual(self.get(), (200, b"0123456789", "10"))
        self.assertEqual(self.get(Range="bytes=2-4"), (206, b"234", "3"))
        self.assertEqual(self.get(Range="bytes=8-99"), (206, b"89", "2"))
