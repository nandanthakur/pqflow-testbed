import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

from world.carrier import Event, Shipment, as_file, deliver, priced
from world.company import Order, State


def orders(*statuses: str) -> State:
    noon = datetime(2026, 6, 10, 12, tzinfo=timezone.utc)
    return State({}, {n: Order(n, None, status, noon, noon) for n, status in enumerate(statuses, start=1)}, {}, {})


class Carrier(unittest.TestCase):
    def test_a_file_has_fixed_widths_and_the_number_of_its_records(self):
        parcel = Shipment("N000000042", 42, 1500)
        event = Event("N000000042", datetime(2026, 7, 1, 15, 5), "PUP")
        self.assertEqual(
            as_file(date(2026, 7, 1), [parcel], [event]).splitlines(),
            ["H20260701", "SN000000042000000004200001500", "EN000000042202607011705PUP", "T00000002"],
        )

    def test_a_heavy_parcel_costs_more(self):
        self.assertEqual([c.euros for c in priced("b", Shipment("N", 1, 10_000))], [Decimal("4.90")])
        self.assertEqual([c.euros for c in priced("b", Shipment("N", 1, 12_345))], [Decimal("5.13"), Decimal("4.50")])

    def test_ships_what_is_paid_and_sends_the_bill_on_the_first_of_the_next_month(self):
        june = [date(2026, 6, 1) + timedelta(days=n) for n in range(30)]
        with tempfile.TemporaryDirectory() as name:
            folder, state = Path(name), orders("paid", "open", "cancelled")
            found = deliver(folder, 1, june, state)
            self.assertEqual([shipment.order_id for shipment in found.shipments], [1])
            self.assertEqual([event.code for event in found.events][0], "PUP")
            self.assertEqual(found.charges, [])
            found = deliver(folder, 1, [date(2026, 7, 1)], state)
            self.assertEqual({charge.bill for charge in found.charges}, {"NR-2026-06"})
            root = ElementTree.parse(folder / "bills" / "NR-2026-06.xml").getroot()
            self.assertEqual([shipment.get("tracking") for shipment in root], ["N000000001"])
