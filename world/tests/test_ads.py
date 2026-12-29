import unittest
from datetime import date
from decimal import Decimal

from world.ads import AdCost, ad_costs, campaign_key, staged
from world.clicks import CAMPAIGNS

JUNE, JULY = date(2026, 6, 30), date(2026, 7, 1)


class AdCosts(unittest.TestCase):
    def test_only_the_last_three_days_still_change(self):
        before, after = ({(r.day, r.channel): r.micros for r in ad_costs(1, today)} for today in (JUNE, JULY))
        changed = {day for (day, channel), micros in before.items() if after[day, channel] != micros}
        self.assertEqual(changed, {date(2026, 6, 28)})
        self.assertEqual(after.keys() - before.keys(), {(JULY, channel) for channel in ("Search", "Social", "Partner")})

    def test_the_platform_and_the_links_mean_the_same_campaigns(self):
        linked = {(source, campaign_key(name)) for source, name in CAMPAIGNS}
        self.assertEqual({(source, campaign) for _, source, campaign, _ in staged(ad_costs(1, JUNE))} - linked, set())

    def test_millionths_become_euros(self):
        row = AdCost(JUNE, "Social", "Summer Sale", 12_345_678)
        self.assertEqual(staged([row]), [(JUNE, "social", "summersale", Decimal("12.345678"))])
