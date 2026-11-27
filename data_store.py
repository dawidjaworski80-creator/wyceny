import hashlib
import hmac
import json
import os
import re
import sys
from typing import Any, Dict, List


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
    def __init__(self, base_dir: str = None):
        if getattr(sys, "frozen", False):
            default_dir = os.path.dirname(sys.executable)
        else:
            default_dir = os.path.dirname(os.path.abspath(__file__))
        self.base_dir = base_dir or default_dir
        self.settings_file = os.path.join(self.base_dir, "cnc_settings.json")
        self.data_folder_error = ""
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
        self.customers_file = os.path.join(directory, "customers_data.json")
        self.suppliers_file = os.path.join(directory, "suppliers_data.json")
        self.users_file = os.path.join(directory, "users_data.json")

    def load_users(self) -> Dict[str, Dict[str, str]]:
        users = self._load_json(self.users_file, {})
        return users if isinstance(users, dict) else {}

    def save_users(self, users: Dict[str, Dict[str, str]]):
        self._save_json(self.users_file, users)

    def _load_json(self, file_path: str, default: Any):
        if os.path.exists(file_path):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return default
        return default

    def _save_json(self, file_path: str, data: Any):
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def load_data(self) -> List[Dict[str, Any]]:
        return self._load_json(self.data_file, [])

    def save_data(self, quotes: List[Dict[str, Any]]):
        self._save_json(self.data_file, quotes)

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
        saved = self._load_json(self.settings_file, {})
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
        self._save_json(self.settings_file, settings)

    def load_customers(self) -> Dict[str, Dict[str, str]]:
        return self._load_json(self.customers_file, {})

    def save_customers(self, customers: Dict[str, Dict[str, str]]):
        self._save_json(self.customers_file, customers)

    def load_suppliers(self) -> Dict[str, Dict[str, str]]:
        suppliers = self._load_json(self.suppliers_file, [])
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
        self._save_json(
            self.suppliers_file,
            dict(sorted(normalized.items(), key=lambda item: item[0].casefold())),
        )
