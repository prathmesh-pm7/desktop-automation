"""Simple commands work locally, without sending the text to an AI service."""
import json
import re

import config


def offline_plan(message):
    command = message.strip()
    normalized = command.casefold().rstrip("?!")
    action = None
    reply = ""
    if normalized in {"time", "what time is it", "current time", "date", "what is the date"}:
        action = {"action": "get_time"}
    elif normalized in {"system info", "system information", "show system info"}:
        action = {"action": "get_system_info"}
    elif normalized == "help":
        reply = ("Local commands: time, system info, open notepad, open calculator, "
                 "open paint, open file explorer, open vs code, open https://example.com, "
                 "open project NAME. Other requests use Groq if configured. "
                 "Launches require approval.")
    elif normalized.startswith("open "):
        name = command[5:].strip()
        key = name.casefold()
        if key in config.APPS:
            action = {"action": "open_app", "app": key}
        elif key.startswith("project ") and key[8:] in config.PROJECTS:
            action = {"action": "open_project", "project": key[8:]}
        elif re.match(r"(?i)^https?://", name):
            action = {"action": "open_website", "url": name}
        else:
            return None
    else:
        return None
    return json.dumps({"reply": reply, "actions": [action] if action else []})
