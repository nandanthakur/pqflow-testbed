"""A bucket in an S3 server: enough of the protocol to create it and to put files into it."""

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
        self._put(f"/{self.name}", b"")

    def put(self, path: str, body: bytes) -> None:
        self._put(f"/{self.name}/{path}", body)

    def _put(self, path: str, body: bytes) -> None:
        path = quote(path)
        headers = signed(self.host, path, body, self.key, self.secret, datetime.now(timezone.utc))
        connection = HTTPConnection(self.host, timeout=30)
        try:
            connection.request("PUT", path, body, headers)
            response = connection.getresponse()
            answer = response.read().decode()
        finally:
            connection.close()
        if response.status != 200:
            raise RuntimeError(f"PUT {path}: {response.status} {answer}")


def signed(host: str, path: str, body: bytes, key: str, secret: str, now: datetime) -> dict[str, str]:
    """The headers of a PUT, with version 4 of Amazon's signature."""
    content = hashlib.sha256(body).hexdigest()
    headers = {"host": host, "x-amz-content-sha256": content, "x-amz-date": f"{now:%Y%m%dT%H%M%SZ}"}
    names = ";".join(headers)
    request = "\n".join(["PUT", path, "", *(f"{name}:{value}" for name, value in headers.items()), "", names, content])
    scope = f"{now:%Y%m%d}/{REGION}/s3/aws4_request"
    to_sign = "\n".join([ALGORITHM, headers["x-amz-date"], scope, hashlib.sha256(request.encode()).hexdigest()])
    signing_key = f"AWS4{secret}".encode()
    for part in scope.split("/"):
        signing_key = hmac.digest(signing_key, part.encode(), "sha256")
    signature = hmac.digest(signing_key, to_sign.encode(), "sha256").hex()
    credential = f"{ALGORITHM} Credential={key}/{scope}, SignedHeaders={names}, Signature={signature}"
    return headers | {"authorization": credential}
