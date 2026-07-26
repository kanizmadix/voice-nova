"""
models.py — Shared dataclasses for inter-module messages in Nova Voice Assistant.
All modules must import from here; do NOT redefine these elsewhere.
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any


@dataclass
class TranscriptResult:
    """Output of voice_input — the raw transcribed text from Whisper."""
    text: str           # raw transcribed text, lowercased
    confidence: float   # 0.0–1.0, use 1.0 if Whisper doesn't give confidence


@dataclass
class ParsedCommand:
    """Output of command_parser — structured representation of a spoken command."""
    action: str                    # e.g. "open_app", "web_search", "system_cmd", "unknown"
    params: Dict[str, Any]         # e.g. {"app": "chrome"}, {"query": "F1 standings"}
    raw_text: str                  # original transcript
    confidence: float              # 0.0–1.0


@dataclass
class ActionResult:
    """Output of action_engine — result of executing a parsed command."""
    success: bool
    message: str                   # human-readable, will be spoken aloud
    error: Optional[str] = None
