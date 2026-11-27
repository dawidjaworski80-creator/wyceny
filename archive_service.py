from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, Iterable


def create_archived_record(
    record: Dict[str, Any],
    deleted_by: str,
    deleted_at: str = None,
) -> Dict[str, Any]:
    archived_record = deepcopy(record)
    archived_record["deleted_at"] = deleted_at or datetime.now().isoformat(timespec="seconds")
    archived_record["deleted_by"] = deleted_by
    return archived_record


def restore_archived_record(record: Dict[str, Any]) -> Dict[str, Any]:
    restored_record = deepcopy(record)
    restored_record.pop("deleted_at", None)
    restored_record.pop("deleted_by", None)
    return restored_record


def has_active_record_with_same_number(
    archived_record: Dict[str, Any],
    active_records: Iterable[Dict[str, Any]],
) -> bool:
    record_number = archived_record.get("number")
    record_status = archived_record.get("status", "quote")
    return any(
        record.get("number") == record_number
        and record.get("status", "quote") == record_status
        for record in active_records
    )
