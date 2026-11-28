#!/usr/bin/env python3
"""Google Gemini API: keyframes (Nano Banana 2.1) and clips (Gemini Omni Flash).

  googlegen.py images <plan.json> [--yes]   pictures -> <out>/<name>.png
  googlegen.py clips  <plan.json> [--yes]   clips -> media/<episode>/<scene>.mp4 (picked up by story.py)

Image plan: {"out": "media/ep", "style": "added to every prompt; an image's own style replaces it", "aspect": "9:16", "size": "1K",
             "images": [{"name": "k1", "prompt": "...", "refs": ["media/ep/ref-couple.png"]}]}
Clip plan:  {"episode": "ep", "style": "...", "resolution": "720p",
             "shots": [{"scene": 1, "image": "media/ep/k1.png", "end": "media/ep/k1b.png",
                        "refs": ["media/ep/ref-couple.png"], "prompt": "...", "seconds": 6}]}
Paths are relative to studio/. Without --yes only the estimate is printed. Results are cached by request.
The key comes from GEMINI_API_KEY or studio/veo.key (git-ignored).
"""
import argparse
import base64
import hashlib
import json
import mimetypes
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
KEY_FILE = STUDIO / "veo.key"
CACHE = Path.home() / ".cache" / "happynations-studio" / "google"
API = "https://generativelanguage.googleapis.com/v1beta"
IMAGE_MODEL, VIDEO_MODEL = "gemini-nano-banana-2.1", "gemini-omni-1.2-flash"
# Paid tier prices from aistudio.google.com/docs/pricing, read 2026-11-28.
IMAGE_PRICE = {"1K": 0.0336, "2K": 0.0504, "4K": 0.113}
VIDEO_PRICE = {"360p": 0.023, "720p": 0.07, "1080p": 0.104, "4k": 0.209}


def key():
    value = os.environ.get("GEMINI_API_KEY", "")
    if not value.strip() and KEY_FILE.is_file():
        value = KEY_FILE.read_text(encoding="utf-8-sig")
    value = value.strip().split("=")[-1].strip().strip("\"'")
    if not value:
        sys.exit(f"error: no Gemini API key. Put it in {KEY_FILE} or set GEMINI_API_KEY.")
    return value


def part(path, digest):
    full = STUDIO / path
    if not full.is_file():
        sys.exit(f"error: picture {full} is missing")
    data = full.read_bytes()
    digest.update(data)
    # Nano Banana answers with JPEG bytes, which are saved under .png names: trust the bytes.
    mime = "image/jpeg" if data[:3] == b"\xff\xd8\xff" else mimetypes.guess_type(full.name)[0] or "image/png"
    return {"type": "image", "mime_type": mime,
            "data": base64.b64encode(data).decode()}


def request(url, body=None, timeout=900, raw=False):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"x-goog-api-key": key(), "Content-Type": "application/json",
                                          "Api-Revision": "2026-05-20"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read() if raw else json.loads(response.read())
    except urllib.error.HTTPError as error:
        sys.exit(f"error: Gemini API returned {error.code}: {error.read().decode(errors='replace')[:500]}")
    except urllib.error.URLError as error:
        sys.exit(f"error: cannot reach Gemini API: {error.reason}")


def output(result, kind):
    """The first generated item of this kind in an interaction."""
    for step in result.get("steps", []):
        for item in step.get("content", []) if step.get("type") == "model_output" else []:
            if item.get("type") == kind:
                return item
    sys.exit(f"error: no {kind} in the answer: {json.dumps(result)[:500]}")


def image_jobs(plan, only):
    size, aspect = plan.get("size", "1K"), plan.get("aspect", "9:16")
    for entry in plan["images"]:
        if only and entry["name"] not in only:
            continue
        digest = hashlib.sha256(IMAGE_MODEL.encode())
        prompt = ", ".join(p for p in (entry["prompt"], entry.get("style", plan.get("style", ""))) if p)
        refs = [part(path, digest) for path in entry.get("refs", [])]
        body = {"model": IMAGE_MODEL, "input": [{"type": "text", "text": prompt}, *refs],
                "response_format": {"type": "image", "aspect_ratio": aspect, "image_size": size}}
        digest.update(json.dumps([prompt, aspect, size]).encode())
        yield entry["name"], body, CACHE / f"{digest.hexdigest()[:16]}.png", IMAGE_PRICE[size], prompt


def clip_jobs(plan, only):
    resolution = plan.get("resolution", "720p")
    for shot in plan["shots"]:
        if only and str(shot["scene"]) not in only:
            continue
        digest = hashlib.sha256(VIDEO_MODEL.encode())
        prompt = ", ".join(p for p in (shot["prompt"], plan.get("style", "")) if p)
        start = [part(shot["image"], digest)] if "image" in shot else []
        end = [part(shot["end"], digest)] if "end" in shot else []
        refs = [part(path, digest) for path in shot.get("refs", [])]
        seconds = int(shot.get("seconds", 6))
        body = {"model": VIDEO_MODEL, "input": [*start, *end, *refs, {"type": "text", "text": prompt}],
                "response_format": {"type": "video", "aspect_ratio": "9:16", "duration": f"{seconds}s",
                                    "resolution": resolution, "delivery": "uri"}}
        digest.update(json.dumps([prompt, seconds, resolution, len(start), len(end), len(refs)]).encode())
        yield shot["scene"], body, CACHE / f"{digest.hexdigest()[:16]}.mp4", VIDEO_PRICE[resolution] * seconds, prompt


def fetch_video(item, target):
    if "data" in item:
        target.write_bytes(base64.b64decode(item["data"]))
        return
    file_id = item["uri"].split("/files/")[1].split(":")[0]
    for _ in range(180):
        state = request(f"{API}/files/{file_id}", timeout=60).get("state")
        if state == "ACTIVE":
            break
        if state == "FAILED":
            sys.exit(f"error: video file {file_id} failed")
        time.sleep(5)
    target.write_bytes(request(f"{API}/files/{file_id}:download?alt=media", timeout=300, raw=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("kind", choices=["images", "clips"])
    parser.add_argument("plan", help="plan JSON file")
    parser.add_argument("--yes", action="store_true", help="send the requests that are not cached (spends money)")
    parser.add_argument("--only", nargs="+", help="image names or scene numbers to process")
    args = parser.parse_args()

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    jobs = list((image_jobs if args.kind == "images" else clip_jobs)(plan, args.only))
    total = 0.0
    for name, _, cached, price, prompt in jobs:
        total += 0.0 if cached.is_file() else price
        print(f"{name}: {'cached' if cached.is_file() else f'${price:.2f}'}: {prompt[:70]}")
    print(f"estimate: ${total:.2f}")
    if total and not args.yes:
        print("nothing sent; run again with --yes to generate")
        return
    folder = STUDIO / (plan["out"] if args.kind == "images" else f"media/{plan['episode']}")
    folder.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, body, cached, _, _ in jobs:
        if not cached.is_file():
            started = time.time()
            result = request(f"{API}/interactions", {**body, "background": True}, timeout=120)
            while result.get("status") not in ("completed", "failed", "cancelled", None):
                if time.time() - started > 1800:
                    sys.exit(f"error: {name}: no result after 30 min (interaction {result.get('id')})")
                time.sleep(10)
                result = request(f"{API}/interactions/{result['id']}", timeout=120)
            if result.get("status") != "completed":
                sys.exit(f"error: {name}: interaction {result.get('status')}: {json.dumps(result)[:500]}")
            if args.kind == "images":
                cached.write_bytes(base64.b64decode(output(result, "image")["data"]))
            else:
                fetch_video(output(result, "video"), cached.with_suffix(".part"))
                cached.with_suffix(".part").replace(cached)
            print(f"{name}: done in {time.time() - started:.0f} s")
        shutil.copyfile(cached, folder / f"{name}.{'png' if args.kind == 'images' else 'mp4'}")
    print(f"results in {folder}")


if __name__ == "__main__":
    main()
