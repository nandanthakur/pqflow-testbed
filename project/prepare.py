"""What pqflow can't read yet, made readable. Run it before `pqflow run`: python prepare.py INCOMING PREPARED

It does as little as possible, and names the requirement for each thing. When pqflow closes one, its part goes.
"""

import csv
import shutil
import sys
from pathlib import Path
from xml.etree import ElementTree


def tills(incoming: Path, prepared: Path) -> None:
    """Latin-1 to UTF-8 (A10), and the shop and the day from the path in front of each line (A17). A folder per shop
    becomes one folder, as pqflow leaves out files in folders below (A20). A shop can send a file again. It is written
    only if it says something else, as pqflow builds the models again for any file that is written."""
    for file in sorted(incoming.glob("*/*.csv")):
        shop, day = file.parent.name, file.stem
        target = prepared / f"{shop}-{day}.csv"
        text = "".join(f"{shop};{day};{line}\n" for line in file.read_text(encoding="latin-1").splitlines())
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")


def tracking(incoming: Path, prepared: Path) -> None:
    """Another name: from a folder, pqflow takes only the files that end in .csv (A12)."""
    for file in sorted(incoming.glob("*.txt")):
        target = prepared / f"{file.stem}.csv"
        if not target.exists():
            shutil.copyfile(file, target)


def bills(incoming: Path, prepared: Path) -> None:
    """XML to CSV (A13)."""
    for file in sorted(incoming.glob("*.xml")):
        target = prepared / f"{file.stem}.csv"
        if not target.exists():
            root = ElementTree.parse(file).getroot()
            with target.open("w", encoding="utf-8", newline="") as out:
                rows = csv.writer(out)
                rows.writerow(["bill", "tracking", "kind", "euros"])
                for shipment in root.iter("Shipment"):
                    for charge in shipment.iter("Charge"):
                        rows.writerow([root.get("number"), shipment.get("tracking"), charge.get("kind"), charge.text])


UBL = "{urn:oasis:names:specification:ubl:schema:xsd:"
PART, VALUE = f"{UBL}CommonAggregateComponents-2}}", f"{UBL}CommonBasicComponents-2}}"
# The total is the one without the tax, as in finance.
OF_INVOICE = {
    "invoice": f"{VALUE}ID",
    "purchase_order": f"{PART}OrderReference/{VALUE}ID",
    "total": f"{PART}LegalMonetaryTotal/{VALUE}TaxExclusiveAmount",
    "currency": f"{VALUE}DocumentCurrencyCode",
    "issued_on": f"{VALUE}IssueDate",
    "due_on": f"{VALUE}DueDate",
}


def invoices(incoming: Path, prepared: Path) -> None:
    """UBL to CSV (A13): one line for each invoice, with the pieces of all its lines."""
    for file in sorted(incoming.glob("*.xml")):
        target = prepared / f"{file.stem}.csv"
        if target.exists():
            continue
        root = ElementTree.parse(file).getroot()
        found = {name: root.findtext(path) for name, path in OF_INVOICE.items()}
        pieces = [int(item.text) for item in root.findall(f"{PART}InvoiceLine/{VALUE}InvoicedQuantity")]
        missing = [name for name, text in found.items() if not text] + ["quantity"] * (not pieces)
        if missing:
            raise ValueError(f"{file}: no {', '.join(missing)}")
        found["quantity"] = sum(pieces)
        names = ["invoice", "purchase_order", "quantity", "total", "currency", "issued_on", "due_on"]
        with target.open("w", encoding="utf-8", newline="") as out:
            rows = csv.writer(out)
            rows.writerows([names, [found[name] for name in names]])


def main() -> None:
    incoming, prepared = Path(sys.argv[1]), Path(sys.argv[2])
    for name, prepare in [("tills", tills), ("tracking", tracking), ("bills", bills), ("invoices", invoices)]:
        (prepared / name).mkdir(parents=True, exist_ok=True)
        prepare(incoming / name, prepared / name)


if __name__ == "__main__":
    main()
