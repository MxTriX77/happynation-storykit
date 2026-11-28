#!/usr/bin/env bash
# Install the local image generator in WSL: ComfyUI + ComfyUI-GGUF + Z-Image-Turbo.
# Safe to re-run: existing parts are kept and partial downloads resume.
set -euo pipefail
UV=$HOME/.local/bin/uv
ROOT=$HOME/comfyui
VENV=$HOME/.venvs/comfyui
step() { echo "== $(date +%H:%M:%S) $*"; }

step "ComfyUI v0.46.0"
[ -d "$ROOT/.git" ] || git clone -q --depth 1 --branch v0.46.0 https://github.com/Comfy-Org/ComfyUI "$ROOT"
step "ComfyUI-GGUF"
NODE=$ROOT/custom_nodes/ComfyUI-GGUF
if [ ! -d "$NODE/.git" ]; then
  git clone -q https://github.com/city96/ComfyUI-GGUF "$NODE"
  git -C "$NODE" checkout -q 6ea2651e7df6
fi

step "Python packages (CUDA build of PyTorch)"
$UV venv -q --allow-existing "$VENV"
export UV_HTTP_TIMEOUT=300 UV_HTTP_CONNECT_TIMEOUT=60 UV_HTTP_RETRIES=10 UV_CONCURRENT_DOWNLOADS=4
# Finished wheels stay in the uv cache, so each attempt continues where the last one stopped.
retry() { for attempt in 1 2 3 4 5 6; do "$@" && return 0; step "attempt $attempt failed, retrying"; sleep 15; done; return 1; }
retry $UV pip install -q -p "$VENV/bin/python" torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130
retry $UV pip install -q -p "$VENV/bin/python" -r "$ROOT/requirements.txt" -r "$NODE/requirements.txt"

# PyTorch 2.14 compiles some kernels at run time when triton is installed, which needs the Python
# headers (python3-dev, sudo). Without triton it uses its regular kernels.
$UV pip uninstall -q -p "$VENV/bin/python" triton

# repo | revision | file in repo | folder | sha256
fetch() {
  local repo=$1 rev=$2 file=$3 dir=$ROOT/models/$4 sum=$5 name
  name=$(basename "$file")
  mkdir -p "$dir"
  if [ ! -f "$dir/$name" ]; then
    step "download $name"
    curl -sSfL --retry 20 --retry-delay 10 --retry-all-errors -C - -o "$dir/$name.part" \
      "https://huggingface.co/$repo/resolve/$rev/$file"
    echo "$sum  $dir/$name.part" | sha256sum -c --quiet - || { echo "bad checksum: $name"; exit 1; }
    mv "$dir/$name.part" "$dir/$name"
  fi
  echo "ok $name"
}

C=Comfy-Org/z_image_turbo
CR=6fc90a3b1b653e935a0d175e260736de25b84df5
fetch jayn7/Z-Image-Turbo-GGUF 6e2dff8e3abd78051c1211fb5833a03818a2f3cc z_image_turbo-Q4_K_M.gguf unet \
  745ec270db042409fde084d6b5cfccabf214a7fe5a494edf994a391125656afd
fetch $C $CR split_files/vae/ae.safetensors vae \
  afc8e28272cd15db3919bacdb6918ce9c1ed22e96cb12c4d5ed0fba823529e38
fetch $C $CR split_files/text_encoders/qwen_3_4b_fp8_mixed.safetensors text_encoders \
  72450b19758172c5a7273cf7de729d1c17e7f434a104a00167624cba94f68f15
step done
du -sh "$ROOT/models" "$VENV"
