"""A small web server for a case: it answers a request with what the case has for it."""

import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread


def answer(answers: list[dict], request: str) -> dict | None:
    """The first one whose `when` is a part of the request. One without `when` is for all others."""
    return next((each for each in answers if each.get("when", "") in request), None)


class Server(ThreadingHTTPServer):
    def handle_error(self, request: object, client_address: object) -> None:
        # Whoever got no answer in time hangs up.
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)


@contextmanager
def serving(answers: list[dict], requests: list[str] | None = None) -> Iterator[str]:
    """Its address, and in `requests` what was asked. A request is its path, its body, with the JSON written in one way only, and its Authorization, if it has them."""

    stopped = Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            # A login is a form, which no case looks into.
            is_json = body.startswith((b"{", b"["))
            sent = json.dumps(json.loads(body), separators=(",", ":"), sort_keys=True) if is_json else ""
            request = " ".join(filter(None, [self.path, sent, self.headers.get("Authorization")]))
            if requests is not None:
                requests.append(request)
            found = answer(answers, request) or {"status": 404}
            if found.get("never"):
                stopped.wait()
                self.close_connection = True
                return
            self.send_response(found.get("status", 200))
            self.end_headers()
            self.wfile.write(found.get("json", "").encode())

        do_POST = do_GET

        def log_message(self, *_: object) -> None:
            pass

    with Server(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            stopped.set()
            server.shutdown()
