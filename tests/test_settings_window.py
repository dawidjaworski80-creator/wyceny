import tkinter as tk
import unittest
from unittest.mock import Mock

from app import CncQuotesApp


class SettingsWindowTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display is unavailable: {exc}")
        self.root.geometry("1x1+0+0")
        self.app = CncQuotesApp.__new__(CncQuotesApp)
        self.app.root = self.root
        self.app.settings = {}

    def tearDown(self):
        self.root.destroy()

    def test_links_and_stats_buttons_are_created_and_work(self):
        self.app.open_order_stats = Mock()
        self.app.open_settings_window()
        self.root.update()
        settings = self.root.winfo_children()[0]
        tools = next(
            widget for widget in settings.winfo_children()
            if isinstance(widget, tk.LabelFrame) and widget.cget("text") == "More Settings"
        )
        buttons = {widget.cget("text"): widget for widget in tools.winfo_children()}
        self.assertEqual(
            set(buttons),
            {"Links", "Rates", "Finance", "Stats", "Archive", "Audit Log",
             "Company Details", "Excel Templates"},
        )
        for button in buttons.values():
            self.assertTrue(button.winfo_ismapped())
            self.assertLessEqual(
                button.winfo_rooty() - settings.winfo_rooty() + button.winfo_height(),
                settings.winfo_height(),
            )

        buttons["Stats"].invoke()
        self.app.open_order_stats.assert_called_once_with(parent=settings)

        buttons["Links"].invoke()
        self.root.update()
        links = next(
            widget for widget in settings.winfo_children()
            if isinstance(widget, tk.Toplevel) and widget.title() == "Links"
        )
        labels = [
            widget.cget("text") for widget in links.winfo_children()
            if isinstance(widget, tk.Label)
        ]
        self.assertIn("Schedule Database (.json):", labels)
        self.assertTrue(any(
            isinstance(widget, tk.Button)
            and widget.cget("text") == "Save"
            and widget.winfo_ismapped()
            for widget in links.winfo_children()
        ))


if __name__ == "__main__":
    unittest.main()
