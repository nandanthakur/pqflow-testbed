import unittest
from datetime import datetime, timezone

from world.billing import Billing
from world.company import Contact, State
from world.identity import (
    CRM, STORE, SUPPORT, Record, Score, digits, letters_apart, persons, plain, records, right, score
)
from world.people import NO_EMAIL, NO_PHONE

MAY = datetime(2026, 5, 1, 10, tzinfo=timezone.utc)


class OneForm(unittest.TestCase):
    def test_a_name_is_the_same_however_it_was_typed(self):
        for typed in ("Zoë Größ", "GRÖSS, ZOË", "Zoe  Gross", "Zoe Groess"):
            self.assertEqual(plain(typed), "zo gross")

    def test_a_number_is_the_same_with_and_without_its_country(self):
        for typed in ("+43 171 2345678", "00431712345678", "0171/2345678", "+43 (0)171 234-5678"):
            self.assertEqual(digits(typed), "712345678")
        self.assertIsNone(digits(None))

    def test_what_more_than_ten_records_have_says_nothing(self):
        for count, email, phone in ((10, NO_EMAIL, "000000000"), (11, None, None)):
            contacts = {n: Contact(n, NO_EMAIL, "club", MAY, "Anna Koch", NO_PHONE) for n in range(count)}
            found = records(State({}, {}, {}, contacts), Billing(1), {})
            self.assertEqual({(record.email, record.phone) for record in found}, {(email, phone)})

    def test_counts_letters(self):
        self.assertEqual(letters_apart("anna", "anna"), 0)
        self.assertEqual(letters_apart("anna", "anne"), 1)
        self.assertEqual(letters_apart("koch", "kohc"), 2)
        self.assertEqual(letters_apart("jan", "jana"), 1)


class Persons(unittest.TestCase):
    def test_matches_are_passed_on(self):
        store = Record(STORE + 1, "Anna Koch", "a@example.com", "712345678")
        contact = Record(CRM + 1, "Anna Kohc", "b@example.com", "712345678")
        ticket = Record(SUPPORT + 1, "A.", "b@example.com")
        self.assertEqual(set(persons([ticket, contact, store]).values()), {store.id})

    def test_people_who_share_a_phone_stay_apart(self):
        anna = Record(STORE + 1, "Anna Koch", "a@example.com", "712345678", "01067")
        emil = Record(STORE + 2, "Emil Koch", "e@example.com", "712345678", "01067")
        self.assertEqual(persons([anna, emil]), {anna.id: anna.id, emil.id: emil.id})

    def test_the_same_name_needs_the_same_postcode(self):
        one, two, other = (
            Record(STORE + n, "Anna Koch", None, None, code) for n, code in enumerate(("01067", "01067", "20095"))
        )
        self.assertEqual(persons([one, two, other]), {one.id: one.id, two.id: one.id, other.id: other.id})

    def test_the_best_value_comes_from_the_first_that_has_one(self):
        store = Record(STORE + 1, "Anna Koch", "a@example.com")
        contact = Record(CRM + 1, "KOCH, Anna", "a@example.com", "712345678")
        self.assertEqual(
            right([contact, store])["dim_person"],
            [(store.id, "Anna Koch", "a@example.com", "712345678", None, 1, 0, 1, 0)],
        )


class Scores(unittest.TestCase):
    def test_counts_pairs(self):
        # 1, 2 and 3 are one person, of whom 3 wasn't found, but taken for 4.
        self.assertEqual(score({1: 1, 2: 1, 3: 1, 4: 4}, {1: 1, 2: 1, 3: 3, 4: 3}), Score(true=3, missed=2, wrong=1))
