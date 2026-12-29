"""The web store: a Postgres database. It writes the time on the wall in Berlin, without saying so."""

from dataclasses import astuple
from datetime import date, datetime

import psycopg

from world.company import BERLIN, State
from world.payments import Payment

TABLES = """
CREATE TABLE customers (
  id bigint PRIMARY KEY, email text NOT NULL, country text NOT NULL,
  updated_at timestamp NOT NULL, deleted_at timestamp,
  name text NOT NULL, phone text, postcode text NOT NULL
);
CREATE TABLE orders (
  id bigint PRIMARY KEY, customer_id bigint, status text NOT NULL,
  ordered_at timestamp NOT NULL, updated_at timestamp NOT NULL, voucher numeric(10, 2) NOT NULL
);
CREATE TABLE order_lines (
  order_id bigint, line integer, sku text NOT NULL, quantity integer NOT NULL,
  unit_price numeric(10, 2) NOT NULL, discount_percent integer NOT NULL,
  PRIMARY KEY (order_id, line)
);
CREATE TABLE payments (
  id bigint PRIMARY KEY, order_id bigint NOT NULL, kind text NOT NULL, amount numeric(12, 2) NOT NULL,
  paid_at timestamp NOT NULL
);
"""
RENAMED_ON = date(2026, 7, 5)  # with a new version of the store
OLD_NAME, NEW_NAME = "postcode", "postal_code"  # of a column of the customers
KEYS = {"customers": 1, "orders": 1, "order_lines": 2, "payments": 1}  # how many of the first columns are the key


def create(connection: psycopg.Connection) -> None:
    connection.execute(TABLES)


def rename(connection: psycopg.Connection) -> None:
    connection.execute(f"ALTER TABLE customers RENAME COLUMN {OLD_NAME} TO {NEW_NAME}")


def load(connection: psycopg.Connection, before: State | None, now: State, payments: list[Payment]) -> dict[str, int]:
    """Bring the store from one state to the next, with the new payments. Returns how many rows of each table changed."""
    changed = {
        "customers": changes(before and before.customers, now.customers),
        "orders": changes(before and before.orders, now.orders),
        "order_lines": changes(before and before.lines, now.lines),
        "payments": payments,
    }
    with connection.transaction(), connection.cursor() as cursor:
        for table, rows in changed.items():
            cursor.execute(f"CREATE TEMP TABLE incoming (LIKE {table}) ON COMMIT DROP")
            with cursor.copy("COPY incoming FROM STDIN") as copy:
                for row in rows:
                    copy.write_row([local(value) for value in astuple(row)])
            names = [column.name for column in cursor.execute("SELECT * FROM incoming LIMIT 0").description]
            key, others = names[: KEYS[table]], names[KEYS[table] :]
            updates = ", ".join(f"{name} = excluded.{name}" for name in others)
            cursor.execute(
                f"INSERT INTO {table} SELECT * FROM incoming ON CONFLICT ({', '.join(key)}) DO UPDATE SET {updates}"
            )
            cursor.execute("DROP TABLE incoming")
    return {table: len(rows) for table, rows in changed.items()}


def changes(before: dict | None, now: dict) -> list:
    return [row for key, row in now.items() if before is None or before.get(key) != row]


def local(value: object) -> object:
    return value.astimezone(BERLIN).replace(tzinfo=None) if isinstance(value, datetime) else value
