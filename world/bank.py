"""The bank's exchange rates: one CSV file on a web server. It runs next to pqflow, as the CRM does."""

from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


class Bank:
    """`file` is what it serves, at `url`. pqflow asks for the size first, and may then read parts."""

    def __init__(self, port: int = 0) -> None:
        self.file = b""
        bank = self

        class Handler(BaseHTTPRequestHandler):
            def do_HEAD(self) -> None:
                self.answer(200, len(bank.file))

            def do_GET(self) -> None:
                file, part = bank.file, self.headers.get("Range")
                if part is None:
                    self.answer(200, len(file))
                    self.wfile.write(file)
                    return
                first, last = part.removeprefix("bytes=").split("-")
                start, end = int(first), min(int(last or len(file)), len(file) - 1)
                self.answer(206, end - start + 1, f"bytes {start}-{end}/{len(file)}")
                self.wfile.write(file[start : end + 1])

            def answer(self, status: int, length: int, content_range: str | None = None) -> None:
                self.send_response(status)
                self.send_header("Content-Length", str(length))
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Last-Modified", formatdate(usegmt=True))
                if content_range:
                    self.send_header("Content-Range", content_range)
                self.end_headers()

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/rates.csv"

    def __enter__(self) -> "Bank":
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()
