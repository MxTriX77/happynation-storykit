#!/usr/bin/env python3
"""Generate 9:16 pictures from a prompt list with the local ComfyUI (Z-Image-Turbo).

Prompt list (JSON): {"style": "...", "seed": 1, "images": [{"name": "1", "prompt": "..."}]}
An image may be made from another one of the same list, keeping its composition:
{"name": "1b", "prompt": "...", "from": "1", "denoise": 0.5}  (0 = unchanged, 1 = ignore the source)
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path.home() / "comfyui"
PYTHON = Path.home() / ".venvs" / "comfyui" / "bin" / "python"
URL = "http://127.0.0.1:8188"
UNET = "z_image_turbo-Q4_K_M.gguf"
CLIP = "qwen_3_4b_fp8_mixed.safetensors"
VAE = "ae.safetensors"


def graph(prompt, seed, width, height, prefix, source=None, denoise=1):
    nodes = {
        "unet": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": UNET}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": CLIP, "type": "lumina2"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
        "model": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["unet", 0], "shift": 3}},
        "positive": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["clip", 0], "text": prompt}},
        "negative": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["positive", 0]}},
        "latent": {"class_type": "EmptySD3LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "sample": {"class_type": "KSampler", "inputs": {
            "model": ["model", 0], "positive": ["positive", 0], "negative": ["negative", 0],
            "latent_image": ["latent", 0], "seed": seed, "steps": 8, "cfg": 1,
            "sampler_name": "res_multistep", "scheduler": "simple", "denoise": denoise}},
        "decode": {"class_type": "VAEDecode", "inputs": {"samples": ["sample", 0], "vae": ["vae", 0]}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["decode", 0], "filename_prefix": prefix}},
    }
    if source:  # start from a picture in ComfyUI's input folder instead of from noise
        nodes["source"] = {"class_type": "LoadImage", "inputs": {"image": source}}
        nodes["latent"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["source", 0], "vae": ["vae", 0]}}
    return nodes


def call(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    request = urllib.request.Request(URL + path, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"error: ComfyUI returned {error.code}: {error.read().decode(errors='replace')[:800]}")


def running():
    try:
        urllib.request.urlopen(URL + "/system_stats", timeout=3).close()
        return True
    except OSError:
        return False


def start(extra):
    log = open(ROOT / "server.log", "w")
    server = subprocess.Popen([str(PYTHON), "main.py", "--listen", "127.0.0.1", "--port", "8188", *extra],
                              cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(180):
        if running():
            return server
        if server.poll() is not None:
            break
        time.sleep(1)
    server.kill()
    sys.exit(f"error: ComfyUI did not start, see {ROOT / 'server.log'}")


def check():
    """Without a graphics card: do the nodes and model files of the graph exist?"""
    info = json.loads(call("/object_info"))
    nodes = [*graph("x", 1, 720, 1280, "x").values(), *graph("x", 1, 720, 1280, "x", "x.png", 0.5).values()]
    for node in nodes:
        name = node["class_type"]
        if name not in info:
            sys.exit(f"error: node {name} is missing")
        for key, value in node["inputs"].items():
            spec = {**info[name]["input"].get("required", {}), **info[name]["input"].get("optional", {})}
            if key not in spec:
                sys.exit(f"error: node {name} has no input {key}")
            kind = spec[key][0]
            choices = kind if isinstance(kind, list) else (spec[key][1:] or [{}])[0].get("options")
            if choices and isinstance(value, str) and value not in choices and name != "LoadImage":
                sys.exit(f"error: {name}.{key}: {value!r} is not among the available choices")
    print("graph ok: all nodes, inputs and model files are present")


def generate(item, style, seed, width, height, target):
    prompt = ", ".join(part for part in (item["prompt"], style) if part)
    started = time.time()
    source = None
    if "from" in item:
        original = target.with_name(f"{item['from']}.png")
        if not original.is_file():
            sys.exit(f"error: {target.name} is made from {original.name}, which does not exist")
        source = f"from-{original.name}"
        shutil.copy(original, ROOT / "input" / source)
    nodes = graph(prompt, item.get("seed", seed), width, height, "gen", source,
                  item.get("denoise", 0.55) if source else 1)
    job = json.loads(call("/prompt", {"prompt": nodes}))["prompt_id"]
    while True:
        history = json.loads(call(f"/history/{job}"))
        if job in history:
            break
        time.sleep(1)
    entry = history[job]
    if entry.get("status", {}).get("status_str") == "error":
        sys.exit(f"error: generation failed, see {ROOT / 'server.log'}")
    image = entry["outputs"]["save"]["images"][0]
    target.write_bytes(call("/view?" + urllib.parse.urlencode(image)))
    print(f"{target.name}: {time.time() - started:.0f} s", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prompts", nargs="?", help="prompt list JSON")
    parser.add_argument("--out", help="target folder")
    parser.add_argument("--width", type=int, default=720)
    parser.add_argument("--height", type=int, default=1280)
    parser.add_argument("--force", action="store_true", help="regenerate existing pictures")
    parser.add_argument("--only", help="comma-separated picture names")
    parser.add_argument("--check", action="store_true", help="verify the setup without generating")
    args = parser.parse_args()
    if not args.check and not (args.prompts and args.out):
        parser.error("give a prompt list and --out, or --check")

    todo = []
    if not args.check:
        data = json.loads(Path(args.prompts).read_text(encoding="utf-8"))
        out = Path(args.out).resolve()
        only = set(args.only.split(",")) if args.only else None
        todo = [(item, out / f"{item['name']}.png") for item in data["images"]
                if only is None or item["name"] in only]
        todo = [(item, target) for item, target in todo if args.force or not target.exists()]
        todo.sort(key=lambda pair: "from" in pair[0])  # sources first
        if not todo:
            print("nothing to do: all pictures exist")
            return
        probe = subprocess.run([str(PYTHON), "-c", "import torch,sys; sys.exit(not torch.cuda.is_available())"],
                               capture_output=True)
        if probe.returncode:
            sys.exit("error: no CUDA graphics card is visible. Plug in power and leave power-saving graphics mode.")
        out.mkdir(parents=True, exist_ok=True)

    server = None if running() else start(["--cpu"] if args.check else [])
    try:
        if args.check:
            check()
        for item, target in todo:
            generate(item, data.get("style", ""), data.get("seed", 1), args.width, args.height, target)
    finally:
        if server:
            server.terminate()
            server.wait(timeout=30)


if __name__ == "__main__":
    main()
