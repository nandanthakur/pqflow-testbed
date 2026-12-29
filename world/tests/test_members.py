import unittest
from datetime import date, datetime
from decimal import Decimal

from world.billing import Billing, Membership, PlanChange
from world.members import per_month, right
from world.office import Rates

APRIL, MAY, JUNE = (date(2026, month, 1) for month in (4, 5, 6))
END = date(2026, 6, 10)


def member(key: str, plan: str, start: datetime, end: datetime | None = None, currency: str = "EUR") -> Membership:
    status = "cancelled" if end else "active"
    return Membership(key, "a@example.com", "Anna", "10115", plan, status, currency, start, end)


def billing(*members: Membership, changes: tuple[PlanChange, ...] = ()) -> Billing:
    return Billing(1, {m.id: m for m in members}, {change.id: change for change in changes})


def months(found: Billing) -> dict[date, tuple]:
    """Of one member: opening, rates, new, expansion, contraction, churn, closing."""
    return {row[0]: row[3:] for row in right(END, found, Rates(1))["fct_membership_months"]}


def euros(*amounts: str) -> tuple[Decimal, ...]:
    return tuple(map(Decimal, amounts))


class TheBridge(unittest.TestCase):
    def test_a_yearly_plan_counts_by_the_month(self):
        self.assertEqual([per_month(plan) for plan in ("basic_monthly", "basic_yearly")], [Decimal("4.90"), Decimal("4.08")])

    def test_who_comes_stays_and_leaves(self):
        found = months(billing(member("1", "basic_monthly", datetime(2026, 4, 3), datetime(2026, 6, 2))))
        self.assertEqual(found[APRIL], euros("0", "0", "4.90", "0", "0", "0", "4.90"))
        self.assertEqual(found[MAY], euros("4.90", "0", "0", "0", "0", "0", "4.90"))
        self.assertEqual(found[JUNE], euros("4.90", "0", "0", "0", "0", "-4.90", "0"))

    def test_a_change_counts_when_it_was_made(self):
        change = PlanChange("c", "1", "basic_monthly", "plus_monthly", datetime(2026, 4, 28), datetime(2026, 5, 4))
        found = months(billing(member("1", "plus_monthly", datetime(2026, 4, 3)), changes=(change,)))
        self.assertEqual(found[APRIL], euros("0", "0", "4.90", "0", "0", "0", "4.90"))
        self.assertEqual(found[MAY], euros("4.90", "0", "0", "5.00", "0", "0", "9.90"))

    def test_the_month_ends_at_midnight_in_berlin(self):
        # 22:30 in UTC is half past midnight.
        found = months(billing(member("1", "basic_monthly", datetime(2026, 4, 30, 22, 30))))
        self.assertEqual(min(month for month, row in found.items() if row[-1]), MAY)

    def test_another_rate_is_neither_more_nor_less_of_a_plan(self):
        opening, rates, *others, closing = months(billing(member("1", "plus_monthly", datetime(2026, 4, 3), currency="CHF")))[MAY]
        self.assertEqual((opening + rates, set(others)), (closing, {Decimal(0)}))
        self.assertNotEqual(rates, 0)

    def test_the_report_counts_the_members(self):
        found = billing(
            member("1", "basic_monthly", datetime(2026, 4, 3)),
            member("2", "plus_monthly", datetime(2026, 4, 3), datetime(2026, 5, 9)),
            member("3", "plus_monthly", datetime(2026, 5, 3)),
            member("gone at once", "plus_monthly", datetime(2026, 5, 3), datetime(2026, 5, 4)),
        )
        report = {row[0]: row[1:] for row in right(END, found, Rates(1))["rep_membership_bridge"]}
        self.assertEqual(report[MAY], (2, 1, 1, 2, *euros("14.80", "0", "9.90", "0", "0", "-9.90", "14.80")))
