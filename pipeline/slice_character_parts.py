#!/usr/bin/env python3
"""
Step 2: Slice a front-view character into animation-ready parts.

Parts extracted (all on same canvas, correct relative positions):
  body     — torso + legs (no arms)
  head     — head + neck, above shoulder line
  hair     — hair layer (on top of head)
  arm_l    — left arm (character's left, screen right)
  arm_r    — right arm (character's right, screen left)

Parts are saved at the SAME canvas size so they layer correctly.

Usage: python3 pipeline/slice_character_parts.py <front_view.png> <output_dir>
"""

import sys
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage

WHITE = 230

def is_white(arr):
    rgb = arr[:,:,:3].astype(np.int32)
    return (rgb[:,:,0] > WHITE) & (rgb[:,:,1] > WHITE) & (rgb[:,:,2] > WHITE)

def flood_fill_bg(arr):
    """Flood fill from all transparent/white edges to get background mask."""
    h, w = arr.shape[:2]
    rgb   = arr[:,:,:3].astype(np.int32)
    white = is_white(arr)
    visited = np.zeros((h, w), bool)
    stack = []
    for x in range(w):
        if white[0, x]: stack.append((0, x))
        if white[h-1, x]: stack.append((h-1, x))
    for y in range(h):
        if white[y, 0]: stack.append((y, 0))
        if white[y, w-1]: stack.append((y, w-1))

    while stack:
        y, x = stack.pop()
        if y < 0 or y >= h or x < 0 or x >= w or visited[y,x] or not white[y,x]:
            continue
        visited[y,x] = True
        stack.extend([(y+1,x),(y-1,x),(y,x+1),(y,x-1)])
    return visited

def find_neck_y(arr, char_mask):
    """Find the neck line: narrowest horizontal span in the upper body."""
    h, w = arr.shape[:2]
    head_end = int(h * 0.55)
    head_start = int(h * 0.05)
    widths = []
    for y in range(head_start, head_end):
        xs = np.where(char_mask[y])[0]
        widths.append((len(xs), y))
    if not widths:
        return h // 2
    # Find the local minimum width (neck) below the head midpoint
    search_start = int(h * 0.3)
    search_end   = int(h * 0.55)
    region = [(w, y) for w, y in widths if search_start <= y <= search_end]
    if not region:
        return int(h * 0.42)
    return min(region, key=lambda t: t[0])[1]

def find_shoulder_y(arr, char_mask, neck_y):
    """Find shoulder line: widest point just below the neck."""
    h, w = arr.shape[:2]
    search_start = int(h * 0.38)
    search_end   = int(h * 0.55)
    best_w, best_y = 0, search_start
    for y in range(search_start, search_end):
        xs = np.where(char_mask[y])[0]
        if len(xs) > best_w:
            best_w = len(xs)
            best_y = y
    return best_y

def find_arm_columns(char_mask, shoulder_y, body_center_x, body_width_ratio=0.52):
    """Find x bounds of left and right arms below shoulder."""
    h = char_mask.shape[0]
    arm_region = char_mask[shoulder_y:shoulder_y+int(h*0.25)]
    if not arm_region.any():
        return None, None

    col_sums = arm_region.sum(axis=0)
    cx = body_center_x
    half_body = int(char_mask.shape[1] * body_width_ratio / 2)

    # Left arm: leftmost ink columns to the left of (cx - half_body)
    left_arm_x1 = cx - half_body
    left_arm_x0 = 0
    for x in range(left_arm_x1):
        if col_sums[x] > 0:
            left_arm_x0 = x
            break

    # Right arm: rightmost ink columns to the right of (cx + half_body)
    right_arm_x0 = cx + half_body
    right_arm_x1 = char_mask.shape[1]

    return (left_arm_x0, left_arm_x1), (right_arm_x0, right_arm_x1)

def save_layer(arr, mask, out_path):
    """Save pixels where mask is True, rest transparent."""
    out = arr.copy()
    out[~mask, 3] = 0
    Image.fromarray(out, "RGBA").save(out_path)

def main():
    src_path = Path(sys.argv[1]) if len(sys.argv) > 1 else \
               Path("assets/characters/neighbor_adult/view_00.png")
    out_dir  = Path(sys.argv[2]) if len(sys.argv) > 2 else \
               Path("assets/characters/neighbor_adult")
    out_dir.mkdir(parents=True, exist_ok=True)

    img = Image.open(src_path).convert("RGBA")
    arr = np.array(img)
    h, w = arr.shape[:2]
    print(f"Character: {w}x{h}")

    # Character mask (non-white, non-background)
    bg_mask   = flood_fill_bg(arr)
    char_mask = (~bg_mask) & (~is_white(arr))
    print(f"  Character pixels: {char_mask.sum()}")

    # Key measurements
    char_ys, char_xs = np.where(char_mask)
    cx = int((char_xs.min() + char_xs.max()) / 2)  # horizontal center
    char_top = char_ys.min()
    char_bot = char_ys.max()
    char_left  = char_xs.min()
    char_right = char_xs.max()
    char_total_h = char_bot - char_top
    print(f"  Center x: {cx}, top: {char_top}, bottom: {char_bot}")

    neck_y     = find_neck_y(arr, char_mask)
    shoulder_y = find_shoulder_y(arr, char_mask, neck_y)
    print(f"  Neck y: {neck_y}, Shoulder y: {shoulder_y}")

    body_w = np.where(char_mask[shoulder_y])[0]
    body_cx_left  = body_w[int(len(body_w) * 0.25)] if len(body_w) > 0 else cx - 20
    body_cx_right = body_w[int(len(body_w) * 0.75)] if len(body_w) > 0 else cx + 20

    # --- HEAD: everything above shoulder line ---
    head_mask = char_mask.copy()
    head_mask[shoulder_y:, :] = False

    # --- BODY: below neck, exclude arms ---
    # Find the body column bounds at torso level
    torso_y   = int(shoulder_y + char_total_h * 0.12)
    torso_row  = np.where(char_mask[torso_y])[0] if char_mask[torso_y].any() else np.array([cx-40, cx+40])
    torso_left  = torso_row[int(len(torso_row) * 0.15)]
    torso_right = torso_row[int(len(torso_row) * 0.85)]

    body_mask = char_mask.copy()
    body_mask[:shoulder_y, :] = False
    # Zero out arm columns
    body_mask[:, :torso_left]  = False
    body_mask[:, torso_right:] = False

    # --- ARM LEFT (screen left = character's right arm) ---
    arm_l_mask = char_mask.copy()
    arm_l_mask[:shoulder_y, :] = False
    arm_l_mask[:, torso_left:] = False   # only left of torso

    # --- ARM RIGHT (screen right = character's left arm) ---
    arm_r_mask = char_mask.copy()
    arm_r_mask[:shoulder_y, :] = False
    arm_r_mask[:, :torso_right] = False  # only right of torso

    print(f"  Head pixels:   {head_mask.sum()}")
    print(f"  Body pixels:   {body_mask.sum()}")
    print(f"  Arm L pixels:  {arm_l_mask.sum()}")
    print(f"  Arm R pixels:  {arm_r_mask.sum()}")

    # Save all parts at full canvas size (so they align when layered)
    parts = {
        "body.png":  body_mask,
        "head.png":  head_mask,
        "arm_l.png": arm_l_mask,
        "arm_r.png": arm_r_mask,
    }

    for name, mask in parts.items():
        save_layer(arr, mask, out_dir / name)
        print(f"  Saved {name}")

    # Save metadata JSON for Godot rig generator
    import json
    meta = {
        "canvas_w": w, "canvas_h": h,
        "neck_y": int(neck_y),
        "shoulder_y": int(shoulder_y),
        "center_x": cx,
        "char_top": int(char_top),
        "char_bottom": int(char_bot),
        "torso_left": int(torso_left),
        "torso_right": int(torso_right),
    }
    with open(out_dir / "rig_meta.json", "w") as f:
        json.dump(meta, f, indent=2)
    print(f"\nSaved rig_meta.json")
    print("Next: run generate_godot_rig.py")

if __name__ == "__main__":
    main()
