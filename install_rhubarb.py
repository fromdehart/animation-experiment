#!/usr/bin/env python3
import urllib.request
import zipfile
import os
import shutil

url = "https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-Linux.zip"
archive = "/tmp/rhubarb.zip"
install_dir = os.path.expanduser("~/.local/bin")

os.makedirs(install_dir, exist_ok=True)

print("Downloading Rhubarb...")
urllib.request.urlretrieve(url, archive)

print("Extracting...")
with zipfile.ZipFile(archive, "r") as z:
    z.extractall("/tmp/rhubarb_extracted")

extracted_dir = "/tmp/rhubarb_extracted/Rhubarb-Lip-Sync-1.14.0-Linux"
pkg_dest = os.path.expanduser("~/.local/share/rhubarb")

if os.path.exists(pkg_dest):
    shutil.rmtree(pkg_dest)
shutil.copytree(extracted_dir, pkg_dest)

# Mark binary executable
binary = os.path.join(pkg_dest, "rhubarb")
os.chmod(binary, 0o755)

# Wrapper on PATH that runs from the package dir (so res/ is found)
wrapper = os.path.join(install_dir, "rhubarb")
if os.path.exists(wrapper):
    os.remove(wrapper)
with open(wrapper, "w") as f:
    f.write(f'#!/bin/bash\nexec "{binary}" "$@"\n')
os.chmod(wrapper, 0o755)

os.unlink(archive)

print(f"Installed: {pkg_dest}")
print("Testing...")

import subprocess
result = subprocess.run([wrapper, "--version"], capture_output=True, text=True)
print(result.stdout.strip() or result.stderr.strip())
print("Rhubarb ready.")
