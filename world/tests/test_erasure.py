import unittest

from world import company, erasure, support
from world.billing import Billing
from world.erasure import PEOPLE, has_word
from world.identity import persons, records

DAY = 9


class Erasure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state, cls.billing = company.days(1, DAY)[-1], Billing(1)
        for day in range(DAY + 1):
            cls.billing.work(company.dates(day), cls.state)
        cls.tickets = support.tickets(1, DAY)
        cls.erased = erasure.choose(1, cls.state, cls.billing, cls.tickets)
        cls.now = erasure.from_store_and_crm(cls.state, cls.erased)
        erasure.from_billing(cls.billing, cls.erased)
        cls.now_tickets = erasure.from_support(cls.tickets, cls.erased)

    def test_all_four_systems_know_them(self):
        for rows in (self.erased.customers, self.erased.memberships, self.erased.contacts, self.erased.tickets):
            self.assertGreaterEqual(len(rows), PEOPLE)

    def test_no_address_and_no_phone_is_left(self):
        found = records(self.now, self.billing, self.now_tickets)
        self.assertFalse(erasure.words(found) & self.erased.words)
        self.assertTrue(erasure.words(records(self.state, self.billing, self.tickets)) & self.erased.words)

    def test_the_rows_are_nobody_together(self):
        """Two that look alike would be the same person again."""
        of = persons(records(self.now, self.billing, self.now_tickets))
        blank = [1_000_000_000 + n for n in self.erased.customers] + [4_000_000_000 + n for n in self.erased.tickets]
        self.assertEqual([of[record] for record in blank], blank)

    def test_what_support_answered_stays(self):
        for n in self.erased.tickets:
            texts = {(m.author, m.text == erasure.NO_TEXT) for m in self.now_tickets[n].messages}
            self.assertLessEqual(texts, {("customer", True), ("agent", False)})

    def test_doing_it_again_changes_nothing(self):
        self.assertEqual(erasure.from_store_and_crm(self.now, self.erased), self.now)

    def test_finds_a_word_however_it_is_written(self):
        words = {"anna@example.com", "511234567"}
        texts = ["ANNA@example.com ", "+49 (0)151 123-4567", "Anna", "4006381333931"]
        self.assertEqual([has_word(text, words) for text in texts], [True, True, False, False])
