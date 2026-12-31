import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.billing import Billing, Invoice, Refund
from world.company import Line, Order, State
from world.finance import (
    DAYS_TO_PAY, ELECTRONIC, ELECTRONIC_FROM, SUPPLIERS, Finance, PurchaseOrder, booking_day,
)
from world.office import CORRECTED_ON, Rates
from world.payments import Payment
from world.warehouse import TWICE_ON, Warehouse

JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
FIRST_OF_JULY = date(2026, 7, 1)


def state(status: str, changed: datetime) -> State:
    noon = datetime(2026, 6, 10, 12, tzinfo=timezone.utc)
    return State({}, {1: Order(1, None, status, noon, changed)}, {(1, 1): Line(1, 1, "HO-0001", 2, Decimal("9.99"), 5)}, {})


class TheLedger(unittest.TestCase):
    def setUp(self):
        june = state("paid", datetime(2026, 6, 10, 12, tzinfo=timezone.utc))
        warehouse, self.finance = Warehouse(1), Finance(1, Rates(1))
        warehouse.work(JUNE, june)
        sale = Payment(1, 1, "sales", Decimal("18.98"), datetime(2026, 6, 10, 12, tzinfo=timezone.utc))
        self.finance.work(JUNE, [sale], Billing(1), warehouse)
        self.booked_in_june = len(self.finance.postings)
        warehouse.work([FIRST_OF_JULY], june)
        refund = Payment(2, 1, "cancelled", Decimal("-18.98"), datetime(2026, 7, 1, 9, tzinfo=timezone.utc))
        self.finance.work([FIRST_OF_JULY], [refund], Billing(1), warehouse)

    def amounts(self, document: str) -> dict[str, Decimal]:
        return {posting.account: posting.amount for posting in self.finance.postings if posting.document == document}

    def test_each_document_adds_up_to_zero(self):
        totals = Counter()
        for posting in self.finance.postings:
            totals[posting.document] += posting.amount
        self.assertEqual(set(totals.values()), {0})

    def test_a_sale_is_taken_back_on_the_day_it_is_cancelled(self):
        self.assertEqual(self.amounts("SALES-2026-06-10"), {"1200": Decimal("18.98"), "4000": Decimal("-18.98")})
        self.assertEqual(self.amounts("CANCEL-2026-07-01"), {"4000": Decimal("18.98"), "1200": Decimal("-18.98")})

    def test_freight_is_booked_late_into_the_month_that_is_over(self):
        late = [p for p in self.finance.postings[self.booked_in_june :] if p.booked_on < FIRST_OF_JULY]
        self.assertEqual({(p.document, p.booked_on) for p in late}, {("FREIGHT-2026-06", date(2026, 6, 30))})
        self.assertEqual({p.posted_at.date() for p in late}, {FIRST_OF_JULY})

    def test_an_invoice_is_paid_when_it_is_due(self):
        due = JUNE[0] + timedelta(days=DAYS_TO_PAY)
        self.assertEqual(due, FIRST_OF_JULY)
        for invoice in self.finance.invoices.values():
            self.assertEqual(invoice.status, "paid" if invoice.due_on <= due else "open")


class ElectronicInvoices(unittest.TestCase):
    def test_since_the_law_two_suppliers_send_files_and_the_ledger_has_them_all_the_same(self):
        for day, senders in ((ELECTRONIC_FROM - timedelta(days=1), ()), (ELECTRONIC_FROM, ELECTRONIC)):
            with self.subTest(day):
                finance = Finance(1, Rates(1))
                for number, (supplier, currency) in enumerate(SUPPLIERS):
                    order = PurchaseOrder(f"PO-{number}", supplier, "0", 1, Decimal(5), currency, day)
                    finance.orders[order.number] = order
                    finance.invoice(order.number, day)
                sent = {invoice.number: finance.orders[invoice.purchase_order].supplier for invoice in finance.electronic()}
                self.assertEqual(sorted(sent.values()), sorted(senders))
                typed = {row[0] for row in finance.right()["stg_supplier_invoices"]}
                self.assertEqual(typed, set(finance.invoices) - set(sent))
                self.assertEqual({posting.document for posting in finance.postings}, set(finance.invoices))


class Memberships(unittest.TestCase):
    def test_what_comes_after_20_00_in_berlin_is_booked_on_the_next_day(self):
        self.assertEqual(booking_day(datetime(2026, 6, 10, 17, 59)), date(2026, 6, 10))
        self.assertEqual(booking_day(datetime(2026, 6, 10, 18, 0)), date(2026, 6, 11))

    def test_adds_the_francs_of_a_day_before_it_changes_them(self):
        billing, noon, day = Billing(1), datetime(2026, 6, 10, 10), date(2026, 6, 10)
        for key, currency in (("a", "CHF"), ("b", "CHF"), ("c", "EUR")):
            billing.invoices[key] = Invoice(key, "mem", 490, currency, day, day, noon)
        billing.refunds["d"] = Refund("d", "c", 90, "downgrade", noon)
        found = Finance(1, Rates(1)).memberships(billing)
        self.assertEqual(found["MEMBER", day], round(Decimal("9.80") / Rates(1).per_euro(day, "CHF"), 2) + Decimal("4.90"))
        self.assertEqual(found["MREFUND", day], Decimal("-0.90"))

    def test_after_a_correction_the_ledger_has_what_the_new_rate_makes(self):
        friday, billing, rates = date(2026, 7, 3), Billing(1), Rates(1)
        billing.invoices["a"] = Invoice("a", "mem", 9_900, "CHF", friday, friday, datetime(2026, 7, 3, 10))
        finance, warehouse = Finance(1, rates), Warehouse(1)
        warehouse.work([friday], State({}, {}, {}, {}))
        for day in (friday, CORRECTED_ON):
            rates.today = day
            finance.work([day], [], billing, warehouse)
        booked = [p for p in finance.postings if p.account == "1200"]
        self.assertEqual([p.document for p in booked], ["MEMBER-2026-07-03", "MEMBER-2026-07-03-B"])
        self.assertEqual({p.booked_on for p in booked}, {friday})
        self.assertNotEqual(booked[1].amount, 0)
        self.assertEqual(sum(p.amount for p in booked), round(99 / rates.per_euro(friday, "CHF"), 2))


class ABoxNotedTwice(unittest.TestCase):
    def test_has_one_invoice(self):
        warehouse, finance = Warehouse(1), Finance(1, Rates(1))
        warehouse.work([TWICE_ON], State({}, {}, {}, {}))
        finance.work([TWICE_ON], [], Billing(1), warehouse)
        self.assertEqual(len(warehouse.receipts), len(warehouse.purchases) + 1)
        documents = Counter(posting.document for posting in finance.postings)
        self.assertEqual({documents[number] for number in finance.invoices}, {2})


class Mistakes(unittest.TestCase):
    def test_some_days_are_typed_twice_or_with_two_digits_swapped(self):
        finance, amount = Finance(1, Rates(1)), Decimal("1234.56")
        days = [date(2025, 1, 1) + timedelta(days=n) for n in range(546)]
        typed = {day: finance.typed(day, amount) for day in days}
        kinds = Counter(finance.mistakes.values())
        self.assertEqual(set(kinds), {"booked twice", "digits swapped"})
        self.assertLess(kinds.total(), 30)
        for day, amounts in typed.items():
            difference = sum(amounts) - amount
            match finance.mistakes.get(day):
                case None:
                    self.assertEqual(difference, 0)
                case "booked twice":
                    self.assertEqual(difference, amount)
                case _:
                    self.assertNotEqual(difference, 0)
                    self.assertEqual(difference * 100 % 9, 0)
