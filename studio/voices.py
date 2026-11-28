"""Text-to-speech engines. Every engine returns mono float samples at RATE."""
from functools import lru_cache
from pathlib import Path

import numpy as np

RATE = 24000
MODELS = Path.home() / ".cache" / "happynations-studio" / "models"
# Controls beyond voice and speed that each engine understands.
CONTROLS = {"kokoro": set(), "holos": {"pitch", "range"}, "piper": {"speaker", "noise", "noise_w"}}


@lru_cache
def _kokoro():
    from kokoro_onnx import Kokoro

    return Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))


@lru_cache
def holos():
    from holos_onnx import HolosTTS
    from ukrainian_word_stress import Stressifier

    return HolosTTS("patriotyk/HolosTTS/onnx"), Stressifier()


@lru_cache
def _piper(name):
    from piper import PiperVoice

    return PiperVoice.load(MODELS / "piper" / f"{name}.onnx")


def _speak_holos(text, voice, speed, pitch=1.0, range=1.0):
    from dataclasses import replace

    from ipa_uk import ipa

    model, stressify = holos()
    # "+" after a vowel forces the stress there: "Му+дрого".
    encoded = model._encode(ipa(stressify(text.replace("+", "́"))), voice, speed)
    f0 = encoded.f0.copy()
    voiced = f0 > 30  # Hz; below that the frame has no pitch
    if voiced.any():
        middle = np.median(f0[voiced])
        # range widens or flattens the melody, pitch moves it up or down.
        f0[voiced] = (middle + (f0[voiced] - middle) * range) * pitch
    return model._decode_exact(replace(encoded, f0=f0.astype(np.float32)))


def _speak_piper(text, voice, speed, speaker=None, noise=None, noise_w=None):
    from piper import SynthesisConfig
    from scipy.signal import resample_poly

    model = _piper(voice)
    config = SynthesisConfig(speaker_id=speaker, length_scale=1 / speed,
                             noise_scale=noise, noise_w_scale=noise_w)
    # The Ukrainian model reads raw letters and silently drops capitals, so lowercase first.
    chunks = list(model.synthesize(text.lower().replace("+", chr(0x301)), config))
    samples = np.concatenate([c.audio_float_array for c in chunks])
    return resample_poly(samples, RATE, chunks[0].sample_rate)


def synthesize(text, settings):
    """settings: engine (default kokoro), voice, speed, plus the engine's CONTROLS."""
    settings = dict(settings)
    engine = settings.pop("engine", "kokoro")
    if engine not in CONTROLS:
        raise ValueError(f"unknown engine {engine!r}; available: {', '.join(CONTROLS)}")
    voice, speed = settings.pop("voice"), settings.pop("speed", 1.0)
    unsupported = set(settings) - CONTROLS[engine]
    if unsupported:
        raise ValueError(f"engine {engine} does not support: {', '.join(sorted(unsupported))}")
    if engine == "holos":
        return _speak_holos(text, voice, speed, **settings)
    if engine == "piper":
        return _speak_piper(text, voice, speed, **settings)
    samples, rate = _kokoro().create(text, voice=voice, speed=speed,
                                     lang="en-gb" if voice.startswith("b") else "en-us")
    assert rate == RATE
    return samples
