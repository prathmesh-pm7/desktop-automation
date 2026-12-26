"""Entry point: create the window, start the hotkey, run Tkinter's event loop."""
import queue
import tkinter as tk

import config
from ui.assistant_window import AssistantWindow
from ui.hotkey import GlobalHotkey


def main():
    root = tk.Tk()
    window = AssistantWindow(root)

    # The hotkey thread never touches Tkinter. It only puts a note in this
    # queue, and the main thread checks the queue a few times a second.
    events = queue.Queue()
    hotkey = GlobalHotkey(config.HOTKEY_MODIFIERS, config.HOTKEY_KEY,
                          lambda: events.put("toggle"))
    if not hotkey.start():
        window.show_notice(
            f"The shortcut {config.HOTKEY_LABEL} is not available. "
            "Another program may be using it. You can change it in config.py.")

    def check_events():
        while not events.empty():
            events.get()
            window.toggle_visibility()
        root.after(config.POLL_MS, check_events)

    check_events()
    try:
        root.mainloop()
    finally:
        hotkey.stop()


if __name__ == "__main__":
    main()
