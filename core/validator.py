"""Checks every action before it can run. AI output is never trusted."""
import re
from urllib.parse import urlsplit

import config
from ai.action_parser import PlanError
from automation import files
from core.registry import ACTIONS, CHOICES


def validate_url(url):
    # Spaces, backslashes and hidden characters can disguise an address.
    if len(url) > 500 or "\\" in url or any(
            c.isspace() or not c.isprintable() for c in url):
        raise PlanError("the web address contains characters that aren't allowed")
    try:
        parts = urlsplit(url)
        parts.port  # raises ValueError if the port is nonsense
    except ValueError:
        raise PlanError("the web address is not valid")
    if parts.scheme not in ("http", "https"):
        raise PlanError("only http and https addresses can be opened")
    if "@" in parts.netloc:
        raise PlanError("addresses containing a user name are not allowed")
    host = parts.hostname or ""
    if not re.fullmatch(r"[a-z0-9.-]+", host) or not (
            "." in host or host == "localhost"):
        raise PlanError("the web address has no valid site name")


def validate_choice(argument):
    def check(value):
        if value not in CHOICES[argument]:
            raise PlanError(f"that {argument} is not on your list")
    return check


def file_check(function):
    def check(value):
        try:
            function(value)
        except (files.FileError, OSError, ValueError) as error:
            raise PlanError(str(error))
    return check


def validate_search(value):
    if len(value) > 100 or (value and not value.isprintable()):
        raise PlanError("that search text isn't allowed")


CHECKS = {"url": validate_url,
          "app": validate_choice("app"),
          "project": validate_choice("project"),
          "name": validate_search,
          "extension": validate_search,
          "path": file_check(files.resolve),
          "source": file_check(files.resolve),
          "destination": file_check(files.resolve),
          "new_name": file_check(files.check_name)}


def validate_actions(actions):
    """Return [(name, arguments)]. One bad action rejects the whole plan."""
    if len(actions) > config.MAX_ACTIONS:
        raise PlanError(f"more than {config.MAX_ACTIONS} actions at once")
    checked = []
    for item in actions:
        if not isinstance(item, dict) or not isinstance(item.get("action"), str):
            raise PlanError("an action was malformed")
        name = item["action"]
        if name not in ACTIONS:
            raise PlanError("it asked for an action that isn't allowed")
        arguments = {k: v for k, v in item.items() if k != "action"}
        if set(arguments) != set(ACTIONS[name].arguments):
            raise PlanError(f"wrong details for {name}")
        for key, value in arguments.items():
            if not isinstance(value, str):
                raise PlanError(f"wrong details for {name}")
            CHECKS[key](value)
        if (name, arguments) not in checked:  # never run a duplicate
            checked.append((name, arguments))
    return checked
