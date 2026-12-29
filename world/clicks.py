"""The click stream: a compressed JSON file for each day on which events were received, whenever they happened."""

import gzip
import json
import random
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import astuple, dataclass
from datetime import date, datetime, time, timedelta, timezone

from world.company import BERLIN, CUSTOMERS, OPENED, Order, moment

VISITS = 60  # a day
MOST_DAYS_LATE = 3
LATE, TWICE = 0.04, 0.03
MOST_DAYS_BEFORE = 45  # of an order, on which its customer looked around
# From this day on, the tracker sends the campaign and the device as fields. Before, a campaign was only in the address.
NEW_TRACKER = date(2026, 3, 1)
# On this evening the tracker couldn't be reached, so the phones kept what they had for two days.
DOWN_SINCE, DOWN_UNTIL = datetime(2026, 6, 30, 16), datetime(2026, 6, 30, 22)
DOWN_DAYS = 2
# From this day on there is a version of the app, and a title in the page. Nobody uses them yet.
NEWER_TRACKER = date(2026, 7, 5)
CAMPAIGNS = [("newsletter", "summer_sale"), ("search", "tents"), ("social", "summer_sale"), ("partner", "alps-2026")]
PAGES = ["/", "/tents", "/stoves", "/sale", "/cart"]


@dataclass(frozen=True)
class Click:
    """An event as it should be in `stg_clicks`: once, as it was first received. Times are in UTC, without a zone."""

    event_id: str
    visitor_id: str
    customer_id: int | None  # None: not signed in
    occurred_at: datetime
    received_at: datetime
    path: str
    campaign_source: str | None
    campaign_name: str | None
    device: str | None
    day: date


@dataclass(frozen=True)
class Delivery:
    received_at: datetime
    click: Click
    is_first: bool


def local_day(utc: datetime) -> date:
    return utc.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()


def later(rng: random.Random, occurred_at: datetime, days: int) -> datetime:
    """Some early morning in Berlin, `days` after the event: a phone was offline, or the tracker tried again."""
    local = datetime.combine(local_day(occurred_at) + timedelta(days=days), time(rng.randrange(4, 7), rng.randrange(60)))
    return local.replace(tzinfo=BERLIN).astimezone(timezone.utc).replace(tzinfo=None)


def visits(seed: int, day: date) -> list[Delivery]:
    """What the visits that begin on this day send, late and repeated events included."""
    rng = random.Random(f"{seed} clicks {day}")
    midnight = datetime.combine(day, time(), BERLIN)
    deliveries = []
    for visit in range(VISITS):
        at = moment(rng, midnight, midnight + timedelta(days=1)).replace(tzinfo=None)
        visitor = f"v{rng.randrange(20_000):05}"
        customer = rng.randint(1, CUSTOMERS) if rng.random() < 0.3 else None
        source, name = rng.choice(CAMPAIGNS) if rng.random() < 0.4 else (None, None)
        device = rng.choice(["phone", "tablet", "desktop"])
        deliveries += pages(rng, f"{day:%Y%m%d}-{visit}", visitor, customer, at, (source, name), device)
    return deliveries


def pages(
    rng: random.Random,
    visit: str,
    visitor: str,
    customer: int | None,
    at: datetime,
    campaign: tuple[str | None, str | None],
    device: str,
) -> list[Delivery]:
    deliveries, day = [], local_day(at)
    for page in range(rng.randint(1, 6)):
        path = rng.choice([*PAGES, f"/p/HO-{rng.randrange(400):04}"])
        days_late = rng.randint(1, MOST_DAYS_LATE) if rng.random() < LATE else 0
        if DOWN_SINCE <= at < DOWN_UNTIL:
            days_late = max(days_late, DOWN_DAYS)
        received = later(rng, at, days_late) if days_late else at + timedelta(milliseconds=rng.randrange(50, 3000))
        click = Click(
            f"{visit}-{page}",
            visitor,
            customer,
            at,
            received,
            path,
            # Only the first page of a visit has the tags of the campaign.
            *(campaign if page == 0 else (None, None)),
            device if day >= NEW_TRACKER else None,
            at.date(),
        )
        deliveries.append(Delivery(received, click, True))
        if days_late < MOST_DAYS_LATE and rng.random() < TWICE:
            again = later(rng, at, rng.randint(days_late + 1, MOST_DAYS_LATE))
            deliveries.append(Delivery(again, click, False))
        at += timedelta(seconds=rng.randrange(5, 900), milliseconds=rng.randrange(1000))
    return deliveries


def shopping(seed: int, order: Order) -> list[Delivery]:
    """The visits that led to an order: one just before it, signed in, and some in the weeks before, often not signed in or on
    another device. Of every second order the tracker saw nothing."""
    rng = random.Random(f"{seed} shopping {order.id}")
    if order.customer_id is None or rng.random() < 0.5:
        return []
    ordered_at = order.ordered_at.astimezone(timezone.utc).replace(tzinfo=None)
    minutes_before = [rng.randint(3, 20)]
    minutes_before += [rng.randint(24 * 60, MOST_DAYS_BEFORE * 24 * 60) for _ in range(rng.randint(0, 4))]
    deliveries = []
    for visit, minutes in enumerate(minutes_before):
        device = rng.choice(["phone", "desktop"])
        customer = order.customer_id if visit == 0 or rng.random() < 0.4 else None
        campaign = rng.choice(CAMPAIGNS) if rng.random() < 0.5 else (None, None)
        at = ordered_at - timedelta(minutes=minutes)
        deliveries += pages(rng, f"o{order.id}-{visit}", f"c{order.customer_id}-{device}", customer, at, campaign, device)
    return deliveries


def as_event(delivery: Delivery) -> dict:
    """The JSON of the tracker, which has other fields since NEW_TRACKER."""
    click = delivery.click
    is_new = click.device is not None
    address = f"https://www.halden.example{click.path}"
    if click.campaign_source and not is_new:
        address += f"?utm_source={click.campaign_source}&utm_campaign={click.campaign_name}"
    event = {
        "event_id": click.event_id,
        "visitor_id": click.visitor_id,
        "customer_id": click.customer_id,
        "occurred_at": as_text(click.occurred_at),
        "received_at": as_text(delivery.received_at),
        "page": {"url": address},
    }
    if is_new:
        campaign = {"source": click.campaign_source, "name": click.campaign_name} if click.campaign_source else None
        event |= {"campaign": campaign, "device": click.device}
    if local_day(delivery.received_at) >= NEWER_TRACKER:
        event["app"] = {"version": "5.0"}
        event["page"]["title"] = "Halden Outdoor"
    return event


def as_text(utc: datetime) -> str:
    return f"{utc.isoformat(timespec='milliseconds')}Z"


def deliver(
    put: Callable[[str, bytes], None], seed: int, days: list[date], orders: Iterable[Order] = ()
) -> list[Click]:
    """Put the files of these days into the bucket. Returns the events that came for the first time.

    `orders` are all that there will ever be: who orders tomorrow has looked around today.
    """
    received = defaultdict(list)
    # A visit can go on after midnight, so its last events are received a day later still.
    first = max(days[0] - timedelta(days=MOST_DAYS_LATE + 1), OPENED.date())
    for number in range((days[-1] - first).days + 1):
        for delivery in visits(seed, first + timedelta(days=number)):
            received[local_day(delivery.received_at)].append(delivery)
    for order in orders:
        for delivery in shopping(seed, order):
            if delivery.click.occurred_at.replace(tzinfo=timezone.utc) >= OPENED:
                received[local_day(delivery.received_at)].append(delivery)
    clicks = []
    for day in days:
        of_day = sorted(received[day], key=lambda delivery: (delivery.received_at, delivery.click.event_id))
        lines = "".join(json.dumps(as_event(delivery)) + "\n" for delivery in of_day)
        put(f"clicks/dt={day}/events.json.gz", gzip.compress(lines.encode(), mtime=0))
        clicks.extend(delivery.click for delivery in of_day if delivery.is_first)
    return clicks
