"""Who the people really are, which no system knows, and what they and others type about them.

Everything is made from the seed and a number, so that asking for a person never changes what the others are like."""

import random
import unicodedata
from dataclasses import dataclass

FIRST = [
    "Anna", "Anne", "Jan", "Jana", "Jürgen", "Zoë", "René", "Mia", "Paul", "Paula", "Lukas", "Sofie", "Käthe", "Björn",
    "Emil", "Clara", "Manuel", "Greta", "Theo", "Ida", "Felix", "Nora", "Oskar", "Helene", "Moritz", "Leonie",
]
LAST = [
    "Müller", "Schäfer", "Weiß", "Größ", "Köhler", "Bauer", "Koch", "Lindner", "Vogel", "Krämer", "Jäger", "Horn",
    "Brandt", "Pohl", "Seidel", "Voß", "Marx", "Dietz", "Fröhlich", "Kühn", "Reuter", "Noack", "Ziegler", "Hübner",
    "Auerbach", "Lorenz", "Steiner", "Gruber", "de Vries", "Jansen", "Bakker", "Egger", "Hofer", "Keller", "Frei",
]
CODES = {"DE": "49", "AT": "43", "CH": "41", "NL": "31"}
# A customer who made a second account, somebody who lives with another customer, and one who is also called the same.
SECOND_ACCOUNT, HOUSEHOLD, NAMESAKE = 0.03, 0.04, 0.10
# What somebody in the office types when the form wants something and they don't have it.
NO_EMAIL, NO_PHONE = "unknown@example.com", "+49 000 0000000"


@dataclass(frozen=True)
class Person:
    id: int
    first: str
    last: str
    phone: str  # ten digits, without the code of the country
    postcode: str
    other_email: str  # the one that the store doesn't know


def person_of(seed: int, customer: int) -> int:
    """Whose account it is: that of the person with the same number, or a second one of somebody before."""
    rng = random.Random(f"{seed} account {customer}")
    if customer > 1 and rng.random() < SECOND_ACCOUNT:
        return person_of(seed, rng.randrange(1, customer))
    return customer


def person(seed: int, number: int) -> Person:
    rng = random.Random(f"{seed} person {number}")
    first, last = rng.choice(FIRST), rng.choice(LAST)
    phone, postcode = f"1{rng.randrange(50, 80)}{rng.randrange(10**7):07}", f"{rng.randrange(1_000, 99_999):05}"
    if number > 1 and rng.random() < HOUSEHOLD:
        other = person(seed, rng.randrange(1, number))
        last, phone, postcode = other.last, other.phone, other.postcode
        if rng.random() < NAMESAKE:
            first = other.first
    return Person(number, first, last, phone, postcode, f"p{number}@mail.example")


def typed_name(rng: random.Random, who: Person) -> str:
    """As others write it down: from hearing, in capitals, or as the office sorts it."""
    first, last = who.first, who.last
    match rng.randrange(10):
        case 0:
            return f"{last}, {first}"
        case 1:
            return f"{first} {last}".upper()
        case 2:
            return as_on_an_old_keyboard(f"{first} {last}")
        case 3:
            return without_accents(f"{first}  {last}")
        case 4:
            # Two letters in the wrong order.
            place = rng.randrange(1, len(last) - 1)
            return f"{first} {last[:place]}{last[place + 1]}{last[place]}{last[place + 2 :]}"
    return f"{first} {last}"


def typed_phone(rng: random.Random, who: Person, country: str) -> str:
    code, area, rest = CODES[country], who.phone[:3], who.phone[3:]
    ways = [f"+{code} {area} {rest}", f"00{code}{area}{rest}", f"0{area}/{rest}", f"+{code} (0){area} {rest[:3]}-{rest[3:]}"]
    return rng.choice(ways)


def as_on_an_old_keyboard(text: str) -> str:
    return text.translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "é": "e", "ë": "e"}))


def without_accents(text: str) -> str:
    letters = unicodedata.normalize("NFD", text.replace("ß", "ss"))
    return "".join(letter for letter in letters if not unicodedata.combining(letter))
