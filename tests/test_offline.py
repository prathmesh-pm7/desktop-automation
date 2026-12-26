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
