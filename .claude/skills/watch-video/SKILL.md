---
name: watch-video
description: Analyze a local video file (cuts, hook frames, speech, tempo, loudness, cut-to-beat). Use before handing a rendered reel over for approval, or when given a reference video file to watch, review or break down.
---

# watch-video

Analyzes a **local** video file. Downloads nothing, sends nothing anywhere.
Do not use it to download videos from TikTok or other platforms: that breaks their terms.

## Run (Linux / WSL)

```bash
~/.venvs/watch-video/bin/python -I <repo>/.claude/skills/watch-video/watch.py "/path/to/video.mp4"
```

On Windows wrap it: `wsl -e bash -lc '...'` with `/mnt/c/...` paths.

- `--out DIR`: where to write (default `<name>.analysis` next to the video). Old `frames/` there are deleted.
- `--language uk|ru|en|...`: if language autodetect gets it wrong.

## After the run

1. Read `report.md`.
2. Look at every `frames/hook_*.jpg`: the hook, on-screen text, face or object, motion.
3. Skim `frames/scene_*.jpg`.
4. Conclude: what grabs in the first 3 s, cut tempo, speech, sound, what to change.

## What the report does not know

- Track name, music mood, sound effects. Do not invent them: ask a human who listened.
- Tempo is approximate; on speech without music "beats" mean nothing.
- Compare the share of cuts on beat with the given share for random cuts.
- Transcription can be wrong over music and singing.

## Setup (once)

```bash
~/.local/bin/uv venv ~/.venvs/watch-video && \
~/.local/bin/uv pip install -p ~/.venvs/watch-video/bin/python -r <repo>/.claude/skills/watch-video/requirements.txt && \
~/.venvs/watch-video/bin/python -I <repo>/.claude/skills/watch-video/watch.py --setup
```
