"""
voice_output.py — Text-to-speech for Nova Voice Assistant.

Primary engine: pyttsx3 (cross-platform, offline, zero model download).
Fallback engine: Coqui TTS (higher quality, requires GPU/CPU model download).

Usage:
    from voice_output import speak, speak_async

    speak("Hello, how can I help you?")          # blocks until done
    t = speak_async("Processing your request")   # returns immediately
"""

import threading
import sys
from typing import Optional

# ---------------------------------------------------------------------------
# Module-level pyttsx3 singleton — initialised once, reused on every call.
# Re-initialising pyttsx3 per call causes thread / event-loop conflicts.
# ---------------------------------------------------------------------------
_engine = None
_lock = threading.Lock()
_tts_backend: str = "pyttsx3"  # "pyttsx3" | "coqui" | "none"


def _get_engine():
    """Lazy-init and return the pyttsx3 engine singleton."""
    global _engine
    if _engine is None:
        try:
            import pyttsx3  # type: ignore
            _engine = pyttsx3.init()
            _engine.setProperty("rate", 175)     # 150-200 wpm feels natural
            _engine.setProperty("volume", 0.9)   # 0.0–1.0

            # Prefer a female-sounding voice when available (index 1 on most
            # platforms).  Fall back silently if only one voice exists.
            voices = _engine.getProperty("voices")
            if voices and len(voices) > 1:
                _engine.setProperty("voice", voices[1].id)
            elif voices:
                _engine.setProperty("voice", voices[0].id)
        except Exception as exc:
            print(f"[voice_output] pyttsx3 init failed: {exc}")
            _engine = None
    return _engine


# ---------------------------------------------------------------------------
# Optional Coqui TTS fallback — only imported / loaded when pyttsx3 is absent.
# Coqui requires `pip install TTS` and downloads a model on first use (~150 MB).
# ---------------------------------------------------------------------------
_coqui_tts = None


def _get_coqui():
    """Lazy-init Coqui TTS.  Returns None if the library is not installed."""
    global _coqui_tts
    if _coqui_tts is None:
        try:
            from TTS.api import TTS as CoquiTTS  # type: ignore
            # LJSpeech is small (~50 MB) and runs on CPU
            _coqui_tts = CoquiTTS(model_name="tts_models/en/ljspeech/tacotron2-DDC",
                                  progress_bar=False, gpu=False)
            print("[voice_output] Coqui TTS loaded as fallback")
        except ImportError:
            pass  # Coqui not installed — silent fallback to print-only
        except Exception as exc:
            print(f"[voice_output] Coqui TTS init warning: {exc}")
    return _coqui_tts


def _detect_backend() -> str:
    """Return which TTS backend is available: 'pyttsx3', 'coqui', or 'none'."""
    try:
        import pyttsx3  # noqa: F401  # type: ignore
        return "pyttsx3"
    except ImportError:
        pass
    try:
        from TTS.api import TTS  # noqa: F401  # type: ignore
        return "coqui"
    except ImportError:
        pass
    return "none"


# Detect once at import time
_tts_backend = _detect_backend()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def speak(text: str) -> None:
    """Speak *text* aloud.  Thread-safe.  Blocks until audio playback is done.

    Falls back gracefully:
      1. pyttsx3 (preferred — offline, instant)
      2. Coqui TTS (high-quality, needs library + model)
      3. Print-only (if neither library is available)
    """
    if not text or not text.strip():
        return

    print(f"🔊 Nova: {text}")

    with _lock:
        if _tts_backend == "pyttsx3":
            _speak_pyttsx3(text)
        elif _tts_backend == "coqui":
            _speak_coqui(text)
        else:
            # Neither library available — already printed above, nothing more to do.
            pass


def speak_async(text: str) -> threading.Thread:
    """Speak *text* without blocking the caller.

    Returns the daemon Thread so the caller can join() if needed.
    """
    t = threading.Thread(target=speak, args=(text,), daemon=True)
    t.start()
    return t


# ---------------------------------------------------------------------------
# Backend-specific helpers (private)
# ---------------------------------------------------------------------------

def _speak_pyttsx3(text: str) -> None:
    """Speak using pyttsx3.  Caller must hold *_lock*."""
    engine = _get_engine()
    if engine is None:
        print("[voice_output] pyttsx3 engine unavailable — skipping audio")
        return
    try:
        engine.say(text)
        engine.runAndWait()
    except RuntimeError as exc:
        # "run loop already started" can happen in certain thread contexts;
        # try stopping and retrying once.
        print(f"[voice_output] pyttsx3 runtime error ({exc}); retrying once")
        try:
            engine.stop()
            engine.say(text)
            engine.runAndWait()
        except Exception as inner:
            print(f"[voice_output] pyttsx3 retry failed: {inner}")
    except Exception as exc:
        print(f"[voice_output] pyttsx3 speak error: {exc}")


def _speak_coqui(text: str) -> None:
    """Speak using Coqui TTS.  Caller must hold *_lock*."""
    import tempfile
    import os

    tts = _get_coqui()
    if tts is None:
        return
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp_path = f.name

        tts.tts_to_file(text=text, file_path=tmp_path)

        # Play the WAV file using the platform's default player
        if sys.platform == "darwin":
            os.system(f"afplay '{tmp_path}'")
        elif sys.platform.startswith("linux"):
            # aplay is standard on most Linux distros; fallback to paplay
            if os.system(f"aplay -q '{tmp_path}' 2>/dev/null") != 0:
                os.system(f"paplay '{tmp_path}' 2>/dev/null")
        elif sys.platform == "win32":
            import winsound  # type: ignore
            winsound.PlaySound(tmp_path, winsound.SND_FILENAME)
    except Exception as exc:
        print(f"[voice_output] Coqui TTS speak error: {exc}")
    finally:
        try:
            os.remove(tmp_path)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Utility / test helpers
# ---------------------------------------------------------------------------

def set_rate(wpm: int) -> None:
    """Adjust the speech rate in words per minute (applies to pyttsx3 only)."""
    with _lock:
        engine = _get_engine()
        if engine:
            engine.setProperty("rate", max(80, min(300, wpm)))


def set_volume(level: float) -> None:
    """Adjust the volume (0.0–1.0, applies to pyttsx3 only)."""
    with _lock:
        engine = _get_engine()
        if engine:
            engine.setProperty("volume", max(0.0, min(1.0, level)))


def list_voices() -> list:
    """Return the list of available pyttsx3 voice objects (for diagnostics)."""
    with _lock:
        engine = _get_engine()
        if engine:
            return list(engine.getProperty("voices") or [])
    return []


def get_backend() -> str:
    """Return the active TTS backend name: 'pyttsx3', 'coqui', or 'none'."""
    return _tts_backend


def test_tts() -> None:
    """Quick smoke-test: speaks a greeting and prints the active backend."""
    print(f"[voice_output] Active backend: {_tts_backend}")
    speak("Nova voice assistant ready. How can I help you?")


# ---------------------------------------------------------------------------
# Allow running as a standalone script for quick testing
#   python voice_output.py
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    test_tts()
