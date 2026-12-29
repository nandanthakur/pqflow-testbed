import unittest
from decimal import Decimal

from world.catalogue import SKUS, Product, Variant, as_document, ean, products

VARIANT = Variant("HO-0001", ean("HO-0001"), Decimal("19.90"), "rot", None)


class Catalogue(unittest.TestCase):
    def test_a_code_has_13_digits_with_a_zero_in_front_and_a_check_digit(self):
        code = ean("HO-0123")
        self.assertRegex(code, r"^040120000123\d$")
        self.assertEqual(sum(int(d) * (3 if place % 2 else 1) for place, d in enumerate(code)) % 10, 0)

    def test_each_item_is_in_one_product(self):
        skus = [variant.sku for product in products(1, 0).values() for variant in product.variants]
        self.assertEqual(skus, SKUS)

    def test_a_field_without_a_value_is_missing_and_weights_are_written_in_two_ways(self):
        light = Product("P-1", "Zelt", None, ("Camping", "Zelte"), 300, False, (VARIANT,))
        document = as_document(light)
        self.assertEqual((document["name"], document["weight"]), ({"de": "Zelt"}, "300 g"))
        self.assertEqual(document["variants"][0]["attributes"], {"colour": "rot"})
        self.assertNotIn("discontinued", document)
        heavy = as_document(Product("P-1", "Zelt", "Tent", ("Camping",), 2_500, True, ()))
        self.assertEqual((heavy["weight"], heavy["discontinued"]), (2.5, True))

    def test_a_day_changes_a_few_products(self):
        before, now = products(1, 0), products(1, 1)
        changed = [key for key in now if now[key] != before[key]]
        self.assertTrue(5 <= len(changed) <= 6)
