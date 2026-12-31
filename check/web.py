"""A small web server for a case: it answers with the JSON that the case has for a request."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


def answer(answers: list[dict], request: str) -> str | None:
    """The first one whose `when` is a part of the request. One without `when` is for all others."""
    return next((each["json"] for each in answers if each.get("when", "") in request), None)


@contextmanager
def serving(answers: list[dict]) -> Iterator[str]:
    """Its address. A request is its path, its body, with the JSON written in one way only, and its Authorization, if it has them."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            # A login is a form, which no case looks into.
            is_json = body.startswith((b"{", b"["))
            sent = json.dumps(json.loads(body), separators=(",", ":"), sort_keys=True) if is_json else ""
            found = answer(answers, " ".join(filter(None, [self.path, sent, self.headers.get("Authorization")])))
            self.send_response(404 if found is None else 200)
            self.end_headers()
            self.wfile.write((found or "").encode())

        do_POST = do_GET

        def log_message(self, *_: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
