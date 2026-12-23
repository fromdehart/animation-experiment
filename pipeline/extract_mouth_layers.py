#!/usr/bin/env python3
"""
Crop 9 mouth shapes from a 3x3 reference grid sheet and save as
pipeline-ready 600x700 RGBA layers, each with the mouth centered at (300, 390).

Grid layout (matches Rhubarb phoneme labels on the sheet):
  Row 0: X  A  B
  Row 1: C  D  E
  Row 2: F  G  H

Usage: python3 pipeline/extract_mouth_layers.py [mouth_sheet.png]
"""

import sys
from pathlib import Path
from PIL import Image
import numpy as np

CANVAS_W, CANVAS_H = 600, 700
MOUTH_CENTER = (297, 209)   # calibrated
WHITE_THRESHOLD = 230
# Target width for each mouth shape on the canvas (pixels).
TARGET_MOUTH_W = 60

GRID = [
    ["X", "A", "B"],
    ["C", "D", "E"],
    ["F", "G", "H"],
]

# Skip this fraction of each cell edge for border/label/margin.
BORDER_SKIP = 0.03
# Use nearly the full cell — isolated lips fill the whole cell now.
MOUTH_ROW_START = 0.34
MOUTH_ROW_END   = 0.98

# HSV ranges for the character's skin tone — pixels in this range are made
# transparent so only lips/teeth/outline remain.
# Hue 0–40°, Saturation 15–60%, Value 50–90% covers the warm skin tones.
SKIN_H_MIN, SKIN_H_MAX = 0,  40
SKIN_S_MIN, SKIN_S_MAX = 15, 60
SKIN_V_MIN, SKIN_V_MAX = 50, 90


def remove_white(img: Image.Image) -> Image.Image:
    img = img.convert("RGBA")
    data = np.array(img, dtype=np.uint16)
    r, g, b = data[:, :, 0], data[:, :, 1], data[:, :, 2]
    mask = (r >= WHITE_THRESHOLD) & (g >= WHITE_THRESHOLD) & (b >= WHITE_THRESHOLD)
    data[:, :, 3] = np.where(mask, 0, data[:, :, 3]).astype(np.uint8)
    return Image.fromarray(data.astype(np.uint8), "RGBA")


def floodfill_transparency(img: Image.Image, tolerance: int = 35) -> Image.Image:
    """
    Remove background by flood-filling from all four corners.
    Stops at dark outlines (lips border), leaving mouth features intact.
    """
    rgba = np.array(img.convert("RGBA"), dtype=np.uint8)
    rgb = rgba[:, :, :3].astype(np.int32)
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), dtype=bool)

    def fill(start_y, start_x):
        seed_color = rgb[start_y, start_x]
        stack = [(start_y, start_x)]
        while stack:
            y, x = stack.pop()
            if y < 0 or y >= h or x < 0 or x >= w:
                continue
            if mask[y, x]:
                continue
            diff = np.abs(rgb[y, x] - seed_color).max()
            if diff > tolerance:
                continue
            mask[y, x] = True
            stack.extend([(y+1, x), (y-1, x), (y, x+1), (y, x-1)])

    for sy, sx in [(0, 0), (0, w-1), (h-1, 0), (h-1, w-1)]:
        fill(sy, sx)

    rgba[mask, 3] = 0
    return Image.fromarray(rgba, "RGBA")


def content_bbox(img: Image.Image):
    data = np.array(img)
    alpha = data[:, :, 3]
    rows = np.any(alpha > 20, axis=1)
    cols = np.any(alpha > 20, axis=0)
    if not rows.any():
        return None
    top, bottom = np.where(rows)[0][[0, -1]]
    left, right = np.where(cols)[0][[0, -1]]
    return int(left), int(top), int(right), int(bottom)


def place_on_canvas(mouth_crop: Image.Image) -> Image.Image:
    """Scale mouth to TARGET_MOUTH_W wide and center it at MOUTH_CENTER."""
    scale = TARGET_MOUTH_W / mouth_crop.width
    new_w = TARGET_MOUTH_W
    new_h = max(1, int(mouth_crop.height * scale))
    mouth_scaled = mouth_crop.resize((new_w, new_h), Image.LANCZOS)

    canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
    mx, my = MOUTH_CENTER
    paste_x = mx - new_w // 2
    paste_y = my - new_h // 2
    canvas.paste(mouth_scaled, (paste_x, paste_y), mouth_scaled)
    return canvas


def main():
    if len(sys.argv) >= 2:
        sheet_path = Path(sys.argv[1])
    else:
        sheet_path = Path("assets/characters/neighbor/mouth_sheet.png")

    if not sheet_path.exists():
        print(f"ERROR: {sheet_path} not found.")
        sys.exit(1)

    out_dir = sheet_path.parent
    sheet = Image.open(sheet_path).convert("RGBA")
    sw, sh = sheet.size
    print(f"Sheet size: {sw}x{sh}")

    cell_w = sw // 3
    cell_h = sh // 3
    skip_x = int(cell_w * BORDER_SKIP)
    skip_y = int(cell_h * BORDER_SKIP)
    print(f"Cell size: {cell_w}x{cell_h}, border skip: {skip_x}px/{skip_y}px")

    for row_i, row in enumerate(GRID):
        for col_i, shape in enumerate(row):
            x0 = col_i * cell_w + skip_x
            y0 = row_i * cell_h + skip_y
            x1 = x0 + cell_w - skip_x * 2
            y1 = y0 + cell_h - skip_y * 2

            # Narrow vertical band to just the mouth region within the cell
            cell_h_inner = y1 - y0
            mouth_y0 = y0 + int(cell_h_inner * MOUTH_ROW_START)
            mouth_y1 = y0 + int(cell_h_inner * MOUTH_ROW_END)
            cell = sheet.crop((x0, mouth_y0, x1, mouth_y1))

            # X = silence; let head_front's baked mouth show through
            if shape == "X":
                canvas = Image.new("RGBA", (CANVAS_W, CANVAS_H), (0, 0, 0, 0))
                out_path = out_dir / "mouth_X.png"
                canvas.save(out_path)
                print(f"  mouth_X.png  transparent (silence shape)")
                continue

            # Isolated lips on white background — white removal is sufficient
            clean = remove_white(cell)

            bbox = content_bbox(clean)
            if bbox is None:
                print(f"  {shape}: no content found after skin removal, skipping")
                continue

            left, top, right, bottom = bbox
            pad = 6
            left = max(0, left - pad)
            top = max(0, top - pad)
            right = min(clean.width, right + pad)
            bottom = min(clean.height, bottom + pad)
            mouth_crop = clean.crop((left, top, right, bottom))

            canvas = place_on_canvas(mouth_crop)
            out_path = out_dir / f"mouth_{shape}.png"
            canvas.save(out_path)
            print(f"  mouth_{shape}.png  crop={mouth_crop.size} -> canvas={canvas.size}")

    print("\nDone. Run render_shot.py to test with real mouth shapes.")


if __name__ == "__main__":
    main()
