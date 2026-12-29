"""The warehouse, finance and the catalogue: three servers of three makers, changed together day after day."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date

import pymongo
import pymssql
import pymysql
from pymongo.database import Database

from world import catalogue, finance, warehouse
from world.billing import Billing
from world.catalogue import Product
from world.company import State
from world.finance import Finance
from world.office import Rates
from world.payments import Payment
from world.warehouse import Warehouse


@dataclass
class Databases:
    seed: int
    rates: Rates
    mysql: pymysql.Connection
    mssql: pymssql.Connection
    mongo: Database
    warehouse: Warehouse = field(init=False)
    finance: Finance = field(init=False)
    products: dict[str, Product] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.warehouse, self.finance = Warehouse(self.seed), Finance(self.seed, self.rates)
        warehouse.create(self.mysql)
        finance.create(self.mssql)

    def work(
        self, day: int, days: list[date], before: State | None, now: State, payments: list[Payment], billing: Billing
    ) -> dict[str, int]:
        """Bring all three to the end of a day of play. Finance has the new payments, and billing. Returns how much changed."""
        products = catalogue.products(self.seed, day)
        changed = {"products": catalogue.load(self.mongo, self.products, products)}
        self.products = products
        # As the carrier, the warehouse has what was paid by the evening before.
        self.warehouse.work(days, before or now)
        self.finance.work(days, payments, billing, self.warehouse)
        return changed | warehouse.load(self.mysql, self.warehouse) | finance.load(self.mssql, self.finance)

    def right(self) -> dict[str, list[tuple]]:
        return self.warehouse.right() | self.finance.right() | catalogue.right(self.products)


def urls(password: str) -> dict[str, str]:
    """What pqflow gets. The servers are on a network of their own, and only SQL Server insists on a password."""
    return {
        "WAREHOUSE_URL": "mysql://root@mysql:3306/warehouse?sslmode=disabled",
        "FINANCE_URL": f"mssql://sa:{password}@mssql:1433/finance?sslmode=disable",
        "CATALOGUE_URL": "mongodb://mongodb:27017/catalogue?tls=false",
    }


@contextmanager
def connected(seed: int, rates: Rates) -> Iterator[Databases]:
    password = os.environ["MSSQL_PASSWORD"]
    with pymssql.connect("mssql", "sa", password, autocommit=True) as server, server.cursor() as cursor:
        cursor.execute("CREATE DATABASE finance")
    with (
        pymysql.connect(host="mysql", user="root", database="warehouse", init_command="SET time_zone = '+00:00'") as mysql,
        pymssql.connect("mssql", "sa", password, "finance") as mssql,
        pymongo.MongoClient("mongodb://mongodb:27017") as mongo,
    ):
        yield Databases(seed, rates, mysql, mssql, mongo["catalogue"])
