"""Stands between pqflow and the bucket, and counts the files that pqflow reads."""

from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from typing import Self
from urllib.parse import unquote, urlsplit


class Traffic:
    """`read` has the path of every file that was asked for. The requests go on as they are, or their signature would be wrong."""

    def __init__(self, host: str, port: int = 0) -> None:
        self.read: set[str] = set()
        lock = Lock()
        traffic = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            # Without this the body of an answer waits until the other side has confirmed its head.
            disable_nagle_algorithm = True

            def forward(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                path = unquote(urlsplit(self.path).path)
                # The list of files is asked for at the bucket itself.
                if self.command == "GET" and path.count("/") > 1 and not path.endswith("/"):
                    with lock:
                        traffic.read.add(path)
                connection = HTTPConnection(host, timeout=60)
                try:
                    connection.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
                    for name, value in self.headers.items():
                        connection.putheader(name, value)
                    connection.endheaders(body or None)
                    answer = connection.getresponse()
                    data = answer.read()
                finally:
                    connection.close()
                self.send_response_only(answer.status)
                for name, value in answer.getheaders():
                    if name.lower() not in ("transfer-encoding", "connection", "content-length"):
                        self.send_header(name, value)
                # A HEAD has the length of what a GET would send.
                length = answer.getheader("Content-Length") if self.command == "HEAD" else None
                self.send_header("Content-Length", length or str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_HEAD = do_PUT = do_POST = do_DELETE = forward

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def files(self, folder: str) -> int:
        """How many files below a folder of the bucket were read since the last `read.clear()`."""
        return sum(path.startswith(f"/{folder}/") for path in self.read)

    def __enter__(self) -> Self:
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()
