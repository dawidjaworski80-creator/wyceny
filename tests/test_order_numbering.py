import json
import tempfile
import unittest
from pathlib import Path

from app import CncQuotesApp
from data_store import DataStore


class OrderNumberingTests(unittest.TestCase):
    def create_app(self, directory, last_order_number=0, quotes=None):
        store = DataStore(directory)
        app = CncQuotesApp.__new__(CncQuotesApp)
        app.store = store
        app.settings = {
            "Starting_Order_No": 1,
            "Last_Order_No": last_order_number,
        }
        app.quotes = quotes or []
        return app

    def test_next_number_uses_persisted_high_water_mark(self):
        with tempfile.TemporaryDirectory() as directory:
            app = self.create_app(directory, last_order_number=42)
            self.assertEqual(app.next_order_number(), 43)

    def test_remember_order_number_does_not_go_backwards(self):
        with tempfile.TemporaryDirectory() as directory:
            app = self.create_app(directory, last_order_number=42)
            app.save_settings = lambda: app.store.save_settings(app.settings)

            app.remember_order_number(43)
            app.remember_order_number(40)

            settings = json.loads(
                Path(app.store.settings_file).read_text(encoding="utf-8")
            )
            self.assertEqual(settings["Last_Order_No"], 43)

    def test_existing_order_numbers_are_not_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            app = self.create_app(
                directory,
                last_order_number=0,
                quotes=[{"status": "order", "number": 100}],
            )
            self.assertEqual(app.next_order_number(), 101)


if __name__ == "__main__":
    unittest.main()
