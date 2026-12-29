"""The right rows about goods: what they cost, what is in stock, what was earned on them and what suppliers may be paid.

By the rules in docs/reports.md, but piece by piece and day by day, where the models use running totals.
"""

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from world.answers import CENT, euros
from world.catalogue import Product, ean
from world.company import BERLIN, State
from world.finance import Finance, rate
from world.payments import Payments
from world.warehouse import Movement, Warehouse

UNIT = Decimal("0.0001")
NOTHING = Decimal("0.00")
# What is let go, in the currency of the supplier.
MISSING, OVERCHARGED, OVERCHARGED_SHARE = 50, 5, Decimal("0.02")


@dataclass
class Shelf:
    """The pieces of one item, oldest first, and what they cost."""

    boxes: deque[list] = field(default_factory=deque)  # [pieces, cost of one]
    came: Decimal = NOTHING  # the cost of all that ever came, and of all that went, not rounded
    went: Decimal = NOTHING
    pieces: int = 0
    average_value: Decimal = NOTHING  # of the stock, when each piece has the average cost

    def put(self, pieces: int, unit_cost: Decimal) -> tuple[Decimal, Decimal]:
        """Returns the cost first in, first out, and the one by average."""
        before = cents(self.came)
        self.came += pieces * unit_cost
        self.boxes.append([pieces, unit_cost])
        self.pieces += pieces
        value = cents(pieces * unit_cost)
        self.average_value += value
        return cents(self.came) - before, value

    def take(self, pieces: int) -> tuple[Decimal, Decimal]:
        before, left = cents(self.went), pieces
        while left:
            box = self.boxes[0]
            taken = min(left, box[0])
            self.went += taken * box[1]
            left, box[0] = left - taken, box[0] - taken
            if not box[0]:
                self.boxes.popleft()
        value = cents(self.average_value * pieces / self.pieces)
        self.pieces -= pieces
        self.average_value -= value
        return cents(self.went) - before, value


@dataclass(frozen=True)
class Costed:
    movement: Movement
    day: date
    cost: Decimal  # below zero for what went out, as the quantity
    average_cost: Decimal


@dataclass
class Costs:
    layers: list[tuple] = field(default_factory=list)
    averages: list[tuple] = field(default_factory=list)
    movements: list[Costed] = field(default_factory=list)


def cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, ROUND_HALF_UP)


def berlin(time: datetime) -> date:
    return time.replace(tzinfo=timezone.utc).astimezone(BERLIN).date()


def right(
    state: State,
    warehouse: Warehouse,
    finance: Finance,
    payments: Payments,
    freight: list[tuple],
    products: dict[str, Product],
) -> dict[str, list[tuple]]:
    """`freight` has the rows of stg_freight_charges."""
    costs = costed(warehouse, finance)
    stock = daily_stock(costs.movements)
    lines = shipped_lines(state, costs.movements, freight)
    months = {bill.removeprefix("NR-") for bill, *_ in freight}
    return {
        "fct_stock_layers": costs.layers,
        "fct_average_cost": costs.averages,
        "fct_stock_movements": [
            (c.movement.id, c.movement.item, c.movement.kind, c.movement.quantity, c.movement.order_id)
            + (c.day, c.cost, c.average_cost)
            for c in costs.movements
        ],
        "fct_daily_stock": stock,
        "fct_shipped_lines": lines,
        "rep_stock_outs": stock_outs(stock),
        "rep_gross_margin": gross_margin(lines, payments, products, months),
        "rep_supplier_invoices": supplier_invoices(warehouse, finance),
    }


def costed(warehouse: Warehouse, finance: Finance) -> Costs:
    boxes = defaultdict(deque)
    for receipt in warehouse.receipts:
        order = finance.orders[receipt.purchase_order]
        per_euro = Decimal(1) if order.currency == "EUR" else rate(finance.seed, berlin(receipt.received_at), order.currency)
        boxes[receipt.item].append((order.unit_cost / per_euro).quantize(UNIT, ROUND_HALF_UP))
    shelves, newest, found = defaultdict(Shelf), {}, Costs()
    pieces, cost_before = defaultdict(int), defaultdict(lambda: Decimal(0))
    for m in warehouse.movements:
        shelf = shelves[m.item]
        if m.kind == "ship":
            cost, average = (-value for value in shelf.take(-m.quantity))
        else:
            if m.kind == "receive":
                newest[m.item] = boxes[m.item].popleft()
            unit_cost = newest[m.item]
            cost, average = shelf.put(m.quantity, unit_cost)
            layer = (m.id, m.item, m.kind, m.quantity, unit_cost, pieces[m.item], cost_before[m.item])
            found.layers.append(layer)
            pieces[m.item] += m.quantity
            cost_before[m.item] += m.quantity * unit_cost
        found.averages.append((m.id, m.item, shelf.pieces, average, shelf.average_value))
        found.movements.append(Costed(m, berlin(m.moved_at), cost, average))
    return found


def daily_stock(movements: list[Costed]) -> list[tuple]:
    of_day = defaultdict(list)
    for costed in movements:
        of_day[costed.day].append(costed)
    rows, there, day = [], {}, min(of_day)
    while day <= max(of_day):
        for costed in of_day[day]:
            quantity, value = there.get(costed.movement.item, (0, NOTHING))
            there[costed.movement.item] = quantity + costed.movement.quantity, value + costed.cost
        rows += [(day, item, *stock) for item, stock in there.items()]
        day += timedelta(days=1)
    return rows


def stock_outs(stock: list[tuple]) -> list[tuple]:
    """`stock` has its days in order."""
    last, open_runs, rows = stock[-1][0], {}, []
    for day, item, quantity, _ in stock:
        if quantity == 0:
            open_runs.setdefault(item, day)
        elif item in open_runs:
            first = open_runs.pop(item)
            rows.append((item, first, day - timedelta(days=1), (day - first).days, False))
    return rows + [(item, first, last, (last - first).days + 1, True) for item, first in open_runs.items()]


def split(total: Decimal, shares: Iterable[Decimal]) -> list[Decimal]:
    """In proportion to the shares, to the cent, with nothing left over."""
    shares = list(shares)
    whole, until, parts = sum(shares), Decimal(0), []
    for share in shares:
        before = cents(total * until / whole)
        until += share
        parts.append(cents(total * until / whole) - before)
    return parts


def shipped_lines(state: State, movements: list[Costed], freight: list[tuple]) -> list[tuple]:
    of_order = defaultdict(list)
    for line in state.lines.values():
        of_order[line.order_id].append(line)
    moved = defaultdict(deque)
    for costed in movements:
        if costed.movement.order_id is not None:
            moved[costed.movement.order_id, costed.movement.item, costed.movement.kind].append(costed)
    charged = defaultdict(Decimal)
    for _, tracking, _, amount in freight:
        charged[int(tracking[1:])] += amount
    rows = []
    for number, lines in of_order.items():
        lines.sort(key=lambda line: line.line)
        if not moved[number, ean(lines[0].sku), "ship"]:
            continue
        amounts = [euros(line) for line in lines]
        parts = split(charged[number], amounts) if number in charged else [None] * len(lines)
        for line, amount, part in zip(lines, amounts, parts):
            out = moved[number, ean(line.sku), "ship"].popleft()
            back = moved[number, ean(line.sku), "return"]
            returned = back.popleft() if back else None
            rows.append(
                (number, line.line, line.sku, line.quantity, out.day, returned and returned.day, amount, -out.cost)
                + (returned and returned.cost, part)
            )
    return rows


def gross_margin(
    lines: list[tuple], payments: Payments, products: dict[str, Product], billed: set[str]
) -> list[tuple]:
    """`billed` has the months for which the carrier has sent a bill, as 2026-06."""
    category = {v.sku: " > ".join(p.category) for p in products.values() for v in p.variants}
    refunded = {p.order_id: p.paid_at.astimezone(BERLIN).date() for p in payments.all if p.kind != "sales"}
    totals = defaultdict(lambda: [NOTHING] * 3)

    def add(day: date, sku: str, *amounts: Decimal) -> None:
        key = (day.replace(day=1), category[sku])
        totals[key] = [total + amount for total, amount in zip(totals[key], amounts)]

    for order, _, sku, _, shipped_on, returned_on, amount, cost, returned_cost, freight in lines:
        add(shipped_on, sku, amount, cost, freight or NOTHING)
        if order in refunded:
            add(refunded[order], sku, -amount, NOTHING, NOTHING)
        if returned_on:
            add(returned_on, sku, NOTHING, -returned_cost, NOTHING)
    return [
        (month, name, revenue, cost, freight, revenue - cost - freight, f"{month:%Y-%m}" in billed)
        for (month, name), (revenue, cost, freight) in totals.items()
    ]


def supplier_invoices(warehouse: Warehouse, finance: Finance) -> list[tuple]:
    received = defaultdict(int)
    for receipt in warehouse.receipts:
        received[receipt.purchase_order] += receipt.quantity
    rows = []
    for invoice in finance.invoices.values():
        order, came = finance.orders[invoice.purchase_order], received[invoice.purchase_order]
        agreed = cents(invoice.quantity * order.unit_cost)
        missing = cents(max(invoice.quantity - came, 0) * order.unit_cost)
        more = invoice.total - agreed
        is_short, is_dear = missing > MISSING, more > OVERCHARGED and more > OVERCHARGED_SHARE * agreed
        result = {
            (True, True): "both",
            (True, False): "pieces missing",
            (False, True): "price too high",
            (False, False): "fine",
        }[is_short, is_dear]
        rows.append(
            (invoice.number, order.supplier, invoice.status, invoice.currency, invoice.total)
            + (order.quantity, came, invoice.quantity, missing, more, result)
        )
    return rows
