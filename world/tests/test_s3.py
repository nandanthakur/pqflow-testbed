import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from world.s3 import Bucket


class Buckets(unittest.TestCase):
    """The signature itself is checked by the real server, in `./testbed run`."""

    def setUp(self):
        self.asked = asked = []

        class Answers(BaseHTTPRequestHandler):
            def do_PUT(self):
                body = self.rfile.read(int(self.headers["content-length"]))
                asked.append((self.path, body, self.headers["authorization"]))
                self.send_response(403 if b"refuse" in body else 200)
                self.end_headers()

            def do_GET(self):
                self.send_response(200 if self.path.endswith("/a") else 404)
                self.end_headers()
                self.wfile.write(b"content")

            def log_message(self, *_):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Answers)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.bucket = Bucket(f"127.0.0.1:{self.server.server_port}", "halden", "key", "never sent")

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def test_puts_a_file_without_sending_the_secret(self):
        self.bucket.put("clicks/dt=2026-07-01/a.gz", b"{}")
        path, body, authorization = self.asked[0]
        self.assertEqual((path, body), ("/halden/clicks/dt%3D2026-07-01/a.gz", b"{}"))
        self.assertIn("Credential=key/", authorization)
        self.assertNotIn("never sent", authorization)

    def test_gets_a_file(self):
        self.assertEqual(self.bucket.get("exports/a"), b"content")
        with self.assertRaisesRegex(RuntimeError, "GET /halden/exports/b: 404"):
            self.bucket.get("exports/b")

    def test_a_refusal_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, "403"):
            self.bucket.put("a", b"refuse")
