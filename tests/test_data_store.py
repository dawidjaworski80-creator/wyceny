import json
import tempfile
import unittest
from pathlib import Path

from data_store import DataStore


class DataStoreTests(unittest.TestCase):
    def test_save_data_keeps_previous_version_in_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            store.save_data([{"number": 1}])
            store.save_data([{"number": 2}])

            data = json.loads(Path(store.data_file).read_text(encoding="utf-8"))
            backup = json.loads(
                Path(f"{store.data_file}.bak").read_text(encoding="utf-8")
            )

            self.assertEqual(data, [{"number": 2}])
            self.assertEqual(backup, [{"number": 1}])

    def test_save_data_keeps_limited_historical_backups(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            for number in range(store.BACKUP_RETENTION + 3):
                store.save_data([{"number": number}])

            historical_backups = list(
                Path(directory).glob("quotes_data.json.*.bak")
            )
            self.assertEqual(len(historical_backups), store.BACKUP_RETENTION)

    def test_failed_save_does_not_replace_existing_data(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            store.save_data([{"number": 1}])

            with self.assertRaises(TypeError):
                store.save_data({"invalid": {1, 2}})

            data = json.loads(Path(store.data_file).read_text(encoding="utf-8"))
            self.assertEqual(data, [{"number": 1}])

    def test_invalid_json_is_reported_and_default_is_returned(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            Path(store.data_file).write_text("{invalid", encoding="utf-8")

            data = store.load_data()

            self.assertEqual(data, [])
            self.assertEqual(len(store.load_errors), 1)
            self.assertIn("quotes_data.json", store.load_errors[0])

    def test_archived_data_is_stored_separately(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            archived = [{"number": 7, "deleted_by": "admin"}]

            store.save_archived_data(archived)

            self.assertEqual(store.load_archived_data(), archived)
            self.assertTrue(Path(store.archive_file).exists())

    def test_audit_events_are_appended(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            store.append_audit_event({"action": "delete", "document_number": 1})
            store.append_audit_event({"action": "restore", "document_number": 1})

            self.assertEqual(
                store.load_audit_log(),
                [
                    {"action": "delete", "document_number": 1},
                    {"action": "restore", "document_number": 1},
                ],
            )

    def test_sqlite_is_primary_store_for_quotes(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)
            quotes = [{"number": 123, "status": "quote"}]

            store.save_data(quotes)
            Path(store.data_file).write_text("[]", encoding="utf-8")

            self.assertEqual(store.load_data(), quotes)
            self.assertTrue(Path(store.sqlite_file).exists())

    def test_file_lock_can_be_acquired_and_released(self):
        with tempfile.TemporaryDirectory() as directory:
            store = DataStore(directory)

            with store._file_lock(store.data_file):
                self.assertTrue(Path(f"{store.data_file}.lock").exists())


if __name__ == "__main__":
    unittest.main()
