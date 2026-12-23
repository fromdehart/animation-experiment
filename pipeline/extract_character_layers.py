#!/usr/bin/env python3
"""
Extract body and head layers from a white-background character reference image.
Both layers are derived from the same scaled viewport so they align correctly
when composited at the same anchor point.

Strategy: show the top VISIBLE_FRACTION of the character scaled to fill
the 600x700 canvas. Split at NECK_SPLIT_RATIO within that viewport.
Head layer = everything above the split. Body layer = everything below.

Usage: python3 pipeline/extract_character_layers.py [reference.png]
"""

import sys
from pathlib import Path
from PIL import Image
import numpy as np

CANVAS_W, CANVAS_H = 600, 700
# How much of the full character height to show (0.5 = top half = head + torso)
VISIBLE_FRACTION = 0.52
# Where to split head vs body within the visible region (fraction of VISIBLE height)
NECK_SPLIT_RATIO = 0.58
WHITE_THRESHOLD = 240


def remove_white_background(img: Image.Image) -> Image.Image:
    img = img.convert("RGBA")
    data = np.array(img, dtype=np.uint16)
    r, g, b, a = data[:, :, 0], data[:, :, 1], data[:, :, 2], data[:, :, 3]
    is_white = (r >= WHITE_THRESHOLD) & (g >= WHITE_THRESHOLD) & (b >= WHITE_THRESHOLD)
    data[:, :, 3] = np.where(is_white, 0, a).astype(np.uint8)
    return Image.fromarray(data.astype(np.uint8), "RGBA")


def find_content_bbox(img: Image.Image):
    data = np.array(img)
    alpha = data[:, :, 3]
    rows = np.any(alpha > 10, axis=1)
    cols = np.any(alpha > 10, axis=0)
    if not rows.any():
        return None
    top, bottom = int(np.where(rows)[0][0]), int(np.where(rows)[0][-1])
    left, right = int(np.where(cols)[0][0]), int(np.where(cols)[0][-1])
    return left, top, right, bottom


def main():
    ref_path = Path(sys.argv[1]) if len(sys.argv) >= 2 else Path("assets/characters/neighbor/reference.png")
    if not ref_path.exists():
        print(f"ERROR: {ref_path} not found.")
        sys.exit(1)

    out_dir = ref_path.parent
    print(f"Loading {ref_path} ...")
    raw = Image.open(ref_path).convert("RGBA")
    print(f"  Input size: {raw.size}")

    print("Removing white background ...")
    img = remove_white_background(raw)

    bbox = find_content_bbox(img)
    if bbox is None:
        print("ERROR: no character found.")
        sys.exit(1)
    left, top, right, bottom = bbox
    char_w = right - left
    char_h = bottom - top
    print(f"  Character bbox: {bbox}  ({char_w}x{char_h})")

    pad = 20
    visible_h = int(char_h * VISIBLE_FRACTION)
    crop_l = max(0, left - pad)
    crop_t = max(0, top - pad)
    crop_r = min(img.width, right + pad)
    crop_b = min(img.height, top + visible_h + pad)
    viewport = img.crop((crop_l, crop_t, crop_r, crop_b))
    vw, vh = viewport.size
    print(f"  Viewport (top {VISIBLE_FRACTION*100:.0f}% of char): {vw}x{vh}")

    # Scale viewport to fit exactly in canvas, anchored to top-left
    scale = min(CANVAS_W / vw, CANVAS_H / vh)
    scaled_w = int(vw * scale)
    scaled_h = int(vh * scale)
    scaled = viewport.resize((scaled_w, scaled_h), Image.LANCZOS)
    print(f"  Scaled to: {scaled_w}x{scaled_h} (scale={scale:.3f})")

    # Place scaled image flush to top-center of the canvas
    offset_x = (CANVAS_W - scaled_w) // 2
    offset_y = 0

    split_y_in_scaled = int(scaled_h * NECK_SPLIT_RATIO)
    split_y_in_canvas = offset_y + split_y_in_scaled
    print(f"  Neck split at scaled_y={split_y_in_scaled}, canvas_y={split_y_in_canvas}")

    # HEAD layer: top of scaled image to split, on canvas
    head_canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    head_crop = scaled.crop((0, 0, scaled_w, split_y_in_scaled))
    head_canvas.paste(head_crop, (offset_x, offset_y), head_crop)
    head_path = out_dir / "head_front.png"
    head_canvas.save(head_path)
    print(f"  Saved head: {head_path}")

    # BODY layer: split to bottom of scaled image, on canvas at same offset
    body_canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    body_crop = scaled.crop((0, split_y_in_scaled, scaled_w, scaled_h))
    body_canvas.paste(body_crop, (offset_x, split_y_in_canvas), body_crop)
    body_path = out_dir / "body_idle.png"
    body_canvas.save(body_path)
    print(f"  Saved body: {body_path}")

    print(f"\nDone.")
    print(f"Eye center will be approximately at canvas_y = {int(split_y_in_canvas * 0.40)}")
    print(f"Mouth center will be approximately at canvas_y = {int(split_y_in_canvas * 0.82)}")
    print(f"Use these values to calibrate eyes/brows/mouth layer positions.")


if __name__ == "__main__":
    main()
