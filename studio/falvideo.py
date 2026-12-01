#!/usr/bin/env python3
"""Animate keyframes with fal.ai -> media/<episode>/<scene>.mp4 (picked up by story.py).

The plan is a JSON file:
  {"episode": "nf01", "model": "kling-v3", "style": "text added to every prompt",
   "shots": [{"scene": 1, "image": "media/nf01/k1.png", "end": "media/nf01/k1-end.png",
              "prompt": "slow push in, the light flickers", "seconds": 5, "model": "pixverse-v6",
              "params": {"seed": 3}}]}
A plan with "images" instead of "shots" draws keyframes with Nano Banana 2 -> <out>/<name>.png
(same format as googlegen.py images; refs go to the edit endpoint, up to 14):
  {"out": "media/nf03", "model": "nano-banana-2", "style": "...", "aspect": "9:16", "size": "1K",
   "images": [{"name": "k1", "prompt": "...", "style": "replaces the plan style", "refs": ["media/nf03/ref.png"]}]}
Refs are read when the estimate is made, so pictures that use each other are drawn in stages with --only.
Paths are relative to studio/. Without --yes only the cost estimate is printed and nothing is sent.
Finished clips are cached by model, settings and picture bytes, so a second run spends nothing.
The key comes from FAL_KEY or studio/fal.key (git-ignored).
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
KEY_FILE = STUDIO / "fal.key"
CACHE = Path.home() / ".cache" / "happynations-studio" / "fal"

# Checked on the fal.ai model pages 2026-11-28. Prices are USD per second of video without audio.
MODELS = {
    "kling-v3": {"endpoint": "fal-ai/kling-video/v3/pro/image-to-video", "price": 0.112,
                 "start": "start_image_url", "end": "end_image_url", "seconds": str,
                 "fixed": {"generate_audio": False}},
    "pixverse-v6": {"endpoint": "fal-ai/pixverse/v6/image-to-video", "price": 0.045,
                    "start": "image_url", "end": None, "seconds": int,
                    "fixed": {"resolution": "720p", "generate_audio_switch": False}},
    "wan-3": {"endpoint": "alibaba/wan-3.0/image-to-video", "price": 0.10,
              "start": "start_image_url", "end": "end_image_url", "seconds": int,
              "fixed": {"resolution": "720p", "aspect_ratio": "9:16", "audio": False}},
}
# Checked on fal.ai/models/fal-ai/nano-banana-2 2026-11-28: $0.08 per 1K image (2K x1.5, 4K x2).
IMAGE_MODELS = {
    "nano-banana-2": {"text": "fal-ai/nano-banana-2", "edit": "fal-ai/nano-banana-2/edit",
                      "price": {"1K": 0.08, "2K": 0.12, "4K": 0.16}},
}


def key():
    value = os.environ.get("FAL_KEY", "")
    if not value.strip() and KEY_FILE.is_file():
        value = KEY_FILE.read_text(encoding="utf-8-sig")
    value = value.strip().split("=")[-1].strip().strip("\"'")
    if not value:
        sys.exit(f"error: no fal.ai key. Put it in {KEY_FILE} or set FAL_KEY.")
    return value


def picture(path):
    """A local picture as a data URI, and its bytes for the cache key."""
    full = STUDIO / path
    if not full.is_file():
        sys.exit(f"error: picture {full} is missing")
    data = full.read_bytes()
    kind = mimetypes.guess_type(full.name)[0] or "image/png"
    return f"data:{kind};base64,{base64.b64encode(data).decode()}", data


def request_body(plan, shot):
    """Endpoint, JSON body and cache name of one shot."""
    name = shot.get("model", plan.get("model", "kling-v3"))
    if name not in MODELS:
        sys.exit(f"error: scene {shot['scene']}: unknown model {name!r}; known: {', '.join(MODELS)}")
    model = MODELS[name]
    prompt = ", ".join(part for part in (shot.get("prompt", ""), plan.get("style", "")) if part)
    body = {"prompt": prompt, "duration": model["seconds"](shot.get("seconds", 5)), **model["fixed"]}
    digest = hashlib.sha256(model["endpoint"].encode())
    body[model["start"]], data = picture(shot["image"])
    digest.update(data)
    if "end" in shot:
        if not model["end"]:
            sys.exit(f"error: scene {shot['scene']}: {name} takes no end picture")
        body[model["end"]], data = picture(shot["end"])
        digest.update(data)
    body.update(shot.get("params", {}))
    settings = {k: v for k, v in body.items() if not str(v).startswith("data:")}
    digest.update(json.dumps(settings, sort_keys=True).encode())
    return name, model, body, CACHE / f"{digest.hexdigest()[:16]}.mp4"


def image_jobs(plan, only):
    """Name, endpoint, body, cache path and price of every picture of an image plan."""
    model = IMAGE_MODELS[plan.get("model", "nano-banana-2")]
    size = plan.get("size", "1K")
    for entry in plan["images"]:
        if only and entry["name"] not in only:
            continue
        prompt = ", ".join(p for p in (entry["prompt"], entry.get("style", plan.get("style", ""))) if p)
        body = {"prompt": prompt, "aspect_ratio": plan.get("aspect", "9:16"), "resolution": size,
                "num_images": 1, "output_format": "png"}
        endpoint = model["edit" if entry.get("refs") else "text"]
        digest = hashlib.sha256(endpoint.encode())
        if entry.get("refs"):
            body["image_urls"] = []
            for path in entry["refs"]:
                uri, data = picture(path)
                body["image_urls"].append(uri)
                digest.update(data)
        digest.update(json.dumps({k: v for k, v in body.items() if k != "image_urls"}, sort_keys=True).encode())
        yield entry["name"], endpoint, body, CACHE / f"{digest.hexdigest()[:16]}.png", model["price"][size], prompt


def call(url, body=None, tries=20):
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": f"Key {key()}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        sys.exit(f"error: fal.ai returned {error.code}: {error.read().decode(errors='replace')[:400]}")
    except (urllib.error.URLError, TimeoutError) as error:
        if body is None and tries > 1:  # a lost connection must not lose a paid request
            time.sleep(15)
            return call(url, tries=tries - 1)
        sys.exit(f"error: cannot reach fal.ai: {error}")


def generate(endpoint, body, target, scene):
    pending = target.with_suffix(".pending.json")  # a paid request that has not been downloaded yet
    if pending.is_file():
        queued = json.loads(pending.read_text(encoding="utf-8"))
    else:
        queued = call(f"https://queue.fal.run/{endpoint}", body)
        target.parent.mkdir(parents=True, exist_ok=True)
        pending.write_text(json.dumps(queued), encoding="utf-8")
    started = time.time()
    while True:
        status = call(queued["status_url"])["status"]
        if status == "COMPLETED":
            break
        if time.time() - started > 900:
            sys.exit(f"error: scene {scene}: no result after 15 min (request {queued['request_id']})")
        time.sleep(5)
    try:
        result = call(queued["response_url"])
    except SystemExit as error:
        if "fal.ai returned 4" in str(error):  # rejected for good: the next run must submit again
            pending.unlink()
        raise
    url = (result.get("video") or (result.get("images") or [{}])[0]).get("url")
    if not url:
        sys.exit(f"error: {scene}: no video or image in the answer: {json.dumps(result)[:400]}")
    target.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=300) as response, open(target.with_suffix(".part"), "wb") as out:
        shutil.copyfileobj(response, out)
    target.with_suffix(".part").replace(target)
    pending.unlink()
    print(f"scene {scene}: done in {time.time() - started:.0f} s")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("plan", help="plan JSON file")
    parser.add_argument("--yes", action="store_true", help="send the requests that are not cached (spends money)")
    parser.add_argument("--only", nargs="+", help="scene numbers (or picture names) to process")
    args = parser.parse_args()

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    if "images" in plan:
        return images(plan, args)
    shots = [s for s in plan["shots"] if not args.only or str(s["scene"]) in args.only]
    jobs, total = [], 0.0
    for shot in shots:
        name, model, body, cached = request_body(plan, shot)
        cost = 0.0 if cached.is_file() else model["price"] * float(body["duration"])
        total += cost
        state = "cached" if cached.is_file() else f"${cost:.2f}"
        print(f"scene {shot['scene']}: {name}, {body['duration']} s, {state}: {body['prompt'][:70]}")
        jobs.append((shot["scene"], model, body, cached))
    print(f"estimate: ${total:.2f} for {sum(not c.is_file() for *_, c in jobs)} new clips")
    if total and not args.yes:
        print("nothing sent; run again with --yes to generate")
        return
    folder = STUDIO / "media" / plan["episode"]
    for scene, model, body, cached in jobs:
        if not cached.is_file():
            generate(model["endpoint"], body, cached, scene)
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cached, folder / f"{scene}.mp4")
    print(f"clips in {folder}")


def images(plan, args):
    jobs = list(image_jobs(plan, args.only))
    total = sum(0.0 if cached.is_file() else price for _, _, _, cached, price, _ in jobs)
    for name, _, _, cached, price, prompt in jobs:
        print(f"{name}: {'cached' if cached.is_file() else f'${price:.2f}'}: {prompt[:70]}")
    print(f"estimate: ${total:.2f}")
    if total and not args.yes:
        print("nothing sent; run again with --yes to generate")
        return
    folder = STUDIO / plan["out"]
    folder.mkdir(parents=True, exist_ok=True)
    for name, endpoint, body, cached, _, _ in jobs:
        if not cached.is_file():
            generate(endpoint, body, cached, name)
        shutil.copyfile(cached, folder / f"{name}.png")
    print(f"pictures in {folder}")


if __name__ == "__main__":
    main()
