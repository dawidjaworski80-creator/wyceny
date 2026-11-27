import unittest

from archive_service import (
    create_archived_record,
    has_active_record_with_same_number,
    restore_archived_record,
)


class ArchiveServiceTests(unittest.TestCase):
    def test_archived_record_keeps_data_and_adds_metadata(self):
        record = {"number": 12, "status": "quote", "name": "Test"}

        archived = create_archived_record(
            record,
            "admin",
            deleted_at="2026-11-06T18:00:00",
        )

        self.assertEqual(archived["deleted_by"], "admin")
        self.assertEqual(archived["deleted_at"], "2026-11-06T18:00:00")
        self.assertEqual(record, {"number": 12, "status": "quote", "name": "Test"})

    def test_restore_removes_archive_metadata(self):
        archived = {
            "number": 12,
            "status": "quote",
            "deleted_at": "2026-11-06T18:00:00",
            "deleted_by": "admin",
        }

        self.assertEqual(
            restore_archived_record(archived),
            {"number": 12, "status": "quote"},
        )

    def test_active_duplicate_is_detected_by_status_and_number(self):
        archived = {"number": 12, "status": "order"}
        active_records = [{"number": 12, "status": "quote"}]

        self.assertFalse(has_active_record_with_same_number(archived, active_records))
        self.assertTrue(
            has_active_record_with_same_number(
                archived,
                [*active_records, {"number": 12, "status": "order"}],
            )
        )


if __name__ == "__main__":
    unittest.main()
