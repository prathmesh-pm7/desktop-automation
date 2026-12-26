"""Calls the function for a validated action and reports what happened."""
import logging

from automation.files import Report
from core.registry import ACTIONS


def execute(name, arguments):
    try:
        return ACTIONS[name].run(**arguments)
    except Exception as error:
        logging.warning("%s failed: %s", name, type(error).__name__)
        # The details may contain file names, so Groq is only told it failed.
        return Report(f"{name} failed: {error}", f"{name}: failed")
