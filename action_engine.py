"""
action_engine.py — Executes parsed commands for Nova Voice Assistant.

Takes a ParsedCommand and performs the appropriate system action,
returning an ActionResult describing outcome and a speakable message.
"""

import os
import sys
import subprocess
import webbrowser
import urllib.parse
from datetime import datetime
from typing import Dict, Callable

try:
    import pyautogui
    _PYAUTOGUI_AVAILABLE = True
except ImportError:
    _PYAUTOGUI_AVAILABLE = False

try:
    from models import ParsedCommand, ActionResult
except ImportError:
    from dataclasses import dataclass
    from typing import Optional, Any

    @dataclass
    class ParsedCommand:
        action: str
        params: Dict[str, Any]
        raw_text: str
        confidence: float

    @dataclass
    class ActionResult:
        success: bool
        message: str
        error: Optional[str] = None

# Import the app name map from command_parser so we have a single source of truth.
try:
    from command_parser import APP_NAME_MAP
except ImportError:
    APP_NAME_MAP = {}


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

_IS_MACOS = sys.platform == "darwin"
_IS_WINDOWS = sys.platform == "win32"
_IS_LINUX = sys.platform.startswith("linux")


def _open_app_macos(app_key: str) -> ActionResult:
    """
    Try to open an application on macOS.

    Strategy:
      1. Try each variant in APP_NAME_MAP with `open -a`.
      2. Try the raw app_key directly with `open -a`.
      3. Fall back to webbrowser.open for known browser keys.
    """
    candidates = list(APP_NAME_MAP.get(app_key, [])) + [app_key.title(), app_key]

    last_error: str = ""
    for name in candidates:
        try:
            result = subprocess.run(
                ["open", "-a", name],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                display = APP_NAME_MAP.get(app_key, [name])[0] if app_key in APP_NAME_MAP else name
                return ActionResult(True, f"Opening {display} now.")
            last_error = result.stderr.strip()
        except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
            last_error = str(exc)

    # Fallback for browsers: open via webbrowser module
    browser_urls = {
        "chrome":  "https://www.google.com",
        "firefox": "https://www.google.com",
        "safari":  "https://www.apple.com",
    }
    if app_key in browser_urls:
        try:
            webbrowser.open(browser_urls[app_key])
            return ActionResult(True, f"Opening {app_key.title()} now.")
        except Exception as exc:
            last_error = str(exc)

    return ActionResult(
        False,
        f"I couldn't find an app called {app_key}. Make sure it's installed.",
        error=last_error,
    )


def _open_app_windows(app_key: str) -> ActionResult:
    """Open an application on Windows using the start command."""
    candidates = list(APP_NAME_MAP.get(app_key, [])) + [app_key.title(), app_key]
    last_error: str = ""
    for name in candidates:
        try:
            subprocess.Popen(["start", "", name], shell=True)
            return ActionResult(True, f"Opening {name} now.")
        except Exception as exc:
            last_error = str(exc)
    return ActionResult(
        False,
        f"I couldn't open {app_key} on Windows.",
        error=last_error,
    )


def _open_app_linux(app_key: str) -> ActionResult:
    """Open an application on Linux via xdg-open or direct exec."""
    candidates = list(APP_NAME_MAP.get(app_key, [])) + [app_key.lower(), app_key]
    last_error: str = ""
    for name in candidates:
        try:
            subprocess.Popen([name.lower().replace(" ", "-")])
            return ActionResult(True, f"Opening {name} now.")
        except Exception as exc:
            last_error = str(exc)
    return ActionResult(
        False,
        f"I couldn't open {app_key} on this system.",
        error=last_error,
    )


# ---------------------------------------------------------------------------
# Action handlers
# ---------------------------------------------------------------------------

def _handle_open_app(command: ParsedCommand) -> ActionResult:
    app_key = str(command.params.get("app", "")).strip().lower()
    if not app_key:
        return ActionResult(False, "I didn't catch which app to open. Could you repeat that?")

    if _IS_MACOS:
        return _open_app_macos(app_key)
    elif _IS_WINDOWS:
        return _open_app_windows(app_key)
    else:
        return _open_app_linux(app_key)


def _handle_web_search(command: ParsedCommand) -> ActionResult:
    query = str(command.params.get("query", "")).strip()
    if not query:
        return ActionResult(False, "I didn't catch what you wanted to search for. Could you repeat that?")

    try:
        encoded = urllib.parse.quote(query)
        url = f"https://www.google.com/search?q={encoded}"
        webbrowser.open(url)
        return ActionResult(True, f"Searching for {query}.")
    except Exception as exc:
        return ActionResult(
            False,
            f"I couldn't perform the search for {query}.",
            error=str(exc),
        )


def _handle_open_url(command: ParsedCommand) -> ActionResult:
    url = str(command.params.get("url", "")).strip()
    if not url:
        return ActionResult(False, "I didn't catch the URL. Could you repeat that?")

    # Ensure scheme is present
    if not url.startswith(("http://", "https://")):
        url = f"https://{url}"

    try:
        webbrowser.open(url)
        return ActionResult(True, f"Opening {url}.")
    except Exception as exc:
        return ActionResult(
            False,
            f"I couldn't open {url}.",
            error=str(exc),
        )


def _handle_screenshot(_command: ParsedCommand) -> ActionResult:
    if not _PYAUTOGUI_AVAILABLE:
        return ActionResult(
            False,
            "Screenshot functionality requires pyautogui. Please install it with: pip install pyautogui",
            error="pyautogui not installed",
        )
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        desktop = os.path.expanduser("~/Desktop")
        filename = os.path.join(desktop, f"nova_screenshot_{timestamp}.png")
        screenshot = pyautogui.screenshot()
        screenshot.save(filename)
        return ActionResult(True, f"Screenshot saved to your Desktop as nova_screenshot_{timestamp}.png")
    except Exception as exc:
        return ActionResult(False, "I couldn't take the screenshot.", error=str(exc))


def _handle_time(_command: ParsedCommand) -> ActionResult:
    try:
        current_time = datetime.now().strftime("%I:%M %p")
        return ActionResult(True, f"The current time is {current_time}.")
    except Exception as exc:
        return ActionResult(False, "I couldn't get the current time.", error=str(exc))


def _handle_date(_command: ParsedCommand) -> ActionResult:
    try:
        current_date = datetime.now().strftime("%A, %B %d, %Y")
        return ActionResult(True, f"Today is {current_date}.")
    except Exception as exc:
        return ActionResult(False, "I couldn't get today's date.", error=str(exc))


def _handle_shutdown(_command: ParsedCommand) -> ActionResult:
    print(
        "\n[NOVA WARNING] Shutdown command received. "
        "The system will attempt to shut down in 1 minute. "
        "Run 'shutdown -c' or 'sudo shutdown -c' to cancel.\n"
    )
    try:
        if _IS_MACOS or _IS_LINUX:
            subprocess.run(["shutdown", "-h", "now"], check=True)
        elif _IS_WINDOWS:
            subprocess.run(["shutdown", "/s", "/t", "60"], check=True)
        return ActionResult(True, "Shutting down the system now. Goodbye!")
    except Exception as exc:
        return ActionResult(
            False,
            "I couldn't initiate the shutdown. You may need administrator privileges.",
            error=str(exc),
        )


def _handle_sleep(_command: ParsedCommand) -> ActionResult:
    try:
        if _IS_MACOS:
            subprocess.run(["pmset", "sleepnow"], check=True)
        elif _IS_LINUX:
            subprocess.run(["systemctl", "suspend"], check=True)
        elif _IS_WINDOWS:
            subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], check=True)
        return ActionResult(True, "Putting the system to sleep. Goodnight!")
    except Exception as exc:
        return ActionResult(False, "I couldn't put the system to sleep.", error=str(exc))


def _handle_lock(_command: ParsedCommand) -> ActionResult:
    try:
        if _IS_MACOS:
            subprocess.run(
                ["osascript", "-e",
                 'tell application "System Events" to keystroke "q" using {command down, control down}'],
                check=True,
            )
        elif _IS_LINUX:
            # Try common Linux screen lockers
            for cmd in [["gnome-screensaver-command", "--lock"],
                        ["xdg-screensaver", "lock"],
                        ["loginctl", "lock-session"]]:
                try:
                    subprocess.run(cmd, check=True)
                    break
                except (FileNotFoundError, subprocess.CalledProcessError):
                    continue
        elif _IS_WINDOWS:
            subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"], check=True)
        return ActionResult(True, "Locking the screen now.")
    except Exception as exc:
        return ActionResult(False, "I couldn't lock the screen.", error=str(exc))


def _handle_volume_up(_command: ParsedCommand) -> ActionResult:
    try:
        if _IS_MACOS:
            subprocess.run(
                ["osascript", "-e",
                 "set volume output volume (output volume of (get volume settings) + 10)"],
                check=True,
            )
        elif _IS_LINUX:
            subprocess.run(["amixer", "-D", "pulse", "sset", "Master", "10%+"], check=True)
        elif _IS_WINDOWS:
            # Use nircmd if available, otherwise fall through
            subprocess.run(["nircmd.exe", "changesysvolume", "6554"], check=True)
        return ActionResult(True, "Volume turned up.")
    except Exception as exc:
        return ActionResult(False, "I couldn't increase the volume.", error=str(exc))


def _handle_volume_down(_command: ParsedCommand) -> ActionResult:
    try:
        if _IS_MACOS:
            subprocess.run(
                ["osascript", "-e",
                 "set volume output volume (output volume of (get volume settings) - 10)"],
                check=True,
            )
        elif _IS_LINUX:
            subprocess.run(["amixer", "-D", "pulse", "sset", "Master", "10%-"], check=True)
        elif _IS_WINDOWS:
            subprocess.run(["nircmd.exe", "changesysvolume", "-6554"], check=True)
        return ActionResult(True, "Volume turned down.")
    except Exception as exc:
        return ActionResult(False, "I couldn't decrease the volume.", error=str(exc))


def _handle_mute(_command: ParsedCommand) -> ActionResult:
    try:
        if _IS_MACOS:
            subprocess.run(
                ["osascript", "-e", "set volume with output muted"],
                check=True,
            )
        elif _IS_LINUX:
            subprocess.run(["amixer", "-D", "pulse", "sset", "Master", "toggle"], check=True)
        elif _IS_WINDOWS:
            subprocess.run(["nircmd.exe", "mutesysvolume", "1"], check=True)
        return ActionResult(True, "Audio muted.")
    except Exception as exc:
        return ActionResult(False, "I couldn't mute the audio.", error=str(exc))


def _handle_type_text(command: ParsedCommand) -> ActionResult:
    if not _PYAUTOGUI_AVAILABLE:
        return ActionResult(
            False,
            "Typing functionality requires pyautogui. Please install it with: pip install pyautogui",
            error="pyautogui not installed",
        )
    text = str(command.params.get("text", "")).strip()
    if not text:
        return ActionResult(False, "I didn't catch what you wanted me to type. Could you repeat that?")
    try:
        pyautogui.write(text, interval=0.05)
        return ActionResult(True, f"Typing: {text}")
    except Exception as exc:
        return ActionResult(False, "I couldn't type that text.", error=str(exc))


def _handle_clipboard(command: ParsedCommand) -> ActionResult:
    operation = str(command.params.get("operation", "")).strip().lower()
    text = str(command.params.get("text", "")).strip()

    if operation == "copy":
        if not text:
            return ActionResult(False, "I didn't catch what you wanted to copy. Could you repeat that?")
        try:
            if _IS_MACOS:
                proc = subprocess.run(
                    ["pbcopy"],
                    input=text.encode("utf-8"),
                    check=True,
                )
            elif _IS_LINUX:
                proc = subprocess.run(
                    ["xclip", "-selection", "clipboard"],
                    input=text.encode("utf-8"),
                    check=True,
                )
            elif _IS_WINDOWS:
                proc = subprocess.run(
                    ["clip"],
                    input=text.encode("utf-8"),
                    check=True,
                )
            return ActionResult(True, f"Copied to clipboard: {text}")
        except Exception as exc:
            return ActionResult(False, "I couldn't copy that to the clipboard.", error=str(exc))

    elif operation == "paste":
        if not _PYAUTOGUI_AVAILABLE:
            # Fall back to keyboard shortcut via subprocess/osascript
            try:
                if _IS_MACOS:
                    subprocess.run(
                        ["osascript", "-e",
                         'tell application "System Events" to keystroke "v" using command down'],
                        check=True,
                    )
                    return ActionResult(True, "Pasted from clipboard.")
                else:
                    return ActionResult(
                        False,
                        "Paste functionality requires pyautogui. Please install it with: pip install pyautogui",
                        error="pyautogui not installed",
                    )
            except Exception as exc:
                return ActionResult(False, "I couldn't paste from the clipboard.", error=str(exc))
        try:
            import pyautogui as _pag
            _pag.hotkey("ctrl" if not _IS_MACOS else "command", "v")
            return ActionResult(True, "Pasted from clipboard.")
        except Exception as exc:
            return ActionResult(False, "I couldn't paste from the clipboard.", error=str(exc))

    return ActionResult(False, "I didn't understand that clipboard command.", error=f"Unknown operation: {operation}")


def _handle_unknown(command: ParsedCommand) -> ActionResult:
    return ActionResult(
        False,
        (
            "I didn't understand that command. "
            "Try saying something like: open Chrome, search for something, "
            "take a screenshot, or what time is it."
        ),
    )


# ---------------------------------------------------------------------------
# System-command dispatch table
# ---------------------------------------------------------------------------

_SYSTEM_CMD_HANDLERS: Dict[str, Callable[[ParsedCommand], ActionResult]] = {
    "screenshot": _handle_screenshot,
    "time":       _handle_time,
    "date":       _handle_date,
    "shutdown":   _handle_shutdown,
    "sleep":      _handle_sleep,
    "lock":       _handle_lock,
    "volume_up":  _handle_volume_up,
    "volume_down": _handle_volume_down,
    "mute":       _handle_mute,
}


def _handle_system_cmd(command: ParsedCommand) -> ActionResult:
    cmd = str(command.params.get("cmd", "")).strip().lower()
    handler = _SYSTEM_CMD_HANDLERS.get(cmd)
    if handler is None:
        return ActionResult(
            False,
            f"I don't know how to handle the system command: {cmd}",
            error=f"Unknown system_cmd: {cmd}",
        )
    return handler(command)


# ---------------------------------------------------------------------------
# Top-level action dispatch table
# ---------------------------------------------------------------------------

_ACTION_HANDLERS: Dict[str, Callable[[ParsedCommand], ActionResult]] = {
    "open_app":   _handle_open_app,
    "web_search": _handle_web_search,
    "open_url":   _handle_open_url,
    "system_cmd": _handle_system_cmd,
    "type_text":  _handle_type_text,
    "clipboard":  _handle_clipboard,
    "unknown":    _handle_unknown,
}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def execute_action(command: ParsedCommand) -> ActionResult:
    """
    Execute a ParsedCommand and return an ActionResult.

    Dispatches to the appropriate handler based on command.action.
    All exceptions are caught and surfaced as failed ActionResults so
    the caller (e.g. main loop / TTS engine) always gets a speakable message.

    Args:
        command: A ParsedCommand produced by command_parser.parse_command().

    Returns:
        An ActionResult with success flag, a human-readable/speakable message,
        and an optional error string for logging.
    """
    handler = _ACTION_HANDLERS.get(command.action, _handle_unknown)
    try:
        return handler(command)
    except Exception as exc:
        return ActionResult(
            False,
            "Something went wrong while executing that command. Please try again.",
            error=str(exc),
        )
