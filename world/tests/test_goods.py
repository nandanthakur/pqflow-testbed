import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.answers import split
from world.catalogue import Product, Variant, ean
from world.company import Line, Order, State
from world.finance import Finance
from world.goods import Shelf, costed, gross_margin, shipped_lines, stock_outs, supplier_invoices
from world.office import Rates
from world.payments import Payment, Payments
from world.warehouse import Movement, Purchase, Receipt, Warehouse

SKU, ITEM = "HO-0001", ean("HO-0001")
DAY = date(2026, 6, 10)


def at(day: date, hour: int = 12) -> datetime:
    return datetime(day.year, day.month, day.day, hour)


def company(*boxes: tuple[int, int, str]) -> tuple[Warehouse, Finance]:
    """A warehouse that got these boxes, as (ordered, received, price of one in euros), one a day."""
    warehouse, finance = Warehouse(1), Finance(1, Rates(1))
    for n, (ordered, received, price) in enumerate(boxes, start=1):
        day = DAY + timedelta(days=n - 1)
        purchase = Purchase(f"PO-{n}", ITEM, ordered, day)
        warehouse.purchases.append(purchase)
        warehouse.receipts.append(Receipt(n, purchase.number, ITEM, received, at(day)))
        warehouse.move(ITEM, "receive", received, None, at(day))
        order = finance.priced(purchase)
        finance.orders[purchase.number] = type(order)(
            purchase.number, order.supplier, ITEM, ordered, Decimal(price), "EUR", day
        )
    return warehouse, finance


class AShelf(unittest.TestCase):
    def test_what_came_first_goes_first_and_the_average_takes_a_share(self):
        shelf = Shelf()
        shelf.put(10, Decimal("1.00"))
        shelf.put(10, Decimal("2.00"))
        self.assertEqual(shelf.take(15), (Decimal("20.00"), Decimal("22.50")))

    def test_nothing_is_left_over_when_it_is_empty(self):
        shelf = Shelf()
        shelf.put(3, Decimal("0.3333"))
        taken = [shelf.take(1) for _ in range(3)]
        self.assertEqual([sum(costs) for costs in zip(*taken)], [Decimal("1.00")] * 2)


class Costs(unittest.TestCase):
    def test_what_comes_back_has_the_cost_of_the_newest_box(self):
        warehouse, finance = company((5, 5, "1.0000"), (5, 5, "2.0000"))
        warehouse.move(ITEM, "ship", -2, 7, at(DAY, 13))
        warehouse.move(ITEM, "return", 2, 7, at(DAY, 14))
        self.assertEqual([c.cost for c in costed(warehouse, finance).movements], [5, 10, -2, 4])


class StockOuts(unittest.TestCase):
    def test_a_run_ends_when_there_is_something_again(self):
        stock = [(DAY + timedelta(days=n), ITEM, quantity, 0) for n, quantity in enumerate([4, 0, 0, 3, 0])]
        first, last = DAY + timedelta(days=1), DAY + timedelta(days=4)
        self.assertEqual(
            stock_outs(stock), [(ITEM, first, first + timedelta(days=1), 2, False), (ITEM, last, last, 1, True)]
        )


class ASplit(unittest.TestCase):
    def test_keeps_every_cent(self):
        self.assertEqual(split(Decimal("1.00"), [Decimal(1)] * 3), [Decimal("0.33"), Decimal("0.34"), Decimal("0.33")])


class TheMargin(unittest.TestCase):
    def setUp(self):
        warehouse, finance = company((9, 9, "2.0000"))
        # The same item in two lines, and both come back in July.
        for quantity in (1, 3):
            warehouse.move(ITEM, "ship", -quantity, 7, at(DAY, 15))
        for quantity in (1, 3):
            warehouse.move(ITEM, "return", quantity, 7, at(date(2026, 7, 2)))
        noon = at(DAY).replace(tzinfo=timezone.utc)
        lines = {(7, n): Line(7, n, SKU, quantity, Decimal(5), 0) for n, quantity in ((1, 1), (2, 3))}
        state = State({}, {7: Order(7, None, "paid", noon, noon)}, lines, {})
        freight = [("NR-2026-06", "N000000007", "freight", Decimal("4.01"))]
        self.lines = shipped_lines(state, costed(warehouse, finance).movements, freight)
        self.payments = Payments(1, [Payment(1, 7, "returned", Decimal(-20), datetime(2026, 7, 3, tzinfo=timezone.utc))])

    def test_a_line_has_its_own_movement_and_its_share_of_the_freight(self):
        self.assertEqual([(line[3], line[7], line[9]) for line in self.lines], [(1, 2, 1), (3, 6, Decimal("3.01"))])

    def test_what_comes_back_counts_in_its_own_month(self):
        product = Product("P-1", "Zelt", "Tent", ("Camping",), 1, False, (Variant(SKU, ITEM, Decimal(5), None, None),))
        found = gross_margin(self.lines, self.payments, {"P-1": product}, {"2026-06"})
        june, july = (date(2026, month, 1) for month in (6, 7))
        self.assertEqual(
            found,
            [
                (june, "Camping", 20, 8, Decimal("4.01"), Decimal("7.99"), True),
                (july, "Camping", -20, -8, 0, -12, False),
            ],
        )


class Invoices(unittest.TestCase):
    def results(self, price: str, received: int, factor: str) -> str:
        warehouse, finance = company((10, received, price))
        finance.invoice("PO-1", DAY)
        invoice = finance.invoices["INV-PO-1"]
        total = (10 * Decimal(price) * Decimal(factor)).quantize(Decimal("0.01"))
        finance.invoices["INV-PO-1"] = type(invoice)(
            invoice.number, "PO-1", 10, total, "EUR", DAY, "open", invoice.updated_at
        )
        return supplier_invoices(warehouse, finance)[0][-1]

    def test_only_what_is_worth_a_letter_is_blocked(self):
        self.assertEqual(self.results("50.0000", 9, "1"), "fine")  # exactly the limit
        self.assertEqual(self.results("50.0100", 9, "1"), "pieces missing")
        self.assertEqual(self.results("50.0000", 10, "1.02"), "fine")
        self.assertEqual(self.results("50.0000", 10, "1.03"), "price too high")
        self.assertEqual(self.results("9.0000", 10, "1.05"), "fine")  # 5%, but only 4.50
        self.assertEqual(self.results("60.0000", 9, "1.05"), "both")
