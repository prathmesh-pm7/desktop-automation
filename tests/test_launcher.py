import sys
import time
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "Windows launcher")
class LauncherTests(unittest.TestCase):
    def test_entry_point(self):
        import main
        from ui.dock import bounds
        windows = []
        original = main.AssistantWindow
        errors = []

        def build(root):
            root.report_callback_exception = lambda kind, exc, tb: errors.append(exc)
            window = original(root)
            windows.append(window)
            return window

        def exercise(root):
            w = windows[0]

            def wait(predicate):
                deadline = time.monotonic() + 6
                while time.monotonic() < deadline:
                    root.update()
                    if errors:
                        raise errors[0]
                    if predicate():
                        return
                    time.sleep(.02)
                self.fail("Launcher timed out")

            try:
                root.update()
                self.assertEqual(main.config.HOTKEY_KEY, ord("J"))
                self.assertEqual(main.config.HOTKEY_LABEL, "Ctrl+Alt+J")
                left, _, right, bottom = bounds(root)
                self.assertLess(root.winfo_y() + root.winfo_height(), bottom)
                self.assertAlmostEqual(root.winfo_x() + root.winfo_width()/2,
                                       (left+right)/2, delta=2)
                self.assertAlmostEqual(root.attributes("-alpha"), .76, delta=.01)
                self.assertTrue(root.attributes("-transparentcolor"))
                self.assertFalse(w.button.find_overlapping(0, 0, 1, 1))
                self.assertEqual(len(w.button.find_withtag("wave")), 19)
                middle = w.button.bars[9]
                with patch.object(sys, "argv", ["main.py", "--motion"]), patch.object(
                        main.config, "REDUCED_MOTION", False):
                    w.button.shimmer()
                    first = w.button.coords(middle)
                    self.assertTrue(first)
                    wait(lambda: w.button.coords(middle) != first)
                    wait(lambda: w.button.timer is None)
                    self.assertEqual(w.button.coords(middle), first)
                with patch.object(main.config, "REDUCED_MOTION", True):
                    w.button.shimmer()
                    self.assertIsNone(w.button.timer)
                with patch("ui.dock.motion", return_value=True):
                    w.button.event_generate("<Button-1>", x=w.width//2, y=w.height//2)
                    wait(lambda: root.winfo_width() > w.width)
                    self.assertIsNone(w.button.timer)
                wait(lambda: w.input.entry.winfo_ismapped())
                self.assertFalse(w.panel.winfo_ismapped())
                self.assertAlmostEqual(root.attributes("-alpha"), .82, delta=.01)
                # Tools is available from the compact bar and only fills a draft.
                w.tools_button.invoke()
                wait(lambda: w.shortcuts.winfo_ismapped())
                self.assertTrue(w.panel.winfo_ismapped())
                self.assertEqual(w.shortcut_buttons["find *.pdf"].cget("state"), "disabled")
                with patch.object(w.ai, "ask") as ask:
                    w.shortcut_buttons["open calculator"].invoke()
                    wait(lambda: not w.shortcuts.winfo_ismapped())
                    self.assertEqual(w.input.entry.get("1.0", "end-1c"), "open calculator")
                    self.assertTrue(w.input.enabled)
                    self.assertIsNone(w.current)
                    ask.assert_not_called()
                    w.input.submit()
                    wait(lambda: w.approval.winfo_ismapped())
                    self.assertEqual(w.tools_button.cget("state"), "disabled")
                    w.answer(False)
                    wait(lambda: w.input.enabled)
                    ask.assert_not_called()
                # A later shortcut is reachable without clearing history.
                self.assertIn("Cancelled", w.chat.text.get("1.0", "end"))
                w.input.entry.insert("1.0", "keep this draft")
                w.input.entry.focus_force()
                root.update()
                w.input.entry.event_generate("<Control-k>")
                wait(lambda: w.shortcuts.winfo_ismapped())
                w.shortcut_buttons["time"].invoke()
                self.assertEqual(w.input.entry.get("1.0", "end-1c"), "keep this draft")
                self.assertTrue(w.input.enabled)
                self.assertIn("draft", w.shortcuts_notice.cget("text"))
                w.input.entry.delete("1.0", "end")
                w.shortcut_buttons["time"].invoke()
                wait(lambda: not w.shortcuts.winfo_ismapped())
                self.assertEqual(w.input.entry.get("1.0", "end-1c"), "time")
                w.input.entry.focus_force()
                root.update()
                w.input.entry.event_generate("<Return>")
                wait(lambda: w.input.enabled)
                self.assertAlmostEqual(root.attributes("-alpha"), .91, delta=.01)
                self.assertIn("It is ", w.chat.text.get("1.0", "end"))
                self.assertEqual(w.recent.commands, ["time"])
                w.tools_button.invoke()
                wait(lambda: w.shortcuts.winfo_ismapped())
                self.assertEqual(len(w.recent_buttons.winfo_children()), 1)
                recent_time = w.recent_buttons.winfo_children()[0]
                self.assertEqual(recent_time.cget("text"), "Time & date")
                self.assertTrue(recent_time.winfo_ismapped())
                # This fills an editable draft, not an execution request.
                recent_time.invoke()
                wait(lambda: not w.shortcuts.winfo_ismapped())
                self.assertEqual(w.input.entry.get("1.0", "end-1c"), "time")
                self.assertTrue(w.input.enabled)
                self.assertIsNone(w.current)
                w.input.entry.delete("1.0", "end")
                # Minimum supported layout: every tool is contained and recent
                # shortcuts remain visible; no real application launches.
                actual_size = w.size
                w.size = (main.config.MIN_WIDTH, main.config.MIN_HEIGHT)
                w.tools_button.invoke()
                wait(lambda: w.shortcuts.winfo_ismapped())
                self.assertEqual(root.winfo_width(), main.config.MIN_WIDTH)
                for widget in [*w.shortcut_buttons.values(), *w.recent_buttons.winfo_children()]:
                    self.assertTrue(widget.winfo_ismapped())
                    self.assertGreaterEqual(widget.winfo_rootx(), w.shortcuts.winfo_rootx())
                    self.assertLessEqual(widget.winfo_rootx() + widget.winfo_width(),
                                         w.shortcuts.winfo_rootx() + w.shortcuts.winfo_width())
                    self.assertLessEqual(widget.winfo_rooty() + widget.winfo_height(),
                                         w.shortcuts.winfo_rooty() + w.shortcuts.winfo_height())
                w.tools_button.invoke()
                w.size = actual_size
                w.layout(*w.size)
                root.update()
                w.handle_message("open notepad")
                wait(lambda: w.approval.winfo_ismapped())
                w.answer(False)
                wait(lambda: w.input.enabled)
                self.assertIn("Cancelled", w.chat.text.get("1.0", "end"))
                with patch.object(w.ai, "ask", return_value='{"reply":"ok","actions":[]}') as ask:
                    w.handle_message("unknown private.txt")
                    wait(lambda: w.cloud.winfo_ismapped())
                    ask.assert_not_called()
                    w.choose_cloud(False)
                    self.assertTrue(w.input.enabled)
                    ask.assert_not_called()
                    w.handle_message("ai: private.txt")
                    wait(lambda: w.cloud.winfo_ismapped())
                    ask.assert_not_called()
                    w.choose_cloud(False)
                    self.assertTrue(w.input.enabled)
                    ask.assert_not_called()
                    w.handle_message("hello")
                    wait(lambda: w.cloud.winfo_ismapped())
                    w.ask_button.invoke()
                    wait(lambda: w.input.enabled)
                    ask.assert_called_once()
                    self.assertNotIn("private.txt", str(ask.call_args))
                    self.assertEqual(ask.call_args.args[0][-1]["content"], "hello")
                self.assertEqual(w.recent.commands, ["time"])
                self.assertEqual(w.link.cget("text"), "Groq online")
                w.link.invoke()
                root.update()
                dialog = root.grab_current()
                self.assertEqual(dialog.title(), "Groq connection")
                dialog.destroy()
                w.toggle_settings()
                root.update()
                self.assertTrue(w.legal_button.winfo_ismapped())
                previous = set(root.winfo_children())
                w.legal_button.invoke()
                root.update()
                dialog, = set(root.winfo_children()) - previous
                self.assertEqual(dialog.title(), "Iris · Privacy & terms")
                notebook = next(child for child in dialog.winfo_children()
                                if child.winfo_class() == "TNotebook")
                self.assertEqual(len(notebook.tabs()), 2)
                for tab in notebook.tabs():
                    page = notebook.nametowidget(tab)
                    text = next(widget for widget in page.winfo_children()
                                if widget.winfo_class() == "Text")
                    self.assertEqual(text.cget("state"), "disabled")
                    self.assertIn("Effective: 31 December 2026", text.get("1.0", "end"))
                dialog.destroy()
                w.toggle_settings()  # return to the actual chat widget
                w.chat.clear()
                from core.history import VISIBLE_INDICES, VISIBLE_LINES
                for index in range(700):
                    w.chat.add_result(f"Synthetic result {index:04d}: " + "x" * 100)
                root.update()
                count = w.chat.text.count("1.0", "end-1c", "indices")[0]
                lines = int(w.chat.text.index("end-1c").split(".")[0])
                self.assertLessEqual(count, VISIBLE_INDICES)
                self.assertLessEqual(lines, VISIBLE_LINES)
                self.assertNotIn("Synthetic result 0000", w.chat.text.get("1.0", "end"))
                self.assertIn("Synthetic result 0699", w.chat.text.get("1.0", "end"))
                self.assertTrue(w.chat.retention.winfo_ismapped())
                self.assertLessEqual(w.chat.retention.winfo_width(), w.chat.winfo_width())
                # A single long result may lose its beginning; it must not
                # create an image at an invalid Tk text index.
                w.chat.add_result("z" * (VISIBLE_INDICES + 500))
                root.update()
                self.assertLessEqual(w.chat.text.count("1.0", "end-1c", "indices")[0],
                                     VISIBLE_INDICES)
                w.new_conversation()
                root.update()
                self.assertEqual(w.recent.commands, [])
                self.assertFalse(w.chat.retention.winfo_ismapped())
                w.toggle_visibility()
                root.update()
                self.assertTrue(w.button.winfo_ismapped())
            finally:
                root.destroy()

        with patch.object(main, "AssistantWindow", build), patch.object(
                main.tk.Tk, "mainloop", exercise), patch.object(
                main.config, "SAVE_HISTORY", False), patch.object(
                main.config, "APPROVED_FOLDERS", []), patch.object(
                main.GlobalHotkey, "start", return_value=True), patch.object(
                main.GlobalHotkey, "stop"):
            main.main()


class ProbeTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Tk connection dialog")
    def test_probe_is_fixed_and_never_runs_actions(self):
        from unittest.mock import Mock
        from ui.connection import probe, AIError
        client = Mock()
        client.ask.return_value = '{"reply":"ok","actions":[]}'
        probe(client)
        self.assertIn("empty actions", client.ask.call_args.args[0][-1]["content"])
        client.ask.return_value = '{"reply":"ok","actions":[{"action":"get_time"}]}'
        with self.assertRaises(AIError):
            probe(client)
