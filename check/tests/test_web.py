import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from check.web import serving

ANSWERS = [{"when": '"variables":{"after":"2"}', "json": '{"page": 2}'}, {"when": "/orders", "json": '{"page": 1}'}]


class Web(unittest.TestCase):
    def test_the_first_answer_that_fits_is_sent(self):
        with serving(ANSWERS) as address:
            self.assertEqual(urlopen(f"{address}/orders").read(), b'{"page": 1}')
            body = b'{ "variables": {"after": "2"}, "query": "" }'
            self.assertEqual(urlopen(f"{address}/orders", body).read(), b'{"page": 2}')

    def test_an_answer_can_want_a_token(self):
        with serving([{"when": "/token", "json": "{}"}, {"when": "/orders Bearer made up", "json": "[]"}]) as address:
            self.assertEqual(urlopen(f"{address}/token", b"client_id=etl").read(), b"{}")
            allowed = Request(f"{address}/orders", headers={"Authorization": "Bearer made up"})
            self.assertEqual(urlopen(allowed).read(), b"[]")
            with self.assertRaises(HTTPError):
                urlopen(f"{address}/orders")

    def test_anything_else_is_not_found(self):
        with serving(ANSWERS) as address, self.assertRaises(HTTPError) as error:
            urlopen(f"{address}/customers")
        self.assertEqual(error.exception.code, 404)

    def test_an_answer_can_have_a_status(self):
        with serving([{"status": 207, "json": '{"errors": []}'}]) as address, urlopen(address) as answer:
            self.assertEqual((answer.status, answer.read()), (207, b'{"errors": []}'))

    def test_an_answer_can_never_come(self):
        with serving([{"never": True}]) as address, self.assertRaises(TimeoutError):
            urlopen(address, timeout=0.2)

    def test_the_requests_are_kept(self):
        requests = []
        with serving(ANSWERS, requests) as address:
            urlopen(f"{address}/orders").close()
            urlopen(f"{address}/orders", b'{"a": 1}').close()
        self.assertEqual(requests, ["/orders", '/orders {"a":1}'])


if __name__ == "__main__":
    unittest.main()
