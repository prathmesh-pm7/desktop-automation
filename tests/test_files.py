"""File safety tests. They only touch a temporary folder."""
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config
from ai.action_parser import PlanError
from automation import files
from core.assistant import Plan


class FileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root, self.outside = base / "root", base / "outside"
        for folder in (self.root / "app", self.root / "notes", self.outside):
            folder.mkdir(parents=True)
        for name in ("a.txt", "notes/b.txt", "app/main.py", ".env", "run.bat"):
            (self.root / name).write_text(name)
        for patcher in (patch.object(config, "APPROVED_FOLDERS", [self.root]),
                        patch.object(config, "APP_FOLDER", self.root / "app")):
            patcher.start()
            self.addCleanup(patcher.stop)
        files.cancel.clear()

    def test_paths_that_escape_or_are_protected_are_refused(self):
        for path in ("../outside", str(self.outside), "notes/../../outside",
                     ".env", ".git/config", "app/main.py", "a.txt:hidden",
                     "nul", "name. ", "\\\\server\\share"):
            with self.subTest(path=path), self.assertRaises(files.FileError):
                files.resolve(path)

    def test_link_out_of_the_folder_is_refused(self):
        try:
            (self.root / "link").symlink_to(self.outside, True)
        except OSError:
            self.skipTest("links need extra rights on this computer")
        with self.assertRaises(files.FileError):
            files.resolve("link/x.txt")

    def test_nothing_is_overwritten(self):
        for action in (lambda: files.copy_file("a.txt", "notes/b.txt"),
                       lambda: files.move_item("a.txt", "notes/b.txt"),
                       lambda: files.rename_item("a.txt", "run.bat"),
                       lambda: files.create_folder("notes")):
            with self.assertRaises(files.FileError):
                action()
        self.assertEqual((self.root / "notes/b.txt").read_text(), "notes/b.txt")
        self.assertEqual((self.root / "a.txt").read_text(), "a.txt")

    def test_copy_move_rename(self):
        files.create_folder("new")
        files.copy_file("a.txt", "new")
        files.rename_item("new/a.txt", "c.txt")
        files.move_item("new/c.txt", "notes")
        self.assertEqual((self.root / "notes/c.txt").read_text(), "a.txt")

    def test_protected_folders_cannot_be_moved(self):
        for path in ("", "app"):
            with self.assertRaises(files.FileError):
                files.move_item(path, "notes/x")

    def test_populated_folders_are_not_moved(self):
        with self.assertRaises(files.FileError):
            files.move_item("notes", "moved")
        self.assertTrue((self.root / "notes/b.txt").is_file())

    def test_root_can_be_opened(self):
        self.assertEqual(files.resolve(""), self.root)

    def test_no_approved_folder(self):
        with patch.object(config, "APPROVED_FOLDERS", []):
            with self.assertRaises(files.FileError):
                files.resolve("a.txt")

    def test_sensitive_names_are_protected(self):
        (self.root / "private.key").write_text("fake")
        (self.root / "settings.local.json").write_text("{}")
        with self.assertRaises(files.FileError):
            files.resolve("private.key")
        with self.assertRaises(files.FileError):
            files.resolve("settings.local.json")
        self.assertNotIn("private.key", files.find_files("", ""))
        self.assertNotIn("settings.local.json", files.find_files("", ""))

    def test_stopped_copy_leaves_no_partial_file(self):
        files.cancel.set()
        files.copy_file("a.txt", "copy.txt")
        self.assertFalse((self.root / "copy.txt").exists())

    def test_programs_are_not_opened(self):
        with patch("os.startfile", create=True) as start:
            with self.assertRaises(files.FileError):
                files.open_path("run.bat")
            files.open_path("a.txt")
        start.assert_called_once_with(self.root / "a.txt")

    def test_search_hides_names_from_groq(self):
        report = files.find_files("", "*.txt")
        self.assertIn("b.txt", report)
        self.assertNotIn("b.txt", report.summary)
        self.assertNotIn("main.py", files.find_files("", ""))
        self.assertNotIn(".env", files.find_files("env", ""))

    def test_plan_asks_before_changing_files(self):
        plan = Plan(json.dumps({"reply": "ok", "actions": [
            {"action": "create_folder", "path": "made"},
            {"action": "move_item", "source": "a.txt", "destination": "made"}]}))
        self.assertIn("Start this plan", plan.advance())
        plan.answer(True)
        self.assertIn("made", plan.advance())
        self.assertFalse((self.root / "made").exists())
        plan.answer(True)
        self.assertIn(str(Path("made", "a.txt")), plan.advance())
        plan.answer(False)
        self.assertTrue((self.root / "a.txt").exists())

    def test_plan_outside_folder_is_blocked(self):
        with self.assertRaises(PlanError):
            Plan(json.dumps({"reply": "ok", "actions": [
                {"action": "create_folder", "path": "../outside/x"}]}))


    def test_hardlinked_credential_is_hidden_and_blocked(self):
        alias = self.root / "alias.txt"
        try:
            os.link(self.root / ".env", alias)
        except OSError:
            self.skipTest("hard links unavailable")
        self.assertNotIn("alias.txt", files.find_files("", ""))
        for operation in (lambda: files.resolve("alias.txt"),
                          lambda: files.copy_file("alias.txt", "leaked.txt"),
                          lambda: files.move_item("alias.txt", "moved.txt")):
            with self.assertRaises(files.FileError):
                operation()
        self.assertFalse((self.root / "leaked.txt").exists())
        self.assertEqual(alias.read_text(), ".env")

    def test_windows_reparse_point_is_blocked(self):
        from types import SimpleNamespace
        info = SimpleNamespace(st_mode=stat.S_IFDIR, st_nlink=1,
                               st_file_attributes=getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
        with patch.object(Path, "lstat", return_value=info):
            self.assertTrue(files._link(self.root / "junction"))

    def test_credential_folders_and_names_are_blocked(self):
        for relative in (".ssh/config", ".aws/credentials", ".kube/config",
                         ".npmrc", "client_secret_test.json", "id_ed25519", "conin$"):
            with self.subTest(relative=relative), self.assertRaises(files.FileError):
                files.resolve(relative)

    def test_different_destination_after_approval_is_refused(self):
        p = Plan(json.dumps({"reply": "ok", "actions": [
            {"action": "copy_file", "source": "a.txt", "destination": "new"}]}))
        original = p.advance()
        (self.root / "new").mkdir()
        self.assertEqual(p.advance(), original)  # question is frozen
        p.answer(True)
        self.assertIn("failed", p.results[0])
        self.assertFalse((self.root / "new/a.txt").exists())

    def test_exact_destination_cannot_silently_become_folder(self):
        (self.root / "new").mkdir()
        for operation in (files.copy_file, files.move_item):
            with self.assertRaises(files.FileError):
                operation("a.txt", "new", exact_destination=str(self.root / "new"))
        self.assertFalse((self.root / "new/a.txt").exists())
        self.assertTrue((self.root / "a.txt").exists())

    def test_changed_source_link_after_approval_is_refused(self):
        p = Plan(json.dumps({"reply": "ok", "actions": [
            {"action": "copy_file", "source": "a.txt", "destination": "copied.txt"}]}))
        p.advance()
        try:
            os.link(self.root / "a.txt", self.root / "alias.txt")
        except OSError:
            self.skipTest("hard links unavailable")
        p.answer(True)
        self.assertIn("failed", p.results[0])
        self.assertFalse((self.root / "copied.txt").exists())

    def test_invalid_rename_targets_are_refused(self):
        for name in ("name. ", "nul", "COM¹.txt", "file\nname", ".env.production",
                     "private.key", "foo:bar"):
            with self.subTest(name=name), self.assertRaises(files.FileError):
                files.check_name(name)
