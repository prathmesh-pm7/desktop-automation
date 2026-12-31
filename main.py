"""Entry point: create the window, start the hotkey, run Tkinter's event loop."""
import queue
import sys
import tkinter as tk

import config
from ui.assistant_window import AssistantWindow
from ui.hotkey import GlobalHotkey


def hotkey_poll_ms(expanded):
    """Bounded-delay hotkey checks; idle launcher gets fewer timer callbacks."""
    return config.POLL_MS if expanded else config.HOTKEY_IDLE_POLL_MS


def main():
    root = tk.Tk()
    window = AssistantWindow(root)

    # The hotkey thread never touches Tkinter. It only puts a note in this
    # queue, and the main thread checks the queue a few times a second.
    events = queue.Queue()
    hotkey = GlobalHotkey(config.HOTKEY_MODIFIERS, config.HOTKEY_KEY,
                          lambda: events.put("toggle"))
    registered = hotkey.start()
    if not registered:
        window.show_notice(
            f"The shortcut {config.HOTKEY_LABEL} is not available. "
            "Another program may be using it. You can change it in config.py.")

    def check_events():
        while not events.empty():
            events.get()
            window.toggle_visibility()
        root.after(hotkey_poll_ms(window.expanded), check_events)

    if registered:
        check_events()
    try:
        root.mainloop()
    finally:
        hotkey.stop()


def release_check():
    """Offline entry-point smoke test used only by the clean package build."""
    from ui.legal import read_documents
    from ai.offline import offline_plan
    import groq  # verify bundled optional SDK imports, without calling the service
    import dotenv
    documents = read_documents()
    if len(documents) != 2 or not all(text.strip() for _, text in documents):
        raise RuntimeError("Bundled legal documents missing")
    if offline_plan("time") is None:
        raise RuntimeError("Offline planner unavailable")
    root = tk.Tk()
    try:
        root.withdraw()
        AssistantWindow(root)
        root.update_idletasks()
    finally:
        root.destroy()


if __name__ == "__main__":
    if "--release-check" in sys.argv:
        release_check()
    else:
        main()
