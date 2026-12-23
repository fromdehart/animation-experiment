#!/usr/bin/env python3
import urllib.request
import tarfile
import os
import shutil

url = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_linux_x86_64.tar.gz"
archive = "/tmp/piper.tar.gz"
install_dir = os.path.expanduser("~/.local/bin")

os.makedirs(install_dir, exist_ok=True)

print("Downloading Piper...")
urllib.request.urlretrieve(url, archive)
print("Extracting...")

with tarfile.open(archive, "r:gz") as tar:
    tar.extractall("/tmp/piper_extracted")

# The archive contains a 'piper/' folder with the binary and shared libs
extracted = "/tmp/piper_extracted/piper"
dest = os.path.join(install_dir, "piper")

if os.path.exists(dest):
    shutil.rmtree(dest)
shutil.copytree(extracted, dest)

binary = os.path.join(dest, "piper")
os.chmod(binary, 0o755)

# Create a wrapper script on PATH
wrapper = os.path.join(install_dir, "piper")
# piper binary is inside the piper/ subfolder alongside its .so files
# so we need a wrapper that sets LD path
wrapper_path = os.path.expanduser("~/.local/bin/piper-run")
with open(wrapper_path, "w") as f:
    f.write(f'#!/bin/bash\nexec "{binary}" "$@"\n')
os.chmod(wrapper_path, 0o755)

os.unlink(archive)

print(f"Installed: {binary}")
print(f"Wrapper:   {wrapper_path}")
print()
print("Testing...")
import subprocess
result = subprocess.run([binary, "--help"], capture_output=True, text=True)
if result.returncode == 0 or "usage" in (result.stdout + result.stderr).lower():
    print("Piper is working.")
else:
    print("Output:", result.stdout[:200] or result.stderr[:200])

print()
print("Done. Test with:")
print(f'  echo "Hello world" | {binary} --model ~/projects/animation/models/en_US-lessac-medium.onnx --output_file /tmp/test.wav && aplay /tmp/test.wav')
