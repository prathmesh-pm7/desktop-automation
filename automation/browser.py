"""Actions that use the web browser."""
import webbrowser
from automation.windows_launch import normal_dll_lookup


def open_website(url):
    with normal_dll_lookup():
        if not webbrowser.open(url):
            raise RuntimeError("No web browser accepted the request.")
    # We can't know whether the page loaded, so we don't claim it did.
    return f"Asked your browser to open {url}"
