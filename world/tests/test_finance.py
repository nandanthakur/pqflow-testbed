import unittest
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.company import Line, Order, State
from world.finance import DAYS_TO_PAY, Finance
from world.warehouse import Warehouse

JUNE = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
FIRST_OF_JULY = date(2026, 7, 1)


def state(status: str, changed: datetime) -> State:
    noon = datetime(2026, 6, 10, 12, tzinfo=timezone.utc)
    return State({}, {1: Order(1, None, status, noon, changed)}, {(1, 1): Line(1, 1, "HO-0001", 2, Decimal("9.99"), 5)}, {})


class TheLedger(unittest.TestCase):
    def setUp(self):
        june = state("paid", datetime(2026, 6, 10, 12, tzinfo=timezone.utc))
        july = state("cancelled", datetime(2026, 7, 1, 9, tzinfo=timezone.utc))
        warehouse, self.finance = Warehouse(1), Finance(1)
        warehouse.work(JUNE, june)
        self.finance.work(JUNE, None, june, warehouse)
        self.booked_in_june = len(self.finance.postings)
        warehouse.work([FIRST_OF_JULY], june)
        self.finance.work([FIRST_OF_JULY], june, july, warehouse)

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
