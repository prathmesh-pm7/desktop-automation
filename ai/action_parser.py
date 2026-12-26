"""Defines the reply format we ask Groq for, and reads what comes back."""
import json

from core.registry import ACTIONS, CHOICES


class PlanError(Exception):
    """The AI's plan is unreadable or not allowed."""


def response_format():
    """Build the JSON schema from the registry, so the two can't disagree."""
    choices = []
    for name, action in ACTIONS.items():
        if name == "open_project" and not CHOICES["project"]:
            continue  # no user-configured project exists
        properties = {"action": {"type": "string", "enum": [name]}}
        for argument in action.arguments:
            properties[argument] = {"type": "string"}
            if argument in CHOICES:
                properties[argument]["enum"] = list(CHOICES[argument])
        choices.append({"type": "object", "properties": properties,
                        "required": list(properties),
                        "additionalProperties": False})
    schema = {
        "type": "object",
        "properties": {
            "reply": {"type": "string"},
            "actions": {"type": "array", "items": {"anyOf": choices}},
        },
        "required": ["reply", "actions"],
        "additionalProperties": False,
    }
    return {"type": "json_schema",
            "json_schema": {"name": "plan", "strict": True, "schema": schema}}


def parse_plan(text):
    """Return (reply, actions). Only checks the shape; the validator does more."""
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        raise PlanError("the reply was not valid JSON")
    if (not isinstance(data, dict)
            or not isinstance(data.get("reply"), str)
            or not isinstance(data.get("actions"), list)
            or set(data) != {"reply", "actions"}):
        raise PlanError("the reply did not have the expected parts")
    return data["reply"].strip(), data["actions"]
