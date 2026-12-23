#!/usr/bin/env python3
"""
Generates WAV audio for each dialogue line in a shot JSON using Piper TTS.
Skips lines whose audio file already exists.

Install Piper: https://github.com/rhasspy/piper/releases
Download a model, e.g.: en_US-lessac-medium.onnx + .json
"""

import json
import os
import subprocess
import sys
from pathlib import Path


def generate_line(text, output_path, model_path, speaker_id=None):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    piper_bin = os.environ.get("PIPER", os.path.expanduser("~/.local/bin/piper/piper"))
    cmd = [
        piper_bin,
        "--model", str(model_path),
        "--output_file", str(output_path),
    ]
    if speaker_id is not None:
        cmd += ["--speaker", str(speaker_id)]

    result = subprocess.run(cmd, input=text.encode(), capture_output=True)
    if result.returncode != 0:
        print(f"  ERROR: {result.stderr.decode()}")
        sys.exit(1)
    print(f"  {output_path}")


def main(shot_path):
    with open(shot_path) as f:
        shot = json.load(f)

    tts = shot.get("tts", {})
    model_path = tts.get("model_path")
    if not model_path:
        print("ERROR: shot JSON missing tts.model_path")
        print("  Set it to the path of your .onnx Piper model file.")
        sys.exit(1)

    speakers = tts.get("speakers", {})

    for line in shot.get("dialogue", []):
        audio_path = line["audio"]
        if Path(audio_path).exists():
            print(f"  skip (exists): {audio_path}")
            continue
        speaker_id = speakers.get(line["character"])
        print(f"  Generating: {line['text'][:50]}...")
        generate_line(line["text"], audio_path, model_path, speaker_id)

    print("\nAudio done. Next: python3 pipeline/run_lipsync.py shots/ep01_sc01_sh01.json")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <shot.json>")
        sys.exit(1)
    main(sys.argv[1])
