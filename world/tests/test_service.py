import unittest
from datetime import date, datetime, timezone

from world.company import Customer, State
from world.identity import STORE, SUPPORT
from world.service import percentile, right, working_seconds
from world.support import Message, Ticket

FRIDAY, MONDAY = date(2026, 6, 12), date(2026, 6, 15)
AT = datetime(2026, 6, 1, tzinfo=timezone.utc)
FIELDS = Customer.__dataclass_fields__


def customer(number: int, country: str) -> Customer:
    known = {"id": number, "country": country, "updated_at": AT, "created_at": AT, "deleted_at": None}
    return Customer(**{name: known.get(name) for name in FIELDS})


def ticket(*sent: datetime) -> Ticket:
    """A customer and support write in turn."""
    messages = tuple(Message(n, 1, ("customer", "agent")[n % 2], "", at) for n, at in enumerate(sent))
    return Ticket(1, "a@example.com", "Anna", "", "open", sent[0], sent[-1], messages, 1)


def found(*sent: datetime, today: date = MONDAY, homes: tuple[str, ...] = ("DE",)) -> dict[str, list[tuple]]:
    customers = {n: customer(n, country) for n, country in enumerate(homes, 1)}
    persons = {STORE + n: 1 for n in customers} | {SUPPORT + 1: 1}
    return right(today, State(customers, {}, {}, {}), {1: ticket(*sent)}, persons)


def waited(*sent: datetime, **more) -> list[tuple]:
    """Of each question its minutes and its result."""
    return [row[-2:] for row in found(*sent, **more)["fct_answers"]]


class Answers(unittest.TestCase):
    """All times are in UTC, two hours behind Berlin."""

    def test_nights_and_weekends_do_not_count(self):
        # From Friday 16:30 to Monday 9:15.
        self.assertEqual(waited(datetime(2026, 6, 12, 14, 30), datetime(2026, 6, 15, 7, 15)), [(45, "in time")])

    def test_eight_hours_are_in_time_and_a_minute_more_is_late(self):
        self.assertEqual(waited(datetime(2026, 6, 11, 12), datetime(2026, 6, 12, 12)), [(480, "in time")])
        self.assertEqual(waited(datetime(2026, 6, 11, 12), datetime(2026, 6, 12, 12, 1)), [(481, "late")])

    def test_each_question_waits_for_the_next_answer(self):
        times = [datetime(2026, 6, 12, hour) for hour in (8, 9, 10, 12)]
        self.assertEqual(waited(*times), [(60, "in time"), (120, "in time")])

    def test_without_an_answer_it_waits_until_the_end_of_the_day(self):
        self.assertEqual(waited(datetime(2026, 6, 12, 14), today=FRIDAY), [(60, "waiting")])
        self.assertEqual(waited(datetime(2026, 6, 11, 14), today=MONDAY), [(60 + 480 + 480, "late")])

    def test_holidays_are_those_of_the_customer(self):
        # 6 January 2026 is a Tuesday, and a holiday in Austria only.
        start, end = datetime(2026, 1, 6), datetime(2026, 1, 7)
        found = {home: working_seconds(start, end, home) for home in ("DE", "AT", "CH", "NL", None)}
        self.assertEqual(found, {"DE": 28800, "AT": 0, "CH": 28800, "NL": 28800, None: 28800})

    def test_the_oldest_account_says_where_a_person_lives(self):
        sent = datetime(2026, 6, 12, 8), datetime(2026, 6, 12, 9)
        self.assertEqual(found(*sent, homes=("CH", "DE"))["fct_answers"][0][2], "CH")
        self.assertEqual(found(*sent, homes=())["rep_service_level"][0][1], "unknown")


class ServiceLevel(unittest.TestCase):
    def test_who_still_waits_is_not_in_the_percentage(self):
        times = datetime(2026, 6, 12, 8), datetime(2026, 6, 12, 9), datetime(2026, 6, 12, 10)
        row = found(*times, today=FRIDAY)["rep_service_level"][0]
        self.assertEqual([str(value) for value in row[2:]], ["2", "1", "0", "1", "100.0", "60.0", "60.0"])

    def test_nobody_has_an_answer_yet(self):
        row = found(datetime(2026, 6, 12, 14), today=FRIDAY)["rep_service_level"][0]
        self.assertEqual(row[2:], (1, 0, 0, 1, None, None, None))

    def test_a_percentile_can_lie_between_two_values(self):
        self.assertEqual(str(percentile([0, 10, 20, 35], 0.5)), "15.0")
