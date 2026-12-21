import io
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
VOICES_DIR = DATA_DIR / "voices"
OUTPUTS_DIR = DATA_DIR / "outputs"
STATIC_DIR = BASE_DIR / "static"

for d in (VOICES_DIR, OUTPUTS_DIR, STATIC_DIR):
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="EchoLab Full Neural Voice Cloner")

# Lazy-loaded global XTTS-v2 model
_tts_model = None


def get_device() -> str:
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass
    return "cpu"


def get_tts():
    global _tts_model
    if _tts_model is None:
        from TTS.api import TTS
        device = get_device()
        print(f"[EchoLab] Loading XTTS-v2 on {device} (first download ~1.8 GB)...")
        _tts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
        print("[EchoLab] Model ready.")
    return _tts_model


def convert_to_wav_24k_mono(src_path: Path, dst_path: Path) -> None:
    """Convert any uploaded/recorded audio (webm, mp3, m4a, ogg, wav) to clean 24kHz mono WAV."""
    if shutil.which("ffmpeg"):
        cmd = [
            "ffmpeg", "-y", "-i", str(src_path),
            "-ac", "1", "-ar", "24000", "-sample_fmt", "s16",
            str(dst_path),
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode == 0 and dst_path.exists():
            return
    # Fallback via pydub
    try:
        from pydub import AudioSegment
        audio = AudioSegment.from_file(str(src_path))
        audio = audio.set_frame_rate(24000).set_channels(1).set_sample_width(2)
        audio.export(str(dst_path), format="wav")
        return
    except Exception as exc:
        if src_path.suffix.lower() == ".wav":
            shutil.copyfile(src_path, dst_path)
            return
        raise HTTPException(
            status_code=400,
            detail=f"Could not convert audio format. Install ffmpeg or upload a .wav file. ({exc})",
        )


def load_manifest() -> list:
    manifest_path = VOICES_DIR / "manifest.json"
    if not manifest_path.exists():
        return []
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_manifest(items: list) -> None:
    manifest_path = VOICES_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(items, indent=2), encoding="utf-8")


@app.get("/api/status")
def status():
    return {
        "device": get_device(),
        "model_loaded": _tts_model is not None,
        "ffmpeg": shutil.which("ffmpeg") is not None,
        "saved_voices": len(load_manifest()),
    }


@app.get("/api/voices")
def list_voices():
    return {"voices": load_manifest()}


@app.post("/api/voices")
async def save_voice(name: str = Form(...), audio: UploadFile = File(...)):
    voice_id = f"v_{uuid.uuid4().hex[:10]}"
    raw_ext = Path(audio.filename or "sample.webm").suffix or ".webm"
    raw_path = VOICES_DIR / f"{voice_id}_raw{raw_ext}"
    wav_path = VOICES_DIR / f"{voice_id}.wav"

    raw_path.write_bytes(await audio.read())
    try:
        convert_to_wav_24k_mono(raw_path, wav_path)
    finally:
        if raw_path.exists():
            raw_path.unlink()

    item = {
        "id": voice_id,
        "name": name.strip() or "Unnamed Voice",
        "created_at": int(time.time()),
    }
    manifest = load_manifest()
    manifest.insert(0, item)
    save_manifest(manifest)
    return {"voice": item}


@app.delete("/api/voices/{voice_id}")
def delete_voice(voice_id: str):
    manifest = load_manifest()
    new_manifest = [v for v in manifest if v["id"] != voice_id]
    save_manifest(new_manifest)
    wav_path = VOICES_DIR / f"{voice_id}.wav"
    if wav_path.exists():
        wav_path.unlink()
    return {"ok": True}


@app.post("/api/clone")
async def clone_voice(
    text: str = Form(...),
    language: str = Form("en"),
    voice_id: Optional[str] = Form(None),
    audio: Optional[UploadFile] = File(None),
):
    script = text.strip()
    if not script:
        raise HTTPException(status_code=400, detail="Please enter the text you want the cloned voice to say.")

    temp_raw = None
    temp_wav = None
    ref_wav_path: Optional[Path] = None

    if voice_id:
        candidate = VOICES_DIR / f"{voice_id}.wav"
        if not candidate.exists():
            raise HTTPException(status_code=404, detail="Saved voice not found.")
        ref_wav_path = candidate
    elif audio is not None:
        rid = uuid.uuid4().hex[:10]
        raw_ext = Path(audio.filename or "ref.webm").suffix or ".webm"
        temp_raw = OUTPUTS_DIR / f"tmp_{rid}{raw_ext}"
        temp_wav = OUTPUTS_DIR / f"tmp_{rid}.wav"
        temp_raw.write_bytes(await audio.read())
        convert_to_wav_24k_mono(temp_raw, temp_wav)
        ref_wav_path = temp_wav
    else:
        raise HTTPException(status_code=400, detail="Upload/record a reference voice or pick a saved voice.")

    out_id = f"clone_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    out_path = OUTPUTS_DIR / f"{out_id}.wav"

    try:
        tts = get_tts()
        tts.tts_to_file(
            text=script,
            speaker_wav=str(ref_wav_path),
            language=language,
            file_path=str(out_path),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Synthesis failed: {exc}")
    finally:
        for p in (temp_raw, temp_wav):
            if p and p.exists():
                p.unlink()

    return FileResponse(
        path=str(out_path),
        media_type="audio/wav",
        filename=f"{out_id}.wav",
    )


app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")