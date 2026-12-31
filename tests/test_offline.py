import unittest
from unittest.mock import patch

from ai.offline import offline_plan
from ai.action_parser import PlanError
from core.assistant import Plan


class OfflineTests(unittest.TestCase):
    def test_time_and_help_without_groq(self):
        plan = Plan(offline_plan("What time is it?"))
        self.assertIsNone(plan.advance())
        self.assertTrue(plan.results[0].startswith("It is "))
        self.assertIn("Local commands", Plan(offline_plan("Help")).reply)

    def test_file_commands(self):
        import json
        for command, expected in [
            ("open folder Notes", "open_path"), ("open file my notes.txt", "open_path"),
            ("open file explorer", "open_app"), ("open file explorer.txt", "open_path"),
            ("copy a.txt to My Files", "copy_file"), ("move a to b", "move_item"),
            ("rename a to b", "rename_item"), ("find *.pdf", "find_files"),
            ("create folder Docs", "create_folder")
        ]:
            self.assertEqual(json.loads(offline_plan(command))["actions"][0]["action"], expected)
        self.assertIsNone(offline_plan("copy a to b to c"))
        self.assertIsNone(offline_plan("time\nunknown"))

    def test_review_cancel(self):
        plan = Plan(offline_plan("time\nopen notepad"))
        self.assertIn("notepad", plan.advance())
        self.assertFalse(plan.results)
        plan.answer(False)
        self.assertIsNone(plan.advance())
        self.assertEqual(plan.results, ["Cancelled: plan"])

    def test_system_info(self):
        plan = Plan(offline_plan("system info"))
        self.assertIsNone(plan.advance())
        self.assertIn("Logical CPU count", plan.results[0])

    @patch("webbrowser.open", return_value=True)
    def test_website_must_be_approved(self, browser):
        plan = Plan(offline_plan("open https://example.com"))
        self.assertIsNotNone(plan.advance())
        browser.assert_not_called()
        plan.answer(False)
        browser.assert_not_called()

    def test_unknown_and_unsafe_requests(self):
        self.assertIsNone(offline_plan("run an arbitrary command"))
        with self.assertRaises(PlanError):
            Plan(offline_plan("open https://trusted.example@unsafe.example"))


if __name__ == "__main__":
    unittest.main()
