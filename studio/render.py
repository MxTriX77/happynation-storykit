#!/usr/bin/env python3
"""Render one chat-skit episode: voices (Kokoro) + visuals (Remotion) -> MP4."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from sfx import effect
from voices import RATE, synthesize

STUDIO = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache" / "happynations-studio"
NODE = Path(os.environ.get("STORYKIT_NODE_BIN", Path.home() / ".local" / "opt" / "node-v26.13.1-linux-x64" / "bin"))
TYPING = 0.45
GAP = 0.18
GAP_AFTER_PUNCH = 0.45
ENDING = 2.8


def trim(samples):
    """Cut the silence Kokoro leaves around a phrase."""
    loud = np.flatnonzero(np.abs(samples) > 0.01)
    if not len(loud):
        return samples
    pad = int(0.03 * RATE)
    return samples[max(loud[0] - pad, 0):loud[-1] + pad]


def pop():
    t = np.arange(int(0.07 * RATE)) / RATE
    return 0.12 * np.sin(2 * np.pi * (520 * t + 3000 * t ** 2)) * np.exp(-t * 55)


def speak(episode, pair_name):
    pair = episode["pairs"][pair_name]
    clips, lines, now = [], [], 0.0
    for line in episode["lines"]:
        # A line may override any voice setting for this pair, and add a pause before itself.
        settings = {**pair[line["who"]], **line.get("voice", {}).get(pair_name, {})}
        samples = trim(synthesize(line.get("say", line["text"]), settings))
        now += line.get("pause", 0)
        typing = None
        if line["who"] == "ai":
            typing, now = now, now + TYPING
        end = now + len(samples) / RATE
        clips += [(now, pop()), (now, samples)]
        if "sfx" in line:
            at = end if line["sfx"].get("at") == "end" else now
            clips.append((at, effect(line["sfx"])))
        lines.append({"who": line["who"], "text": line["text"], "punch": line.get("punch", False),
                      "typing": typing, "start": now, "end": end})
        now = end + (GAP_AFTER_PUNCH if line.get("punch") else GAP)
    duration = now + ENDING

    track = np.zeros(int(duration * RATE) + 1)
    for start, clip in clips:
        i = int(start * RATE)
        clip = clip[:len(track) - i]  # an effect may be longer than what is left
        track[i:i + len(clip)] += clip
    track *= 0.9 / np.max(np.abs(track))
    timeline = {"title": episode["title"], "ending": episode["ending"], "lines": lines,
                "labels": episode.get("labels", {"you": "YOU", "ai": "AI"}),
                "endingStart": now, "duration": duration}
    return track, timeline


def remotion(composition, track, timeline, out, assets=()):
    """Write the soundtrack and props into the build folder and render one composition."""
    work = CACHE / "work"
    work.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(work / "src", ignore_errors=True)
    shutil.copytree(STUDIO / "src", work / "src")
    for name in ("package.json", "package-lock.json"):
        shutil.copy(STUDIO / name, work / name)
    # CACHE/syslibs holds libnss3 and libnspr4 unpacked without sudo (see requirements notes).
    env = {**os.environ, "PATH": f"{NODE}:{os.environ['PATH']}",
           "LD_LIBRARY_PATH": str(CACHE / "syslibs" / "usr" / "lib" / "x86_64-linux-gnu")}
    if not (work / "node_modules").is_dir():
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=work, env=env, check=True)

    shutil.rmtree(work / "public", ignore_errors=True)
    (work / "public" / "media").mkdir(parents=True)
    for asset in assets:
        shutil.copy(asset, work / "public" / "media" / asset.name)
    sf.write(work / "public" / "audio.wav", track, RATE)
    (work / "props.json").write_text(json.dumps(timeline), encoding="utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["npx", "remotion", "render", "src/index.jsx", composition, str(out),
                    "--props=props.json", "--log=error", "--timeout=120000"], cwd=work, env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode", help="episode JSON file")
    parser.add_argument("--pair", required=True, help="voice pair name from the episode file")
    parser.add_argument("--out", help="output MP4 (default: ../out/<episode>-<pair>.mp4)")
    args = parser.parse_args()

    path = Path(args.episode).resolve()
    episode = json.loads(path.read_text(encoding="utf-8"))
    if args.pair not in episode["pairs"]:
        sys.exit(f"error: unknown voice pair {args.pair!r}; available: {', '.join(episode['pairs'])}")
    out = Path(args.out).resolve() if args.out else STUDIO.parent / "out" / f"{path.stem}-{args.pair}.mp4"

    track, timeline = speak(episode, args.pair)
    remotion("Chat", track, timeline, out)
    for line in timeline["lines"]:
        print(f"{line['start']:6.2f}-{line['end']:6.2f} {line['who']:3} {line['text']}")
    print(f"duration {timeline['duration']:.2f} s -> {out}")


if __name__ == "__main__":
    main()
