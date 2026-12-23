# Animation Pipeline — Full Design Document

*Session summary: architecture, decisions, rationale, and implementation plan.*

---

## What We're Building

A low-cost, AI-assisted animation pipeline for a **dialogue-heavy animated comedy series** in the style of **Archer and motion comics**. The show is suburban HOA comedy — deadpan delivery, stiff characters, awkward pauses, suburban tension.

The goal is not to build an animation studio. The goal is to produce one genuinely funny scene, then iterate from there.

---

## Core Constraints

| Constraint | Decision |
|---|---|
| Infrastructure | Cheap VPS + optional GPU burst (RunPod/Vast.ai) |
| Tooling | Open-source preferred |
| Composition | Programmatic (no timeline editor) |
| Assets | Reusable layered PNGs per character |
| Style | Minimal animation — holds, cuts, mouth swaps |
| Scene definition | JSON files as the single source of truth |
| Rendering | Automated pipeline, no manual steps |
| Voice | TTS-generated or recorded WAV |
| Lip sync | Rhubarb Lip Sync (deterministic, CPU-only) |
| Backgrounds | Generated separately (AI or hand-drawn) |
| Repeatability | Assets are immutable once named |

---

## Architecture

### The Mental Model

Animation in this pipeline is **not** "AI doing animation." It is:

- **Compositing** — layering assets over each other
- **Timing** — driving mouth/eye swaps from audio data
- **Sequencing** — assembling shots into scenes into episodes
- **Asset orchestration** — selecting the right layer at the right frame

This distinction is why the pipeline has a chance of actually working where most indie AI animation projects fail.

### Pipeline Stages

```
Script → Assets → Audio → Lip Sync → Frames → Video
           ↑                              ↑
    AI Generation                    Compositor
    (GPU burst)                      (CPU, Pillow)
```

Each stage is decoupled by files on disk. Nothing calls anything else directly. The JSON scene/shot definition is the contract between all stages. This means:

- TTS provider can be swapped without touching the compositor
- Render engine can be replaced without touching audio
- Scenes can be tested in isolation
- Any stage can be re-run independently

### Hierarchy

```
Episode
  └── Scene
        └── Shot          ← the atomic unit of rendering
              └── Frames  ← internal to render_shot.py
```

**Shot** is the key abstraction. Camera changes, cuts, reaction shots, and composition changes all happen at the shot level. Scene JSON is a manifest of shots. This was identified as a gap in the initial design and corrected before implementation.

---

## Recommended Stack

### Core (CPU, VPS)

| Role | Tool | Why |
|---|---|---|
| Orchestration | Python 3.11+ | Glue language, universal |
| Frame composition | Pillow (PIL) | Adequate for flat Archer-style, CPU-only |
| Video encoding | FFmpeg | Frame sequences → MP4, audio mixing |
| Lip sync | **Rhubarb Lip Sync** | Deterministic, Preston Blair mouth shapes, CPU-only |
| Voice (MVP) | **Piper TTS** | Fast on CPU, offline, no licensing |
| Voice (upgrade) | Coqui XTTS v2 | Voice cloning from reference audio |
| Schema validation | Pydantic | Catches bad JSON before render starts |
| Task runner | Makefile | Simple, no dependencies |

### AI / GPU Burst (RunPod or Vast.ai, ~$0.20–0.40/hr)

| Role | Tool | Why |
|---|---|---|
| Background generation | Stable Diffusion XL + ComfyUI | API mode, batch jobs |
| Style consistency | LoRA trained on target look | Fixed seed per location |
| Voice cloning | Coqui XTTS v2 | One-time per character voice |

GPU is a **burst cost**, not ongoing. Backgrounds are generated once and reused forever. Everything else runs on CPU.

### Future Consideration: Remotion

If Pillow hits limits (easing, opacity, complex transforms, transitions), **Remotion** is the highest-ceiling upgrade path. The show format — "PowerPoint with timing and dialogue" — maps directly to what Remotion is built for. Not needed now.

---

## Why These Tools

### Rhubarb Lip Sync

The single most important dependency. Rhubarb takes a WAV file and outputs a JSON sequence of Preston Blair mouth shapes (A–H + X) with timestamps. This is exactly what the compositor needs.

Do **not** use AI face animation, temporal diffusion, or neural motion synthesis for lip sync. Those systems drift, break character consistency, explode compute costs, and reduce editability. Rhubarb keeps the pipeline **deterministic**.

### CPU-First Rendering

People massively overestimate GPU requirements for Archer-style animation. The show concept is: static holds, limited motion, dialogue-driven. Pillow + FFmpeg is genuinely enough for MVP.

At 12fps native, a 30-second scene = 360 frames. A $5/month VPS renders that in under 2 minutes. The frame compositor only does meaningful work when the mouth shape changes.

### Asset Immutability

Assets are immutable once named. If a character asset is updated, it gets a new name. Scene JSON references assets by name, so old scenes always render identically. This prevents silent regressions and "why did episode 2 suddenly change?" problems. It is standard VFX pipeline discipline.

### JSON as the API

The shot JSON is the contract between all pipeline stages. No stage talks directly to another. This keeps every component testable in isolation and makes the entire system swappable piece by piece.

---

## Rendering Approach

### Frame Composition Order (back to front)

1. Background (with camera transform if panning)
2. Props (z-ordered)
3. Body pose layer (per character, z-ordered by screen position)
4. Head layer (composited onto body at anchor point)
5. Expression overlay (eyes/brows)
6. Mouth layer (swapped per frame from Rhubarb JSON)
7. Accessories (hat, glasses — above head)

### Frame Rate Strategy

- Render at **12fps** (classic limited-animation feel)
- Export at **24fps** (each frame held for 2 output frames)
- Halves render time; preserves the aesthetic

### Timing Driver

Rhubarb outputs `{start, end, value}` mouth cue objects. The compositor maps these to mouth layer swaps. Hold frames (mouth_X / closed) fill all silence gaps.

### Camera Moves

- **Static**: background is fixed, no transform needed
- **Pan**: background is a wide image (e.g. 3840px for 1920px output); compositor translates the crop window linearly or with easing
- **Zoom**: scale the composite before crop

### PNG Frames vs Direct FFmpeg Composition

**Avoid PNG frame sequences as the primary output path.** They fill VPS storage fast and create IO bottlenecks. The compositor pipes raw RGB frames directly to FFmpeg stdin. PNG output is a debug/inspection option only.

---

## Asset Pipeline

### Character Asset Structure

```
assets/characters/{name}/
├── body/           # PNG per pose: idle, sitting, arms_crossed, pointing
├── head/           # PNG per angle: front, 3q_left, 3q_right
├── expressions/    # PNG overlays: neutral, smug, angry, shocked
├── mouths/         # One PNG per Preston Blair shape: A B C D E F G H X
├── accessories/    # Hat, glasses, etc. — composited above head
└── character.json  # Anchor points, z-order, scale metadata
```

### Mouth Shapes (Preston Blair)

| Shape | Phonemes |
|---|---|
| X | Silence / rest |
| A | Uh, oo, ooh |
| B | M, B, P (lips together) |
| C | Eee, ih |
| D | T, D, N, L |
| E | Oh |
| F | F, V |
| G | W, oo |
| H | R |

MVP uses only X (closed) and B (open). All other shapes map to B until individual assets are drawn.

### Background Production

- Wide images (3840px+) to allow panning in 1920×1080 output
- SD XL workflow: ComfyUI API → fixed seed per location → consistent between shots
- Variant naming: `driveway_day.png`, `driveway_night.png`
- Registered in `config/locations.json` with camera bounds metadata

### Minimum Asset Set for MVP

```
assets/backgrounds/driveway/driveway_day.png
assets/characters/neighbor/
  body_idle.png
  head_front.png
  eyes_open.png
  eyes_closed.png
  mouth_X.png      ← closed / silence
  mouth_B.png      ← open / talking
```

---

## Local vs Cloud GPU

| Task | Where | Notes |
|---|---|---|
| Scene JSON authoring | VPS | CPU-only |
| Piper TTS | VPS | Fast on CPU |
| Coqui XTTS cloning | GPU burst | Slow on CPU |
| Rhubarb lip sync | VPS | CPU-only, fast |
| Pillow frame composition | VPS | ~seconds per 30s scene |
| FFmpeg encode + audio mix | VPS | CPU, fast |
| SD background generation | GPU burst | One-time per location |
| Style LoRA training | GPU burst | One-time setup |

GPU burst workflow: spin up RunPod → ComfyUI in API mode → batch jobs via HTTP from VPS → download results → terminate pod. A batch of 20 locations × 3 variants costs roughly $0.15.

---

## Folder Structure

```
/project
├── .venv/                          # Python virtualenv (Pillow, etc.)
├── assets/
│   ├── characters/
│   │   └── {name}/
│   │       ├── body/
│   │       ├── head/
│   │       ├── expressions/
│   │       ├── mouths/
│   │       ├── accessories/
│   │       └── character.json
│   ├── backgrounds/
│   │   └── {location}/
│   │       ├── {variant}.png
│   │       └── location.json
│   ├── props/
│   ├── sfx/
│   ├── music/
│   └── fonts/
├── shots/
│   └── ep{nn}/
│       └── sh{nn}.json             # one file per shot
├── scenes/
│   └── ep{nn}/
│       └── sc{nn}.json             # ordered shot list + scene metadata
├── episodes/
│   └── ep{nn}.json                 # ordered scene list + episode metadata
├── audio/
│   └── ep{nn}/sc{nn}/
│       └── line_{nn}.wav
├── lipsync/
│   └── ep{nn}/sc{nn}/
│       └── line_{nn}.json          # Rhubarb output
├── models/                         # Piper TTS .onnx model files
├── output/
│   └── ep{nn}/
│       ├── sh{nn}.mp4
│       └── ep{nn}_final.mp4
├── pipeline/
│   ├── make_placeholder_assets.py
│   ├── generate_audio.py
│   ├── run_lipsync.py
│   ├── render_shot.py
│   └── assemble_episode.py         # future
├── config/
│   ├── characters.json
│   └── locations.json
├── scripts/
│   └── ep{nn}.fountain             # raw script (optional)
├── Makefile
└── PIPELINE.md                     # this file
```

---

## Shot JSON Schema

```json
{
  "shot_id": "ep01_sc01_sh01",
  "description": "Human-readable description of the shot.",
  "duration": 25.0,
  "fps": 12,
  "resolution": [1920, 1080],
  "background": "assets/backgrounds/driveway/driveway_day.png",
  "output": "output/ep01_sc01_sh01.mp4",

  "tts": {
    "model_path": "models/en_US-lessac-medium.onnx",
    "speakers": {}
  },

  "characters": [
    {
      "id": "neighbor",
      "anchor": [960, 520],
      "blink_interval": [3.0, 5.5],
      "layers": {
        "body": "assets/characters/neighbor/body_idle.png",
        "head": "assets/characters/neighbor/head_front.png",
        "eyes_open": "assets/characters/neighbor/eyes_open.png",
        "eyes_closed": "assets/characters/neighbor/eyes_closed.png",
        "mouths": {
          "X": "assets/characters/neighbor/mouth_X.png",
          "B": "assets/characters/neighbor/mouth_B.png"
        }
      }
    }
  ],

  "dialogue": [
    {
      "character": "neighbor",
      "text": "Trash day gets political.",
      "audio": "audio/ep01_sc01/line_01.wav",
      "lipsync": "lipsync/ep01_sc01/line_01.json",
      "start": 3.0
    }
  ]
}
```

---

## Pipeline Scripts

### Current Implementation

| Script | Purpose |
|---|---|
| `pipeline/make_placeholder_assets.py` | Generates test PNGs using Pillow drawing — unblocks the render loop without real art |
| `pipeline/generate_audio.py` | Calls Piper TTS on each dialogue line in a shot JSON; skips existing files |
| `pipeline/run_lipsync.py` | Calls Rhubarb on each audio file; produces mouth-cue JSON; skips existing files |
| `pipeline/render_shot.py` | Core compositor — loads shot JSON, composites frames, pipes to FFmpeg, mixes audio |

### Makefile

```makefile
PYTHON = .venv/bin/python3
SHOT   = shots/ep01_sc01_sh01.json

assets:   # generate placeholder PNGs
audio:    # run Piper TTS
lipsync:  # run Rhubarb
render:   # composite → MP4
clean:    # remove all generated files
```

### render_shot.py — What It Does

1. Loads shot JSON
2. Loads all character layer PNGs into memory
3. Pre-computes a random blink schedule (frame numbers where eyes are closed)
4. Loads Rhubarb lipsync JSON for each dialogue line
5. Opens an FFmpeg subprocess accepting raw RGB frames on stdin
6. For each frame at target FPS:
   - Composite background
   - Per character: paste body → head → eyes (open or closed) → mouth (from Rhubarb cue)
   - Write RGB bytes to FFmpeg stdin
7. Close FFmpeg, wait for encode
8. Mix audio with FFmpeg (adelay per line start time, amix all lines)
9. Combine video + mixed audio into final MP4
10. Clean up temp files

---

## System Dependencies

### Required

```bash
# FFmpeg — video encoding and audio mixing
sudo apt install ffmpeg

# Python virtualenv with Pillow — already set up
python3 -m venv .venv && .venv/bin/pip install Pillow
```

### For Audio Generation

```bash
# Piper TTS binary
# Download from: https://github.com/rhasspy/piper/releases
# Then download a voice model:
mkdir models
# en_US-lessac-medium is a good default voice
# Model files: .onnx + .onnx.json
# Update shots/ep01_sc01_sh01.json → tts.model_path
```

### For Lip Sync

```bash
# Rhubarb Lip Sync binary
# Download from: https://github.com/DanielSWolf/rhubarb-lip-sync/releases
# Add to PATH, or use: RHUBARB=./rhubarb make lipsync
```

---

## MVP Scene — "Trash Day"

**EXT. DRIVEWAY — DAY**

Neighbor walks into frame holding banana bread. Static shot. One character speaking.

```
NEIGHBOR
Trash day gets political.

[beat]

NEIGHBOR
You'll want to keep your cans inside by seven.

[beat]

NEIGHBOR
Eight if the Hendersons are out of town.
```

**Why this is the right MVP scene:**
- One character, one background, one camera angle
- Validates: TTS → Rhubarb → compositor → FFmpeg → MP4
- Tests: blink timing, mouth sync, audio mix, hold frames
- Short enough to iterate in minutes
- Writing is strong enough to validate tone

**Success criterion:** The output makes you think "okay, this actually feels like a show." Not perfect animation. Tone + timing + consistency.

---

## Full Pipeline Run (once deps are installed)

```bash
# 1. Generate placeholder art (already done)
make assets

# 2. Generate voice lines
make audio

# 3. Generate mouth cue JSON from audio
make lipsync

# 4. Render the shot
make render

# Output: output/ep01_sc01_sh01.mp4
```

---

## Remote Access (VPS)

Claude Code is running on a VPS. To keep sessions persistent and accessible from mobile/desktop:

```bash
# Install tmux
sudo apt install tmux

# Start a persistent named session
tmux new -s claude
cd ~/projects/animation
claude remote-control --name "Animation Pipeline"

# Detach (session keeps running)
# Ctrl+B, then D

# Reattach later
tmux attach -t claude
```

Remote control requirements:
- Claude Code v2.1.51 or later
- Logged in with `claude /login` (claude.ai account, not API key)
- Pro, Max, Team, or Enterprise plan
- Outbound HTTPS only — no ports to open

---

## What NOT to Build Yet

Until the MVP scene works and tone is validated, do not build:

- Shot assembly system
- Episode assembly system
- Background AI generation pipeline
- Multiple character scenes
- Camera move system
- Scene grammar / shot type library
- Web UI or scene editor
- Job queue or batch rendering
- Cloud GPU automation
- Multi-pose characters
- Multiple head angles

---

## Phased Roadmap

### Phase 1 — MVP (Now)
One talking head. Prove the loop works. Prove the tone works.

- [x] Project structure
- [x] Shot JSON schema
- [x] Placeholder asset generator
- [x] Compositor (`render_shot.py`)
- [x] Audio generator (`generate_audio.py`)
- [x] Lip sync runner (`run_lipsync.py`)
- [ ] Install FFmpeg
- [ ] Install Piper + voice model
- [ ] Install Rhubarb
- [ ] Run full pipeline on Trash Day scene
- [ ] Replace placeholder art with real character

### Phase 2 — First Full Scene
Two characters. Camera cuts. Real backgrounds.

- [ ] Shot abstraction in scene JSON (scene → ordered shot list)
- [ ] Two-character compositing with z-ordering
- [ ] Reaction shot support (second character silent, in frame)
- [ ] Static hand-drawn or SD-generated background
- [ ] `assemble_scene.py` — concatenate shots into scene MP4

### Phase 3 — Episode Pipeline
Multiple scenes. Music. Assembly.

- [ ] `assemble_episode.py` — concatenate scenes with title cards
- [ ] Music/SFX layer in shot JSON
- [ ] Background generation via ComfyUI on GPU burst
- [ ] Character pose library expansion (3-5 poses per character)
- [ ] Multiple head angles (front, 3/4 left, 3/4 right)
- [ ] Batch audio generation for full episode

### Phase 4 — Production Acceleration
Reusable shot grammar. AI-assisted scripting.

- [ ] Scene grammar — named shot types (`awkward_medium`, `slow_push`, `reaction_tight`)
- [ ] LLM script draft → human edit → shot JSON generation
- [ ] Voice cloning via XTTS (reference audio per character)
- [ ] Automated pre-render QA (asset existence check before render starts)
- [ ] Lightweight web UI for shot JSON editing and preview

### Phase 5 — Scale (if needed)
Parallel rendering. Cloud workers.

- [ ] Split scenes into chunks, render in parallel on multiple VPS workers
- [ ] FFmpeg concat merge
- [ ] ComfyUI background generation integrated into pipeline
- [ ] GPU burst orchestration (spin up → batch → terminate)

---

## Key Architecture Decisions (Summary)

| Decision | Rationale |
|---|---|
| Sprite library, not a rig | Easier to produce, easier to automate, correct for the style |
| Rhubarb over neural lip sync | Deterministic, no compute cost, editable, consistent |
| JSON as the stage contract | Every stage is independently testable and swappable |
| CPU for compositing | Pillow + FFmpeg is enough; GPU only for generative AI |
| GPU as burst, not ongoing | Backgrounds generated once and reused |
| 12fps render / 24fps output | Halves render time; preserves limited-animation aesthetic |
| Immutable asset names | Prevents silent regressions across episodes |
| Shot as atomic unit | Camera, timing, and composition changes happen at shot level |
| FFmpeg pipe over PNG frames | Less IO, faster iteration, no storage bottleneck |
| Tone-first, infrastructure-second | A funny 20-second scene proves more than a scalable pipeline |

---

*Last updated: 2026-05-07*
