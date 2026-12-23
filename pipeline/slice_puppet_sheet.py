#!/usr/bin/env python3
"""
Slices the labeled puppet design sheet using its grid divider lines.

Detects horizontal/vertical divider lines → defines sections → within each
section extracts individual figure blobs → saves as named PNGs.

Usage: python3 pipeline/slice_puppet_sheet.py <sheet.png> <out_dir>
"""

import sys, json
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage

WHITE = 215

def is_white(arr):
    rgb = arr[:,:,:3].astype(np.int32)
    return (rgb[:,:,0] > WHITE) & (rgb[:,:,1] > WHITE) & (rgb[:,:,2] > WHITE)

def get_ink(arr):
    return ~is_white(arr)

def find_dividers(ink, axis, min_length_frac=0.3, min_thickness=1, max_thickness=4):
    """Find thin near-solid lines spanning most of the given axis."""
    total = ink.shape[1 - axis]   # perpendicular span
    min_len = int(total * min_length_frac)
    dividers = []
    dim = ink.shape[axis]
    for i in range(dim):
        if axis == 0:
            row = ink[i, :]
        else:
            row = ink[:, i]
        count = row.sum()
        if count >= min_len:
            dividers.append(i)
    # Merge consecutive into bands
    bands = []
    if dividers:
        start = prev = dividers[0]
        for d in dividers[1:]:
            if d - prev <= 2:
                prev = d
            else:
                if prev - start <= max_thickness:
                    bands.append((start + prev) // 2)
                start = prev = d
        if prev - start <= max_thickness:
            bands.append((start + prev) // 2)
    return bands

def extract_figures_from_section(arr, y0, x0, y1, x1, min_px=300, pad=5):
    """Within a section, find individual figure blobs and return cropped images."""
    section = arr[y0:y1, x0:x1]
    ink = get_ink(section)

    # Label connected components
    labeled, n = ndimage.label(ink)

    figures = []
    for i in range(1, n + 1):
        mask = labeled == i
        px = mask.sum()
        if px < min_px: continue
        ys, xs = np.where(mask)
        sy0, sx0, sy1, sx1 = ys.min(), xs.min(), ys.max(), xs.max()
        # Skip thin lines (dividers)
        bh, bw = sy1 - sy0 + 1, sx1 - sx0 + 1
        if bh < 4 or bw < 4: continue
        if min(bh, bw) < 8 and max(bh, bw) / max(min(bh, bw), 1) > 20: continue

        # Crop with padding
        cy0 = max(0, sy0 - pad); cy1 = min(section.shape[0]-1, sy1 + pad)
        cx0 = max(0, sx0 - pad); cx1 = min(section.shape[1]-1, sx1 + pad)
        crop = section[cy0:cy1+1, cx0:cx1+1].copy()

        # Make background transparent
        crop_white = is_white(crop)
        if crop.shape[2] == 3:
            crop = np.dstack([crop, np.full(crop.shape[:2], 255, np.uint8)])
        crop[crop_white, 3] = 0

        # Center in canvas = absolute position + section offset
        abs_x = x0 + sx0; abs_y = y0 + sy0
        figures.append({
            "crop": crop,
            "x": abs_x, "y": abs_y,
            "w": int(bw), "h": int(bh),
            "px": int(px),
        })

    figures.sort(key=lambda f: (f["y"], f["x"]))
    return figures

def main():
    sheet_path = Path(sys.argv[1]) if len(sys.argv) > 1 else \
                 Path("assets/characters/fullbody_ref/sheet.png")
    out_dir    = Path(sys.argv[2]) if len(sys.argv) > 2 else \
                 Path("assets/characters/new_character/parts_raw")
    out_dir.mkdir(parents=True, exist_ok=True)

    img = Image.open(sheet_path).convert("RGBA")
    arr = np.array(img)
    H, W = arr.shape[:2]
    ink  = get_ink(arr)
    print(f"Sheet: {W}x{H}")

    # ── Detect grid dividers ───────────────────────────────────────────────
    h_divs = find_dividers(ink, axis=0, min_length_frac=0.30)
    v_divs = find_dividers(ink, axis=1, min_length_frac=0.25)
    print(f"Horizontal dividers: {h_divs}")
    print(f"Vertical dividers:   {v_divs}")

    # Build section grid from dividers
    h_splits = sorted(set([0] + h_divs + [H]))
    v_splits = sorted(set([0] + v_divs + [W]))

    print(f"\nSection grid: {len(h_splits)-1} rows x {len(v_splits)-1} cols")
    for ri in range(len(h_splits)-1):
        for ci in range(len(v_splits)-1):
            y0, y1 = h_splits[ri], h_splits[ri+1]
            x0, x1 = v_splits[ci], v_splits[ci+1]
            print(f"  [{ri},{ci}] y={y0}-{y1} x={x0}-{x1}  {x1-x0}x{y1-y0}")

    # ── Extract figures from each section ─────────────────────────────────
    all_figures = []
    for ri in range(len(h_splits)-1):
        for ci in range(len(v_splits)-1):
            y0, y1 = h_splits[ri], h_splits[ri+1]
            x0, x1 = v_splits[ci], v_splits[ci+1]
            if (y1-y0) < 20 or (x1-x0) < 20: continue
            figs = extract_figures_from_section(arr, y0, x0, y1, x1, min_px=200)
            for f in figs:
                f["row"] = ri; f["col"] = ci
                all_figures.append(f)

    # Sort all figures top→down, left→right
    all_figures.sort(key=lambda f: (f["y"], f["x"]))
    print(f"\nTotal figures: {len(all_figures)}")

    # ── Save ──────────────────────────────────────────────────────────────
    manifest = []
    saved_idx = 0
    for f in all_figures:
        # Skip very large blobs (full-body reference) — save separately
        area = f["w"] * f["h"]
        label = "fullbody" if area > W*H*0.05 else f"part_{saved_idx:03d}"
        if area <= W*H*0.05: saved_idx += 1

        fname = label + ".png"
        Image.fromarray(f["crop"], "RGBA").save(out_dir / fname)
        print(f"  {fname:30s} {f['w']:4d}x{f['h']:4d}  {f['px']:6d}px  "
              f"@ ({f['x']},{f['y']})  section[{f['row']},{f['col']}]")
        manifest.append({
            "file": fname, "rename_to": "",
            "x": int(f["x"]), "y": int(f["y"]),
            "w": int(f["w"]), "h": int(f["h"]),
            "section_row": int(f["row"]), "section_col": int(f["col"]),
        })

    with open(out_dir / "manifest.json", "w") as fp:
        json.dump(manifest, fp, indent=2)
    print(f"\nDone. {saved_idx} parts + full body in {out_dir}/")

if __name__ == "__main__":
    main()
