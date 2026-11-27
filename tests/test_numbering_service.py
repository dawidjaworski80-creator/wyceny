import tempfile
import unittest

from data_store import DataStore
from numbering_service import NumberingService


class NumberingServiceTests(unittest.TestCase):
    def test_order_number_uses_persisted_high_water_mark(self):
        settings = {"Starting_Order_No": 1, "Last_Order_No": 25}
        service = NumberingService(settings, [], lambda: None)

        self.assertEqual(service.next_order_number(), 26)

    def test_delivery_note_number_ignores_quotes(self):
        settings = {"Starting_Delivery_Note_No": 10}
        records = [
            {"status": "quote", "delivery_note_number": 99},
            {"status": "order", "delivery_note_number": 12},
        ]
        service = NumberingService(settings, records, lambda: None)

        self.assertEqual(service.next_delivery_note_number(), 13)

    def test_order_number_persistence_is_delegated(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            settings = {"Last_Order_No": 4}
            service = NumberingService(
                settings,
                [],
                lambda: store.save_settings(settings),
            )

            service.remember_order_number(5)

            self.assertEqual(store.load_settings()["Last_Order_No"], 5)


if __name__ == "__main__":
    unittest.main()
