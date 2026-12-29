"""Everything that arrives as a file, in S3 or from the bank, day after day, and what the staging models should make of it."""

from collections.abc import Callable, Iterable
from dataclasses import astuple, dataclass, field
from datetime import date
from pathlib import Path

from world import ads, carrier, clicks, office, tills
from world.company import Order, State
from world.office import Rates
from world.tills import Content


OF_TILLS = ("stg_till_lines", "stg_till_sales", "rejected_till_sales")


@dataclass
class Files:
    """`right` has the rows of each staging model so far. Only the files of the tills can come again, and the rates change."""

    folder: Path
    put: Callable[[str, bytes], None]  # a file into the bucket
    seed: int
    bank: Rates
    orders: Iterable[Order] = ()  # all until the last day, for the visits that lead to them
    right: dict[str, list[tuple]] = field(default_factory=dict)
    rates: bytes = b""
    of_tills: dict[tuple[str, date], Content] = field(default_factory=dict)
    days: list[date] = field(default_factory=list)
    clicks: int = 0  # files in the bucket, one for each day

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
            "stg_shipments": from_carrier.shipments,
            "stg_shipment_events": from_carrier.events,
            "stg_freight_charges": from_carrier.charges,
            "stg_clicks": clicks.deliver(self.put, self.seed, days, self.orders),
        }
        self.clicks += len(days)
        self.days += days
        from_tills = tills.deliver(self.folder / "tills", self.seed, days)
        self.of_tills |= from_tills
        self.right["stg_till_sales"] = [astuple(row) for file in self.of_tills.values() for row in file.sales]
        self.right["rejected_till_sales"] = [astuple(row) for file in self.of_tills.values() for row in file.rejected]
        rates = self.bank.published(self.days)
        self.right["stg_exchange_rates"] = [astuple(rate) for rate in rates]
        self.rates = office.rates_as_csv(rates)
        for model, rows in new.items():
            self.right.setdefault(model, []).extend(astuple(row) for row in rows)
        # The whole file is new each day, as the platform still corrects the last ones.
        costs = ads.ad_costs(self.seed, days[-1])
        ads.write_ad_costs(self.folder / "ad_costs.csv", costs)
        self.right["stg_ad_costs"] = ads.staged(costs)
        new["stg_ad_costs"] = costs
        new |= dict.fromkeys(OF_TILLS, from_tills)
        return {model for model, rows in new.items() if rows}
