"""Coordinates one plan: validate it, then run it one action at a time."""
from ai.action_parser import PlanError, parse_plan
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
        self._question = None
        self._approved_preview = None

    def advance(self):
        """Run safe actions. Return a question if approval is needed, else None."""
        if self.stopped:
            return None
        if self._waiting:
            return self._question  # don't replace the details already shown
        if self.review and not self.stopped:
            self._waiting = True
            steps = [f"{i}. {name}  " + "  ".join(
                f"{k}={v!r}" for k, v in args.items())
                for i, (name, args) in enumerate(self.pending, 1)]
            self._question = "Start this plan? Launches and changes ask again.\n" + "\n".join(steps)
            return self._question
        while self.pending and not self.stopped:
            name, arguments = self.pending[0]
            if needs_approval(name):
                action = ACTIONS[name]
                snapshot = action.preview(**arguments)
                self._approved_preview = snapshot
                self._question = action.question.format(**snapshot)
                self._waiting = True
                return self._question
            self._run_next()
        return None

    def answer(self, approved):
        """Apply the user's Run or Cancel choice to the waiting action."""
        if not self.pending or self.stopped or not self._waiting:
            return  # refuse an unsolicited or duplicate approval
        self._waiting = False
        self._question = None
        if self.review:
            self.review = False
            if approved is not True:
                self.pending.clear()
                self._record("Cancelled: plan")
        elif approved is True:
            name, arguments = self.pending[0]
            # The user approved exactly what was displayed. A destination
            # becoming a directory, or a different resolved root, must never
            # silently redirect that approval to a new file.
            try:
                validate_actions([{"action": name, **arguments}])
                if ACTIONS[name].preview(**arguments) != self._approved_preview:
                    raise PlanError("the approved target changed; submit it again")
            except (PlanError, OSError, ValueError) as error:
                self.pending.clear()
                self._record(f"{name} failed: {error}")
                return
            except Exception:
                self.pending.clear()
                self._record(f"{name} failed: could not re-check approved target")
                return
            snapshot, self._approved_preview = self._approved_preview, None
            self._run_next(snapshot)
        else:
            name, _ = self.pending.pop(0)
            self.pending.clear()
            self._record(f"Cancelled: {name}")

    def _run_next(self, snapshot=None):
        name, arguments = self.pending.pop(0)  # remove first, then run
        # Re-check dynamic path and allowlist constraints at execution time.
        try:
            validate_actions([{"action": name, **arguments}])
        except PlanError as error:
            self.pending.clear()
            self._record(f"{name} failed: {error}")
            return
        if snapshot is not None:
            # Pass the actual approved path to the action, not a relative or
            # destination-folder expression that could resolve differently.
            arguments = {key: str(value) for key, value in snapshot.items()}
            if name in {"copy_file", "move_item"}:
                arguments["exact_destination"] = arguments["destination"]
        result = execute(name, arguments)
        self._record(result)
        if result.startswith(f"{name} failed:"):
            self.pending.clear()

    def _record(self, result):
        self.results.append(result)
        self.summaries.append(getattr(result, "summary", result))
