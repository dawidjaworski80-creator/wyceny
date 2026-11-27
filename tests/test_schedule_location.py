import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app import CncQuotesApp
from data_store import DataStore


class ScheduleLocationTests(unittest.TestCase):
    def create_app(self, directory, settings=None):
        app = CncQuotesApp.__new__(CncQuotesApp)
        app.store = SimpleNamespace(base_dir=str(directory))
        app.settings = settings or {}
        return app

    def test_explicit_database_location_is_used_and_order_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            database = root / "elsewhere" / "schedule.json"
            database.parent.mkdir()
            database.write_text('{"jobs": {}, "clients": []}', encoding="utf-8")
            app = self.create_app(root, {"Schedule_Database_Path": str(database)})

            path, created = app._add_order_to_schedule(
                {"customer": {"name": "Customer"}, "items": [{"name": "Part"}]},
                123,
            )

            self.assertEqual(Path(path), database)
            self.assertTrue(created)
            data = json.loads(database.read_text(encoding="utf-8"))
            self.assertEqual(data["jobs"]["123"]["sub_items"][0]["name"], "Part")
            self.assertEqual(data["clients"], ["Customer"])

    def test_explicit_missing_file_does_not_fall_back_to_another_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "Schedule" / "Schedule" / "config.json"
            config.parent.mkdir(parents=True)
            config.write_text("{}", encoding="utf-8")
            missing = root / "missing.json"
            app = self.create_app(root, {"Schedule_Database_Path": str(missing)})

            with self.assertRaisesRegex(FileNotFoundError, "missing.json"):
                app._schedule_database_path()

    def test_empty_setting_preserves_automatic_discovery(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "Schedule" / "Schedule" / "config.json"
            config.parent.mkdir(parents=True)
            config.write_text("{}", encoding="utf-8")
            app = self.create_app(root)
            self.assertEqual(
                Path(app._schedule_database_path()),
                config.parent / "cnc_schedule_db.json",
            )

    def test_schedule_config_cannot_be_used_as_database(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.json"
            config.write_text('{"db_file_path": "database.json"}', encoding="utf-8")
            app = self.create_app(directory, {"Schedule_Database_Path": str(config)})
            with self.assertRaisesRegex(ValueError, "not its database"):
                app._add_order_to_schedule(
                    {"customer": {"name": "Customer"}, "items": [{"name": "Part"}]},
                    123,
                )
            self.assertEqual(
                json.loads(config.read_text(encoding="utf-8")),
                {"db_file_path": "database.json"},
            )

    def test_schedule_location_is_persisted_in_settings(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            settings = store.load_settings()
            settings["Schedule_Database_Path"] = str(Path(directory) / "schedule.json")
            store.save_settings(settings)

            self.assertEqual(
                DataStore(directory).load_settings()["Schedule_Database_Path"],
                settings["Schedule_Database_Path"],
            )


if __name__ == "__main__":
    unittest.main()
