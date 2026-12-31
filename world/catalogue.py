"""The catalogue: products with a list of variants in MongoDB. Nothing in it says when a product changed."""

import random
from dataclasses import dataclass, replace
from decimal import Decimal

from bson.decimal128 import Decimal128
from pymongo import ReplaceOne
from pymongo.database import Database

SKUS = [f"HO-{number:04}" for number in range(400)]
KINDS = [
    (["Camping", "Zelte", "Leichtzelte"], "Zelt", "Tent"),
    (["Camping", "Schlafsäcke"], "Schlafsack", "Sleeping bag"),
    (["Kochen"], "Kocher", "Stove"),
    (["Bekleidung", "Jacken"], "Jacke", "Jacket"),
]
NAMES = ["Fjäll", "Halden", "Nordwand", "Kiebitz", "Größe", "O'Hara"]
COLOURS, SIZES = ["rot", "blau", "grün"], ["S", "M", "L", "XL"]


@dataclass(frozen=True)
class Variant:
    sku: str
    ean: str
    price: Decimal
    colour: str | None
    size: str | None


@dataclass(frozen=True)
class Product:
    id: str
    name_de: str
    name_en: str | None
    category: tuple[str, ...]
    grams: int
    is_discontinued: bool
    variants: tuple[Variant, ...]


def ean(sku: str) -> str:
    """The code on the box, which is all that the warehouse knows: 13 digits, zeros in front included."""
    digits = f"04012{int(sku.removeprefix('HO-')):07}"
    total = sum(int(digit) * (3 if place % 2 else 1) for place, digit in enumerate(digits))
    return f"{digits}{-total % 10}"


def price(rng: random.Random) -> Decimal:
    return Decimal(rng.randrange(299, 29_999)) / 100


def products(seed: int, day: int) -> dict[str, Product]:
    """The catalogue at the end of a day of play. Each day some prices change, a product is taken out of sale and
    one gets another category."""
    rng = random.Random(f"{seed} catalogue")
    found, left = {}, list(SKUS)
    while left:
        skus = [left.pop(0) for _ in range(min(rng.randint(1, 4), len(left)))]
        category, german, english = rng.choice(KINDS)
        name = f'"{rng.choice(NAMES)}" {rng.randint(1, 9)}'
        has_sizes = category[0] == "Bekleidung"
        variants = tuple(
            Variant(sku, ean(sku), price(rng), rng.choice([*COLOURS, None]), rng.choice(SIZES) if has_sizes else None)
            for sku in skus
        )
        number = f"P-{len(found) + 1:03}"
        found[number] = Product(
            number,
            f"{german} {name}",
            f"{english} {name}" if rng.random() < 0.8 else None,
            tuple(category),
            rng.randrange(50, 9_000),
            rng.random() < 0.05,
            variants,
        )
    for number in range(1, day + 1):
        rng = random.Random(f"{seed} catalogue {number}")
        for key in rng.sample(sorted(found), 5):
            first, *others = found[key].variants
            found[key] = replace(found[key], variants=(replace(first, price=price(rng)), *others))
        key = rng.choice(sorted(found))
        found[key] = replace(found[key], is_discontinued=True)
        key = rng.choice(sorted(found))
        category = rng.choice([category for category, *_ in KINDS if tuple(category) != found[key].category])
        found[key] = replace(found[key], category=tuple(category))
    return found


def as_document(product: Product) -> dict:
    """As people typed it in: fields that are missing when there is nothing to say, and weights in two ways."""
    is_light = product.grams < 1_000
    document = {
        "_id": product.id,
        "name": {"de": product.name_de} | ({"en": product.name_en} if product.name_en else {}),
        "category": list(product.category),
        "weight": f"{product.grams} g" if is_light else product.grams / 1_000,
        "variants": [
            {"sku": variant.sku, "ean": variant.ean, "price": Decimal128(variant.price)}
            | {"attributes": {k: v for k, v in (("colour", variant.colour), ("size", variant.size)) if v}}
            for variant in product.variants
        ],
    }
    return document | ({"discontinued": True} if product.is_discontinued else {})


def load(database: Database, before: dict[str, Product], now: dict[str, Product]) -> int:
    """Replace what changed. Returns how many products did."""
    changed = [product for key, product in now.items() if before.get(key) != product]
    database.products.bulk_write([ReplaceOne({"_id": p.id}, as_document(p), upsert=True) for p in changed])
    return len(changed)


def lose(database: Database, now: dict[str, Product]) -> int:
    """An import breaks off, and only every tenth product is there. `load` puts them back. Returns how many are left."""
    left = sorted(now)[::10]
    database.products.delete_many({"_id": {"$nin": left}})
    return len(left)


def right(now: dict[str, Product]) -> dict[str, list[tuple]]:
    """The rows of the staging models."""
    return {
        "stg_products": [
            (p.id, p.name_de, p.name_en, " > ".join(p.category), p.grams, p.is_discontinued) for p in now.values()
        ],
        "stg_product_variants": [
            (v.sku, p.id, v.ean, v.price, v.colour, v.size) for p in now.values() for v in p.variants
        ],
    }
