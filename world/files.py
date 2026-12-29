"""Everything that arrives as a file, in S3 or from the bank, day after day, and what the staging models should make of it."""

from collections.abc import Callable
from dataclasses import astuple, dataclass, field
from datetime import date
from pathlib import Path

from world import carrier, clicks, office, tills
from world.company import State


@dataclass
class Files:
    """`right` has the rows of each staging model so far. Files that have arrived never change."""

    folder: Path
    put: Callable[[str, bytes], None]  # a file into the bucket
    seed: int
    right: dict[str, list[tuple]] = field(default_factory=dict)
    rates: bytes = b""

    def arrive(self, days: list[date], state: State) -> set[str]:
        """Write the files of these days. Returns the models for which there is something new."""
        new = {}
        if not self.right:
            self.folder.mkdir(parents=True)
            office.write_shops(self.folder / "shops.db")
            budget = office.budget(self.seed)
            office.write_budget(self.folder / "budget.xlsx", budget)
            new = {"stg_shops": office.SHOPS, "stg_budget": budget}
        from_carrier = carrier.deliver(self.folder, self.seed, days, state)
        new |= {
            "stg_till_sales": tills.deliver(self.folder / "tills", self.seed, days),
            "stg_shipments": from_carrier.shipments,
            "stg_shipment_events": from_carrier.events,
            "stg_freight_charges": from_carrier.charges,
            "stg_clicks": clicks.deliver(self.put, self.seed, days),
            "stg_exchange_rates": office.rates(self.seed, days),
        }
        for model, rows in new.items():
            self.right.setdefault(model, []).extend(astuple(row) for row in rows)
        self.rates = office.rates_as_csv([office.Rate(*row) for row in self.right["stg_exchange_rates"]])
        return {model for model, rows in new.items() if rows}
