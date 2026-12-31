import tempfile
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

from world.electronic import CAC, CBC, deliver, lines, right
from world.finance import Invoice

DUE = date(2026, 8, 12)
INVOICES = [
    (Invoice("INV-1", "PO-1", 7, Decimal("10.01"), "EUR", DUE, "open", datetime(2026, 7, 13, 10)), "Zeltwerk Müller"),
    (Invoice("INV-2", "PO-2", 1, Decimal("5.00"), "EUR", DUE, "open", datetime(2026, 7, 13, 10)), "Nähhaus Süd"),
]


class ElectronicInvoices(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "invoices"

    def test_the_lines_add_up_to_the_invoice(self):
        for invoice, _ in INVOICES:
            found = lines(invoice)
            self.assertEqual(sum(pieces for pieces, _ in found), invoice.quantity)
            self.assertEqual(sum(amount for _, amount in found), invoice.total)
        self.assertGreater(len(lines(INVOICES[0][0])), 1)

    def test_what_is_to_pay_has_the_tax_and_what_was_agreed_has_not(self):
        deliver(self.folder, INVOICES)
        total = ElementTree.parse(self.folder / "INV-1.xml").getroot().find(f"{{{CAC}}}LegalMonetaryTotal")
        found = [total.findtext(f"{{{CBC}}}{name}") for name in ("TaxExclusiveAmount", "PayableAmount")]
        self.assertEqual(found, ["10.01", "11.91"])

    def test_each_supplier_has_prefixes_of_its_own(self):
        deliver(self.folder, INVOICES)
        first, second = ((self.folder / f"INV-{n}.xml").read_text(encoding="utf-8") for n in (1, 2))
        self.assertIn("<cbc:ID>INV-1<", first)
        self.assertNotIn("cbc:", second)
        self.assertIn("Zeltwerk Müller", first)

    def test_a_file_comes_once(self):
        self.assertEqual(deliver(self.folder, INVOICES[:1]), 1)
        self.assertEqual(deliver(self.folder, INVOICES), 1)

    def test_knows_what_the_staging_model_should_have(self):
        rows = right(INVOICES[:1])["stg_electronic_invoices"]
        self.assertEqual(rows, [("INV-1", "PO-1", 7, Decimal("10.01"), "EUR", date(2026, 7, 13), DUE)])
