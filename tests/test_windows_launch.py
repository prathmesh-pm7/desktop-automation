"""Test portable DLL search behavior without starting an external process."""
import ctypes
import sys
import unittest
from unittest.mock import Mock, patch

from automation.windows_launch import normal_dll_lookup


class WindowsLaunchTests(unittest.TestCase):
    def test_source_mode_does_not_change_windows_lookup(self):
        with patch.object(sys, "frozen", False, create=True), patch.object(
                sys, "platform", "win32"), patch.object(ctypes, "windll", create=True) as win:
            with normal_dll_lookup():
                pass
            self.assertFalse(win.called)

    def test_frozen_mode_restores_lookup_after_error(self):
        api = Mock()
        api.kernel32.SetDllDirectoryW.return_value = True
        with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "_MEIPASS", r"C:\Iris\_internal", create=True), patch.object(
                sys, "platform", "win32"), patch.object(ctypes, "windll", api, create=True):
            with self.assertRaisesRegex(ValueError, "synthetic"):
                with normal_dll_lookup():
                    api.kernel32.SetDllDirectoryW.assert_called_once_with(None)
                    raise ValueError("synthetic")
            self.assertEqual(api.kernel32.SetDllDirectoryW.call_args.args,
                             (r"C:\Iris\_internal",))
            self.assertEqual(api.kernel32.SetDllDirectoryW.call_count, 2)

    def test_failed_reset_does_not_launch(self):
        api = Mock()
        api.kernel32.SetDllDirectoryW.return_value = False
        with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "platform", "win32"), patch.object(ctypes, "windll", api, create=True):
            with self.assertRaises(OSError):
                with normal_dll_lookup():
                    self.fail("External launch must be refused")
