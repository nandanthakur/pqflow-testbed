import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen

from world.traffic import Traffic


class Bucket(BaseHTTPRequestHandler):
    """Answers with what was asked: the path, the host and the range."""

    def do_GET(self):
        body = f"{self.path} {self.headers['Host']} {self.headers['Range']}".encode()
        self.send_response(206)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *_):
        pass


class Counting(unittest.TestCase):
    def setUp(self):
        self.bucket = ThreadingHTTPServer(("127.0.0.1", 0), Bucket)
        Thread(target=self.bucket.serve_forever, daemon=True).start()
        self.addCleanup(self.bucket.server_close)
        self.addCleanup(self.bucket.shutdown)

    def test_a_request_goes_on_as_it_is(self):
        with Traffic(f"127.0.0.1:{self.bucket.server_port}") as traffic:
            answer = urlopen(Request(f"{traffic.url}/halden/clicks/a%3D1.gz?x=1", headers={"Range": "bytes=0-9"}))
            right = f"/halden/clicks/a%3D1.gz?x=1 {traffic.url.removeprefix('http://')} bytes=0-9"
            self.assertEqual((answer.status, answer.read().decode()), (206, right))

    def test_counts_each_file_once_and_no_lists_or_heads(self):
        with Traffic(f"127.0.0.1:{self.bucket.server_port}") as traffic:
            for path in ("clicks/a", "clicks/a", "clicks/b", "exports/c", "?prefix=clicks"):
                urlopen(f"{traffic.url}/halden/{path}").read()
            head = urlopen(Request(f"{traffic.url}/halden/clicks/d", method="HEAD"))
            self.assertGreater(int(head.headers["Content-Length"]), 0)
            self.assertEqual(traffic.files("halden/clicks"), 2)


if __name__ == "__main__":
    unittest.main()
