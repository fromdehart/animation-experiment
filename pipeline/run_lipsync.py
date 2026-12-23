#!/usr/bin/env python3
"""
Runs Rhubarb Lip Sync on each dialogue audio file to produce mouth-cue JSON.
Skips lines whose lipsync file already exists.

Install Rhubarb: https://github.com/DanielSWolf/rhubarb-lip-sync/releases
Add the binary to your PATH or set RHUBARB= env var.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


RHUBARB = os.environ.get("RHUBARB", "rhubarb")


def run_rhubarb(audio_path, output_path, dialog_text=None):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        RHUBARB,
        "--exportFormat", "json",
        "--recognizer", "phonetic",
        "--output", str(output_path),
    ]

    if dialog_text:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write(dialog_text)
            dialog_file = f.name
        cmd += ["--dialogFile", dialog_file]
    else:
        dialog_file = None

    cmd.append(str(audio_path))

    try:
        subprocess.run(cmd, check=True)
    finally:
        if dialog_file:
            Path(dialog_file).unlink(missing_ok=True)

    print(f"  {output_path}")


def main(shot_path):
    with open(shot_path) as f:
        shot = json.load(f)

    for line in shot.get("dialogue", []):
        lipsync_path = line["lipsync"]
        if Path(lipsync_path).exists():
            print(f"  skip (exists): {lipsync_path}")
            continue
        audio_path = line["audio"]
        if not Path(audio_path).exists():
            print(f"  ERROR: audio not found: {audio_path}")
            print("  Run generate_audio.py first.")
            sys.exit(1)
        print(f"  Processing: {audio_path}")
        run_rhubarb(audio_path, lipsync_path, line.get("text"))

    print("\nLipsync done. Next: python3 pipeline/render_shot.py shots/ep01_sc01_sh01.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <shot.json>")
        sys.exit(1)
    main(sys.argv[1])
