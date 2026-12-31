import unittest

from core.recent import RecentCommands
from ui.assistant_window import RECENT_SHORTCUTS


class RecentTests(unittest.TestCase):
    def test_three_unique_successful_commands_newest_first(self):
        recent = RecentCommands(RECENT_SHORTCUTS)
        for command in ("time", "system info", "open calculator", "open notepad", "TIME"):
            recent.record(command, successful_local=True)
        self.assertEqual(recent.commands, ["time", "open notepad", "open calculator"])
        recent.clear()
        self.assertEqual(recent.commands, [])

    def test_only_fixed_allowlist_and_successful_local_operations(self):
        recent = RecentCommands(RECENT_SHORTCUTS)
        for message, success in (
            ("open notepad", False), ("ai: time", True), ("open https://x.test/?key=secret", True),
            ("find private.pdf", True), ("find *.pdf", True), ("open file private.txt", True),
            ("time\nopen calculator", True), ("open project secret", True),
        ):
            recent.record(message, successful_local=success)
        self.assertEqual(recent.commands, [])
        recent.record("open file explorer", successful_local=True)
        self.assertEqual(recent.commands, ["open file explorer"])

    def test_new_instance_does_not_restore_from_disk(self):
        first = RecentCommands(RECENT_SHORTCUTS)
        first.record("time", successful_local=True)
        self.assertEqual(RecentCommands(RECENT_SHORTCUTS).commands, [])
