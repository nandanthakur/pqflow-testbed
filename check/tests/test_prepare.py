import tempfile
import unittest
from pathlib import Path

from project import prepare


class Prepare(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.incoming, self.prepared = folder / "incoming", folder / "prepared"
        self.incoming.mkdir()
        self.prepared.mkdir()

    def test_a_till_line_gets_its_shop_and_day_and_is_utf_8(self):
        (self.incoming / "KOE").mkdir()
        (self.incoming / "KOE" / "2026-07-01.csv").write_bytes("Filiale;Köln\n7;1\n".encode("latin-1"))
        prepare.tills(self.incoming, self.prepared)
        text = (self.prepared / "KOE-2026-07-01.csv").read_text(encoding="utf-8")
        self.assertEqual(text, "KOE;2026-07-01;Filiale;Köln\nKOE;2026-07-01;7;1\n")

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
