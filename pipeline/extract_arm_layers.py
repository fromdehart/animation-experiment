#!/usr/bin/env python3
"""
Extract arm layers from body_idle.png for Godot cutout animation.

Strategy:
1. Flood-fill from left/right edges using dark outlines as barriers
   to isolate left and right arm regions
2. Inpaint the torso by mirroring/patching shirt color where arms were
3. Output: arm_left.png, arm_right.png, body_torso.png

Usage: python3 pipeline/extract_arm_layers.py [body_idle.png]
"""

import sys
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage

OUTLINE_THRESHOLD = 60   # pixel brightness below this = outline/dark line
MIN_ARM_PIXELS    = 500  # ignore tiny noise regions


def is_dark(rgb: np.ndarray) -> np.ndarray:
    return (rgb[:, :, 0].astype(np.int32)
          + rgb[:, :, 1].astype(np.int32)
          + rgb[:, :, 2].astype(np.int32)) < (OUTLINE_THRESHOLD * 3)


def flood_fill_from_edge(mask_allowed: np.ndarray, seeds: list) -> np.ndarray:
    """BFS flood fill into allowed pixels from seed points."""
    h, w = mask_allowed.shape
    visited = np.zeros((h, w), bool)
    queue = []
    for (y, x) in seeds:
        if 0 <= y < h and 0 <= x < w and mask_allowed[y, x] and not visited[y, x]:
            visited[y, x] = True
            queue.append((y, x))
    idx = 0
    while idx < len(queue):
        y, x = queue[idx]; idx += 1
        for dy, dx in [(-1,0),(1,0),(0,-1),(0,1)]:
            ny, nx = y+dy, x+dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny,nx] and mask_allowed[ny,nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))
    return visited


def dominant_color(rgba: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Mean color of masked pixels (ignore transparent)."""
    pixels = rgba[mask & (rgba[:,:,3] > 10)]
    if len(pixels) == 0:
        return np.array([100, 140, 180, 255])
    return pixels[:, :3].mean(axis=0).astype(np.uint8)


def main():
    src_path = Path(sys.argv[1]) if len(sys.argv) >= 2 else \
               Path("assets/characters/neighbor/body_idle.png")
    if not src_path.exists():
        print(f"ERROR: {src_path} not found"); sys.exit(1)

    out_dir = src_path.parent
    img = Image.open(src_path).convert("RGBA")
    rgba = np.array(img, dtype=np.uint8)
    h, w = rgba.shape[:2]
    print(f"Loaded {src_path}: {w}x{h}")

    alpha = rgba[:, :, 3]
    rgb   = rgba[:, :, :3]

    # Visible non-outline pixels — these are the fill-able regions
    visible  = alpha > 10
    dark     = is_dark(rgba)
    fillable = visible & ~dark

    # --- Seed points: walk inward from left/right edges to find arm pixels ---
    def find_edge_seeds(side: str, sample_rows=40):
        seeds = []
        # Sample from the lower 60% of the image where arms are
        row_start = int(h * 0.40)
        row_end   = int(h * 0.95)
        step = max(1, (row_end - row_start) // sample_rows)
        for row in range(row_start, row_end, step):
            if side == "left":
                for col in range(w):
                    if fillable[row, col]:
                        seeds.append((row, col))
                        break
            else:
                for col in range(w - 1, -1, -1):
                    if fillable[row, col]:
                        seeds.append((row, col))
                        break
        return seeds

    left_seeds  = find_edge_seeds("left")
    right_seeds = find_edge_seeds("right")
    print(f"  Left seeds: {len(left_seeds)}, Right seeds: {len(right_seeds)}")

    left_arm_mask  = flood_fill_from_edge(fillable, left_seeds)
    right_arm_mask = flood_fill_from_edge(fillable, right_seeds)

    # Remove any overlap (give to neither — outline artifact)
    overlap = left_arm_mask & right_arm_mask
    left_arm_mask  = left_arm_mask  & ~overlap
    right_arm_mask = right_arm_mask & ~overlap

    # Also include dark outline pixels adjacent to each arm (so arms have their borders)
    def grow_mask_to_include_outline(arm_mask):
        dilated = ndimage.binary_dilation(arm_mask, iterations=5)
        return arm_mask | (dilated & dark & visible)

    left_with_outline  = grow_mask_to_include_outline(left_arm_mask)
    right_with_outline = grow_mask_to_include_outline(right_arm_mask)

    print(f"  Left arm pixels:  {left_arm_mask.sum()}")
    print(f"  Right arm pixels: {right_arm_mask.sum()}")

    # --- Build arm layers ---
    def make_layer(mask):
        out = np.zeros_like(rgba)
        out[mask] = rgba[mask]
        return Image.fromarray(out, "RGBA")

    def add_inner_stroke(arm_img: Image.Image, is_left: bool, width: int = 2) -> Image.Image:
        """Paint a dark stroke on the arm's inner edge (the side cut from the torso)."""
        arr = np.array(arm_img).copy()
        alpha = arr[:, :, 3] > 10
        h, w_img = alpha.shape
        ink = np.array([22, 22, 22, 255], dtype=np.uint8)
        for y in range(h):
            xs = np.where(alpha[y])[0]
            if len(xs) == 0:
                continue
            if is_left:
                edge = xs[-1]          # rightmost pixel = inner edge
                for dx in range(1, width + 1):
                    nx = edge + dx
                    if nx < w_img and arr[y, nx, 3] < 10:
                        arr[y, nx] = ink
            else:
                edge = xs[0]           # leftmost pixel = inner edge
                for dx in range(1, width + 1):
                    nx = edge - dx
                    if nx >= 0 and arr[y, nx, 3] < 10:
                        arr[y, nx] = ink
        return Image.fromarray(arr, "RGBA")

    arm_left_img  = add_inner_stroke(make_layer(left_with_outline),  is_left=True)
    arm_right_img = add_inner_stroke(make_layer(right_with_outline), is_left=False)

    # --- Build torso: remove arm pixels, patch with shirt color ---
    torso = rgba.copy()
    arm_pixels = left_with_outline | right_with_outline

    # Sample shirt color from center chest area
    cx, cy = w // 2, int(h * 0.65)
    sample_region = fillable[cy-20:cy+20, cx-40:cx+40]
    shirt_color = dominant_color(rgba[cy-20:cy+20, cx-40:cx+40], sample_region)
    print(f"  Shirt patch color: {shirt_color}")

    # Patch arm holes with shirt color (simple fill — seams may need cleanup)
    torso[arm_pixels, 0] = shirt_color[0]
    torso[arm_pixels, 1] = shirt_color[1]
    torso[arm_pixels, 2] = shirt_color[2]
    torso[arm_pixels, 3] = 255

    # Smooth the patch boundary slightly
    patch_zone = arm_pixels & visible
    dilated_patch = ndimage.binary_dilation(patch_zone, iterations=3)
    boundary = dilated_patch & ~patch_zone & fillable & ~dark
    for _ in range(2):
        for y, x in zip(*np.where(boundary)):
            neighbors = rgba[max(0,y-1):y+2, max(0,x-1):x+2]
            alpha_n = neighbors[:,:,3]
            if alpha_n.sum() > 0:
                torso[y, x, :3] = (
                    (neighbors[:,:,:3].astype(float) * alpha_n[:,:,None]).sum(axis=(0,1))
                    / alpha_n.sum()
                ).astype(np.uint8)

    torso_img = Image.fromarray(torso, "RGBA")

    # --- Save ---
    paths = {
        "arm_left.png":   arm_left_img,
        "arm_right.png":  arm_right_img,
        "body_torso.png": torso_img,
    }
    for name, pil_img in paths.items():
        p = out_dir / name
        pil_img.save(p)
        print(f"  Saved {p}")

    print("\nDone. Check the seams — shoulder joints may need Procreate cleanup.")
    print("Pivot points for Godot:")
    print(f"  Left arm:  top-right corner of arm_left.png (shoulder joint)")
    print(f"  Right arm: top-left corner of arm_right.png (shoulder joint)")


if __name__ == "__main__":
    main()
