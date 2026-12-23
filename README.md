# Nova Voice Assistant

A Jarvis-style voice command OS built on faster-whisper and sounddevice.
Say **"Hey Nova"** (or **"Jarvis"**) followed by your command and Nova will execute it.

---

## Architecture

```
main.py
  └── orchestrator.py          ← pipeline glue
        ├── voice_input.py     ← mic capture + Whisper STT + wake word  [THIS REPO]
        ├── command_parser.py  ← intent + entity extraction              [external agent]
        ├── action_engine.py   ← executes structured commands            [external agent]
        └── voice_output.py    ← text-to-speech playback                 [external agent]

models.py   ← shared dataclasses (TranscriptResult, ParsedCommand, ActionResult)
config.py   ← all constants and tuneable settings
```

---

## Requirements

- Python 3.10 or later
- macOS, Linux, or Windows (cross-platform)
- A working microphone

---

## Installation

### 1. Create and activate a virtual environment (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

> **Note for Linux users:** `sounddevice` requires PortAudio.
> Install it with your package manager first:
> ```bash
> sudo apt install portaudio19-dev   # Debian / Ubuntu
> sudo dnf install portaudio-devel   # Fedora
> ```

### 3. Install Playwright browser (used by action_engine for web tasks)

```bash
python -m playwright install chromium
```

### 4. Install the three external agent modules

Place the following files (provided by other agents) in this directory:

| File | Purpose |
|------|---------|
| `command_parser.py` | Parses a `TranscriptResult` → `ParsedCommand` |
| `action_engine.py`  | Executes a `ParsedCommand` → `ActionResult` |
| `voice_output.py`   | Speaks a string aloud via TTS |

Each module must match the interface contract in `models.py`.

---

## Running Nova

```bash
python main.py
```

Nova will:
1. Load the Whisper model on first start (~5 seconds on CPU)
2. Print `Waiting for wake word…`
3. Listen continuously for a wake word

---

## Wake Words

Any of the following (case-insensitive) will trigger Nova:

| Wake Word | Example full command |
|-----------|----------------------|
| `nova` | *"Nova open Chrome"* |
| `hey nova` | *"Hey Nova search for F1 standings"* |
| `jarvis` | *"Jarvis what's the weather"* |
| `hey jarvis` | *"Hey Jarvis open Spotify"* |

---

## Example Commands

Once the wake word is detected, speak any of:

### App Control
```
"Open Chrome"
"Launch Spotify"
"Open Terminal"
"Open VS Code"
"Open Finder"
```

### Web Search
```
"Search for F1 standings"
"Look up Python asyncio tutorial"
"Google the latest news"
"Search YouTube for lo-fi music"
```

### System Commands
```
"Take a screenshot"
"Turn the volume down"
"Mute the volume"
"Lock the screen"
"What time is it"
```

### Browser / Web
```
"Go to github.com"
"Open youtube.com"
"Navigate to news.ycombinator.com"
```

---

## Configuration

Edit `config.py` to customise:

| Setting | Default | Description |
|---------|---------|-------------|
| `WAKE_WORDS` | `["nova", "hey nova", "jarvis", "hey jarvis"]` | Trigger phrases |
| `RECORD_SECONDS` | `8` | Max recording window after wake word |
| `SILENCE_THRESHOLD` | `0.01` | RMS below this = silence |
| `SILENCE_DURATION` | `1.5` | Seconds of silence before stopping early |
| `WHISPER_MODEL` | `"base.en"` | Whisper model size |
| `WHISPER_DEVICE` | `"cpu"` | `"cpu"` or `"cuda"` |

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `NOVA_DEBUG` | `0` | Set to `1` for verbose debug output |
| `NOVA_LOG_TRANSCRIPTS` | `1` | Set to `0` to suppress transcript logging |

```bash
NOVA_DEBUG=1 python main.py
```

---

## Whisper Model Sizes

| Model | Size | Speed | Accuracy |
|-------|------|-------|---------|
| `tiny.en` | ~75 MB | Fastest | Lower |
| `base.en` | ~145 MB | Fast | Good ← default |
| `small.en` | ~485 MB | Moderate | Better |
| `medium.en` | ~1.5 GB | Slower | High |

Change `WHISPER_MODEL` in `config.py` to switch.

---

## Troubleshooting

**No audio input detected**
- Check your default microphone in System Settings / Sound
- Run `python -c "import sounddevice; print(sounddevice.query_devices())"` to list devices

**`OSError: PortAudio library not found`**
- macOS: `brew install portaudio`
- Linux: `sudo apt install portaudio19-dev`

**Whisper model download fails**
- Models are downloaded from Hugging Face on first use. Ensure internet access.
- Cached at `~/.cache/huggingface/hub/`

**Wake word not detected**
- Speak clearly and at normal pace
- Increase mic gain in system audio settings
- Lower `SILENCE_THRESHOLD` in `config.py` if your room is quiet

---

## Module Interface Contract

All inter-module messages use the dataclasses defined in `models.py`:

```python
@dataclass
class TranscriptResult:
    text: str           # raw transcribed text, lowercased
    confidence: float   # 0.0–1.0

@dataclass
class ParsedCommand:
    action: str         # "open_app" | "web_search" | "system_cmd" | "unknown"
    params: Dict[str, Any]
    raw_text: str
    confidence: float

@dataclass
class ActionResult:
    success: bool
    message: str        # spoken aloud by voice_output
    error: Optional[str] = None
```

## Live Project Guide

Explore the wake-word pipeline, local speech stack, desktop actions, platform support and verified setup steps at **https://kanizmadix.github.io/voice-nova/**.

The hosted page is a static project overview. Nova itself runs on your machine because it needs microphone access, a locally downloaded Whisper model and OS automation permissions. No API key is required.