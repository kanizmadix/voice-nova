"""
command_parser.py — Rule-based NLP command parser for Nova Voice Assistant.

Takes a TranscriptResult and returns a ParsedCommand by matching the
lowercased transcript text against an ordered list of regex patterns.
"""

import re
from typing import Callable, Dict, Any, List, Tuple, Optional

try:
    from models import TranscriptResult, ParsedCommand
except ImportError:
    from dataclasses import dataclass
    from typing import Optional

    @dataclass
    class TranscriptResult:
        text: str
        confidence: float

    @dataclass
    class ParsedCommand:
        action: str
        params: Dict[str, Any]
        raw_text: str
        confidence: float


# ---------------------------------------------------------------------------
# Known application name map: spoken name -> macOS .app name variant list
# ---------------------------------------------------------------------------
APP_NAME_MAP: Dict[str, List[str]] = {
    "chrome":      ["Google Chrome", "Chromium"],
    "firefox":     ["Firefox"],
    "terminal":    ["Terminal", "iTerm", "iTerm2"],
    "vscode":      ["Visual Studio Code", "Code"],
    "spotify":     ["Spotify"],
    "finder":      ["Finder"],
    "notepad":     ["TextEdit", "Notepad"],
    "calculator":  ["Calculator"],
    "safari":      ["Safari"],
    "slack":       ["Slack"],
    "zoom":        ["Zoom"],
    "discord":     ["Discord"],
    "mail":        ["Mail"],
    "messages":    ["Messages"],
    "maps":        ["Maps"],
    "music":       ["Music"],
    "photos":      ["Photos"],
    "calendar":    ["Calendar"],
    "notes":       ["Notes"],
    "reminders":   ["Reminders"],
    "preview":     ["Preview"],
    "xcode":       ["Xcode"],
}


def _normalize_app_name(raw: str) -> str:
    """Return the canonical (lowercased) app key from spoken text."""
    raw = raw.strip().lower()
    # Try direct match first
    if raw in APP_NAME_MAP:
        return raw
    # Try partial match — e.g. "vs code" -> "vscode"
    aliases = {
        "vs code": "vscode",
        "visual studio code": "vscode",
        "google chrome": "chrome",
        "iterm": "terminal",
        "iterm2": "terminal",
        "text edit": "notepad",
        "textedit": "notepad",
    }
    if raw in aliases:
        return aliases[raw]
    # Return as-is (action engine will try the raw string)
    return raw


def _normalize_url(raw: str) -> str:
    """Ensure the URL has a scheme."""
    raw = raw.strip()
    if raw.lower().startswith(("http://", "https://")):
        return raw
    return f"https://{raw}"


# ---------------------------------------------------------------------------
# Param extractor functions
# Each receives the re.Match object and returns Dict[str, Any]
# ---------------------------------------------------------------------------

def _extract_app(match: re.Match) -> Dict[str, Any]:
    app_raw = match.group("app").strip()
    return {"app": _normalize_app_name(app_raw)}


def _extract_query(match: re.Match) -> Dict[str, Any]:
    return {"query": match.group("query").strip()}


def _extract_url(match: re.Match) -> Dict[str, Any]:
    url_raw = match.group("url").strip()
    return {"url": _normalize_url(url_raw)}


def _extract_screenshot(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "screenshot"}


def _extract_time(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "time"}


def _extract_date(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "date"}


def _extract_shutdown(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "shutdown"}


def _extract_sleep(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "sleep"}


def _extract_lock(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "lock"}


def _extract_volume_up(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "volume_up"}


def _extract_volume_down(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "volume_down"}


def _extract_mute(_match: re.Match) -> Dict[str, Any]:
    return {"cmd": "mute"}


def _extract_type_text(match: re.Match) -> Dict[str, Any]:
    return {"text": match.group("text").strip()}


def _extract_copy(match: re.Match) -> Dict[str, Any]:
    return {"operation": "copy", "text": match.group("text").strip()}


def _extract_paste(_match: re.Match) -> Dict[str, Any]:
    return {"operation": "paste", "text": ""}


# ---------------------------------------------------------------------------
# Rule table: (compiled_pattern, action_name, param_extractor_fn, confidence)
#
# Ordered from most specific to least specific so that earlier rules win.
# confidence is the base confidence given to the ParsedCommand; the final
# value is weighted with the transcript confidence.
# ---------------------------------------------------------------------------

_RULES: List[Tuple[re.Pattern, str, Callable[[re.Match], Dict[str, Any]], float]] = []


def _add_rule(
    pattern: str,
    action: str,
    extractor: Callable[[re.Match], Dict[str, Any]],
    confidence: float = 0.95,
) -> None:
    _RULES.append((re.compile(pattern, re.IGNORECASE), action, extractor, confidence))


# --- open_url ---
_add_rule(
    r"(?:go\s+to|navigate\s+to|visit)\s+(?P<url>\S+)",
    "open_url", _extract_url,
)
_add_rule(
    r"open\s+(?P<url>(?:https?://\S+|\S+\.(?:com|org|net|io|gov|edu|co)\S*))",
    "open_url", _extract_url,
)

# --- open_app ---
_add_rule(
    r"(?:open|launch|start)\s+(?P<app>.+)",
    "open_app", _extract_app,
)

# --- web_search ---
_add_rule(
    r"(?:search\s+for|search|google|look\s+up)\s+(?P<query>.+)",
    "web_search", _extract_query,
)

# --- system_cmd: screenshot ---
_add_rule(
    r"(?:take\s+a?\s*screenshot|capture\s+(?:the\s+)?screen)",
    "system_cmd", _extract_screenshot,
)

# --- system_cmd: time ---
_add_rule(
    r"(?:what\s+time\s+is\s+it|what(?:'s|\s+is)\s+the\s+(?:current\s+)?time|current\s+time|tell\s+me\s+the\s+time)",
    "system_cmd", _extract_time,
)

# --- system_cmd: date ---
_add_rule(
    r"(?:what(?:'s|\s+is)\s+(?:today(?:'s|\s+is)?\s+)?(?:the\s+)?date|today(?:'s)?\s+date|what\s+day\s+is\s+it)",
    "system_cmd", _extract_date,
)

# --- system_cmd: shutdown ---
_add_rule(
    r"(?:shut\s*down(?:\s+(?:the\s+)?(?:system|computer|mac))?|power\s+off)[.!?]*$",
    "system_cmd", _extract_shutdown,
)

# --- system_cmd: sleep ---
_add_rule(
    r"(?:put\s+(?:the\s+)?(?:computer|mac|system)?\s*to\s+sleep|go\s+to\s+sleep|sleep\s+(?:now|mode)?|(?:^|\s)sleep$)",
    "system_cmd", _extract_sleep,
)

# --- system_cmd: lock ---
_add_rule(
    r"(?:lock\s+(?:the\s+)?(?:screen|computer|mac)|lock\s+screen)",
    "system_cmd", _extract_lock,
)

# --- system_cmd: volume_up ---
_add_rule(
    r"(?:volume\s+up|turn\s+(?:up\s+(?:the\s+)?volume|(?:the\s+)?volume\s+up)|increase\s+(?:the\s+)?volume)",
    "system_cmd", _extract_volume_up,
)

# --- system_cmd: volume_down ---
_add_rule(
    r"(?:volume\s+down|turn\s+(?:down\s+(?:the\s+)?volume|(?:the\s+)?volume\s+down)|decrease\s+(?:the\s+)?volume|lower\s+(?:the\s+)?volume)",
    "system_cmd", _extract_volume_down,
)

# --- system_cmd: mute ---
_add_rule(
    r"(?:mute(?:\s+(?:the\s+)?(?:audio|sound|volume))?|silence(?:\s+(?:the\s+)?(?:audio|sound))?)",
    "system_cmd", _extract_mute,
)

# --- type_text ---
_add_rule(
    r"(?:type|write)\s+(?P<text>.+)",
    "type_text", _extract_type_text,
)

# --- clipboard: paste ---
_add_rule(
    r"paste(?:\s+(?:it|that|here|this))?",
    "clipboard", _extract_paste,
)

# --- clipboard: copy ---
_add_rule(
    r"copy\s+(?P<text>.+)",
    "clipboard", _extract_copy,
)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def parse_command(transcript: TranscriptResult) -> ParsedCommand:
    """
    Parse a TranscriptResult into a ParsedCommand using rule-based matching.

    Iterates the ordered rule table and returns the first match.  Falls back
    to action="unknown" if no rule matches.

    Args:
        transcript: A TranscriptResult with .text (str) and .confidence (float).

    Returns:
        A ParsedCommand with action, params, raw_text, and confidence.
    """
    text = transcript.text.strip()
    # Match intent at the start so dictation cannot trigger embedded actions.
    command = re.sub(r"^(?:please|can you|could you)\s+", "", text, flags=re.I)

    for pattern, action, extractor, rule_confidence in _RULES:
        match = pattern.match(command)
        if match:
            try:
                params = extractor(match)
            except (IndexError, AttributeError):
                # Extractor failed to pull group — skip this rule
                continue

            # Combined confidence: geometric mean of transcript and rule confidence
            combined = round((transcript.confidence * rule_confidence) ** 0.5, 4)

            return ParsedCommand(
                action=action,
                params=params,
                raw_text=text,
                confidence=combined,
            )

    # Fallback: unknown
    return ParsedCommand(
        action="unknown",
        params={"raw": text},
        raw_text=text,
        confidence=0.0,
    )
