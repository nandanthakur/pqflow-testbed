"""Support: a web API that lists tickets by the page, gives out the messages of one ticket at a time, and says when it
has had enough."""

import random
from dataclasses import astuple, dataclass
from datetime import date, datetime, timedelta, timezone

from world import people
from world.company import BERLIN, CUSTOMERS, FIRST_DAY, OPENED, moment
from world.web import Answer, Api

TICKETS = 2  # a day
PAGE = 100
RENAMED_ON = date(2026, 7, 12)  # with a new version of support
OLD_NAME, NEW_NAME = "status", "state"  # of a field of the tickets
# After so many requests the next one is refused with 429.
LISTS_IN_A_ROW, MESSAGES_IN_A_ROW = 5, 500
SUBJECTS = ["Wo ist mein Paket?", "Zelt undicht", "Falsche Größe", "Rechnung fehlt", 'Frage zu "Fjäll"']
QUESTIONS = ["Guten Tag,\nwo bleibt meine Bestellung?", "Hallo? 🙁", 'Es heißt "wasserdicht", ist es aber nicht.']
REPLIES = ["Wir schauen nach.", "Das tut uns leid.\n\nEine neue Lieferung ist unterwegs.", "Danke für Ihre Geduld 🙂"]


@dataclass(frozen=True)
class Message:
    id: int
    ticket_id: int
    author: str  # customer or agent
    text: str
    sent_at: datetime


@dataclass(frozen=True)
class Ticket:
    id: int
    email: str
    name: str
    subject: str
    status: str  # open: the customer waits; pending: support does; solved
    created_at: datetime
    updated_at: datetime
    messages: tuple[Message, ...]
    customer: int  # who wrote it, which support doesn't know


def tickets(seed: int, day: int) -> dict[int, Ticket]:
    """All tickets as they are at the end of a day of play."""
    end = (FIRST_DAY + timedelta(days=day)).astimezone(timezone.utc)
    found = {}
    for number in range(((FIRST_DAY.date() - OPENED.date()).days + day) * TICKETS):
        ticket = conversation(seed, number + 1, OPENED.date() + timedelta(days=number // TICKETS), end)
        found[ticket.id] = ticket
    return found


def conversation(seed: int, number: int, day: date, end: datetime) -> Ticket:
    """What was written until then. Answers take from some minutes to two days."""
    rng = random.Random(f"{seed} ticket {number}")
    start = datetime(day.year, day.month, day.day, tzinfo=BERLIN)
    sent_at = moment(rng, start, start + timedelta(days=1))
    messages, authors = [], ["customer", "agent"] * rng.randint(1, 3)
    for place, author in enumerate(authors):
        if sent_at < end:
            text = rng.choice(QUESTIONS if author == "customer" else REPLIES)
            messages.append(Message(number * 10 + place, number, author, text, naive(sent_at)))
        sent_at += timedelta(minutes=rng.randrange(5, 2_880), seconds=rng.randrange(60))
    status = "solved" if len(messages) == len(authors) else {"customer": "open", "agent": "pending"}[messages[-1].author]
    customer = rng.randint(1, CUSTOMERS)
    who = people.person(seed, people.person_of(seed, customer))
    by_hand = random.Random(f"{seed} requester {number}")
    return Ticket(
        number,
        who.other_email if by_hand.random() < 0.15 else f"person{customer}@example.com",
        people.typed_name(by_hand, who),
        rng.choice(SUBJECTS),
        status,
        messages[0].sent_at,
        messages[-1].sent_at,
        tuple(messages),
        customer,
    )


def naive(utc: datetime) -> datetime:
    return utc.replace(tzinfo=None)


def right(now: dict[int, Ticket]) -> dict[str, list[tuple]]:
    """The rows of the staging models."""
    return {
        "stg_tickets": [astuple(ticket)[:-2] for ticket in now.values()],
        "stg_ticket_messages": [astuple(message) for ticket in now.values() for message in ticket.messages],
    }


class SupportApi(Api):
    """`tickets` is what it holds, and `status_name` how it calls the status."""

    def __init__(self, port: int = 0) -> None:
        super().__init__(port)
        self.tickets: dict[int, Ticket] = {}
        self.status_name = OLD_NAME
        self.lists = self.of_one_ticket = 0

    def answer(self, path: str, query: dict[str, str]) -> Answer:
        match path.strip("/").split("/"):
            case ["tickets"]:
                self.lists += 1
                if self.lists > LISTS_IN_A_ROW:
                    self.lists = 0
                    return 429, {"error": "too many requests"}
                return 200, self.page(query)
            case ["tickets", number, "messages"] if number.isdecimal() and int(number) in self.tickets:
                self.of_one_ticket += 1
                if self.of_one_ticket > MESSAGES_IN_A_ROW:
                    self.of_one_ticket = 0
                    return 429, {"error": "too many requests"}
                return 200, {"messages": [message_json(m) for m in self.tickets[int(number)].messages]}
        return 404, {"error": "not found"}

    def page(self, query: dict[str, str]) -> dict:
        since = naive(datetime.fromisoformat(query["updated_since"])) if "updated_since" in query else datetime.min
        found = [ticket for ticket in self.tickets.values() if ticket.updated_at >= since]
        start = (int(query.get("page", 1)) - 1) * PAGE
        rows = [ticket_json(ticket, self.status_name) for ticket in found[start : start + PAGE]]
        return {"tickets": rows, "has_more": len(found) > start + PAGE}


def ticket_json(ticket: Ticket, status_name: str) -> dict:
    return {
        "id": ticket.id,
        "requester": {"email": ticket.email, "name": ticket.name},
        "subject": ticket.subject,
        status_name: ticket.status,
        "created_at": as_text(ticket.created_at),
        "updated_at": as_text(ticket.updated_at),
    }


def message_json(message: Message) -> dict:
    return {
        "id": message.id,
        "author": message.author,
        "text": message.text,
        "sent_at": as_text(message.sent_at),
    }


def as_text(utc: datetime) -> str:
    return f"{utc.isoformat()}Z"
