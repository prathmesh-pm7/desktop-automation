"""Coordinates one plan: validate it, then run it one action at a time."""
from ai.action_parser import parse_plan
from core.action_router import execute
from core.permissions import needs_approval
from core.registry import ACTIONS
from core.validator import validate_actions


class Plan:
    """Raises PlanError on creation if anything in the reply is not allowed."""

    def __init__(self, raw_reply):
        self.reply, actions = parse_plan(raw_reply)
        self.pending = validate_actions(actions)
        self.review = len(self.pending) > 1
        self.results = []    # one line per finished action, shown to the user
        self.summaries = []  # the same, but safe to send back to Groq
        self.stopped = False
        self._waiting = False

    def advance(self):
        """Run safe actions. Return a question if approval is needed, else None."""
        if self.review and not self.stopped:
            self._waiting = True
            steps = [f"{i}. {name}  " + "  ".join(
                f"{k}={v!r}" for k, v in args.items())
                for i, (name, args) in enumerate(self.pending, 1)]
            return "Start this plan? Launches and changes ask again.\n" + "\n".join(steps)
        while self.pending and not self.stopped:
            name, arguments = self.pending[0]
            if needs_approval(name):
                action = ACTIONS[name]
                question = action.question.format(**action.preview(**arguments))
                self._waiting = True
                return question
            self._run_next()
        return None

    def answer(self, approved):
        """Apply the user's Run or Cancel choice to the waiting action."""
        if not self.pending or self.stopped or not self._waiting:
            return  # refuse an unsolicited or duplicate approval
        self._waiting = False
        if self.review:
            self.review = False
            if not approved:
                self.pending.clear()
                self._record("Cancelled: plan")
        elif approved:
            self._run_next()
        else:
            name, _ = self.pending.pop(0)
            self.pending.clear()
            self._record(f"Cancelled: {name}")

    def _run_next(self):
        name, arguments = self.pending.pop(0)  # remove first, then run
        # Re-check dynamic path and allowlist constraints at execution time.
        validate_actions([{"action": name, **arguments}])
        result = execute(name, arguments)
        self._record(result)
        if result.startswith(f"{name} failed:"):
            self.pending.clear()

    def _record(self, result):
        self.results.append(result)
        self.summaries.append(getattr(result, "summary", result))
