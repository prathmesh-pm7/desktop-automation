"""A tiny in-memory list of completed, fixed local commands.

No free text, file names, URLs, cloud prompts or generated actions are kept.
The list is not written to disk and never runs commands by itself.
"""

class RecentCommands:
    def __init__(self, allowed_commands):
        self.allowed = frozenset(allowed_commands)
        self.commands = []

    def record(self, message, *, successful_local):
        command = message.strip().casefold()
        if not successful_local or command not in self.allowed:
            return
        self.commands = [command] + [item for item in self.commands if item != command]
        del self.commands[3:]

    def clear(self):
        self.commands.clear()
