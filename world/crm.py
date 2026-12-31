"""The CRM: a web API with OAuth and pages. It runs next to pqflow, which takes http:// only on its own machine."""

import json
import secrets
from collections.abc import Iterable
from datetime import datetime
from http.server import BaseHTTPRequestHandler
from threading import Event, Thread
from urllib.parse import parse_qs, urlsplit

from world.company import Contact
from world.web import Server

PAGE = 500
# So few that a token runs out while the contacts are read, and while the segments are written.
REQUESTS_PER_TOKEN = 3
MOST_SEGMENTS = 1000  # in one request


class Crm:
    """`contacts` is what it holds, and `deleted` when it deleted others; `sent` counts the contacts that it gave out.

    `segments` is what it was told about them, and `received` counts how often. It is busy once when `is_busy` is set.
    A segment of a contact that is gone is passed over.
    """

    def __init__(self, port: int = 0) -> None:
        self.contacts: dict[int, Contact] = {}
        self.deleted: dict[int, datetime] = {}
        self.sent = 0
        self.client_id, self.client_secret = "halden-etl", secrets.token_hex(16)
        self.tokens: dict[str, int] = {}
        self.segments: dict[int, tuple[str, str]] = {}  # with the time of the change
        self.received, self.is_busy = 0, False
        self.answers = Event()  # while it isn't set, the CRM takes segments and doesn't say so
        self.answers.set()
        crm = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
                if self.path == "/segments":
                    status, reply = crm.take(self.token, json.loads(body))
                    if status == 200:
                        crm.answers.wait()
                    self.answer(status, reply)
                    return
                form = parse_qs(body)
                self.answer(*crm.log_in({name: values[0] for name, values in form.items()}))

            @property
            def token(self) -> str:
                return self.headers.get("Authorization", "").removeprefix("Bearer ")

            def do_GET(self) -> None:
                query = {name: values[0] for name, values in parse_qs(urlsplit(self.path).query).items()}
                self.answer(*crm.page(self.token, query))

            def answer(self, status: int, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_: object) -> None:
                pass

        self.server = Server(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self) -> "Crm":
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()

    def delete(self, contacts: Iterable[int], at: datetime) -> None:
        """With what it was told about them."""
        for number in contacts:
            self.deleted[number] = at
            self.segments.pop(number, None)

    def log_in(self, form: dict[str, str]) -> tuple[int, dict]:
        login = (form.get("grant_type"), form.get("client_id"), form.get("client_secret"))
        if login != ("client_credentials", self.client_id, self.client_secret):
            return 401, {"error": "invalid_client"}
        token = secrets.token_hex(16)
        self.tokens[token] = REQUESTS_PER_TOKEN
        return 200, {"access_token": token, "token_type": "Bearer", "expires_in": 3600}

    def lets_in(self, token: str) -> bool:
        if self.tokens.get(token, 0) == 0:
            return False
        self.tokens[token] -= 1
        return True

    def take(self, token: str, rows: list[dict]) -> tuple[int, dict]:
        """The newest change of a contact counts, in whatever order they come."""
        if not self.lets_in(token):
            return 401, {"error": "invalid_token"}
        if len(rows) > MOST_SEGMENTS:
            return 413, {"error": "too many rows"}
        if self.is_busy:
            self.is_busy = False
            return 429, {"error": "too many requests"}
        self.received += len(rows)
        for row in rows:
            if row["contact_id"] in self.deleted:
                continue
            _, known = self.segments.get(row["contact_id"], ("", ""))
            if row["changed_at"] >= known:
                self.segments[row["contact_id"]] = row["segment"], row["changed_at"]
        return 200, {}

    def page(self, token: str, query: dict[str, str]) -> tuple[int, dict]:
        if not self.lets_in(token):
            return 401, {"error": "invalid_token"}
        since = datetime.fromisoformat(query["updated_since"]) if "updated_since" in query else None
        after = int(query.get("after", 0))
        rows = [(n, c.updated_at, as_json(c)) for n, c in self.contacts.items()]
        rows += [(n, at, {"id": n, "deleted": True, "updated_at": as_text(at)}) for n, at in self.deleted.items()]
        rows.sort(key=lambda row: row[0])
        found = [(n, row) for n, at, row in rows if n > after and (since is None or at >= since)]
        rows = found[:PAGE]
        self.sent += len(rows)
        more = str(rows[-1][0]) if len(found) > PAGE else None
        return 200, {"data": [row for _, row in rows], "paging": {"after": more}}


def as_json(contact: Contact) -> dict:
    return {
        "id": contact.id,
        "properties": {
            "email": contact.email,
            "segment": contact.segment,
            "full_name": contact.name,
            "phone": contact.phone,
        },
        "updated_at": as_text(contact.updated_at),
    }


def as_text(utc: datetime) -> str:
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")
