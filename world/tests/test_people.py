import random
import unittest

from world.company import CUSTOMERS, days
from world.people import NO_EMAIL, NO_PHONE, Person, person, person_of, typed_name, typed_phone

ZOE = Person(1, "Zoë", "Größ", "1712345678", "01067", "p1@mail.example")


class People(unittest.TestCase):
    def test_the_same_seed_gives_the_same_person(self):
        self.assertEqual(person(1, 77), person(1, 77))
        self.assertNotEqual(person(1, 77), person(2, 77))

    def test_some_have_two_accounts_and_some_live_together(self):
        own = [person_of(1, n) for n in range(1, CUSTOMERS + 1)]
        self.assertGreater(CUSTOMERS - len(set(own)), 100)
        everyone = [person(1, n) for n in set(own)]
        homes = {(p.last, p.phone, p.postcode) for p in everyone}
        self.assertGreater(len(everyone) - len(homes), 100)
        namesakes = len(everyone) - len({(p.first, p.last, p.phone, p.postcode) for p in everyone})
        self.assertGreater(namesakes, 5)

    def test_names_and_numbers_are_typed_in_many_ways(self):
        names = {typed_name(random.Random(n), ZOE) for n in range(100)}
        self.assertLessEqual({"Zoë Größ", "Größ, Zoë", "Zoe Groess", "Zoe  Gross", "ZOË GRÖSS"}, names)
        phones = {typed_phone(random.Random(n), ZOE, "AT") for n in range(100)}
        self.assertEqual(phones, {"+43 171 2345678", "00431712345678", "0171/2345678", "+43 (0)171 234-5678"})

    def test_the_office_types_something_when_it_does_not_know(self):
        contacts = days(seed=1, last=0)[0].contacts.values()
        self.assertGreater(sum(c.email.strip().lower() == NO_EMAIL for c in contacts), 10)
        self.assertGreater(sum(c.phone == NO_PHONE for c in contacts), 10)
