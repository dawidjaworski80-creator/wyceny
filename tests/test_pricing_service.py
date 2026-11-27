import unittest

from pricing_service import calculate_quote_totals, get_item_markup


class PricingServiceTests(unittest.TestCase):
    def test_totals_include_quantity_markup_discount_and_vat(self):
        items = [{
            "quantity": 2,
            "material_cost": 10,
            "markup": 50,
            "operations": [{"cost": 20}],
        }]

        totals = calculate_quote_totals(items, discount_pct=10, vat_rate=20)

        self.assertEqual(totals, (90.0, 9.0, 81.0, 16.2, 97.2))

    def test_invalid_markup_is_treated_as_zero(self):
        self.assertEqual(get_item_markup({"markup": "nan"}), 0.0)
        self.assertEqual(get_item_markup({"markup": -10}), 0.0)


if __name__ == "__main__":
    unittest.main()
