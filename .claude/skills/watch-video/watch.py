#!/usr/bin/env python3
"""Turn a local video file into a report about picture, speech, audio and editing."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL = "large-v3-turbo"
HOOK_SECONDS = 3
HOOK_FPS = 4
BEAT_TOLERANCE = 0.1


def fail(message):
    sys.exit(f"error: {message}")


def ffmpeg(*args):
    import imageio_ffmpeg

    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", *args]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode:
        fail(f"ffmpeg failed: {result.stderr.strip()}")


def load_model(download):
    from faster_whisper import WhisperModel

    return WhisperModel(MODEL, device="cpu", compute_type="int8", local_files_only=not download)


def probe(video):
    import av

    try:
        with av.open(str(video)) as container:
            if not container.streams.video or not container.duration:
                fail(f"no video stream or unknown duration: {video}")
            stream = container.streams.video[0]
            return (
                container.duration / av.time_base,
                float(stream.average_rate or 0),
                bool(container.streams.audio),
            )
    except (av.FFmpegError, OSError) as exc:
        fail(f"cannot read video {video}: {exc}")


def find_scenes(video, duration):
    from scenedetect import ContentDetector, detect

    # 6 frames instead of the default 15, so fast cuts are not merged away.
    scenes = detect(str(video), ContentDetector(min_scene_len=6), start_in_scene=True)
    return [(a.seconds, b.seconds) for a, b in scenes] or [(0.0, duration)]


def extract_frames(video, frames, scenes):
    scale = "scale=-2:'min(960,ih)'"
    ffmpeg("-t", str(HOOK_SECONDS), "-i", str(video),
           "-vf", f"fps={HOOK_FPS},{scale}", str(frames / "hook_%02d.jpg"))
    for number, (start, end) in enumerate(scenes, 1):
        middle = (start + end) / 2
        ffmpeg("-ss", f"{middle:.3f}", "-i", str(video), "-frames:v", "1",
               "-vf", scale, str(frames / f"scene_{number:03d}_{middle:07.2f}s.jpg"))


def analyze_audio(wav, cuts):
    import librosa
    import numpy as np

    samples, rate = librosa.load(wav, sr=22050)
    loudness = []
    for second in range(int(np.ceil(len(samples) / rate))):
        chunk = samples[second * rate:(second + 1) * rate]
        rms = float(np.sqrt(np.mean(chunk ** 2)))
        loudness.append((second, 20 * np.log10(max(rms, 1e-5))))
    tempo, beats = librosa.beat.beat_track(y=samples, sr=rate, units="time")
    tempo = float(np.atleast_1d(tempo)[0])
    on_beat = None
    if cuts and len(beats):
        on_beat = sum(float(np.min(np.abs(beats - cut))) <= BEAT_TOLERANCE for cut in cuts)
    return loudness, tempo, len(beats), on_beat


def transcribe(wav, language):
    import librosa

    # Pass samples, not a path: faster-whisper 1.2.1 cannot decode files with av 19.
    samples, _ = librosa.load(wav, sr=16000)
    segments, info = load_model(download=False).transcribe(samples, language=language, vad_filter=True)
    lines = [(s.start, s.end, s.text.strip()) for s in segments]
    return lines, info.language, info.language_probability


def build_report(video, out, language):
    duration, fps, has_audio = probe(video)
    scenes = find_scenes(video, duration)
    cuts = [start for start, _ in scenes[1:]]

    frames = out / "frames"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir(parents=True)
    (out / "report.md").unlink(missing_ok=True)
    extract_frames(video, frames, scenes)

    import cv2

    # A full-size decoded frame gives the real resolution, with rotation applied.
    with tempfile.TemporaryDirectory() as tmp:
        full = os.path.join(tmp, "full.png")
        ffmpeg("-i", str(video), "-frames:v", "1", full)
        height, width = cv2.imread(full).shape[:2]

    report = [
        f"# Video analysis: {video.name}",
        "",
        f"- Duration: {duration:.2f} s",
        f"- Resolution: {width}x{height}, {fps:.2f} fps",
        f"- Scenes: {len(scenes)}, cuts: {len(cuts)}, average scene {duration / len(scenes):.2f} s",
        f"- Cuts in first {HOOK_SECONDS} s: {sum(c < HOOK_SECONDS for c in cuts)}",
        f"- Cut times (s): {', '.join(f'{c:.2f}' for c in cuts) or 'none'}",
        f"- Hook frames: {len(list(frames.glob('hook_*.jpg')))} at {HOOK_FPS} per second, in frames/",
        "",
        "## Audio",
    ]
    if not has_audio:
        report.append("No audio track: no transcript, tempo, loudness or beat data.")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            wav = os.path.join(tmp, "audio.wav")
            ffmpeg("-i", str(video), "-vn", "-ac", "1", "-ar", "22050", wav)
            loudness, tempo, beat_count, on_beat = analyze_audio(wav, cuts)
            lines, detected, probability = transcribe(wav, language)

        if beat_count:
            report.append(f"- Tempo (approximate): {tempo:.0f} BPM, {beat_count} beats")
        else:
            report.append("- Tempo: no beat found")
        if on_beat is None:
            report.append("- Cuts on beat: n/a (no cuts or no beats)")
        else:
            chance = min(1.0, 2 * BEAT_TOLERANCE * tempo / 60)
            report.append(
                f"- Cuts on beat (within {BEAT_TOLERANCE} s): {on_beat}/{len(cuts)} "
                f"({on_beat / len(cuts):.0%}); random cuts would give about {chance:.0%}"
            )
        report += ["", "### Loudness (dBFS per second)", ""]
        report.append(", ".join(f"{s}s: {db:.0f}" for s, db in loudness))
        report += ["", "## Speech", ""]
        if lines:
            report.append(f"Detected language: {detected} ({probability:.0%})")
            report.append("")
            report += [f"- [{a:.2f}-{b:.2f}] {text}" for a, b, text in lines]
        else:
            report.append("No speech detected.")

    (out / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", nargs="?", help="path to a local video file")
    parser.add_argument("--out", help="output folder (default: <video name>.analysis next to the video)")
    parser.add_argument("--language", help="speech language code such as uk, ru, en (default: auto)")
    parser.add_argument("--setup", action="store_true", help="download the speech model, then exit")
    args = parser.parse_args()

    if args.setup:
        load_model(download=True)
        print(f"model {MODEL} is ready")
        return
    if not args.video:
        parser.error("a video path is required")

    os.environ["HF_HUB_OFFLINE"] = "1"
    video = Path(args.video).resolve()
    if not video.is_file():
        fail(f"file not found: {video}")
    out = Path(args.out).resolve() if args.out else video.with_name(video.stem + ".analysis")
    build_report(video, out, args.language)
    print(out / "report.md")


if __name__ == "__main__":
    main()
