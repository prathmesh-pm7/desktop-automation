"""Builds the messages sent to the AI: instructions, recent history, new text."""
import config
from core.registry import ACTIONS

SYSTEM_PROMPT = (
    "You are a friendly Windows desktop assistant. Answer with a short "
    "'reply' (simple Markdown and ``` code blocks are fine) and a list of 'actions' (empty if none are needed). The only actions "
    "you have are:\n"
    + "".join(f"- {name}: {a.purpose}\n" for name, a in ACTIONS.items()
              if name != "open_project" or config.PROJECTS)
    + "File paths are relative to the user's main folder ('' means that folder). "
    "You cannot see which files exist: use find_files, or ask for the exact path. "
    "If the user asks for anything else, say it is not available yet. You only "
    "propose actions: the app runs them and reports the result, so never say in "
    "'reply' that something has already been done, and never guess the time. "
    "Actions may be cancelled by the user, so word the reply as a proposal, such "
    "as 'I can open these for you', not 'Opening'."
)


class Conversation:
    """Remembers recent exchanges so follow-up questions make sense."""

    def __init__(self):
        self.exchanges = []

    def build_messages(self, user_text):
        history = [message for exchange in self.exchanges for message in exchange]
        return ([{"role": "system", "content": SYSTEM_PROMPT}]
                + history
                + [{"role": "user", "content": user_text}])

    def remember(self, user_text, raw_reply, results=()):
        exchange = [{"role": "user", "content": user_text},
                    {"role": "assistant", "content": raw_reply}]
        if results:
            exchange.append({"role": "system",
                             "content": "Action results: " + "; ".join(results)})
        # Keep only the newest exchanges, so requests stay small and cheap.
        self.exchanges = (self.exchanges + [exchange])[-config.HISTORY_EXCHANGES:]
