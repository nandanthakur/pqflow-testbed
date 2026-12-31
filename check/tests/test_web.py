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


if __name__ == "__main__":
    unittest.main()
