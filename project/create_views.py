"""Views in the catalogue's MongoDB. pqflow reads nested documents as JSON text, which its SQL can't take apart (A06)."""

import os

import pymongo

VIEWS = {
    "products_flat": [
        {"$set": {"name_de": "$name.de", "name_en": "$name.en"}},
        {"$unset": ["name", "variants"]},
    ],
    "variants_flat": [
        {"$unwind": "$variants"},
        {
            "$project": {
                "_id": 0,
                "product_id": "$_id",
                "sku": "$variants.sku",
                "ean": "$variants.ean",
                "price": "$variants.price",
                "colour": "$variants.attributes.colour",
                "size": "$variants.attributes.size",
            }
        },
    ],
}

if __name__ == "__main__":
    with pymongo.MongoClient(os.environ["CATALOGUE_URL"]) as client:
        database = client.get_default_database()
        for name, pipeline in VIEWS.items():
            database.create_collection(name, viewOn="products", pipeline=pipeline)
