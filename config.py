"""
config.py — All constants and settings for Nova Voice Assistant.
Import from here instead of hardcoding values in other modules.
"""

import os
import sys
from typing import List, Dict

# ---------------------------------------------------------------------------
# Wake word configuration
# ---------------------------------------------------------------------------
WAKE_WORDS: List[str] = ["nova", "hey nova", "jarvis", "hey jarvis"]

# ---------------------------------------------------------------------------
# Audio / recording settings
# ---------------------------------------------------------------------------
SAMPLE_RATE: int = 16000          # Hz — Whisper expects 16 kHz
CHANNELS: int = 1                 # Mono
RECORD_SECONDS: int = 8           # max recording window after wake word detected
SILENCE_THRESHOLD: float = 0.01   # RMS amplitude below this is treated as silence
SILENCE_DURATION: float = 1.5     # consecutive seconds of silence to stop early

# ---------------------------------------------------------------------------
# Whisper (faster-whisper) settings
# ---------------------------------------------------------------------------
WHISPER_MODEL: str = "base.en"         # fast, english-only model
WHISPER_DEVICE: str = "cpu"
WHISPER_COMPUTE_TYPE: str = "int8"
WHISPER_BEAM_SIZE: int = 5
WHISPER_LANGUAGE: str = "en"

# ---------------------------------------------------------------------------
# Minimum confidence to act on a transcript (0.0 = always act)
# ---------------------------------------------------------------------------
MIN_CONFIDENCE: float = 0.0

# ---------------------------------------------------------------------------
# App launch commands — tried in order, first one found on PATH wins.
# Keys are canonical app names (lowercase); values are ordered candidate
# shell commands / binary names.
# ---------------------------------------------------------------------------
APPS: Dict[str, List[str]] = {
    "chrome": [
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "open -a 'Google Chrome'",
    ],
    "firefox": [
        "firefox",
        "open -a Firefox",
    ],
    "terminal": [
        "open -a Terminal",
        "gnome-terminal",
        "xfce4-terminal",
        "xterm",
    ],
    "vscode": [
        "code",
        "open -a 'Visual Studio Code'",
    ],
    "spotify": [
        "open -a Spotify",
        "spotify",
    ],
    "finder": [
        "open -a Finder",
    ],
    "safari": [
        "open -a Safari",
    ],
    "slack": [
        "open -a Slack",
        "slack",
    ],
    "zoom": [
        "open -a zoom.us",
        "zoom",
    ],
    "notes": [
        "open -a Notes",
    ],
    "calculator": [
        "open -a Calculator",
        "gnome-calculator",
        "kcalc",
    ],
    "mail": [
        "open -a Mail",
        "thunderbird",
        "evolution",
    ],
    "photos": [
        "open -a Photos",
    ],
    "preview": [
        "open -a Preview",
    ],
    "activity monitor": [
        "open -a 'Activity Monitor'",
    ],
    "system preferences": [
        "open -a 'System Preferences'",
        "open -a 'System Settings'",
    ],
}

# ---------------------------------------------------------------------------
# Platform detection helpers (used by action_engine)
# ---------------------------------------------------------------------------
PLATFORM: str = sys.platform  # "darwin", "linux", "win32"

IS_MACOS: bool = PLATFORM == "darwin"
IS_LINUX: bool = PLATFORM.startswith("linux")
IS_WINDOWS: bool = PLATFORM == "win32"

# ---------------------------------------------------------------------------
# Web search URL templates
# ---------------------------------------------------------------------------
SEARCH_ENGINES: Dict[str, str] = {
    "google": "https://www.google.com/search?q={query}",
    "duckduckgo": "https://duckduckgo.com/?q={query}",
    "bing": "https://www.bing.com/search?q={query}",
}
DEFAULT_SEARCH_ENGINE: str = "google"

# ---------------------------------------------------------------------------
# Logging / debug
# ---------------------------------------------------------------------------
DEBUG: bool = os.environ.get("NOVA_DEBUG", "0") == "1"
LOG_TRANSCRIPTS: bool = os.environ.get("NOVA_LOG_TRANSCRIPTS", "1") == "1"
