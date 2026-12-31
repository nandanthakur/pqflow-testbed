"""Finance: the ledger, the accounts and what suppliers want, in SQL Server."""

import random
from collections import defaultdict
from dataclasses import astuple, dataclass, field, replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

import pymssql

from world.answers import CENT
from world.billing import Billing
from world.company import BERLIN
from world.office import CORRECTED_ON, SHOPS, Rates
from world.payments import Payment
from world.warehouse import Purchase, Warehouse

TABLES = """
CREATE TABLE accounts (number char(8) PRIMARY KEY, name nvarchar(60) NOT NULL, parent char(8));
CREATE TABLE cost_centres (code char(8) PRIMARY KEY, name nvarchar(60) NOT NULL);
CREATE TABLE postings (
  id bigint PRIMARY KEY, document varchar(20) NOT NULL, posted_at datetimeoffset NOT NULL, booked_on date NOT NULL,
  account char(8) NOT NULL, cost_centre char(8), amount decimal(15, 2) NOT NULL, currency char(3) NOT NULL
);
CREATE TABLE purchase_orders (
  number varchar(12) PRIMARY KEY, supplier nvarchar(60) NOT NULL, item varchar(13) NOT NULL, quantity int NOT NULL,
  unit_cost money NOT NULL, currency char(3) NOT NULL, ordered_on date NOT NULL
);
CREATE TABLE supplier_invoices (
  number varchar(20) PRIMARY KEY, purchase_order varchar(12) NOT NULL, quantity int NOT NULL, total money NOT NULL,
  currency char(3) NOT NULL, due_on date NOT NULL, status varchar(10) NOT NULL, updated_at datetime NOT NULL
);
"""
# Some branches of the tree have two levels, some four.
ACCOUNTS = [
    ("1", "Vermögen", None),
    ("1200", "Forderungen", "1"),
    ("1600", "Verbindlichkeiten", "1"),
    ("1800", "Bank", "1"),
    ("4", "Erlöse", None),
    ("4000", "Web store", "4"),
    ("4200", "Mitgliedschaften", "4"),
    ("6", "Aufwand", None),
    ("60", "Waren und Fracht", "6"),
    ("6000", "Fracht", "60"),
    ("605", "Wareneinkauf", "60"),
    ("6050", "Wareneinkauf Euroraum", "605"),
    ("6051", "Wareneinkauf übrige Länder", "605"),
    ("6100", "Miete", "6"),
]
COST_CENTRES = [("WEB", "Web store"), *((shop.id, f"Laden {shop.name}") for shop in SHOPS)]
SUPPLIERS = [("Zeltwerk Müller", "EUR"), ("Alpin Größ AG", "CHF"), ("Summit Gear Inc.", "USD"), ("Nähhaus Süd", "EUR")]
DAYS_TO_PAY = 30
# From this day on, these two send files (see electronic.py), and nobody types their invoices into finance any more.
ELECTRONIC, ELECTRONIC_FROM = ("Zeltwerk Müller", "Nähhaus Süd"), date(2026, 7, 13)
CUT = 20  # finance takes what billing has at this hour, so what comes later is booked a day later
FORGOTTEN_ON = date(2026, 7, 7)  # a rent in francs for the month before, which is closed
DOCUMENTS = {"sales": "SALES", "cancelled": "CANCEL", "returned": "RETURN"}


@dataclass(frozen=True)
class Posting:
    id: int
    document: str
    posted_at: datetime  # in UTC, as all times here
    booked_on: date
    account: str
    cost_centre: str | None
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class PurchaseOrder:
    number: str
    supplier: str
    item: str
    quantity: int
    unit_cost: Decimal
    currency: str
    ordered_on: date


@dataclass(frozen=True)
class Invoice:
    number: str
    purchase_order: str
    quantity: int
    total: Decimal
    currency: str
    due_on: date
    status: str
    updated_at: datetime


@dataclass
class Finance:
    seed: int
    rates: Rates
    postings: list[Posting] = field(default_factory=list)
    orders: dict[str, PurchaseOrder] = field(default_factory=dict)
    invoices: dict[str, Invoice] = field(default_factory=dict)
    received: int = 0  # the number of the newest receipt that has an invoice
    mistakes: dict[date, str] = field(default_factory=dict)  # in the sales of a day

    def work(self, days: list[date], payments: list[Payment], billing: Billing, warehouse: Warehouse) -> None:
        """Book what was paid, paid back, bought and invoiced on these days. Goods are invoiced on the day they come."""
        for purchase in warehouse.purchases[len(self.orders) :]:
            self.orders[purchase.number] = self.priced(purchase)
        receipts = defaultdict(list)
        for receipt in warehouse.receipts:
            of_day = receipts[receipt.received_at.date()]
            # A box that was noted twice has one invoice.
            if receipt.id > self.received and receipt.purchase_order not in {other.purchase_order for other in of_day}:
                of_day.append(receipt)
        self.received = warehouse.receipts[-1].id
        due = defaultdict(list)
        for invoice in self.invoices.values():
            due[invoice.due_on].append(invoice.number)
        of_store = defaultdict(Decimal)
        for payment in payments:
            of_store[payment.kind, payment.paid_at.astimezone(BERLIN).date()] += payment.amount
        of_billing = self.memberships(billing)
        for day in days:
            if day.day == 1:
                self.month(day)
            if day == FORGOTTEN_ON:
                last = day.replace(day=1) - timedelta(days=1)
                self.book(f"RENT-ZRH-{last:%Y-%m}-B", at(day, 11), last, "6100", "1600", Decimal(1_200), "CHF", "ZRH")
            if day == CORRECTED_ON:
                self.book_again(day, of_billing)
            for number in due[day]:
                invoice = replace(self.invoices[number], status="paid", updated_at=at(day, 10))
                self.invoices[number] = invoice
                self.book(f"PAY-{number}", at(day, 10), day, "1600", "1800", invoice.total, invoice.currency)
            for receipt in receipts[day]:
                invoice = self.invoice(receipt.purchase_order, day)
                due[invoice.due_on].append(invoice.number)
            for document in ("MEMBER", "MREFUND"):
                self.book(f"{document}-{day}", at(day, 22), day, "1200", "4200", of_billing[document, day], "EUR", "WEB")
            for kind, document in DOCUMENTS.items():
                for amount in self.typed(day, of_store[kind, day]) if kind == "sales" else [of_store[kind, day]]:
                    self.book(f"{document}-{day}", at(day, 23), day, "1200", "4000", amount, "EUR", "WEB")

    def typed(self, day: date, amount: Decimal) -> list[Decimal]:
        """Somebody types in the sales of the day. Now and then they do it twice, or swap two digits."""
        rng = random.Random(f"{self.seed} mistake {day}")
        luck, digits = rng.random(), list(str(amount))
        places = [n for n in range(len(digits) - 1) if "." not in digits[n : n + 2] and digits[n] != digits[n + 1]]
        if luck < 0.01:
            self.mistakes[day] = "booked twice"
            return [amount, amount]
        if luck < 0.02 and places:
            self.mistakes[day] = "digits swapped"
            n = rng.choice(places)
            digits[n], digits[n + 1] = digits[n + 1], digits[n]
        return [Decimal("".join(digits))]

    def memberships(self, billing: Billing) -> dict[tuple[str, date], Decimal]:
        """The euros of each day that finance books. The francs of a day are added first, and then changed at its rate."""
        totals = defaultdict(Decimal)
        for invoice in billing.invoices.values():
            totals["MEMBER", booking_day(invoice.created_at), invoice.currency] += Decimal(invoice.cents) / 100
        for refund in billing.refunds.values():
            currency = billing.invoices[refund.invoice_id].currency
            totals["MREFUND", booking_day(refund.created_at), currency] -= Decimal(refund.cents) / 100
        found = defaultdict(Decimal)
        for (document, day, currency), amount in totals.items():
            found[document, day] += amount if currency == "EUR" else amount / self.rates.per_euro(day, currency)
        return defaultdict(Decimal, {key: amount.quantize(CENT, ROUND_HALF_UP) for key, amount in found.items()})

    def month(self, day: date) -> None:
        """The rent of the month that begins, and freight for the one that is over: it is booked into the closed month."""
        rng = random.Random(f"{self.seed} month {day}")
        for shop in SHOPS:
            self.book(f"RENT-{shop.id}-{day:%Y-%m}", at(day, 8), day, "6100", "1800", Decimal(4_250), "EUR", shop.id)
        last = day - timedelta(days=1)
        amount = Decimal(rng.randrange(100_000, 500_000)) / 100
        self.book(f"FREIGHT-{last:%Y-%m}", at(day, 9), last, "6000", "1600", amount, "EUR", "WEB")

    def book_again(self, today: date, of_billing: dict[tuple[str, date], Decimal]) -> None:
        """A rate of this month was corrected, so the memberships of its days are worth more or less: book the difference."""
        booked = defaultdict(Decimal)
        for posting in self.postings:
            if posting.account == "1200":
                booked[posting.document, posting.booked_on] += posting.amount
        for day in (today.replace(day=n) for n in range(1, today.day)):
            for kind in ("MEMBER", "MREFUND"):
                difference = of_billing[kind, day] - booked[f"{kind}-{day}", day]
                self.book(f"{kind}-{day}-B", at(today, 12), day, "1200", "4200", difference, "EUR", "WEB")

    def priced(self, purchase: Purchase) -> PurchaseOrder:
        rng = random.Random(f"{self.seed} supplier {purchase.item}")
        supplier, currency = rng.choice(SUPPLIERS)
        cost = Decimal(rng.randrange(10_000, 900_000)) / 10_000  # with four decimals
        return PurchaseOrder(
            purchase.number, supplier, purchase.item, purchase.quantity, cost, currency, purchase.ordered_on
        )

    def invoice(self, order_number: str, day: date) -> Invoice:
        """Suppliers invoice what was ordered, also when the box had fewer. Sometimes the price is higher."""
        order = self.orders[order_number]
        rng = random.Random(f"{self.seed} invoice {order_number}")
        factor = Decimal("1.05") if rng.random() < 0.02 else Decimal(1)
        total = (order.quantity * order.unit_cost * factor).quantize(CENT, ROUND_HALF_UP)
        due_on = day + timedelta(days=DAYS_TO_PAY)
        number = f"INV-{order_number}"
        invoice = Invoice(number, order_number, order.quantity, total, order.currency, due_on, "open", at(day, 12))
        self.invoices[number] = invoice
        account = "6050" if order.currency == "EUR" else "6051"
        self.book(number, at(day, 12), day, account, "1600", total, order.currency)
        return invoice

    def book(
        self,
        document: str,
        posted_at: datetime,
        booked_on: date,
        debit: str,
        credit: str,
        amount: Decimal,
        currency: str,
        cost_centre: str | None = None,
    ) -> None:
        """Two postings that add up to zero, or none for an amount of zero."""
        if amount:
            for account, signed in ((debit, amount), (credit, -amount)):
                number = len(self.postings) + 1
                self.postings.append(
                    Posting(number, document, posted_at, booked_on, account, cost_centre, signed, currency)
                )

    def electronic(self) -> list[Invoice]:
        """Those that came as a file. They are booked in the ledger as the others are."""
        since = ELECTRONIC_FROM + timedelta(days=DAYS_TO_PAY)
        return [
            invoice
            for invoice in self.invoices.values()
            if invoice.due_on >= since and self.orders[invoice.purchase_order].supplier in ELECTRONIC
        ]

    def typed_in(self) -> list[Invoice]:
        files = {invoice.number for invoice in self.electronic()}
        return [invoice for invoice in self.invoices.values() if invoice.number not in files]

    def right(self) -> dict[str, list[tuple]]:
        """The rows of the staging models."""
        return {
            "stg_accounts": ACCOUNTS,
            "stg_cost_centres": COST_CENTRES,
            "stg_postings": [astuple(posting) for posting in self.postings],
            "stg_purchase_orders": [astuple(order) for order in self.orders.values()],
            "stg_supplier_invoices": [astuple(invoice) for invoice in self.typed_in()],
        }


def at(day: date, hour: int) -> datetime:
    return datetime.combine(day, time(hour), BERLIN).astimezone(timezone.utc).replace(tzinfo=None)


def create(connection: pymssql.Connection) -> None:
    with connection.cursor() as cursor:
        cursor.execute(TABLES)
        insert(cursor, "accounts", ACCOUNTS)
        insert(cursor, "cost_centres", COST_CENTRES)
    connection.commit()


def load(connection: pymssql.Connection, finance: Finance) -> dict[str, int]:
    """Add what is new, and change the invoices that were paid."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM postings")
        postings = finance.postings[cursor.fetchone()[0] :]
        # The program of finance writes the time in Berlin, with its offset.
        insert(cursor, "postings", [astuple(replace(p, posted_at=with_offset(p.posted_at))) for p in postings])
        cursor.execute("SELECT count(*) FROM purchase_orders")
        orders = list(finance.orders.values())[cursor.fetchone()[0] :]
        insert(cursor, "purchase_orders", [astuple(order) for order in orders])
        cursor.execute("SELECT number, status FROM supplier_invoices")
        there = dict(cursor.fetchall())
        invoices = finance.typed_in()
        insert(cursor, "supplier_invoices", [astuple(i) for i in invoices if i.number not in there])
        paid = [i for i in invoices if there.get(i.number, i.status) != i.status]
        for invoice in paid:
            cursor.execute(
                "UPDATE supplier_invoices SET status = %s, updated_at = %s WHERE number = %s",
                (invoice.status, invoice.updated_at, invoice.number),
            )
    connection.commit()
    new = len(invoices) - len(there)
    return {"postings": len(postings), "purchase orders": len(orders), "invoices": new, "invoices paid": len(paid)}


def booking_day(created_at: datetime) -> date:
    """The day on which finance books what billing has made at this time."""
    local = created_at.replace(tzinfo=timezone.utc).astimezone(BERLIN)
    return local.date() + timedelta(days=local.hour >= CUT)


def with_offset(utc: datetime) -> str:
    return utc.replace(tzinfo=timezone.utc).astimezone(BERLIN).isoformat()


def insert(cursor: pymssql.Cursor, table: str, rows: list[tuple]) -> None:
    """Many rows at a time: SQL Server takes up to 1,000 in one statement."""
    for start in range(0, len(rows), 500):
        part = rows[start : start + 500]
        places = ", ".join(["(" + ", ".join(["%s"] * len(part[0])) + ")"] * len(part))
        cursor.execute(f"INSERT INTO {table} VALUES {places}", tuple(value for row in part for value in row))
