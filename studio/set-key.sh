#!/usr/bin/env bash
# Store the ElevenLabs API key outside the project, readable only by you. Input is hidden.
set -e
dir="$HOME/.config/happynations"
mkdir -p "$dir"
read -rsp "ElevenLabs API key: " key
echo
[ -n "$key" ] || { echo "empty input, nothing saved"; exit 1; }
(umask 077; printf '%s' "$key" > "$dir/elevenlabs.key")
chmod 600 "$dir/elevenlabs.key"
echo "saved to $dir/elevenlabs.key"
