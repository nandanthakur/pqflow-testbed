"""The dashboards' database, over its HTTP interface. It answers in Parquet, so DuckDB reads it like what pqflow wrote."""

from http.client import HTTPConnection
from urllib.parse import urlencode

HOST = "clickhouse:8123"
DATABASE = "reports"
# The network has no way in or out, so there is no password.
URL = f"clickhouse://default:@{HOST}/{DATABASE}?sslmode=disable"


def execute(query: str, database: str = DATABASE) -> bytes:
    connection = HTTPConnection(HOST, timeout=30)
    try:
        connection.request("POST", "/?" + urlencode({"database": database}), query.encode())
        response = connection.getresponse()
        answer = response.read()
    finally:
        connection.close()
    if response.status != 200:
        raise RuntimeError(f"{query}: {answer.decode()}")
    return answer


def create() -> None:
    execute(f"CREATE DATABASE {DATABASE}", database="default")


def table(name: str) -> bytes:
    return execute(f"SELECT * FROM {name} FORMAT Parquet")
