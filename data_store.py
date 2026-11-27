import hashlib
import hmac
import json
import logging
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import time
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, List


logger = logging.getLogger(__name__)

try:
    import msvcrt
except ImportError:
    msvcrt = None
    import fcntl


def clean_address(value: Any) -> str:
    """Replace tabs/control characters (shown as boxes in documents) with plain text."""
    text = str(value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"[^\n\x20-\uFFFF]", "", text)
    text = re.sub(r" +,", ",", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


PASSWORD_ITERATIONS = 200_000
CURRENCY_SYMBOLS = {
    "GBP": "\u00a3",
    "USD": "$",
    "EUR": "\u20ac",
}


def get_currency_symbol(settings: Dict[str, Any]) -> str:
    currency_code = str(settings.get("Currency_Code", "GBP")).upper()
    return CURRENCY_SYMBOLS.get(currency_code, CURRENCY_SYMBOLS["GBP"])


def format_currency(amount: Any, settings: Dict[str, Any]) -> str:
    return f"{get_currency_symbol(settings)}{float(amount):,.2f}"


def make_password_record(password: str) -> Dict[str, Any]:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return {
        "salt": salt.hex(),
        "hash": digest.hex(),
        "iterations": PASSWORD_ITERATIONS,
    }


def verify_password(record: Dict[str, Any], password: str) -> bool:
    try:
        salt = bytes.fromhex(record["salt"])
        expected = bytes.fromhex(record["hash"])
        iterations = int(record.get("iterations", PASSWORD_ITERATIONS))
    except (KeyError, TypeError, ValueError):
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(digest, expected)


class DataStore:
    BACKUP_RETENTION = 10

    def __init__(self, base_dir: str = None):
        if getattr(sys, "frozen", False):
            default_dir = os.path.dirname(sys.executable)
        else:
            default_dir = os.path.dirname(os.path.abspath(__file__))
        self.base_dir = base_dir or default_dir
        self.settings_file = os.path.join(self.base_dir, "cnc_settings.json")
        self.settings_sqlite_file = os.path.join(self.base_dir, "wyceny.sqlite3")
        self.data_folder_error = ""
        self.load_errors: List[str] = []
        self.set_data_folder("")

    def set_data_folder(self, folder: str):
        """Point the quotes, customers and suppliers files at folder (empty = app folder)."""
        folder = str(folder or "").strip()
        self.data_folder_error = ""
        if folder and not os.path.isdir(folder):
            self.data_folder_error = f"Data folder is not available: {folder}"
            folder = ""
        directory = folder or self.base_dir
        self.data_file = os.path.join(directory, "quotes_data.json")
        self.archive_file = os.path.join(directory, "quotes_archive.json")
        self.audit_file = os.path.join(directory, "audit_log.json")
        self.customers_file = os.path.join(directory, "customers_data.json")
        self.suppliers_file = os.path.join(directory, "suppliers_data.json")
        self.users_file = os.path.join(directory, "users_data.json")
        self.sqlite_file = os.path.join(directory, "wyceny.sqlite3")
        self._initialize_sqlite()

    def _initialize_sqlite(self):
        with self._sqlite_connection(self.sqlite_file) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS json_records (
                    collection TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (collection, record_key)
                )
                """
            )
        if self.settings_sqlite_file != self.sqlite_file:
            with self._sqlite_connection(self.settings_sqlite_file) as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS json_records (
                        collection TEXT NOT NULL,
                        record_key TEXT NOT NULL,
                        payload TEXT NOT NULL,
                        PRIMARY KEY (collection, record_key)
                    )
                    """
                )

    @contextmanager
    def _sqlite_connection(self, database_file):
        connection = sqlite3.connect(database_file)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def _load_collection(self, collection: str, legacy_file: str, default: Any):
        database_file = (
            self.settings_sqlite_file
            if collection == "settings"
            else self.sqlite_file
        )
        with self._sqlite_connection(database_file) as connection:
            rows = connection.execute(
                "SELECT record_key, payload FROM json_records "
                "WHERE collection = ? ORDER BY record_key",
                (collection,),
            ).fetchall()
        if rows:
            try:
                if len(rows) == 1 and rows[0][0] == "main":
                    return json.loads(rows[0][1])
                return [json.loads(payload) for _, payload in rows]
            except json.JSONDecodeError as exc:
                error = f"Invalid SQLite payload in collection {collection}: {exc}"
                self.load_errors.append(error)
                logger.warning("%s", error)
                return default

        legacy_data = self._load_json(legacy_file, default)
        self._replace_collection(collection, legacy_data)
        return legacy_data

    def _replace_collection(self, collection: str, data: Any):
        payload = json.dumps(data, ensure_ascii=False)
        if isinstance(data, list):
            records = [
                (collection, str(index), json.dumps(item, ensure_ascii=False))
                for index, item in enumerate(data)
            ]
        else:
            records = [(collection, "main", payload)]
        database_file = (
            self.settings_sqlite_file
            if collection == "settings"
            else self.sqlite_file
        )
        with self._sqlite_connection(database_file) as connection:
            connection.execute(
                "DELETE FROM json_records WHERE collection = ?",
                (collection,),
            )
            connection.executemany(
                "INSERT INTO json_records (collection, record_key, payload) "
                "VALUES (?, ?, ?)",
                records,
            )

    def _save_collection(self, collection: str, legacy_file: str, data: Any):
        json.dumps(data, ensure_ascii=False)
        self._replace_collection(collection, data)
        self._save_json(legacy_file, data)

    def load_users(self) -> Dict[str, Dict[str, str]]:
        users = self._load_collection("users", self.users_file, {})
        return users if isinstance(users, dict) else {}

    def save_users(self, users: Dict[str, Dict[str, str]]):
        self._save_collection("users", self.users_file, users)

    def _load_json(self, file_path: str, default: Any):
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except json.JSONDecodeError as exc:
                error = (
                    f"{os.path.basename(file_path)} is not valid JSON "
                    f"(line {exc.lineno}, column {exc.colno})."
                )
                self.load_errors.append(error)
                logger.warning("%s: %s", error, exc)
                return default
            except (OSError, UnicodeError) as exc:
                error = f"Could not read {os.path.basename(file_path)}: {exc}"
                self.load_errors.append(error)
                logger.warning("%s", error, exc_info=True)
                return default
        return default

    def _save_json(self, file_path: str, data: Any):
        directory = os.path.dirname(file_path) or "."
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=directory,
                prefix=f".{os.path.basename(file_path)}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name
                json.dump(data, temporary_file, indent=4, ensure_ascii=False)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            with self._file_lock(file_path):
                if os.path.exists(file_path):
                    shutil.copy2(file_path, f"{file_path}.bak")
                    self._create_historical_backup(file_path)
                os.replace(temporary_path, file_path)
                temporary_path = None
        finally:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    pass

    @classmethod
    def _create_historical_backup(cls, file_path: str):
        directory = os.path.dirname(file_path) or "."
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        backup_path = os.path.join(
            directory,
            f"{os.path.basename(file_path)}.{timestamp}.bak",
        )
        shutil.copy2(file_path, backup_path)
        prefix = f"{os.path.basename(file_path)}."
        backups = [
            os.path.join(directory, name)
            for name in os.listdir(directory)
            if (
                name.startswith(prefix)
                and name.endswith(".bak")
                and name != f"{os.path.basename(file_path)}.bak"
            )
        ]
        backups.sort(key=os.path.getmtime, reverse=True)
        for old_backup in backups[cls.BACKUP_RETENTION:]:
            try:
                os.remove(old_backup)
            except OSError:
                pass

    @staticmethod
    @contextmanager
    def _file_lock(file_path: str, timeout: float = 10.0):
        lock_path = f"{file_path}.lock"
        lock_file = open(lock_path, "a+b")
        try:
            lock_file.seek(0)
            if os.path.getsize(lock_path) == 0:
                lock_file.write(b"0")
                lock_file.flush()
            lock_file.seek(0)
            deadline = time.monotonic() + timeout
            while True:
                try:
                    if msvcrt is not None:
                        msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except (BlockingIOError, OSError):
                    if time.monotonic() >= deadline:
                        raise TimeoutError(
                            f"Timed out waiting to write {os.path.basename(file_path)}."
                        )
                    time.sleep(0.05)
            try:
                yield
            finally:
                if msvcrt is not None:
                    lock_file.seek(0)
                    msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
        finally:
            lock_file.close()

    def load_data(self) -> List[Dict[str, Any]]:
        return self._load_collection("quotes", self.data_file, [])

    def save_data(self, quotes: List[Dict[str, Any]]):
        self._save_collection("quotes", self.data_file, quotes)

    def load_archived_data(self) -> List[Dict[str, Any]]:
        archived = self._load_collection("archive", self.archive_file, [])
        return archived if isinstance(archived, list) else []

    def save_archived_data(self, quotes: List[Dict[str, Any]]):
        self._save_collection("archive", self.archive_file, quotes)

    def load_audit_log(self) -> List[Dict[str, Any]]:
        entries = self._load_collection("audit", self.audit_file, [])
        return entries if isinstance(entries, list) else []

    def append_audit_event(self, event: Dict[str, Any]):
        entries = self.load_audit_log()
        entries.append(event)
        self._save_collection("audit", self.audit_file, entries)

    def load_settings(self) -> Dict[str, Any]:
        default_rates = {
            "Turning": 50.0,
            "Milling": 55.0,
            "Phosphate": 30.0,
            "Blasting": 25.0,
            "VAT_Rate": 20.0,
            "Currency_Code": "GBP",
            "Starting_Quote_No": 1,
            "Starting_Order_No": 1,
            "Starting_Delivery_Note_No": 1,
            "Last_Order_No": 0,
            "Software_End_Date": "",
            "Company_Name": "247 Machining Services Ltd.",
            "Company_Address": "Aberdeenshire",
            "Company_Postcode": "AB21 0TZ",
            "Company_Reg_No": "",
            "VAT_Reg_No": "",
            "Company_Phone_Landline": "",
            "Company_Phone_Mobile": "",
            "Excel_Templates": {
                "quote": os.path.join(self.base_dir, "templates", "quote.xlsx"),
                "delivery_note": os.path.join(
                    self.base_dir, "templates", "delivery_note.xlsx"
                ),
                "job_card": os.path.join(self.base_dir, "templates", "job_card.xlsx"),
            },
        }
        saved = self._load_collection("settings", self.settings_file, {})
        default_templates = default_rates["Excel_Templates"]
        default_rates.update(saved)
        saved_templates = saved.get("Excel_Templates", {})
        if isinstance(saved_templates, dict):
            default_rates["Excel_Templates"] = {
                **default_templates,
                **saved_templates,
            }
        else:
            default_rates["Excel_Templates"] = default_templates
        self.set_data_folder(default_rates.get("Data_Folder", ""))
        return default_rates

    def save_settings(self, settings: Dict[str, Any]):
        self._save_collection("settings", self.settings_file, settings)

    def load_customers(self) -> Dict[str, Dict[str, str]]:
        customers = self._load_collection("customers", self.customers_file, {})
        return customers if isinstance(customers, dict) else {}

    def save_customers(self, customers: Dict[str, Dict[str, str]]):
        self._save_collection("customers", self.customers_file, customers)

    def load_suppliers(self) -> Dict[str, Dict[str, str]]:
        suppliers = self._load_collection("suppliers", self.suppliers_file, [])
        normalized: Dict[str, Dict[str, str]] = {}
        if isinstance(suppliers, list):
            for supplier in suppliers:
                name = str(supplier).strip()
                if name:
                    normalized[name] = {"address": "", "contact": ""}
        elif isinstance(suppliers, dict):
            for raw_name, details in suppliers.items():
                name = str(raw_name).strip()
                if not name:
                    continue
                if isinstance(details, dict):
                    normalized[name] = {
                        "address": str(details.get("address", "")),
                        "contact": str(details.get("contact", "")),
                    }
                else:
                    normalized[name] = {"address": "", "contact": ""}
        return dict(sorted(normalized.items(), key=lambda item: item[0].casefold()))

    def save_suppliers(self, suppliers: Dict[str, Dict[str, str]]):
        normalized = {
            name.strip(): {
                "address": str(details.get("address", "")),
                "contact": str(details.get("contact", "")),
            }
            for name, details in suppliers.items()
            if name.strip()
        }
        self._save_collection(
            "suppliers",
            self.suppliers_file,
            dict(sorted(normalized.items(), key=lambda item: item[0].casefold())),
        )
