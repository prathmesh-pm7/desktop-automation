"""Regression coverage for long-lived chat and idle scheduling."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import config
import main
from core.history import (VISIBLE_INDICES, VISIBLE_LINES, SAVED_CHARS,
                          retention_excess, read_saved_excerpt, saved_excerpt)
from tools.simulate_daily import simulate


class HistoryTests(unittest.TestCase):
    def test_visible_limits(self):
        self.assertEqual(retention_excess(VISIBLE_INDICES, VISIBLE_LINES), (0, 0))
        self.assertEqual(retention_excess(VISIBLE_INDICES + 1, VISIBLE_LINES + 2), (1, 2))

    def test_saved_utf8_tail_across_split_codepoint(self):
        text = "a" * 50000 + "✨🚀" * 14000 + "x"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.txt"
            path.write_text(text, encoding="utf-8")
            self.assertEqual(read_saved_excerpt(path), text[-SAVED_CHARS:])
            self.assertEqual(saved_excerpt(text), text[-SAVED_CHARS:])
            self.assertEqual(len(read_saved_excerpt(path)), SAVED_CHARS)

    def test_small_invalid_utf8_is_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.txt"
            path.write_bytes(b"abc\xff")
            with self.assertRaises(UnicodeError):
                read_saved_excerpt(path)

    def test_synthetic_daily_use_smoke(self):
        result = simulate(days=31, checkpoint_days=14)
        self.assertEqual(result["counts"]["days"], 31)
        self.assertEqual(result["first_phase"]["counts"]["days"], 14)
        self.assertEqual(result["additional_phase"]["counts"]["days"], 17)
        self.assertGreater(result["additional_phase"]["fixture_files_end"],
                           result["additional_phase"]["fixture_files_start"])
        self.assertGreater(result["counts"]["completed_actions"], 0)
        self.assertGreater(result["counts"]["approval_declined"], 0)
        self.assertGreater(result["counts"]["changed_destination_blocked"], 0)
        self.assertGreater(result["counts"]["mock_ai_outage_failures"], 0)
        self.assertGreater(result["counts"]["trim_events"], 0)
        self.assertEqual(result["actual_external_launches_or_network_calls"], 0)
        self.assertLessEqual(result["transcript"]["bounded_peak_text_chars"], VISIBLE_INDICES)
        self.assertLessEqual(result["transcript"]["bounded_peak_lines"], VISIBLE_LINES)


class HotkeyPollingTests(unittest.TestCase):
    def test_active_and_collapsed_intervals(self):
        self.assertEqual(main.hotkey_poll_ms(True), config.POLL_MS)
        self.assertGreater(main.hotkey_poll_ms(False), config.POLL_MS)
        self.assertLessEqual(main.hotkey_poll_ms(False), 300)

    def test_poll_only_if_registration_succeeds(self):
        for registered in (False, True):
            with self.subTest(registered=registered):
                root, window, hotkey = Mock(), Mock(), Mock()
                window.expanded = False
                hotkey.start.return_value = registered
                with patch.object(main.tk, "Tk", return_value=root), patch.object(
                        main, "AssistantWindow", return_value=window), patch.object(
                        main, "GlobalHotkey", return_value=hotkey):
                    main.main()
                if registered:
                    self.assertEqual(root.after.call_args.args[0], config.HOTKEY_IDLE_POLL_MS)
                    # Subsequent timer callback sees the new expanded state.
                    window.expanded = True
                    root.after.call_args.args[1]()
                    self.assertEqual(root.after.call_args.args[0], config.POLL_MS)
                else:
                    root.after.assert_not_called()
                hotkey.stop.assert_called_once()
