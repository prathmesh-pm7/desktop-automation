"""Deterministic eight-year Iris workload; no real Windows launch or cloud call.

The local parser, validators, approval state machine and narrow file operations
are exercised. All files belong to a temporary fixture. Windows/time/system/
website/AI services are replaced with test doubles. This is accelerated model
testing, not an eight-year device runtime or a low-spec performance benchmark.
"""
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
import argparse
import json
from pathlib import Path
import queue
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config
from ai.groq_client import AIError
from ai.offline import offline_plan
from ai.action_parser import PlanError
from automation import files
from core.assistant import Plan
from core.history import retention_excess, saved_excerpt, VISIBLE_INDICES, VISIBLE_LINES
from core.registry import ACTIONS
from main import hotkey_poll_ms
from ui.assistant_window import AssistantWindow


def trim_model(text):
    """Use the widget's bounds on a plain-text transcript approximation."""
    excess, lines = retention_excess(len(text), text.count("\n") + 1)
    cut = excess
    if lines:
        line_cut = 0
        for _ in range(lines):
            line_cut = text.index("\n", line_cut) + 1
        cut = max(cut, line_cut)
    if cut and text[cut - 1] != "\n":
        next_line = text.find("\n", cut)
        if 0 <= next_line < len(text) - 1:
            cut = next_line + 1
    return text[cut:]


def simulate(days=2922, first=date(2027, 1, 1), checkpoint_days=None):
    counts = Counter()
    current = {"day": first, "clock": "07:15", "network": True}
    transcript = ""
    legacy_chars = weekly_chars = legacy_max = weekly_max = bounded_max = bounded_lines = 0
    phase_bounded_max = phase_bounded_lines = 0
    checkpoint = None

    with tempfile.TemporaryDirectory(prefix="iris-lifecycle-") as temporary:
        root = Path(temporary) / "approved-work"
        root.mkdir()
        notes = root / "Notes"
        notes.mkdir()
        archive = root / "Archive"
        archive.mkdir()
        (notes / "report.pdf").write_bytes(b"synthetic exercise report\n")
        (notes / "draft.txt").write_text("synthetic draft", encoding="utf-8")
        (notes / ".env-example.pdf").write_text("FAKE fixture, never a real key", encoding="utf-8")
        outside = root.parent / "outside.txt"
        outside.write_text("fixture outside approved root", encoding="utf-8")

        def clock_read():
            return f"It is {current['clock']} on {current['day']} (simulated time)."

        def system_read():
            return "System: Windows 10 (simulated)\nLogical CPU count: 2\nRAM: 8 GiB"

        def fake_run(name):
            def run(**arguments):
                counts["mock_" + name] += 1
                return f"Synthetic {name} accepted: " + ", ".join(arguments.values())
            return run

        mocked_names = ("open_app", "open_project", "open_path", "open_website")
        replacements = {name: replace(ACTIONS[name], run=fake_run(name)) for name in mocked_names}
        replacements["get_time"] = replace(ACTIONS["get_time"], run=clock_read)
        replacements["get_system_info"] = replace(ACTIONS["get_system_info"], run=system_read)

        def append_turn(*parts):
            nonlocal transcript, legacy_chars, weekly_chars, legacy_max, weekly_max, bounded_max, bounded_lines
            nonlocal phase_bounded_max, phase_bounded_lines
            # Use a stable fictional root rather than measuring machine-specific paths.
            text = "\n".join(str(part).replace(str(root), "<work>") for part in parts) + "\n"
            legacy_chars += len(text)
            weekly_chars += len(text)
            legacy_max = max(legacy_max, legacy_chars)
            weekly_max = max(weekly_max, weekly_chars)
            transcript += text
            capped = trim_model(transcript)
            if capped != transcript:
                counts["trim_events"] += 1
            transcript = capped
            bounded_max = max(bounded_max, len(transcript))
            bounded_lines = max(bounded_lines, transcript.count("\n") + 1)
            phase_bounded_max = max(phase_bounded_max, len(transcript))
            phase_bounded_lines = max(phase_bounded_lines, transcript.count("\n") + 1)
            assert len(transcript) <= VISIBLE_INDICES
            assert transcript.count("\n") + 1 <= VISIBLE_LINES
            assert len(saved_excerpt(transcript)) <= 12_000

        def run_local(command, ordinal, cancel=True, expect_invalid=False):
            counts["local_requests"] += 1
            raw = offline_plan(command)
            assert raw is not None, command
            try:
                plan = Plan(raw)
            except PlanError as error:
                assert expect_invalid, f"Unexpected rejection for {command}: {error}"
                counts["unsafe_rejected"] += 1
                append_turn(command, "Rejected", error)
                return
            assert not expect_invalid, f"Unsafe command unexpectedly validated: {command}"
            counts["validated_plans"] += 1
            questions = []
            while (question := plan.advance()) is not None:
                questions.append(question)
                counts["approval_questions"] += 1
                permit = not cancel or (ordinal + counts["approval_questions"]) % 19 != 0
                counts["approval_granted" if permit else "approval_declined"] += 1
                plan.answer(permit)
            for result in plan.results:
                if result.startswith("Cancelled"):
                    counts["cancelled_plans"] += 1
                elif " failed:" in result.split("\n", 1)[0]:
                    # Regular synthetic operations have known valid fixtures.
                    raise AssertionError(f"Unexpected action failure: {result}")
                else:
                    counts["completed_actions"] += 1
            counts["read_only_searches"] += int(command.startswith("find "))
            append_turn(command, *questions, plan.reply, *plan.results)

        def cloud_stub(messages, response_format):
            counts["mock_ai_attempts"] += 1
            assert len(messages) == 2 and messages[-1]["role"] == "user"
            assert response_format["type"] == "json_schema"
            if not current["network"]:
                raise AIError("Synthetic network outage")
            return '{"reply":"Synthetic answer only.","actions":[]}'

        with patch.object(config, "APPROVED_FOLDERS", [str(root)]), patch.dict(
                config.PROJECTS, {"demo": str(root)}, clear=True), patch.dict(
                ACTIONS, replacements):
            for ordinal in range(days):
                day = first + timedelta(days=ordinal)
                current["day"] = day
                current["network"] = ordinal % 7 != 0
                counts["days"] += 1
                counts["offline_days"] += int(not current["network"])
                if ordinal and ordinal % 7 == 0:
                    weekly_chars = 0  # alternate restart-every-week comparison
                files.cancel.clear()
                current["clock"] = "07:15"
                run_local("time", ordinal)
                run_local("open calculator", ordinal)
                current["clock"] = "09:10"
                if day.weekday() < 5:
                    run_local("open vs code", ordinal)
                    run_local("open project demo", ordinal)
                    run_local("find *.pdf", ordinal)
                    run_local("open file Notes/report.pdf", ordinal)
                else:
                    run_local("find report", ordinal)
                if ordinal % 3 == 0:
                    run_local("open file explorer", ordinal)
                if ordinal % 5 == 0:
                    run_local("open https://example.com", ordinal)
                    run_local("open notepad\nfind report", ordinal)
                current["clock"] = "13:30"
                if ordinal % 7 == 0:
                    folder = f"Archive/week-{ordinal}"
                    run_local(f"create folder {folder}", ordinal, cancel=False)
                    run_local(f"copy Notes/report.pdf to {folder}/report-{day}.pdf", ordinal, cancel=False)
                    counts["synthetic_file_changes"] += 2
                if ordinal % 14 == 0:
                    source = notes / f"edit-{ordinal}.txt"
                    source.write_text("synthetic edited notes", encoding="utf-8")
                    files.cancel.clear()
                    run_local(f"rename Notes/{source.name} to done-{ordinal}.txt", ordinal, cancel=False)
                    run_local(f"move Notes/done-{ordinal}.txt to Archive", ordinal, cancel=False)
                    counts["synthetic_file_changes"] += 2
                if ordinal % 31 == 0:
                    run_local("open file ../outside.txt", ordinal, expect_invalid=True)
                    run_local("open file Notes/.env-example.pdf", ordinal, expect_invalid=True)
                    run_local("open https://example.com@other.example", ordinal, expect_invalid=True)
                    redirect = archive / f"redirect-{ordinal}"
                    plan = Plan(offline_plan(f"copy Notes/report.pdf to Archive/{redirect.name}"))
                    question = plan.advance()
                    assert question and not redirect.exists()
                    # The proposed destination changes after presentation.
                    redirect.mkdir()
                    plan.answer(True)
                    assert "approved target changed" in plan.results[0]
                    assert not (redirect / "report.pdf").exists()
                    counts["changed_destination_blocked"] += 1
                    append_turn(question, *plan.results)
                if ordinal % 11 == 0:
                    run_local("find missing-file-xyz", ordinal)
                current["clock"] = "17:00"
                if ordinal % 4 == 0:
                    # This is a consent state-machine test with a dummy service,
                    # never a request from the user's account or an actual API call.
                    command = "Explain a synthetic coding exercise."
                    assert offline_plan(command) is None
                    counts["mock_ai_consent_prompts"] += 1
                    if ordinal % 8 != 0:
                        counts["mock_ai_declined"] += 1
                        append_turn(command, "Kept on this device.")
                    else:
                        replies = queue.Queue()
                        assistant = SimpleNamespace(ai=SimpleNamespace(ask=cloud_stub))
                        AssistantWindow._ask_ai(assistant, command, replies, True)
                        _, raw, plan, error = replies.get_nowait()
                        if error:
                            assert not current["network"] and isinstance(error, AIError)
                            counts["mock_ai_outage_failures"] += 1
                            append_turn(command, error)
                        else:
                            assert plan.reply == "Synthetic answer only." and not plan.pending
                            counts["mock_ai_successes"] += 1
                            append_turn(command, plan.reply)
                current["clock"] = "21:30"
                run_local("system info", ordinal)
                if ordinal % 7 == 0:
                    run_local("help", ordinal)
                if checkpoint_days == ordinal + 1:
                    checkpoint = {
                        "start": first.isoformat(), "end": day.isoformat(),
                        "counts": dict(sorted(counts.items())),
                        "fixture_files": sum(p.is_file() for p in root.rglob("*")),
                        "legacy_always_open_chars": legacy_max,
                        "legacy_weekly_restart_peak_chars": weekly_max,
                        "bounded_peak_text_chars": bounded_max,
                        "bounded_peak_lines": bounded_lines,
                    }
                    phase_bounded_max = phase_bounded_lines = 0
            assert outside.read_text(encoding="utf-8") == "fixture outside approved root"
            assert (notes / ".env-example.pdf").read_text(encoding="utf-8") == "FAKE fixture, never a real key"
            counts["fixture_files_remaining"] = sum(p.is_file() for p in root.rglob("*"))

    # A scheduling estimate only, not observed CPU use. Assume the launcher
    # is open 20 minutes of each 16-hour awake day, collapsed for the rest.
    awake = days * 16 * 60 * 60
    active = days * 20 * 60
    collapsed = awake - active
    baseline_checks = awake * 1000 // config.POLL_MS
    adaptive_checks = (active * 1000 // hotkey_poll_ms(True) +
                       collapsed * 1000 // hotkey_poll_ms(False))
    result = {
        "start": first.isoformat(), "end": (first + timedelta(days=days-1)).isoformat(),
        "counts": dict(sorted(counts.items())),
        "transcript": {"legacy_always_open_chars": legacy_max,
                       "legacy_weekly_restart_peak_chars": weekly_max,
                       "bounded_peak_text_chars": bounded_max,
                       "bounded_peak_lines": bounded_lines,
                       "saved_excerpt_limit_chars": 12_000},
        "timer_estimate": {"awake_hours_per_day": 16, "expanded_minutes_per_day": 20,
                           "previous_poll_ms": config.POLL_MS,
                           "collapsed_poll_ms": hotkey_poll_ms(False),
                           "previous_callbacks": baseline_checks,
                           "adaptive_callbacks": adaptive_checks,
                           "fewer_callbacks_percent": round(100*(1-adaptive_checks/baseline_checks), 2)},
        "actual_external_launches_or_network_calls": 0,
    }
    if checkpoint is not None and checkpoint_days < days:
        result["first_phase"] = checkpoint
        result["additional_phase"] = {
            "start": (first + timedelta(days=checkpoint_days)).isoformat(),
            "end": result["end"],
            "counts": {key: total - checkpoint["counts"].get(key, 0)
                       for key, total in sorted(counts.items())
                       if key != "fixture_files_remaining"},
            "fixture_files_start": checkpoint["fixture_files"],
            "fixture_files_end": counts["fixture_files_remaining"],
            "bounded_peak_text_chars": phase_bounded_max,
            "bounded_peak_lines": phase_bounded_lines,
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=2922)
    parser.add_argument("--checkpoint-days", type=int, help="Record an intermediate phase without resetting state")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be positive")
    if args.checkpoint_days is not None and not 0 < args.checkpoint_days < args.days:
        parser.error("--checkpoint-days must be between zero and --days")
    print(json.dumps(simulate(days=args.days, checkpoint_days=args.checkpoint_days), indent=2))
