"""Daily shortcuts only prepare explicitly supported, local commands."""
import unittest
from unittest.mock import Mock

from ai.offline import offline_plan
from core.assistant import Plan
from ui.assistant_window import SHORTCUTS
from ui.command_input import CommandInput


class ShortcutTests(unittest.TestCase):
    def test_all_shortcuts_are_locally_parsed(self):
        for label, command in SHORTCUTS:
            with self.subTest(label=label):
                plan = Plan(offline_plan(command))
                self.assertIsNotNone(plan)

    def test_prefill_does_not_execute_or_replace_draft(self):
        input_box = Mock(spec=CommandInput)
        input_box.enabled = True
        input_box.entry = Mock()
        input_box.entry.get.return_value = ""
        self.assertTrue(CommandInput.prefill(input_box, "open calculator"))
        input_box.entry.insert.assert_called_once_with("1.0", "open calculator")
        input_box.entry.mark_set.assert_called_once_with("insert", "end-1c")
        input_box.submit.assert_not_called()
        input_box.entry.reset_mock()
        input_box.entry.get.return_value = "my draft"
        self.assertFalse(CommandInput.prefill(input_box, "time"))
        input_box.entry.delete.assert_not_called()
        input_box.entry.insert.assert_not_called()
        input_box.submit.assert_not_called()

    def test_prefill_is_blocked_while_approval_or_reply_pending(self):
        input_box = Mock(spec=CommandInput)
        input_box.enabled = False
        input_box.entry = Mock()
        self.assertFalse(CommandInput.prefill(input_box, "open notepad"))
        input_box.entry.insert.assert_not_called()
        input_box.submit.assert_not_called()
