#!/usr/bin/env python3
"""Render a narrated story video: ElevenLabs voice and effects + Remotion scenes.

A scene may list "shots" (several pictures with camera moves and effects, composition Cinema);
then every picture is media/<episode>/<name>.png. Times inside a scene may be given as
"start", "end", seconds from the scene start, or {"word": "...", "offset": -0.2}.

Instead of "text" a scene may have "lines", spoken one after another, each with its own voice:
  {"text": "...", "who": "<name in episode voices>", "voice": {...}, "pause": 0.15 (silence before),
   "at": 1.2 (seconds from the scene's voice start: laid over the others, moves nothing),
   "sync": 0.25 (starts that long after the previous line: voices in unison),
   "caption": false, "fx": {"pitch": -12, "lowpass": 3000, "volume": 0.5,
                            "reverb": {"decay": 1.0, "wet": 0.4, "delay": 0.07, "echo": 0.6, "tone": 3500}}}
pitch is in semitones and works like tape speed: lower is also slower.
A scene without "text" and "lines" is picture and sound only; its length is "lead" plus "pause".
An episode with "acts": [{"text": "[quietly] |1| First words |2| of the next scene |~0.9| after a silence.", "volume": 1}]
speaks every act in one request and changes scene at the |id| marks; such scenes have an "id" and no lines.
"caption_top" (pixels from the top, default 1200) moves the captions of a scene off something they would hide.

Episode options: "flash": false turns off the white flash and shake on cuts; "clip_volume" (or a scene's
"clip_volume") plays the sound of the scene's own clip at that volume (default muted); "music":
{"model": "music_v2_5", "styles": [...], "negative": [...], "volume": 0.6, "duck": 0.35 (level under the voice),
 "chunks": [{"until": <scene number the chunk ends with; omit for the last>, "styles": [...], "text": "[Intro]"}]}
generates an instrumental score with ElevenLabs, chunk lengths taken from the scene timings.
"""
import argparse
import json
import re
from fractions import Fraction
from pathlib import Path

import numpy as np

from music import duck_under, score
from narration import speak
from render import STUDIO, remotion
from sfx import effect
from voices import RATE

TAIL = 3.2  # seconds of the closing card
SILENT = False  # --silent: no ElevenLabs at all; lines are silence timed by estimate()
BED = True  # effects, ambient and music; off for --silent and --timings (timings depend on the voice only)


def estimate(text):
    """A silent stand-in for a line at a slow narration pace (about 10 letters a second, as measured on our cached v3 lines),
    with word times for the captions. A lone dash or ellipsis counts as a short pause."""
    t, words = 0.0, []
    for token in re.sub(r"\[[^\]]*\]", " ", text).split():
        letters = sum(c.isalnum() for c in token)
        if letters:
            words.append({"text": token, "start": t, "end": t + 0.068 * letters + 0.05})
            t = words[-1]["end"]
        t += 0.4 if token[-1] in ".!?…" else 0.2 if token[-1] in ",:;—-" else 0.06
    t = words[-1]["end"] if words else t  # a real line is trimmed right after its last word
    return np.zeros(int(t * RATE) + 1), words


def say(text, settings, language):
    return estimate(text) if SILENT else speak(text, settings, language)


def moment(value, start, end, words):
    """Absolute time of a point inside a scene."""
    if value in ("start", "end"):
        return start if value == "start" else end
    if isinstance(value, (int, float)):
        return start + value
    if "word" in value:
        wanted = value["word"].lower()
        for word in words:
            if word["text"].lower().strip("«»\".,!?…:—-").startswith(wanted):
                return word["start"] + value.get("offset", 0)
        raise SystemExit(f"error: no word {wanted!r} in: {' '.join(w['text'] for w in words)}")
    return moment(value["at"], start, end, words) + value.get("offset", 0)


def color_quotes(words, colors):
    """Colour the captions of the n-th «quotation» of a scene (null keeps the default)."""
    number, inside = -1, False
    for word in words:
        if "«" in word["text"]:
            number, inside = number + 1, True
        if inside and number < len(colors) and colors[number]:
            word["color"] = colors[number]
        if "»" in word["text"]:
            inside = False


def resolve(shot, start, end, words):
    """Replace the scene-relative times of a shot and its effects with absolute ones."""
    shot = json.loads(json.dumps(shot))
    shot["start"] = moment(shot.pop("at", "start"), start, end, words)
    if "freeze" in shot:
        shot["freeze"] = moment(shot["freeze"], start, end, words)
    for entry in shot.get("shake", []):
        entry["at"] = moment(entry["at"], start, end, words)
    for fx in shot.get("fx", []):
        for key in ("from", "to", "until", "jump", "still", "merge"):
            if key in fx:
                fx[key] = moment(fx[key], start, end, words)
    return shot


def apply_fx(samples, fx):
    """Pitch (tape-like), low-pass, reverb with echoes, volume. Returns samples and the time stretch."""
    from scipy.signal import butter, fftconvolve, lfilter, resample_poly

    stretch = 1.0
    if fx.get("pitch"):
        ratio = Fraction(2 ** (-fx["pitch"] / 12)).limit_denominator(64)
        samples = resample_poly(samples, ratio.numerator, ratio.denominator)
        stretch = ratio.numerator / ratio.denominator
    if fx.get("lowpass"):
        samples = lfilter(*butter(2, fx["lowpass"] / (RATE / 2)), samples)
    if "reverb" in fx:
        spec = fx["reverb"]
        decay, wet, delay = spec.get("decay", 1.0), spec.get("wet", 0.4), spec.get("delay", 0)
        t = np.arange(int(decay * RATE)) / RATE
        ir = np.random.default_rng(1).standard_normal(len(t)) * np.exp(-6.9 * t / decay)  # -60 dB at decay
        ir = lfilter(*butter(1, spec.get("tone", 3500) / (RATE / 2)), ir)
        size = np.sqrt(np.sum(ir ** 2))
        for k in range(1, int(decay / delay) + 1 if delay else 1):  # discrete echoes off the walls
            if k * delay * RATE < len(ir):
                ir[int(k * delay * RATE)] += size * spec.get("echo", 0.6) ** k
        ir /= np.sqrt(np.sum(ir ** 2))
        tail = fftconvolve(samples, ir)
        samples = np.pad(samples, (0, len(tail) - len(samples))) * (1 - wet) + tail * wet
    return samples * fx.get("volume", 1.0), stretch


def voice_lines(scene, episode):
    """The voice of a scene: its "text", or its "lines" one after another.
    Returns samples, words and length; effect tails may run past the length into the next scene."""
    base = {**episode["voice"], **scene.get("voice", {})}
    if not scene.get("lines") and not scene.get("text"):  # a scene of picture and sound only
        return np.zeros(1), [], 0.0
    if "lines" not in scene:
        samples, words = say(scene["text"], base, episode["language"])
        return samples, words, len(samples) / RATE
    placed, words, cursor = [], [], 0.0
    for number, line in enumerate(scene["lines"]):
        settings = {**base, **episode.get("voices", {}).get(line.get("who"), {}), **line.get("voice", {})}
        samples, said = say(line["text"], settings, episode["language"])
        loud = np.flatnonzero(np.abs(samples) > 0.02)  # v3 may leave a second of silence around a line
        if len(loud):
            cut = max(0, loud[0] - int(0.04 * RATE))
            samples = samples[cut:loud[-1] + int(0.08 * RATE)]
            said = [{**w, "start": max(0.0, w["start"] - cut / RATE), "end": w["end"] - cut / RATE} for w in said]
        dry = len(samples) / RATE
        samples, stretch = apply_fx(samples, line.get("fx", {}))
        if "at" in line:
            at = line["at"]
        elif "sync" in line:  # together with the previous line, "sync" seconds later
            at = placed[-1][0] + line["sync"]
            cursor = max(cursor, at + dry * stretch)
        else:
            at = cursor + line.get("pause", 0.15 if number else 0)
            cursor = at + dry * stretch
        placed.append((at, samples))
        if line.get("caption", True):
            words += [{**w, "start": at + w["start"] * stretch, "end": at + w["end"] * stretch} for w in said]
    mix = np.zeros(int(max(at * RATE + len(s) for at, s in placed)) + 1)
    for at, samples in placed:
        mix[int(at * RATE):int(at * RATE) + len(samples)] += samples
    return mix, sorted(words, key=lambda w: w["start"]), cursor


def split_act(act, episode):
    """Speak a whole act in one request, so the delivery runs through it, and cut it where the scenes change.
    In its text |6| starts the scene with that "id" and |~0.9| inserts a silence. Returns {id: (samples, words, length)}."""
    pieces = re.split(r"\|([^|]+)\|", act["text"])
    marks, spoken = [], 0  # (word number, scene id or silence)
    for number, piece in enumerate(pieces):
        if number % 2:
            marks.append((spoken, piece))
        else:
            spoken += sum(any(c.isalnum() for c in w) for w in re.sub(r"\[[^\]]*\]", " ", piece).split())
    text = " ".join("".join(pieces[::2]).split())
    if not marks or marks[0][0] or marks[0][1].startswith("~"):
        raise SystemExit(f"error: an act must begin with a scene mark: {text[:60]}")
    samples, words = say(text, {**episode["voice"], **act.get("voice", {})}, episode["language"])
    samples = samples * act.get("volume", 1.0)
    if len(words) != spoken:
        raise SystemExit(f"error: {spoken} words written, {len(words)} spoken in: {text}")
    loud = np.flatnonzero(np.abs(samples) > 0.02)
    first, last = max(0, loud[0] - int(0.04 * RATE)), min(len(samples), loud[-1] + int(0.15 * RATE))

    def cut(word):  # the quietest moment between two words
        if word == 0:
            return first
        a, b = int((words[word - 1]["end"] - 0.06) * RATE), int((words[word]["start"] + 0.06) * RATE)
        hop = RATE // 100
        spots = range(max(0, a), max(a + 1, b), hop)
        return min(spots, key=lambda i: float(np.mean(samples[max(0, i - hop):i + hop] ** 2)))

    parts, current = {}, None
    for (word, mark), (following, _) in zip(marks, marks[1:] + [(len(words), "")]):
        begin, end = cut(word), last if following == len(words) else cut(following)
        said = [{**w, "start": w["start"] - begin / RATE, "end": w["end"] - begin / RATE} for w in words[word:following]]
        before = np.zeros(0)
        if mark.startswith("~"):
            before = np.concatenate([parts[current][0], np.zeros(int(float(mark[1:]) * RATE))])
            said = parts[current][1] + [{**w, "start": w["start"] + len(before) / RATE,
                                         "end": w["end"] + len(before) / RATE} for w in said]
        else:
            current = mark
        voice = np.concatenate([before, samples[begin:end]])
        parts[current] = (voice, said, len(voice) / RATE)
    return parts


def build(episode):
    clips, voices, scenes, shots, ducks, now = [], [], [], [], [], 0.0
    acts = {}
    for act in episode.get("acts", []):
        acts.update(split_act(act, episode))
    missing = set(acts) - {scene.get("id") for scene in episode["scenes"]}
    if missing:
        raise SystemExit(f"error: no scene with id {', '.join(sorted(missing))}")
    for scene in episode["scenes"]:
        samples, words, length = acts.get(scene.get("id")) or voice_lines(scene, episode)
        start = now
        voice_at = start + scene.get("lead", 0)
        end = voice_at + length
        clips.append((voice_at, samples))
        voices.append((voice_at, samples))
        now = end + scene.get("pause", 0.0 if scene.get("id") in acts else 0.12)
        words = [{"text": w["text"], "start": w["start"] + voice_at, "end": w["end"] + voice_at} for w in words]
        for spec in scene.get("sfx", []) if BED else []:
            spec = {**episode.get("sounds", {}).get(spec.get("use"), {}), **spec}
            at = spec.get("at", "start")
            # "end" of an effect means the end of the narration; shots use the end of the scene.
            at = moment(at, start, end, words)
            clip = effect(spec)[int(spec.get("skip", 0) * RATE):]  # drop a quiet start
            if "cut" in spec:  # stop the effect here, with a very short fade
                clip = clip[:max(0, int((moment(spec["cut"], start, end, words) - at) * RATE))].copy()
                fade = min(len(clip), int(0.04 * RATE))
                clip[len(clip) - fade:] *= np.linspace(1, 0, fade)
            clips.append((max(0.0, at), clip))
        for duck in scene.get("duck", []):  # quieter ambient bed between two moments
            ducks.append((moment(duck["from"], start, now, words), moment(duck["to"], start, now, words),
                          duck["level"]))
        color_quotes(words, scene.get("quotes", []))
        shots += [resolve(shot, start, now, words) for shot in scene.get("shots", [])]
        scenes.append({"visual": scene.get("visual"), "start": start, "end": now, "words": words,
                       "clipVolume": scene.get("clip_volume", episode.get("clip_volume", 0)),
                       **({"captionTop": scene["caption_top"]} if "caption_top" in scene else {})})
    ending_start = now
    for spec in episode.get("endingSfx", []) if BED else []:
        spec = {**episode.get("sounds", {}).get(spec.get("use"), {}), **spec}
        clips.append((ending_start, effect(spec)[int(spec.get("skip", 0) * RATE):]))
    duration = now + episode.get("tail", TAIL)

    track = np.zeros(int(duration * RATE) + 1)
    if "ambient" in episode and BED:
        bed = effect(episode["ambient"])
        fade = int(0.4 * RATE)
        ramp = np.linspace(0, 1, fade)
        bed[:fade] *= ramp
        bed[-fade:] *= ramp[::-1]
        for i in range(0, len(track), len(bed) - fade):  # overlap the fades to hide the seam
            piece = bed[:len(track) - i]
            track[i:i + len(piece)] += piece
        for start, end, level in ducks:
            a, b = int(start * RATE), min(len(track), int(end * RATE))
            gain = np.full(b - a, float(level))
            edge = min(int(0.15 * RATE), len(gain) // 2)
            gain[:edge] = np.linspace(1, level, edge)
            gain[len(gain) - edge:] = np.linspace(level, 1, edge)
            track[a:b] *= gain
    for start, clip in clips:
        i = int(start * RATE)
        clip = clip[:len(track) - i]
        track[i:i + len(clip)] += clip
    if "music" in episode and BED:  # score in chunks that end with the given scenes, lowered under the voice
        spec = episode["music"]
        bounds = [0.0] + [scenes[chunk["until"] - 1]["end"] if chunk.get("until") else duration
                          for chunk in spec["chunks"]]
        bed = score(spec, np.diff(bounds))[:len(track)]
        voice = np.zeros(len(track))
        for start, samples in voices:
            i = int(start * RATE)
            samples = samples[:len(voice) - i]
            voice[i:i + len(samples)] += samples
        bed = bed * duck_under(voice[:len(bed)], spec.get("duck", 0.35))
        for start, end, level in ducks:  # the scenes' quiet stretches hold for the score too
            a, b = int(start * RATE), min(len(bed), int(end * RATE))
            if b > a:
                edge = min(int(0.15 * RATE), (b - a) // 2)
                gain = np.full(b - a, float(level))
                gain[:edge] = np.linspace(1, level, edge)
                gain[len(gain) - edge:] = np.linspace(level, 1, edge)
                bed[a:b] *= gain
        track[:len(bed)] += bed
    track *= 0.95 / (np.max(np.abs(track)) or 1.0)
    if "gain_db" in episode:  # louder overall; peaks above the knee are rounded off, not clipped
        track *= 10 ** (episode["gain_db"] / 20)
        knee, room = 0.8, 0.17
        over = np.abs(track) > knee
        track[over] = np.sign(track[over]) * (knee + room * np.tanh((np.abs(track[over]) - knee) / room))
    timeline = {key: episode[key] for key in ("series", "hook", "credit", "ending", "flash") if key in episode}
    if shots:
        shots[0]["start"] = 0.0
        for shot, following in zip(shots, shots[1:] + [{"start": ending_start}]):
            shot["end"] = following["start"]
            if shot["end"] <= shot["start"]:
                raise SystemExit(f"error: shot {shot['img']} at {shot['start']:.2f} s does not come before the next one")
        timeline["shots"] = shots
    return track, {**timeline, "scenes": scenes, "endingStart": ending_start, "duration": duration}


def find_media(name, scenes):
    """media/<episode>/<scene number>.<ext> replaces the drawn picture of that scene."""
    assets = []
    for number, scene in enumerate(scenes, 1):
        for extension in ("mp4", "webm", "mov", "png", "jpg", "jpeg", "webp"):
            path = STUDIO / "media" / name / f"{number}.{extension}"
            if path.is_file():
                scene["media"] = f"media/{path.name}"
                assets.append(path)
                break
    return assets


def find_pictures(name, shots):
    """media/<episode>/<name>.png for every picture and picture layer of the shots."""
    assets = {}
    for shot in shots:
        for entry in [shot, *(fx for fx in shot.get("fx", []) if fx["type"] == "layer")]:
            path = STUDIO / "media" / name / f"{entry['img']}.png"
            if not path.is_file():
                raise SystemExit(f"error: picture {path} is missing")
            entry["img"] = path.name
            assets[path.name] = path
    return list(assets.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", help="story JSON file")
    parser.add_argument("--out", help="output MP4 (default: ../out/<episode>.mp4)")
    parser.add_argument("--silent", action="store_true",
                        help="draft without voice, effects and music (spends no credits): estimated line timings")
    parser.add_argument("--timings", action="store_true", help="print the scene timings (voice only: no effects or music are made) and stop before rendering")
    args = parser.parse_args()
    global SILENT, BED
    SILENT, BED = args.silent, not (args.silent or args.timings)

    path = Path(args.episode).resolve()
    episode = json.loads(path.read_text(encoding="utf-8"))
    track, timeline = build(episode)
    cinema = "shots" in timeline
    if cinema:
        assets = find_pictures(path.stem, timeline["shots"])
        name = path.stem
    else:
        assets = find_media(path.stem, timeline["scenes"])
        name = f"{path.stem}-media" if assets else path.stem
    out = Path(args.out).resolve() if args.out else STUDIO.parent / "out" / f"{name}.mp4"
    if args.timings:
        for number, scene in enumerate(timeline["scenes"], 1):
            print(f"{number:2} {scene['start']:6.2f}-{scene['end']:6.2f} ({scene['end'] - scene['start']:5.2f} s) {scene['visual']}")
        print(f"duration {timeline['duration']:.2f} s")
        return
    remotion("Cinema" if cinema else "Story", track, timeline, out, assets)
    if cinema:
        print(f"shots: {len(timeline['shots'])}, pictures: {len(assets)}")
    else:
        print(f"media scenes: {len(assets)} of {len(timeline['scenes'])}")
    for number, scene in enumerate(timeline["scenes"], 1):
        print(f"{scene['start']:6.2f}-{scene['end']:6.2f} {scene['visual'] or number}")
    print(f"duration {timeline['duration']:.2f} s -> {out}")


if __name__ == "__main__":
    main()
