"""
voice_input.py — Microphone capture, Whisper STT, and wake-word detection.

Public API
----------
listen_for_command() -> TranscriptResult
    Blocks until a wake word is detected followed by a command.
    Returns a TranscriptResult whose .text has the wake word stripped.

transcribe_audio(audio_array: np.ndarray, sample_rate: int) -> TranscriptResult
    Transcribes a pre-recorded NumPy float32 array.
"""

from __future__ import annotations

import time
import threading
from typing import Optional, Tuple

import numpy as np
import sounddevice as sd

from config import (
    SAMPLE_RATE,
    CHANNELS,
    RECORD_SECONDS,
    SILENCE_THRESHOLD,
    SILENCE_DURATION,
    WAKE_WORDS,
    WHISPER_MODEL,
    WHISPER_DEVICE,
    WHISPER_COMPUTE_TYPE,
    WHISPER_BEAM_SIZE,
    WHISPER_LANGUAGE,
    DEBUG,
)
from models import TranscriptResult

# ---------------------------------------------------------------------------
# Lazy-load the Whisper model once (expensive to initialise)
# ---------------------------------------------------------------------------
_whisper_model = None
_model_lock = threading.Lock()


def _get_model():
    """Return the singleton CTranslate2 Whisper model, loading it on first call."""
    global _whisper_model
    if _whisper_model is None:
        with _model_lock:
            if _whisper_model is None:
                from faster_whisper import WhisperModel  # type: ignore
                print(
                    f"[NOVA] Loading Whisper model '{WHISPER_MODEL}' "
                    f"(device={WHISPER_DEVICE}, compute_type={WHISPER_COMPUTE_TYPE}) …"
                )
                _whisper_model = WhisperModel(
                    WHISPER_MODEL,
                    device=WHISPER_DEVICE,
                    compute_type=WHISPER_COMPUTE_TYPE,
                )
                print("[NOVA] Whisper model loaded.")
    return _whisper_model


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _rms(audio: np.ndarray) -> float:
    """Return root-mean-square amplitude of an audio array."""
    if audio.size == 0:
        return 0.0
    return float(np.sqrt(np.mean(audio.astype(np.float64) ** 2)))


def _record_chunk(duration: float, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Record *duration* seconds of mono audio and return a float32 array."""
    frames = int(duration * sample_rate)
    recording = sd.rec(
        frames,
        samplerate=sample_rate,
        channels=CHANNELS,
        dtype="float32",
        blocking=True,
    )
    # Shape: (frames, 1) → flatten to (frames,)
    return recording.flatten()


def _strip_wake_word(text: str) -> Tuple[bool, str]:
    """
    Check whether *text* contains a wake word.

    Returns (found, stripped_text) where stripped_text has the wake-word
    prefix removed (and any leading punctuation/whitespace trimmed).
    Wake words are matched longest-first to avoid "nova" matching inside
    "hey nova".
    """
    lowered = text.lower().strip()
    # Sort longest first so "hey nova" is matched before "nova"
    for wake_word in sorted(WAKE_WORDS, key=len, reverse=True):
        if lowered.startswith(wake_word):
            remainder = lowered[len(wake_word):].lstrip(" ,.:;-").strip()
            return True, remainder
        # Also handle wake word anywhere in very short utterances (e.g. "hey nova")
        if lowered == wake_word:
            return True, ""
    return False, lowered


# ---------------------------------------------------------------------------
# Core transcription
# ---------------------------------------------------------------------------

def transcribe_audio(audio_array: np.ndarray, sample_rate: int = SAMPLE_RATE) -> TranscriptResult:
    """
    Transcribe a NumPy float32 audio array using faster-whisper.

    Parameters
    ----------
    audio_array : np.ndarray
        1-D float32 array of audio samples.
    sample_rate : int
        Sample rate of the audio (faster-whisper expects 16 kHz).

    Returns
    -------
    TranscriptResult
        .text is lowercased.  .confidence is 1.0 (faster-whisper segment
        no_speech_prob is used as a proxy when available).
    """
    model = _get_model()

    # faster-whisper needs float32, 1-D, at 16 kHz
    if audio_array.ndim != 1:
        audio_array = audio_array.flatten()
    audio_array = audio_array.astype(np.float32)

    segments, info = model.transcribe(
        audio_array,
        language=WHISPER_LANGUAGE,
        beam_size=WHISPER_BEAM_SIZE,
        vad_filter=True,          # built-in voice-activity detection
        vad_parameters=dict(min_silence_duration_ms=500),
    )

    # Collect all segment texts
    full_text = ""
    avg_no_speech = 0.0
    seg_count = 0
    for seg in segments:
        full_text += seg.text + " "
        avg_no_speech += getattr(seg, "no_speech_prob", 0.0)
        seg_count += 1

    full_text = full_text.strip().lower()
    # Convert no_speech_prob → confidence  (0.0 no_speech → 1.0 confidence)
    confidence = 1.0 - (avg_no_speech / seg_count) if seg_count > 0 else 1.0
    confidence = max(0.0, min(1.0, confidence))

    if DEBUG:
        print(f"[DEBUG] Transcript: '{full_text}' (confidence={confidence:.2f})")

    return TranscriptResult(text=full_text, confidence=confidence)


# ---------------------------------------------------------------------------
# Wake-word polling loop (short-window approach)
# ---------------------------------------------------------------------------

def _poll_for_wake_word(poll_duration: float = 3.0) -> Optional[TranscriptResult]:
    """
    Record *poll_duration* seconds, transcribe, and check for a wake word.

    Returns a TranscriptResult (with wake word stripped) if detected,
    otherwise None.
    """
    audio = _record_chunk(poll_duration)
    if _rms(audio) < SILENCE_THRESHOLD:
        # Pure silence — skip transcription to save CPU
        return None

    result = transcribe_audio(audio)
    if not result.text:
        return None

    found, stripped = _strip_wake_word(result.text)
    if found:
        return TranscriptResult(text=stripped, confidence=result.confidence)
    return None


# ---------------------------------------------------------------------------
# Main public entry point
# ---------------------------------------------------------------------------

def listen_for_command() -> TranscriptResult:
    """
    Block until a wake word is detected, then record and return the command.

    If the utterance after the wake word is non-empty it is returned
    immediately.  Otherwise a second recording window is opened to capture
    the follow-on command.

    Returns
    -------
    TranscriptResult
        .text contains the command text (wake word stripped, lowercased).
        Returns TranscriptResult(text="", confidence=1.0) if nothing was
        captured (caller should loop).
    """
    model = _get_model()  # warm up the model before the first listen loop

    print("\n[NOVA] Waiting for wake word…  (say 'Hey Nova' or 'Jarvis')")

    while True:
        # --- Phase 1: listen for wake word in short windows ---
        result = _poll_for_wake_word(poll_duration=3.0)
        if result is None:
            continue  # silence or no wake word

        # Wake word detected
        if result.text:
            # Command was in the same utterance as the wake word
            print(f"\n🎤 [LISTENING] Wake word detected. Command: '{result.text}'")
            return result

        # Wake word detected but no trailing command — open a dedicated
        # command-capture window
        print("\n🎤 [LISTENING] Wake word detected! Listening for command…")
        command_audio = _capture_command_audio()

        if _rms(command_audio) < SILENCE_THRESHOLD:
            print("[NOVA] No command audio detected. Resuming wake-word polling…")
            continue

        print("[PROCESSING] Transcribing…")
        transcript = transcribe_audio(command_audio)

        if not transcript.text:
            print("[NOVA] Empty transcript. Resuming…")
            continue

        # Strip wake word if the user said it again in the command window
        _, clean_text = _strip_wake_word(transcript.text)
        return TranscriptResult(text=clean_text, confidence=transcript.confidence)


def _capture_command_audio() -> np.ndarray:
    """
    Record up to RECORD_SECONDS of audio, stopping early after
    SILENCE_DURATION consecutive seconds of silence.

    Returns a 1-D float32 NumPy array.
    """
    chunk_duration = 0.5           # seconds per chunk
    chunk_frames = int(chunk_duration * SAMPLE_RATE)
    max_chunks = int(RECORD_SECONDS / chunk_duration)
    silence_chunks_needed = int(SILENCE_DURATION / chunk_duration)

    collected: list[np.ndarray] = []
    consecutive_silence = 0
    speech_started = False

    for i in range(max_chunks):
        chunk = sd.rec(
            chunk_frames,
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="float32",
            blocking=True,
        ).flatten()

        rms = _rms(chunk)
        collected.append(chunk)

        if rms >= SILENCE_THRESHOLD:
            speech_started = True
            consecutive_silence = 0
        else:
            if speech_started:
                consecutive_silence += 1
                if consecutive_silence >= silence_chunks_needed:
                    if DEBUG:
                        print(f"[DEBUG] Silence detected after {i * chunk_duration:.1f}s — stopping early.")
                    break

    return np.concatenate(collected) if collected else np.array([], dtype=np.float32)
