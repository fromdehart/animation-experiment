#!/usr/bin/env python3
"""
Composites a shot JSON spec into an MP4.

Pipeline:
  1. Load background + character layers
  2. Build blink schedule
  3. Load Rhubarb lipsync cues per dialogue line
  4. Pipe frames to FFmpeg (rawvideo -> libx264)
  5. Mix audio with FFmpeg (adelay + amix)
  6. Combine video + audio into final MP4
"""

import json
import random
import subprocess
import sys
from pathlib import Path
from PIL import Image


def load_lipsync(path):
    with open(path) as f:
        return json.load(f)["mouthCues"]


def get_mouth_at(cues, t):
    for cue in cues:
        if cue["start"] <= t < cue["end"]:
            return cue["value"]
    return "X"


def build_blink_schedule(duration, fps, interval_range):
    blink_frames = set()
    t = random.uniform(*interval_range)
    while t < duration:
        f = int(t * fps)
        blink_frames.add(f)
        blink_frames.add(f + 1)
        t += random.uniform(*interval_range)
    return blink_frames


def get_active_mouth(dialogue_cues, char_id, t):
    for entry in dialogue_cues:
        if entry["character"] != char_id:
            continue
        local_t = t - entry["start"]
        if local_t < 0:
            continue
        shape = get_mouth_at(entry["cues"], local_t)
        if shape != "X":
            return shape
    return "X"


def paste_centered(canvas, layer, anchor_x, anchor_y):
    x = anchor_x - layer.width // 2
    y = anchor_y - layer.height // 2
    canvas.paste(layer, (x, y), layer)


def mix_audio(dialogue, shot_duration, output_path):
    lines_with_audio = [d for d in dialogue if Path(d["audio"]).exists()]
    if not lines_with_audio:
        return None

    inputs = []
    filter_parts = []
    labels = []
    for i, line in enumerate(lines_with_audio):
        inputs += ["-i", line["audio"]]
        delay_ms = int(line["start"] * 1000)
        filter_parts.append(f"[{i}]adelay={delay_ms}|{delay_ms}[a{i}]")
        labels.append(f"[a{i}]")

    n = len(lines_with_audio)
    filter_complex = ";".join(filter_parts)
    filter_complex += f";{''.join(labels)}amix=inputs={n}:duration=longest"

    cmd = (
        ["ffmpeg", "-y"]
        + inputs
        + ["-filter_complex", filter_complex, "-t", str(shot_duration), output_path]
    )
    subprocess.run(cmd, check=True, capture_output=True)
    return output_path


def load_characters(shot):
    chars = {}
    blink_schedules = {}
    fps = shot["fps"]
    duration = shot["duration"]

    for spec in shot["characters"]:
        cid = spec["id"]
        L = spec["layers"]
        chars[cid] = {
            "spec": spec,
            "body": Image.open(L["body"]).convert("RGBA"),
            "head": Image.open(L["head"]).convert("RGBA"),
            "brows": Image.open(L["brows"]).convert("RGBA") if "brows" in L else None,
            "eyes_open": Image.open(L["eyes_open"]).convert("RGBA"),
            "eyes_closed": Image.open(L["eyes_closed"]).convert("RGBA"),
            "mouths": {k: Image.open(v).convert("RGBA") for k, v in L["mouths"].items()},
        }
        blink_schedules[cid] = build_blink_schedule(
            duration, fps, spec.get("blink_interval", [3.0, 6.0])
        )

    return chars, blink_schedules


def load_dialogue_cues(dialogue):
    cues = []
    for line in dialogue:
        lipsync_path = line.get("lipsync", "")
        mouth_cues = load_lipsync(lipsync_path) if Path(lipsync_path).exists() else []
        cues.append({
            "character": line["character"],
            "start": line["start"],
            "cues": mouth_cues,
        })
    return cues


def render_shot(shot_path):
    shot_path = Path(shot_path)
    with open(shot_path) as f:
        shot = json.load(f)

    width, height = shot["resolution"]
    fps = shot["fps"]
    duration = shot["duration"]
    total_frames = int(duration * fps)
    output_path = Path(shot["output"])
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Loading assets...")
    bg = Image.open(shot["background"]).convert("RGBA").resize((width, height), Image.LANCZOS)
    chars, blink_schedules = load_characters(shot)
    dialogue = shot.get("dialogue", [])
    dialogue_cues = load_dialogue_cues(dialogue)

    video_tmp = output_path.with_stem(output_path.stem + "_vid")
    ffmpeg_in = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{width}x{height}",
        "-pix_fmt", "rgb24",
        "-r", str(fps),
        "-i", "pipe:0",
        "-vcodec", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        str(video_tmp),
    ]
    proc = subprocess.Popen(ffmpeg_in, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    print(f"Rendering {total_frames} frames ({duration}s at {fps}fps)...")
    for frame_num in range(total_frames):
        t = frame_num / fps
        frame = bg.copy()

        for spec in shot["characters"]:
            cid = spec["id"]
            char = chars[cid]
            ax, ay = spec["anchor"]

            paste_centered(frame, char["body"], ax, ay)
            paste_centered(frame, char["head"], ax, ay)
            if char["brows"]:
                paste_centered(frame, char["brows"], ax, ay)

            eyes = char["eyes_closed"] if frame_num in blink_schedules[cid] else char["eyes_open"]
            paste_centered(frame, eyes, ax, ay)

            mouth_name = get_active_mouth(dialogue_cues, cid, t)
            mouth = char["mouths"].get(mouth_name, char["mouths"]["X"])
            paste_centered(frame, mouth, ax, ay)

        proc.stdin.write(frame.convert("RGB").tobytes())

        if frame_num % (fps * 2) == 0:
            print(f"  {t:.0f}s / {duration:.0f}s", end="\r", flush=True)

    proc.stdin.close()
    proc.wait()
    print(f"\nVideo encoded.")

    audio_tmp = output_path.with_stem(output_path.stem + "_aud").with_suffix(".wav")
    mixed = mix_audio(dialogue, duration, str(audio_tmp))

    if mixed:
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_tmp),
            "-i", mixed,
            "-c:v", "copy", "-c:a", "aac", "-shortest",
            str(output_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        video_tmp.unlink(missing_ok=True)
        audio_tmp.unlink(missing_ok=True)
    else:
        video_tmp.rename(output_path)

    print(f"Done: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <shot.json>")
        sys.exit(1)
    render_shot(sys.argv[1])
