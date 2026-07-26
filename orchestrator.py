"""
orchestrator.py — The main pipeline: listen → parse → execute → respond.

The VoiceOrchestrator ties together all four subsystems:
    voice_input    : mic capture + Whisper STT + wake word detection
    command_parser : NLP-style intent + entity extraction  (external agent)
    action_engine  : executes the structured command       (external agent)
    voice_output   : TTS playback                          (external agent)

Only the three external modules are expected to follow the interface contract
defined in models.py — this file must not assume their internals.
"""

from __future__ import annotations

import sys
import traceback
import logging
from typing import NoReturn

# Internal modules
from models import TranscriptResult, ParsedCommand, ActionResult

# These three are implemented by other agents.  Import defensively so that
# the orchestrator file itself can always be imported even if they are absent
# (useful during development / unit testing).
try:
    from voice_input import listen_for_command
except ImportError as _e:
    raise ImportError(f"voice_input module missing: {_e}") from _e

try:
    from command_parser import parse_command          # type: ignore[import]
except ImportError as _e:
    raise ImportError(
        "command_parser.py not found. "
        "This module must be provided by a separate agent."
    ) from _e

try:
    from action_engine import execute_action          # type: ignore[import]
except ImportError as _e:
    raise ImportError(
        "action_engine.py not found. "
        "This module must be provided by a separate agent."
    ) from _e

try:
    from voice_output import speak                    # type: ignore[import]
except ImportError as _e:
    raise ImportError(
        "voice_output.py not found. "
        "This module must be provided by a separate agent."
    ) from _e

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("nova.orchestrator")


# ---------------------------------------------------------------------------
# Pipeline stage helpers
# ---------------------------------------------------------------------------

def _stage_listen() -> TranscriptResult:
    """Phase 1 — capture microphone audio and transcribe to text."""
    print("\n🎤  [LISTEN]  Waiting for wake word…")
    result: TranscriptResult = listen_for_command()
    log.info("Transcript: '%s'  (confidence=%.2f)", result.text, result.confidence)
    return result


def _stage_parse(transcript: TranscriptResult) -> ParsedCommand:
    """Phase 2 — convert raw transcript to a structured ParsedCommand."""
    print(f"🧠  [PARSE]   '{transcript.text}'")
    command: ParsedCommand = parse_command(transcript)
    log.info(
        "ParsedCommand: action=%s  params=%s  confidence=%.2f",
        command.action,
        command.params,
        command.confidence,
    )
    return command


def _stage_execute(command: ParsedCommand) -> ActionResult:
    """Phase 3 — execute the structured command and obtain a result."""
    print(f"⚡  [EXECUTE] action={command.action}  params={command.params}")
    result: ActionResult = execute_action(command)
    if result.success:
        log.info("ActionResult: OK — %s", result.message)
    else:
        log.warning("ActionResult: FAIL — %s | error=%s", result.message, result.error)
    return result


def _stage_speak(message: str) -> None:
    """Phase 4 — speak the result message aloud via TTS."""
    print(f"🔊  [SPEAK]   '{message}'")
    speak(message)


# ---------------------------------------------------------------------------
# Main orchestrator class
# ---------------------------------------------------------------------------

class VoiceOrchestrator:
    """
    Ties together all four pipeline stages in an infinite run loop.

    Usage
    -----
        VoiceOrchestrator().run()

    Lifecycle
    ---------
        * KeyboardInterrupt  →  graceful shutdown (says "Goodbye", exits 0)
        * Any other exception per iteration  →  logged, spoken apology, loop continues
    """

    # Message spoken when shutting down
    GOODBYE_MESSAGE = "Goodbye! Nova is shutting down."

    # Message spoken when an unexpected error occurs in one iteration
    ERROR_MESSAGE = "Sorry, I had trouble with that. Please try again."

    # Minimum transcript length to bother parsing (avoids acting on noise)
    MIN_COMMAND_LENGTH = 2

    def run(self) -> NoReturn:  # type: ignore[return]
        """
        Start the infinite listen → parse → execute → speak loop.

        This method never returns normally; it exits via SystemExit on
        KeyboardInterrupt or after an unrecoverable startup error.
        """
        log.info("VoiceOrchestrator started.")

        while True:
            try:
                # ── Stage 1: Listen ──────────────────────────────────────
                transcript = _stage_listen()

                # Guard: ignore empty or too-short transcripts (mic noise, etc.)
                if not transcript.text or len(transcript.text.strip()) < self.MIN_COMMAND_LENGTH:
                    log.debug("Transcript too short — skipping.")
                    continue

                # ── Stage 2: Parse ───────────────────────────────────────
                command = _stage_parse(transcript)

                # ── Stage 3: Execute ─────────────────────────────────────
                result = _stage_execute(command)

                # ── Stage 4: Speak ───────────────────────────────────────
                _stage_speak(result.message)

            except KeyboardInterrupt:
                print("\n\n[NOVA] KeyboardInterrupt received — shutting down…")
                log.info("KeyboardInterrupt — shutting down gracefully.")
                try:
                    _stage_speak(self.GOODBYE_MESSAGE)
                except Exception:
                    # Voice output might itself fail; that's acceptable here.
                    print(f"🔊  {self.GOODBYE_MESSAGE}")
                sys.exit(0)

            except Exception as exc:  # noqa: BLE001
                log.error("Unhandled exception in pipeline iteration: %s", exc)
                if __debug__:
                    traceback.print_exc()
                try:
                    _stage_speak(self.ERROR_MESSAGE)
                except Exception:
                    print(f"🔊  {self.ERROR_MESSAGE}")
                # Continue the loop — a single bad iteration should not crash Nova.
                continue
