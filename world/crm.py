"""The CRM: a web API with OAuth and pages. It runs next to pqflow, which takes http:// only on its own machine."""

import json
import secrets
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from world.company import Contact

PAGE = 500
# So few that a token runs out while the contacts are read.
REQUESTS_PER_TOKEN = 3


class Crm:
    """`contacts` is what it holds; `sent` counts the contacts that it gave out."""

    def __init__(self, port: int = 0) -> None:
        self.contacts: dict[int, Contact] = {}
        self.sent = 0
        self.client_id, self.client_secret = "halden-etl", secrets.token_hex(16)
        self.tokens: dict[str, int] = {}
        crm = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                form = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
                self.answer(*crm.log_in({name: values[0] for name, values in form.items()}))

            def do_GET(self) -> None:
                token = self.headers.get("Authorization", "").removeprefix("Bearer ")
                query = {name: values[0] for name, values in parse_qs(urlsplit(self.path).query).items()}
                self.answer(*crm.page(token, query))

            def answer(self, status: int, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self) -> "Crm":
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_: object) -> None:
        self.server.shutdown()
        self.server.server_close()

    def log_in(self, form: dict[str, str]) -> tuple[int, dict]:
        login = (form.get("grant_type"), form.get("client_id"), form.get("client_secret"))
        if login != ("client_credentials", self.client_id, self.client_secret):
            return 401, {"error": "invalid_client"}
        token = secrets.token_hex(16)
        self.tokens[token] = REQUESTS_PER_TOKEN
        return 200, {"access_token": token, "token_type": "Bearer", "expires_in": 3600}

    def page(self, token: str, query: dict[str, str]) -> tuple[int, dict]:
        if self.tokens.get(token, 0) == 0:
            return 401, {"error": "invalid_token"}
        self.tokens[token] -= 1
        since = datetime.fromisoformat(query["updated_since"]) if "updated_since" in query else None
        after = int(query.get("after", 0))
        found = [c for n, c in sorted(self.contacts.items()) if n > after and (since is None or c.updated_at >= since)]
        rows = found[:PAGE]
        self.sent += len(rows)
        more = str(rows[-1].id) if len(found) > PAGE else None
        return 200, {"data": [as_json(contact) for contact in rows], "paging": {"after": more}}


def as_json(contact: Contact) -> dict:
    return {
        "id": contact.id,
        "properties": {
            "email": contact.email,
            "segment": contact.segment,
            "full_name": contact.name,
            "phone": contact.phone,
        },
        "updated_at": contact.updated_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
