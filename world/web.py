"""A small web API that answers with JSON to those who have its token. It runs next to pqflow, as the CRM does."""

import json
import secrets
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from typing import Self
from urllib.parse import parse_qs, urlsplit

Answer = tuple[int, dict]


class Server(ThreadingHTTPServer):
    """One that doesn't mind when pqflow is killed in the middle of a request."""

    def handle_error(self, request: object, client_address: object) -> None:
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)


class Api:
    """`requests` counts what was asked. An API says in `answer` what it answers with."""

    def __init__(self, port: int = 0) -> None:
        self.token = secrets.token_hex(16)
        self.requests = 0
        self.lock = Lock()
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                address = urlsplit(self.path)
                query = {name: values[0] for name, values in parse_qs(address.query).items()}
                with api.lock:
                    api.requests += 1
                    if self.headers.get("Authorization") == f"Bearer {api.token}":
                        status, body = api.answer(address.path, query)
                    else:
                        status, body = 401, {"error": "invalid token"}
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                if status == 429:
                    self.send_header("Retry-After", "1")
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_: object) -> None:
                pass

        self.server = Server(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def answer(self, path: str, query: dict[str, str]) -> Answer:
        raise NotImplementedError

    def __enter__(self) -> Self:
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()


def seconds(utc: datetime) -> int:
    """Since 1970, for a time in UTC without a zone."""
    return int(utc.replace(tzinfo=timezone.utc).timestamp())
