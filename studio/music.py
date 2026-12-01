"""Instrumental score from the ElevenLabs Music API, one chunk per stretch of scenes, cached per request."""
import hashlib
import io
import json
import urllib.error
import urllib.request

import numpy as np
import soundfile as sf

from render import STUDIO
from sfx import CACHE as SFX_CACHE, _key
from voices import RATE

CACHE = SFX_CACHE.parent / "music"
URL = "https://api.elevenlabs.io/v1/music?output_format=mp3_44100_128"
NO_VOICE = ["vocals", "singing", "choir", "lyrics", "spoken words"]


def score(spec, lengths):
    """spec: model, styles (whole piece), negative, chunks [{text, styles, negative}];
    lengths: seconds of every chunk. Returns mono samples at RATE scaled to peak 0.5 * volume."""
    if spec.get("engine") == "sfx":
        return from_effects(spec, lengths)
    if spec.get("engine") == "synth":
        return synth(spec, lengths)
    if spec.get("engine") == "file":
        return from_file(spec, lengths)
    model = spec.get("model", "music_v2_5")
    chunks = [{"text": chunk.get("text", "[Instrumental]"), "duration_ms": max(3000, int(seconds * 1000)),
               "positive_styles": [*spec.get("styles", []), *chunk["styles"]],
               "negative_styles": [*NO_VOICE, *spec.get("negative", []), *chunk.get("negative", [])]}
              for chunk, seconds in zip(spec["chunks"], lengths)]
    body = {"model_id": model, "composition_plan": {"chunks": chunks}, "seed": spec.get("seed", 7)}
    path = CACHE / (hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16] + ".mp3")
    if not path.is_file():
        request = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                         headers={"xi-api-key": _key(), "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=600) as response:
                audio = response.read()
        except urllib.error.HTTPError as error:
            raise SystemExit(f"error: ElevenLabs music returned {error.code}: {error.read().decode(errors='replace')[:600]}")
        except urllib.error.URLError as error:
            raise SystemExit(f"error: cannot reach ElevenLabs: {error.reason}")
        CACHE.mkdir(parents=True, exist_ok=True)
        path.with_suffix(".part").write_bytes(audio)
        path.with_suffix(".part").replace(path)
        print(f"music: generated {sum(c['duration_ms'] for c in chunks) / 1000:.1f} s with {model}")
    samples, rate = sf.read(io.BytesIO(path.read_bytes()), dtype="float32", always_2d=True)
    from scipy.signal import resample_poly

    samples = resample_poly(samples.mean(axis=1), RATE, rate)
    return samples / (np.max(np.abs(samples)) or 1.0) * 0.5 * spec.get("volume", 1.0)


def from_file(spec, lengths):
    """Chunks cut from a finished track ("file" in studio/): "from" is where a chunk starts in it, "to" where it ends."""
    from scipy.signal import resample_poly

    samples, rate = sf.read(STUDIO / spec["file"], dtype="float32", always_2d=True)
    samples = resample_poly(samples.mean(axis=1), RATE, rate)
    samples = samples / (np.max(np.abs(samples)) or 1.0) * 0.5 * spec.get("volume", 1.0)
    fade = int(0.25 * RATE)
    out = np.zeros(int(sum(lengths) * RATE) + fade + len(lengths))
    at = 0
    for chunk, seconds in zip(spec["chunks"], lengths):
        need = int(seconds * RATE)
        begin = int(chunk["from"] * RATE) if "from" in chunk else max(0, int(chunk["to"] * RATE) - need)
        piece = samples[begin:begin + need + fade].copy()
        edge = min(fade, len(piece) // 2)
        piece[:edge] *= np.linspace(0, 1, edge)
        if chunk.get("stop"):  # break off at the end of the chunk instead of fading into the next one
            piece = piece[:need]
        else:
            piece[len(piece) - edge:] *= np.linspace(1, 0, edge)
        out[at:at + len(piece)] += piece
        at += need
    return out


def from_effects(spec, lengths):
    """The same chunks made with the sound effects model (works on the free plan, which has no Music API).
    A chunk's "seconds" (at most 30) is generated as a seamless loop and repeated to fill the chunk."""
    from sfx import effect

    fade = int(0.5 * RATE)
    out = np.zeros(0)
    for chunk, seconds in zip(spec["chunks"], lengths):
        made = min(30.0, chunk.get("seconds", seconds))
        piece = effect({"prompt": ", ".join([*spec.get("styles", []), *chunk["styles"]]), "seconds": made,
                        "loop": made < seconds, "influence": chunk.get("influence", 0.6)}) * 2 * chunk.get("volume", 1.0)
        need = int(seconds * RATE)
        filled = piece.copy()
        while len(filled) < need + fade:  # overlap the repeats to hide the seam
            filled = np.concatenate([filled[:-fade], filled[-fade:] * np.linspace(1, 0, fade) +
                                     piece[:fade] * np.linspace(0, 1, fade), piece[fade:]])
        filled = filled[:need + fade]
        filled[-fade:] *= np.linspace(1, 0, fade)
        if len(out):
            filled[:fade] *= np.linspace(0, 1, fade)
            out = np.concatenate([out[:-fade], out[-fade:] + filled[:fade], filled[fade:]])
        else:
            out = filled
    return out * 0.5 * spec.get("volume", 1.0)


def synth(spec, lengths):
    """A score built here without any service: every chunk is one "kind" of texture.
    drone (low dissonant pad), pulse (drone + heartbeat), riser (Shepard tone climbing to a peak),
    boom (sub hit with a dark tail), bells (sparse soft glassy notes over a thin pad).
    Chunk keys: kind, note (Hz of the root, default 55), volume, grow (end level relative to start)."""
    from scipy.signal import butter, lfilter

    rng = np.random.default_rng(spec.get("seed", 7))
    fade = int(0.6 * RATE)

    def pad(t, root):
        lfo = 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)
        tone = sum(np.sin(2 * np.pi * root * k * t + rng.uniform(0, 6)) * a
                   for k, a in ((1, 1), (1.059, 0.6), (2.003, 0.35), (2.996, 0.15), (0.5, 0.5)))
        air = lfilter(*butter(2, [300 / (RATE / 2), 1200 / (RATE / 2)], "band"), rng.standard_normal(len(t)))
        return tone * (0.7 + 0.3 * lfo) + air * 0.6

    out = np.zeros(0)
    for chunk, seconds in zip(spec["chunks"], lengths):
        n = int(seconds * RATE) + fade
        t = np.arange(n) / RATE
        root, kind = chunk.get("note", 55.0), chunk["kind"]
        if kind in ("drone", "pulse"):
            piece = pad(t, root)
            if kind == "pulse":  # lub-dub every beat
                beat = chunk.get("beat", 1.15)
                for start in np.arange(0.3, seconds, beat):
                    for offset, a in ((0, 1.0), (0.28, 0.7)):
                        i = int((start + offset) * RATE)
                        k = np.arange(min(int(0.25 * RATE), n - i)) / RATE
                        piece[i:i + len(k)] += a * 3 * np.sin(2 * np.pi * 48 * k) * np.exp(-k * 18)
        elif kind == "riser":  # octave-spaced partials climbing forever, loudest in the middle register
            climb = np.cumsum(np.full(n, 1.0 / (seconds * RATE)))
            piece = np.zeros(n)
            for octave in range(6):
                position = (octave + climb * chunk.get("octaves", 1.5)) % 6
                freq = 40 * 2 ** position
                piece += np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-((position - 3) ** 2) / 2)
            piece += pad(t, root) * 0.5
        elif kind == "boom":
            freq = 30 + 40 * np.exp(-t * 6)
            piece = np.sin(2 * np.pi * np.cumsum(freq) / RATE) * np.exp(-t * 1.4) * 4
            piece += lfilter(*butter(2, 200 / (RATE / 2)), rng.standard_normal(n)) * np.exp(-t * 3) * 3
        elif kind == "bells":
            piece = pad(t, root) * 0.25
            for start in np.arange(0.8, seconds - 1, chunk.get("every", 2.6)):
                i = int(start * RATE)
                k = np.arange(n - i) / RATE
                f = root * 8 * rng.choice([1, 1.189, 1.335, 1.498, 1.782])
                piece[i:] += np.sin(2 * np.pi * f * k + 2.0 * np.sin(2 * np.pi * f * 1.41 * k) * np.exp(-k * 2)) \
                    * np.exp(-k * 1.1) * 0.9
        else:
            raise SystemExit(f"error: unknown score kind {kind!r}")
        piece = lfilter(*butter(2, chunk.get("tone", 2500) / (RATE / 2)), piece)
        piece *= np.linspace(1, chunk.get("grow", 1.0), n)
        piece = piece / (np.max(np.abs(piece)) or 1.0) * chunk.get("volume", 1.0)
        piece[:fade] *= np.linspace(0, 1, fade) if len(out) else 1
        piece[-fade:] *= np.linspace(1, 0, fade)
        out = np.concatenate([out[:-fade], out[-fade:] + piece[:fade], piece[fade:]]) if len(out) else piece
    return out * 0.5 * spec.get("volume", 1.0)


def duck_under(voice, level, attack=0.08, release=0.45):
    """Gain curve that lowers the music to level wherever the voice sounds, with smooth edges."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d

    loud = maximum_filter1d(np.abs(voice), size=int(0.25 * RATE)) > 0.02
    gain = np.where(loud, level, 1.0)
    gain = uniform_filter1d(gain, size=int(release * RATE))
    return np.minimum(gain, uniform_filter1d(np.where(loud, level, 1.0), size=int(attack * RATE)))
