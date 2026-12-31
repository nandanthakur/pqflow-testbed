import tempfile
import unittest
from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from project import prepare
from world import electronic
from world.finance import Invoice


class Prepare(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.incoming, self.prepared = folder / "incoming", folder / "prepared"
        self.incoming.mkdir()
        self.prepared.mkdir()

    def test_a_bill_gets_a_line_for_each_charge(self):
        (self.incoming / "b.xml").write_text(
            '<Bill number="NR-1"><Shipment tracking="N1"><Charge kind="freight">4.90</Charge>'
            '<Charge kind="heavy">4.50</Charge></Shipment></Bill>'
        )
        prepare.bills(self.incoming, self.prepared)
        text = (self.prepared / "b.csv").read_text()
        self.assertEqual(text.splitlines(), ["bill,tracking,kind,euros", "NR-1,N1,freight,4.90", "NR-1,N1,heavy,4.50"])

    def test_leaves_alone_what_is_there(self):
        """A file that is written again looks changed, and pqflow would build its models again."""
        (self.incoming / "NORD_1.txt").write_text("H\n")
        prepare.tracking(self.incoming, self.prepared)
        target = self.prepared / "NORD_1.csv"
        before = target.stat().st_mtime_ns
        prepare.tracking(self.incoming, self.prepared)
        self.assertEqual(target.stat().st_mtime_ns, before)

    def test_an_electronic_invoice_becomes_one_line_whatever_its_prefixes(self):
        invoice = Invoice("INV-1", "PO-1", 7, Decimal("10.01"), "EUR", date(2026, 8, 12), "open", datetime(2026, 7, 13, 10))
        for supplier in ("Zeltwerk Müller", "Nähhaus Süd"):
            with self.subTest(supplier):
                electronic.deliver(self.incoming, [(replace(invoice, number=supplier[:4]), supplier)])
                prepare.invoices(self.incoming, self.prepared)
                text = (self.prepared / f"{supplier[:4]}.csv").read_text(encoding="utf-8")
                self.assertEqual(
                    text.splitlines(),
                    [
                        "invoice,purchase_order,quantity,total,currency,issued_on,due_on",
                        f"{supplier[:4]},PO-1,7,10.01,EUR,2026-07-13,2026-08-12",
                    ],
                )

    def test_an_invoice_without_a_field_is_an_error_that_names_the_file(self):
        (self.incoming / "a.xml").write_text("<Invoice/>")
        with self.assertRaisesRegex(ValueError, "a.xml"):
            prepare.invoices(self.incoming, self.prepared)
        self.assertEqual(list(self.prepared.iterdir()), [])
