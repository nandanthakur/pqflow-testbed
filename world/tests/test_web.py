import unittest
from contextlib import redirect_stderr
from http.server import BaseHTTPRequestHandler
from io import StringIO

from world.web import Server


class Errors(unittest.TestCase):
    def printed(self, error: Exception) -> str:
        with Server(("127.0.0.1", 0), BaseHTTPRequestHandler) as server, redirect_stderr(StringIO()) as output:
            try:
                raise error
            except type(error):
                server.handle_error(None, ("127.0.0.1", 1))
        return output.getvalue()

    def test_a_client_that_is_gone_is_no_error_and_everything_else_is(self):
        self.assertEqual(self.printed(ConnectionResetError()), "")
        self.assertEqual(self.printed(BrokenPipeError()), "")
        self.assertIn("ValueError", self.printed(ValueError()))


if __name__ == "__main__":
    unittest.main()
