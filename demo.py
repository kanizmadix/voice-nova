"""
demo.py — CLI demo for Nova Voice Assistant.

Test all commands without a microphone: type text, see parsed actions, hear
spoken responses.  Requires the action_engine, command_parser, models and
voice_output modules to be present in the same directory.

Usage:
    python demo.py
    python demo.py --no-tts      # suppress audio (print-only mode)
    python demo.py --help
"""

import sys
import argparse
from datetime import datetime
from typing import Optional


# ---------------------------------------------------------------------------
# Argument parsing — must happen before any module imports so --help works
# even when optional dependencies are absent.
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="demo.py",
        description="Nova Voice Assistant — text-input demo (no microphone needed)",
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        default=False,
        help="Disable audio output (print-only mode)",
    )
    parser.add_argument(
        "--history",
        action="store_true",
        default=False,
        help="Print the session command history and exit",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Import project modules — give helpful error messages if they're missing
# ---------------------------------------------------------------------------

def _import_modules(no_tts: bool):
    """Import Nova modules and return (TranscriptResult, parse_command,
    execute_action, speak).  Raises SystemExit with a clear message on failure.
    """
    try:
        from models import TranscriptResult, ParsedCommand, ActionResult  # noqa: F401
    except ImportError as exc:
        _fatal(f"Cannot import 'models': {exc}\nMake sure models.py is in the same directory.")

    try:
        from command_parser import parse_command  # type: ignore
    except ImportError as exc:
        _fatal(f"Cannot import 'command_parser': {exc}\nMake sure command_parser.py is present.")

    try:
        from action_engine import execute_action  # type: ignore
    except ImportError as exc:
        _fatal(f"Cannot import 'action_engine': {exc}\nMake sure action_engine.py is present.")

    if no_tts:
        def speak(text: str) -> None:  # type: ignore
            print(f"🔊 Nova: {text}")
    else:
        try:
            from voice_output import speak  # type: ignore  # noqa: F401
        except ImportError as exc:
            _fatal(f"Cannot import 'voice_output': {exc}")

    from models import TranscriptResult
    return TranscriptResult, parse_command, execute_action, speak


def _fatal(msg: str) -> None:
    print(f"\n❌  {msg}\n", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Session history — kept in memory; optionally written to disk
# ---------------------------------------------------------------------------

_history: list = []  # list of dicts for dashboard / --history flag


def _record(
    text: str,
    action: str,
    params: dict,
    success: bool,
    message: str,
    error: Optional[str],
) -> None:
    _history.append(
        {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "text": text,
            "action": action,
            "params": params,
            "success": success,
            "message": message,
            "error": error,
        }
    )


def _print_history() -> None:
    if not _history:
        print("No commands recorded this session.")
        return
    print(f"\n{'─'*70}")
    print(f"  Session history ({len(_history)} command{'s' if len(_history) != 1 else ''})")
    print(f"{'─'*70}")
    for i, entry in enumerate(_history, 1):
        status = "✅" if entry["success"] else "❌"
        print(
            f"  {i:>2}. [{entry['timestamp']}] {status} "
            f"{entry['action']:<18} | {entry['text']}"
        )
    print(f"{'─'*70}\n")


# ---------------------------------------------------------------------------
# Built-in meta-commands (handled before touching the pipeline)
# ---------------------------------------------------------------------------

_META_COMMANDS = {
    "help": (
        "Available meta-commands:\n"
        "  help          — show this help\n"
        "  history       — show command history for this session\n"
        "  clear         — clear the screen\n"
        "  quit / exit   — quit the demo\n\n"
        "Any other text is sent through the full Nova pipeline:\n"
        "  TranscriptResult → parse_command → execute_action → speak"
    ),
    "history": None,  # handled specially below
    "clear": None,    # handled specially below
}


def _handle_meta(text: str) -> bool:
    """If *text* is a meta-command, handle it and return True.
    Return False if it should be forwarded to the Nova pipeline.
    """
    cmd = text.lower().strip()
    if cmd == "help":
        print(_META_COMMANDS["help"])
        return True
    if cmd == "history":
        _print_history()
        return True
    if cmd == "clear":
        import os
        os.system("cls" if sys.platform == "win32" else "clear")
        return True
    return False


# ---------------------------------------------------------------------------
# Statistics banner
# ---------------------------------------------------------------------------

def _print_stats() -> None:
    if not _history:
        return
    total = len(_history)
    successes = sum(1 for e in _history if e["success"])
    rate = f"{successes / total * 100:.0f}%" if total else "—"

    from collections import Counter
    action_counts = Counter(e["action"] for e in _history)
    top_action = action_counts.most_common(1)[0][0] if action_counts else "—"

    print(f"\n{'─'*50}")
    print(f"  📊  Session stats")
    print(f"  Total commands  : {total}")
    print(f"  Success rate    : {rate}")
    print(f"  Most used action: {top_action}")
    print(f"{'─'*50}\n")


# ---------------------------------------------------------------------------
# Core REPL
# ---------------------------------------------------------------------------

_BANNER = """
╔══════════════════════════════════════════════════════╗
║        🤖  Nova Voice Demo  — text-input mode        ║
║   Type commands and press Enter to execute them.     ║
║   Type  help  to see meta-commands, quit  to exit.   ║
╚══════════════════════════════════════════════════════╝
"""

_EXAMPLE_COMMANDS = [
    "open chrome",
    "search for F1 standings",
    "what time is it",
    "what's today's date",
    "set volume to 70",
    "type hello world",
    "take a screenshot",
]


def _print_examples() -> None:
    print("  Example commands you can try:")
    for ex in _EXAMPLE_COMMANDS:
        print(f"    • {ex}")
    print()


def run_demo(no_tts: bool = False) -> None:
    """Main REPL loop."""
    TranscriptResult, parse_command, execute_action, speak = _import_modules(no_tts)

    print(_BANNER)
    _print_examples()

    speak("Nova text demo ready. Type a command and press enter.")

    while True:
        # ── Prompt ──────────────────────────────────────────────────────────
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()  # newline after ^C / ^D
            speak("Goodbye!")
            _print_stats()
            break

        # ── Quit ────────────────────────────────────────────────────────────
        if raw.lower() in ("quit", "exit", "q", "bye", "goodbye"):
            speak("Goodbye!")
            _print_stats()
            break

        # ── Empty input ──────────────────────────────────────────────────────
        if not raw:
            continue

        # ── Meta-commands (help / history / clear) ───────────────────────────
        if _handle_meta(raw):
            continue

        # ── Nova pipeline ────────────────────────────────────────────────────
        text = raw.lower()

        try:
            # 1. Wrap in TranscriptResult (confidence=1.0 for typed text)
            transcript = TranscriptResult(text=text, confidence=1.0)

            # 2. Parse
            cmd = parse_command(transcript)
            print(f"🧠 Parsed: {cmd.action} {cmd.params}")

            # 3. Execute
            print("⚡ Executing...")
            result = execute_action(cmd)

            # 4. Speak result
            speak(result.message)

            # 5. Status line
            if result.success:
                print("✅ Success")
            else:
                err_detail = f" — {result.error}" if result.error else ""
                print(f"❌ Failed{err_detail}")

            # 6. Record for history
            _record(
                text=text,
                action=cmd.action,
                params=cmd.params,
                success=result.success,
                message=result.message,
                error=result.error,
            )

        except Exception as exc:
            msg = f"Internal error: {exc}"
            print(f"💥 {msg}")
            speak("Sorry, something went wrong.")
            _record(
                text=text,
                action="error",
                params={},
                success=False,
                message="Internal error",
                error=str(exc),
            )

        print()  # blank line between commands for readability


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    args = _parse_args()

    if args.history:
        # Just print any persistent history and exit (future: load from file)
        _print_history()
        sys.exit(0)

    run_demo(no_tts=args.no_tts)
