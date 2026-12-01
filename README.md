# happynations-storykit

A pile of Python and Remotion that glues Claude, fal, Gemini and ElevenLabs into short spooky vertical videos, mostly on purpose.

## What's inside

| Part | What it does |
|---|---|
| `studio/googlegen.py` | Keyframes with Gemini Nano Banana 2.1 (reference images keep characters consistent) and clips with Gemini Omni Flash |
| `studio/falvideo.py` | Clips from keyframes through fal.ai (Kling v3, PixVerse v6, Wan 3), keyframes through Nano Banana 2; a lost connection doesn't lose a paid request |
| `studio/imagegen/` | Optional local keyframes: ComfyUI + Z-Image-Turbo (needs an NVIDIA GPU) |
| `studio/story.py` | Builds the reel: ElevenLabs voice with word timings, narration by whole acts cut at scene marks (one request, so the delivery runs through it), several voices per scene, voice fx (pitch, reverb, lowpass), sound effects and ambience, a score in chunks per scene ducked under the voice, the clips' own sound at a set volume, word-by-word captions, clips per scene, optional cut flash, captions movable per scene, `--silent` drafts and `--timings` that spend nothing on effects or music, rendered by Remotion |
| `studio/narration.py`, `studio/sfx.py` | ElevenLabs speech and sound effects, cached so a re-render spends nothing |
| `studio/music.py` | Score per stretch of scenes: ElevenLabs Music API (paid plans), ElevenLabs sound effects, a local synth fallback, or chunks cut from a finished track |
| `studio/src/` | Remotion compositions (`Story`, `Cinema`, `Chat`) |
| `.claude/agents/` | Claude Code agents: `writer` (two story options) and `creative-producer` (script to finished reel) |
| `.claude/skills/watch-video/` | Claude Code skill: analyzes a rendered video (cuts, hook frames, speech, loudness) for self-checks |
| `STYLE.example.md` | The config for taste: genre, tone, language, length, rules. Copy to `STYLE.md` and make it yours |
| `examples/` | Plan and episode templates |

The flow: **story** (writer) → **keyframes** (`googlegen.py images`) → **clips** (`googlegen.py clips` or `falvideo.py`) → **episode JSON** with voice, sound and scenes → **`story.py`** → `out/<episode>-media.mp4`.

Who does what:

- **Claude Code is the orchestrator.** The main session and its agents write the story, the prompts and the plans, run the scripts and check the result.
- **The scripts are swappable generators.** Anything that drops `studio/media/<episode>/<n>.mp4` (or `.png`) works: `googlegen.py` (Gemini Omni), `falvideo.py` (Kling, PixVerse, Wan), or your own. Keyframes the same way: Nano Banana, local ComfyUI, or anything else that writes a PNG.
- **Remotion is only the editor and renderer.** It takes the clips, the soundtrack and the word timings from `story.py` and lays out cuts, captions and the final MP4. It doesn't call any AI service.
- **ElevenLabs is the voice** (`narration.py`, `sfx.py`); swap it by replacing those two modules.

Claude Code drives the whole thing: open the repo in Claude Code, say "make a video", and the main session runs the agents and scripts. Or run the scripts by hand.

## Setup

Linux or WSL (Ubuntu 24.04 tested). Python 3.12, Node 20+.

```bash
python3 -m venv ~/.venvs/studio && ~/.venvs/studio/bin/pip install -r studio/requirements.txt
cd studio && npm ci        # Remotion
```

`render.py` looks for Node in `~/.local/opt/node-v26.13.1-linux-x64/bin`; point `STORYKIT_NODE_BIN` at your Node `bin` folder if it lives elsewhere. Headless Chrome for Remotion may need `libnss3` and `libnspr4`.

Keys (all git-ignored, one line each):

| File | Service |
|---|---|
| `studio/api` | ElevenLabs (or `ELEVENLABS_API_KEY`, or `studio/set-key.sh`) |
| `studio/fal.key` | fal.ai (or `FAL_KEY`) |
| `studio/veo.key` | Gemini API (or `GEMINI_API_KEY`) |

You need ElevenLabs plus one video service (fal or Gemini). Local keyframes are optional.

Optional: the `watch-video` skill has its own setup line in its `SKILL.md`. For change tracking we use [OpenSpec](https://github.com/Fission-AI/OpenSpec) (`openspec init`), not included.

## Usage

Every paid step prints an estimate first and spends money only with `--yes`. Results are cached by request.

```bash
cd studio
~/.venvs/studio/bin/python googlegen.py images ../examples/images.json          # estimate
~/.venvs/studio/bin/python googlegen.py images ../examples/images.json --yes    # keyframes -> media/demo/
~/.venvs/studio/bin/python googlegen.py clips  ../examples/clips.json --yes     # or: falvideo.py ../examples/clips-fal.json --yes
~/.venvs/studio/bin/python story.py ../examples/demo.json                        # -> ../out/demo-media.mp4
```

Clips land in `studio/media/<episode>/<scene number>.mp4`; `story.py` picks them up by scene order. Keep each clip at least as long as its scene.

### Episode JSON in short

- `language`, `voice` (ElevenLabs voice id and settings), `voices` (named extra voices), `ambient` (looped sound bed), `tail`.
- `scenes[]`: `visual` (a label), and either `text` (narrator) or `lines[]` (each with `who` or `voice`, `pause`, `at` to overlap, `caption: false`, `fx: {pitch, lowpass, reverb, volume}`), plus `sfx[]` (prompt, seconds, at, volume) and `duck[]`.
- ElevenLabs v3 audio tags work inside text: `[whispers]`, `[quietly]`, `[pause]`.

## Things we learned the hard way

- Flat cartoon styles look like a kids' magazine in horror; video models move realistic or 3D frames much better.
- Give the video model your own keyframe and a character reference, never just text.
- Don't squeeze pauses or speed the narrator up to hit a length. Fear lives in the silence.
- Open with context (who, where, which rule is about to break), end with a real scene, not a cryptic line.
- Realistic AI video must be labeled as AI on TikTok and Instagram.
