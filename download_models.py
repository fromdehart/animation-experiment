#!/usr/bin/env python3
import urllib.request
import os

os.makedirs("models", exist_ok=True)

files = [
    (
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx",
        "models/en_US-lessac-medium.onnx",
    ),
    (
        "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json",
        "models/en_US-lessac-medium.onnx.json",
    ),
]

for url, dest in files:
    if os.path.exists(dest):
        print(f"skip (exists): {dest}")
        continue
    print(f"Downloading {dest}...")
    urllib.request.urlretrieve(url, dest)
    size = os.path.getsize(dest)
    print(f"  Done ({size // 1024 // 1024}MB)")

print("Models ready.")
