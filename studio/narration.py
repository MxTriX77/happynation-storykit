"""Narration from ElevenLabs with character timestamps, cached per request."""
import base64
import hashlib
import io
import json
import urllib.error
import urllib.request

import numpy as np
import soundfile as sf

from sfx import CACHE as SFX_CACHE, _key
from voices import RATE

CACHE = SFX_CACHE.parent / "narration"
MODEL = "eleven_v3"


def _request(voice, body):
    path = CACHE / (hashlib.sha256(json.dumps([voice, body], sort_keys=True).encode()).hexdigest()[:16] + ".json")
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    request = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps", data=json.dumps(body).encode(),
        headers={"xi-api-key": _key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"error: ElevenLabs returned {error.code}: {error.read().decode(errors='replace')[:400]}")
    except urllib.error.URLError as error:
        raise SystemExit(f"error: cannot reach ElevenLabs: {error.reason}")
    CACHE.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.write_text(json.dumps(result), encoding="utf-8")
    partial.replace(path)
    print(f"narration: generated {len(body['text'])} characters")
    return result


def words_from(alignment):
    """Group characters into words with times; [audio tags] are not shown."""
    words, current, depth = [], None, 0
    for char, start, end in zip(alignment["characters"], alignment["character_start_times_seconds"],
                                alignment["character_end_times_seconds"]):
        if char == "[":
            depth += 1
        if depth:
            depth -= char == "]"
            continue
        if char.isspace():
            current = None
            continue
        if current is None:
            current = {"text": "", "start": start, "end": end}
            words.append(current)
        current["text"] += char
        current["end"] = end
    # A dash or ellipsis standing alone is a pause, not a caption.
    return [w for w in words if any(c.isalnum() for c in w["text"])]


def speak(text, settings, language):
    """settings: voice (id), speed, stability, style, seed. Returns (samples, words)."""
    from scipy.signal import resample_poly

    body = {"text": text, "model_id": MODEL, "language_code": language, "seed": settings.get("seed", 7),
            "voice_settings": {k: settings[k] for k in ("stability", "style", "speed") if k in settings}}
    result = _request(settings["voice"], body)
    samples, rate = sf.read(io.BytesIO(base64.b64decode(result["audio_base64"])), dtype="float32", always_2d=True)
    samples = resample_poly(samples.mean(axis=1), RATE, rate)
    return samples / (np.max(np.abs(samples)) or 1.0) * 0.9, words_from(result["alignment"])
