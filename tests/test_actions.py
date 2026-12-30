"""Run with: python -m unittest   (no internet or API key needed)"""
import json
import os
import unittest
from unittest.mock import patch

from ai.action_parser import PlanError
import config
from core.assistant import Plan


def plan(*actions):
    return Plan(json.dumps({"reply": "ok", "actions": list(actions)}))


def web(url):
    return {"action": "open_website", "url": url}


class UnsafeInputTests(unittest.TestCase):
    def test_bad_addresses_are_refused(self):
        for url in ("file:///C:/Windows/notepad.exe", r"C:\Windows\notepad.exe",
                    "javascript:alert(1)", "ms-settings:", "python.org",
                    "https://", "https://google.com@evil.example",
                    "https://exa mple.com", "https://a.com:99999",
                    "http://[bad", r"https://a.com\@b.com"):
            with self.subTest(url=url), self.assertRaises(PlanError):
                plan(web(url))

    def test_bad_plans_are_refused(self):
        for actions in ([{"action": "delete_files"}], ["get_time"],
                        [{"action": "get_time", "extra": "x"}],
                        [{"action": "open_website"}], [web(5)],
                        [{"action": "get_time"}] * 6):
            with self.subTest(actions=actions), self.assertRaises(PlanError):
                plan(*actions)
        for raw in ("not json", "[]", '{"reply": "x"}'):
            with self.subTest(raw=raw), self.assertRaises(PlanError):
                Plan(raw)


@patch("webbrowser.open", return_value=True)
class ApprovalTests(unittest.TestCase):
    def test_website_waits_for_approval(self, browser):
        p = plan(web("https://python.org"))
        self.assertEqual(p.advance(), "Open https://python.org?")
        browser.assert_not_called()
        p.answer(True)
        p.answer(True)  # double click
        browser.assert_called_once_with("https://python.org")

    def test_cancel_runs_nothing(self, browser):
        p = plan(web("https://python.org"))
        p.advance()
        p.answer(False)
        browser.assert_not_called()
        self.assertEqual(p.results, ["Cancelled: open_website"])

    def test_safe_action_runs_at_once(self, browser):
        p = plan({"action": "get_time"})
        self.assertIsNone(p.advance())
        self.assertTrue(p.results[0].startswith("It is "))

    def test_unsolicited_and_double_approval_refused(self, browser):
        p = plan(web("https://a.com"), web("https://b.com"))
        p.answer(True)
        browser.assert_not_called()
        self.assertIn("Start this plan", p.advance())
        p.answer(True)
        p.advance()
        p.answer(True)
        p.answer(True)
        browser.assert_called_once_with("https://a.com")
        p.advance()
        p.answer(False)
        browser.assert_called_once()

    def test_truthy_non_boolean_is_not_approval(self, browser):
        p = plan(web("https://a.com"))
        p.advance()
        p.answer("true")
        browser.assert_not_called()
        self.assertIn("Cancelled", p.results[0])

    def test_duplicates_run_once(self, browser):
        p = plan(web("https://a.com"), web("https://a.com"))
        self.assertEqual(len(p.pending), 1)


@patch("os.path.isdir", return_value=True)
@patch("os.path.isfile", return_value=True)
@patch("subprocess.Popen")
class LaunchTests(unittest.TestCase):
    def test_unlisted_names_are_refused(self, popen, *_):
        for item in ({"action": "open_app", "app": "cmd"},
                     {"action": "open_app", "app": r"C:\Windows\System32\cmd.exe"},
                     {"action": "open_project", "project": r"C:\Windows"}):
            with self.subTest(item=item), self.assertRaises(PlanError):
                plan(item)
        popen.assert_not_called()

    @patch.dict(config.PROJECTS, {"task manager": "C:/ExampleProject"})
    def test_every_launch_asks_first(self, popen, *_):
        p = plan({"action": "open_app", "app": "notepad"},
                 {"action": "open_project", "project": "task manager"})
        self.assertIn("Start this plan", p.advance())
        p.answer(True)
        self.assertEqual(p.advance(), "Open notepad?")
        popen.assert_not_called()
        p.answer(True)
        self.assertIn("task manager", p.advance())
        self.assertEqual(popen.call_count, 1)
        p.answer(True)
        self.assertEqual(popen.call_count, 2)
        self.assertFalse(popen.call_args.kwargs["shell"])

    def test_launch_does_not_inherit_api_keys(self, popen, *_):
        from automation.applications import open_app
        with patch.dict(os.environ, {"GROQ_API_KEY": "fake", "OPENAI_API_KEY": "fake",
                                     "GITHUB_TOKEN": "fake", "DATABASE_URL": "fake",
                                     "USERPROFILE": "example"}):
            open_app("notepad")
        env = popen.call_args.kwargs["env"]
        for key in ("GROQ_API_KEY", "OPENAI_API_KEY", "GITHUB_TOKEN", "DATABASE_URL"):
            self.assertNotIn(key, env)
        self.assertEqual(env["USERPROFILE"], "example")
        self.assertFalse(popen.call_args.kwargs["shell"])

    def test_missing_app_is_reported(self, popen, isfile, isdir):
        isfile.return_value = False
        p = plan({"action": "open_app", "app": "paint"})
        p.advance()
        p.answer(True)
        self.assertIn("couldn't find paint", p.results[0])
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
