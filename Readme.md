# EchoLab — Full Neural Voice Cloner (Local XTTS-v2)

A self-hosted, open-source zero-shot voice cloning web app powered by **Coqui XTTS-v2**.
Upload or record 6–15 seconds of clean speech, type any text, and generate photorealistic cloned audio locally in WAV format.

## Requirements
- Python 3.10 or 3.11 (recommended for `TTS`)
- `ffmpeg` (optional, recommended so `.mp3`, `.m4a`, and mic `.webm` recordings convert cleanly)
  - macOS: `brew install ffmpeg`
  - Ubuntu/Debian: `sudo apt install ffmpeg`
  - Windows: `winget install Gyan.FFmpeg`
- ~3 GB free disk space (first clone downloads the ~1.8 GB XTTS-v2 model once)
- NVIDIA GPU optional (runs on CPU too, just slower)

## Quick Start
### macOS / Linux
```bash
chmod +x run.sh
./run.sh
```

### Windows
Double-click `run.bat` (or run it in Command Prompt).

Then open **http://localhost:8000** in your browser.

## Consent Notice
Only clone your own voice or voices for which you have explicit permission.
