"""A bucket in an S3 server: enough of the protocol to create it, to put files into it and to get them."""

import hashlib
import hmac
from dataclasses import dataclass
from datetime import datetime, timezone
from http.client import HTTPConnection
from urllib.parse import quote

REGION = "us-east-1"
ALGORITHM = "AWS4-HMAC-SHA256"


@dataclass(frozen=True)
class Bucket:
    host: str
    name: str
    key: str
    secret: str

    def create(self) -> None:
        self._request("PUT", f"/{self.name}")

    def put(self, path: str, body: bytes) -> None:
        self._request("PUT", f"/{self.name}/{path}", body)

    def get(self, path: str) -> bytes:
        return self._request("GET", f"/{self.name}/{path}")

    def _request(self, method: str, path: str, body: bytes = b"") -> bytes:
        path = quote(path)
        headers = signed(method, self.host, path, body, self.key, self.secret, datetime.now(timezone.utc))
        connection = HTTPConnection(self.host, timeout=30)
        try:
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            answer = response.read()
        finally:
            connection.close()
        if response.status != 200:
            raise RuntimeError(f"{method} {path}: {response.status} {answer.decode()}")
        return answer


def signed(method: str, host: str, path: str, body: bytes, key: str, secret: str, now: datetime) -> dict[str, str]:
    """The headers of a request, with version 4 of Amazon's signature."""
    content = hashlib.sha256(body).hexdigest()
    headers = {"host": host, "x-amz-content-sha256": content, "x-amz-date": f"{now:%Y%m%dT%H%M%SZ}"}
    names = ";".join(headers)
    request = "\n".join([method, path, "", *(f"{name}:{value}" for name, value in headers.items()), "", names, content])
    scope = f"{now:%Y%m%d}/{REGION}/s3/aws4_request"
    to_sign = "\n".join([ALGORITHM, headers["x-amz-date"], scope, hashlib.sha256(request.encode()).hexdigest()])
    signing_key = f"AWS4{secret}".encode()
    for part in scope.split("/"):
        signing_key = hmac.digest(signing_key, part.encode(), "sha256")
    signature = hmac.digest(signing_key, to_sign.encode(), "sha256").hex()
    credential = f"{ALGORITHM} Credential={key}/{scope}, SignedHeaders={names}, Signature={signature}"
    return headers | {"authorization": credential}
