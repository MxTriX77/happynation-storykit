"""Sound effects from the ElevenLabs API, cached so a re-render spends no credits."""
import hashlib
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from voices import RATE

URL = "https://api.elevenlabs.io/v1/sound-generation"
MODEL = "eleven_text_to_sound_v3"
CACHE = Path.home() / ".cache" / "happynations-studio" / "sfx"
PROJECT_KEY_FILE = Path(__file__).resolve().parent / "api"
KEY_FILE = Path.home() / ".config" / "happynations" / "elevenlabs.key"


def _key():
    """From the environment, studio/api (git-ignored) or KEY_FILE; a bare key or NAME=key."""
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    for path in (PROJECT_KEY_FILE, KEY_FILE):
        if not key.strip() and path.is_file():
            key = path.read_text(encoding="utf-8-sig")
    # The file may hold other services' keys on their own lines (FAL=...): skip those.
    lines = [line for line in key.strip().splitlines() if line.strip() and not line.strip().upper().startswith("FAL")]
    key = lines[0] if lines else ""
    key = key.strip().split("=")[-1].strip().strip("\"'")
    if not key:
        raise SystemExit(f"error: no ElevenLabs API key. Put it in {PROJECT_KEY_FILE} or run studio/set-key.sh.")
    return key


def _fetch(body):
    request = urllib.request.Request(
        URL, data=json.dumps(body).encode(),
        headers={"xi-api-key": _key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        raise SystemExit(f"error: ElevenLabs returned {error.code}: {error.read().decode(errors='replace')[:400]}")
    except urllib.error.URLError as error:
        raise SystemExit(f"error: cannot reach ElevenLabs: {error.reason}")


def cache_path(spec):
    body = {"text": spec["prompt"], "duration_seconds": spec.get("seconds", 1.5),
            "prompt_influence": spec.get("influence", 0.5), "model_id": MODEL}
    if spec.get("loop"):
        body["loop"] = True
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
    return CACHE / f"{digest}.mp3", body


def effect(spec):
    """spec: prompt (English), seconds 0.5-30, influence 0-1, volume (1 = half of full scale)."""
    path, body = cache_path(spec)
    if not path.is_file():
        audio = _fetch(body)
        CACHE.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        partial.write_bytes(audio)
        partial.replace(path)
        print(f"sfx: generated {body['duration_seconds']} s for {body['text']!r}")
    samples, rate = sf.read(path, dtype="float32", always_2d=True)
    from scipy.signal import resample_poly

    samples = resample_poly(samples.mean(axis=1), RATE, rate)
    peak = np.max(np.abs(samples)) or 1.0
    return samples / peak * 0.5 * spec.get("volume", 1.0)
