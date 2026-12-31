"""Invoices as the law wants them: UBL, an XML in which each supplier's program chooses other prefixes for the same names."""

from collections.abc import Iterable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from world.answers import CENT
from world.finance import DAYS_TO_PAY, Invoice

UBL = "urn:oasis:names:specification:ubl:schema:xsd"
CAC, CBC = f"{UBL}:CommonAggregateComponents-2", f"{UBL}:CommonBasicComponents-2"
TAX_PERCENT = 19
A_BOX = 5  # pieces: a line of the invoice has no more
# Of the invoice, of what has parts, and of what is a value.
PREFIXES = {"Zeltwerk Müller": ("", "cac:", "cbc:"), "Nähhaus Süd": ("ubl:", "ns1:", "ns2:")}


def lines(invoice: Invoice) -> list[tuple[int, Decimal]]:
    """The pieces and the euros of each. The last one has what rounding leaves, so that they add up."""
    pieces = [A_BOX] * (invoice.quantity // A_BOX) + [invoice.quantity % A_BOX] * (invoice.quantity % A_BOX > 0)
    amounts = [(invoice.total * n / invoice.quantity).quantize(CENT, ROUND_HALF_UP) for n in pieces[:-1]]
    return list(zip(pieces, [*amounts, invoice.total - sum(amounts)]))


def as_xml(invoice: Invoice, supplier: str) -> str:
    """What is to pay has the tax, which finance doesn't count: the right total is the one without it."""
    root, a, b = PREFIXES[supplier]
    tax = (invoice.total * TAX_PERCENT / 100).quantize(CENT, ROUND_HALF_UP)

    def money(name: str, amount: Decimal) -> str:
        return f'<{b}{name} currencyID="{invoice.currency}">{amount:.2f}</{b}{name}>'

    items = "".join(
        f'<{a}InvoiceLine><{b}ID>{n}</{b}ID><{b}InvoicedQuantity unitCode="C62">{pieces}</{b}InvoicedQuantity>'
        f"{money('LineExtensionAmount', amount)}</{a}InvoiceLine>\n"
        for n, (pieces, amount) in enumerate(lines(invoice), 1)
    )

    def named(prefix: str) -> str:
        return f"xmlns:{prefix[:-1]}" if prefix else "xmlns"

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<{root}Invoice {named(root)}="{UBL}:Invoice-2" {named(a)}="{CAC}" {named(b)}="{CBC}">\n'
        f"<{b}ID>{invoice.number}</{b}ID><{b}IssueDate>{issued_on(invoice)}</{b}IssueDate>"
        f"<{b}DueDate>{invoice.due_on}</{b}DueDate><{b}InvoiceTypeCode>380</{b}InvoiceTypeCode>"
        f"<{b}DocumentCurrencyCode>{invoice.currency}</{b}DocumentCurrencyCode>\n"
        f"<{a}OrderReference><{b}ID>{invoice.purchase_order}</{b}ID></{a}OrderReference>\n"
        f"<{a}AccountingSupplierParty><{a}Party><{a}PartyName><{b}Name>{escape(supplier)}</{b}Name></{a}PartyName>"
        f"</{a}Party></{a}AccountingSupplierParty>\n"
        f"<{a}TaxTotal>{money('TaxAmount', tax)}</{a}TaxTotal>\n"
        f"<{a}LegalMonetaryTotal>{money('LineExtensionAmount', invoice.total)}"
        f"{money('TaxExclusiveAmount', invoice.total)}{money('TaxInclusiveAmount', invoice.total + tax)}"
        f"{money('PayableAmount', invoice.total + tax)}</{a}LegalMonetaryTotal>\n"
        f"{items}</{root}Invoice>\n"
    )


def issued_on(invoice: Invoice) -> date:
    return invoice.due_on - timedelta(days=DAYS_TO_PAY)


def deliver(folder: Path, invoices: Iterable[tuple[Invoice, str]]) -> int:
    """A file for each invoice, with the name of its supplier, that isn't there yet. Returns how many."""
    new = [(folder / f"{invoice.number}.xml", invoice, supplier) for invoice, supplier in invoices]
    new = [entry for entry in new if not entry[0].exists()]
    for file, invoice, supplier in new:
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text(as_xml(invoice, supplier), encoding="utf-8")
    return len(new)


def right(invoices: Iterable[tuple[Invoice, str]]) -> dict[str, list[tuple]]:
    """The rows of the staging model."""
    return {
        "stg_electronic_invoices": [
            (i.number, i.purchase_order, i.quantity, i.total, i.currency, issued_on(i), i.due_on) for i, _ in invoices
        ]
    }
