import unittest
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from world.company import Order, State
from world.payments import Payment, Payments
from world.visits import right, shares

NOON = datetime(2026, 6, 10, 12)
COSTS = [(date(2026, 6, 1), "search", "tents", Decimal("4.005")), (date(2026, 6, 2), "search", "tents", Decimal("4.001"))]


def click(name: str, minutes: float, customer: int | None = None, campaign: str | None = None, visitor: str = "v") -> tuple:
    at = NOON + timedelta(minutes=minutes)
    return (name, visitor, customer, at, at, "/", campaign and "search", campaign, "phone", at.date())


def found(clicks: list[tuple], paid: int = 100, back: int = 0) -> dict[str, list[tuple]]:
    at = NOON.replace(tzinfo=timezone.utc)
    money = [Payment(1, 1, "sales", Decimal(paid), at)]
    if back:
        money.append(Payment(2, 1, "returned", Decimal(-back), at))
    return right(State({}, {1: Order(1, 7, "paid", at, at)}, {}, {}), Payments(1, money), clicks, COSTS)


def sessions(*clicks: tuple) -> list[tuple]:
    """Of each visit its first click, its customer and its pages."""
    return [(row[0], row[2], row[7]) for row in found(list(clicks))["fct_sessions"]]


def credit(*clicks: tuple) -> dict[str, Decimal]:
    return {row[1]: row[-1] for row in found(list(clicks))["fct_campaign_credit"]}


class Visits(unittest.TestCase):
    def test_a_visit_ends_after_more_than_30_minutes(self):
        self.assertEqual(sessions(click("a", 0), click("b", 30), click("c", 60.1)), [("a", None, 2), ("c", None, 1)])

    def test_a_campaign_begins_a_new_one(self):
        self.assertEqual(sessions(click("a", 0), click("b", 1, campaign="tents")), [("a", None, 1), ("b", None, 1)])

    def test_who_signs_in_later_was_there_before(self):
        clicks = [click("a", 0), click("b", 100, 7), click("c", 200), click("d", 300, 8), click("e", 400)]
        customers = [customer for _, customer, _ in sessions(*clicks)]
        self.assertEqual(customers, [7, 7, 8, 8, None])


class Credit(unittest.TestCase):
    def test_the_first_and_the_last_have_40_percent_each(self):
        self.assertEqual([share / sum(shares(5)) * 100 for share in shares(5)], [40, *[Decimal(20) / 3] * 3, 40])
        clicks = [click(str(n), n * 60 - 300, 7, "tents") for n in range(4)]
        self.assertEqual(credit(*clicks), {"0": Decimal(40), "1": Decimal(10), "2": Decimal(10), "3": Decimal(40)})

    def test_two_have_half_each_to_the_cent(self):
        clicks = [click("a", -90, 7, "tents"), click("b", -10, 7, "tents")]
        rows = found(clicks, paid=1)["fct_campaign_credit"]
        self.assertEqual([row[-1] for row in rows], [Decimal("0.50"), Decimal("0.50")])

    def test_only_visits_of_the_customer_in_the_30_days_before(self):
        month = 30 * 24 * 60
        clicks = [
            click("too early", -month, 7, "tents"),
            click("just right", 1 - month, 7, "tents"),
            click("after it", 1, 7, "tents"),
            click("no campaign", -100, 7, visitor="w"),
            click("somebody else", -100, 8, "tents", visitor="x"),
        ]
        self.assertEqual(credit(*clicks), {"just right": Decimal(100)})

    def test_what_is_paid_back_was_worth_nothing(self):
        self.assertEqual(found([click("a", -9, 7, "tents")], back=100)["fct_campaign_credit"], [])


class TheReturn(unittest.TestCase):
    JUNE = date(2026, 6, 1)

    def test_is_revenue_for_each_euro(self):
        rows = found([click("a", -9, 7, "tents"), click("b", 100)])["rep_marketing_return"]
        # The costs are added before they are rounded: 8.006.
        campaign = (self.JUNE, "search", "tents", 1, 1, Decimal(100), Decimal("8.01"), Decimal("12.48"))
        self.assertEqual(sorted(rows), [(self.JUNE, "none", "none", 1, 0, Decimal(0), Decimal(0), None), campaign])

    def test_an_order_without_a_campaign_is_with_none(self):
        rows = {row[1]: row[4:6] for row in found([])["rep_marketing_return"]}
        self.assertEqual(rows, {"none": (1, Decimal(100)), "search": (0, Decimal(0))})
