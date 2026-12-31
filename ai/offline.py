"""Simple commands work locally, without sending the text to an AI service."""
import json
import re

import config


def offline_plan(message):
    """One explicit local command per line. Reject a partial match."""
    actions = []
    replies = []
    for line in message.strip().splitlines():
        if not line.strip():
            continue
        part = _single(line)
        if part is None:
            return None
        actions.extend(part["actions"])
        if part["reply"]:
            replies.append(part["reply"])
    return json.dumps({"reply": "\n".join(replies), "actions": actions})


def _single(message):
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
                 "open project NAME. "
                 "find report, find *.pdf, open file PATH, open folder PATH, "
                 "create folder PATH, copy SOURCE to DEST, move SOURCE to DEST, "
                 "rename PATH to NAME. Shift+Enter adds a step. "
                 "For other requests, choose Ask Groq to send your message. Launches and changes require approval.")
    elif normalized.startswith("find "):
        query = command[5:].strip()
        by_type = query.startswith("*.")
        action = dict(action="find_files", name="" if by_type else query,
                      extension=query if by_type else "")
    elif normalized.startswith("open ") and command[5:].strip().casefold() in config.APPS:
        # Match exact configured app names first: "open file explorer" is a
        # launch, not an instruction to open a file called "explorer".
        action = {"action": "open_app", "app": command[5:].strip().casefold()}
    elif match := re.fullmatch(r"(open file|open folder|create folder) +(.+)", command, re.I):
        action = dict(action="create_folder" if normalized.startswith("create") else "open_path",
                      path=match[2])
    elif match := re.fullmatch(r"(copy|move|rename) +(.+)", command, re.I):
        parts = re.split(" +to +", match[2], flags=re.I)
        if len(parts) != 2:
            return None
        verb = match[1].lower()
        if verb == "rename":
            action = dict(action="rename_item", path=parts[0], new_name=parts[1])
        else:
            action = dict(action="copy_file" if verb == "copy" else "move_item",
                          source=parts[0], destination=parts[1])
    elif normalized.startswith("open "):
        name = command[5:].strip()
        key = name.casefold()
        if key.startswith("project ") and key[8:] in config.PROJECTS:
            action = {"action": "open_project", "project": key[8:]}
        elif re.match(r"(?i)^https?://", name):
            action = {"action": "open_website", "url": name}
        else:
            return None
    else:
        return None
    return {"reply": reply, "actions": [action] if action else []}
