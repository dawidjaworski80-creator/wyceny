from typing import Any, Callable, Dict, List


class NumberingService:
    def __init__(
        self,
        settings: Dict[str, Any],
        records: List[Dict[str, Any]],
        save_settings: Callable[[], None],
    ):
        self.settings = settings
        self.records = records
        self.save_settings = save_settings

    def next_quote_number(self) -> int:
        starting_number = int(self.settings.get("Starting_Quote_No", 1))
        quote_numbers = [
            int(quote["number"])
            for quote in self.records
            if quote.get("status", "quote") != "order"
        ]
        for record in self.records:
            try:
                quote_numbers.append(int(record["quote_number"]))
            except (KeyError, TypeError, ValueError):
                continue
        try:
            quote_numbers.append(int(self.settings.get("Last_Quote_No", 0)))
        except (TypeError, ValueError):
            pass
        if not quote_numbers:
            return starting_number
        return max(starting_number, max(quote_numbers) + 1)

    def remember_quote_number(self, number: Any):
        try:
            number = int(number)
            if number <= int(self.settings.get("Last_Quote_No", 0) or 0):
                return
        except (TypeError, ValueError):
            return
        self.settings["Last_Quote_No"] = number
        try:
            self.save_settings()
        except OSError:
            pass

    def next_order_number(self) -> int:
        starting_number = int(self.settings.get("Starting_Order_No", 1))
        order_numbers = [
            int(order["number"])
            for order in self.records
            if order.get("status") == "order"
        ]
        try:
            order_numbers.append(int(self.settings.get("Last_Order_No", 0)))
        except (TypeError, ValueError):
            pass
        if not order_numbers:
            return starting_number
        return max(starting_number, max(order_numbers) + 1)

    def remember_order_number(self, number: Any):
        try:
            number = int(number)
            if number <= int(self.settings.get("Last_Order_No", 0) or 0):
                return
        except (TypeError, ValueError):
            return
        self.settings["Last_Order_No"] = number
        self.save_settings()

    def next_delivery_note_number(self) -> int:
        starting_number = int(self.settings.get("Starting_Delivery_Note_No", 1))
        existing_numbers = []
        for order in self.records:
            if order.get("status") != "order":
                continue
            note_number = order.get("delivery_note_number")
            if note_number is not None:
                try:
                    existing_numbers.append(int(note_number))
                except (TypeError, ValueError):
                    continue
        if not existing_numbers:
            return starting_number
        return max(starting_number, max(existing_numbers) + 1)
