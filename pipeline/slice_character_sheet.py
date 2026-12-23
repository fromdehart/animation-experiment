#!/usr/bin/env python3
"""
Step 1: Extract the front-view character and face expressions from a design sheet.
Usage: python3 pipeline/slice_character_sheet.py <sheet.png> <output_dir>
"""

import sys
import numpy as np
from pathlib import Path
from PIL import Image
from scipy import ndimage

WHITE = 230

def remove_white(arr):
    rgb = arr[:,:,:3].astype(np.int32)
    is_white = (rgb[:,:,0] > WHITE) & (rgb[:,:,1] > WHITE) & (rgb[:,:,2] > WHITE)
    out = arr.copy()
    out[:,:,3] = np.where(is_white, 0, 255)
    return out

def find_figures(band_arr, min_pixels=3000, gap=30):
    """Find left/right bounds of each distinct figure in a horizontal band."""
    rgb = band_arr[:,:,:3].astype(np.int32)
    ink_cols = np.any(
        ~((rgb[:,:,0] > WHITE) & (rgb[:,:,1] > WHITE) & (rgb[:,:,2] > WHITE)),
        axis=0
    )
    figures = []
    in_fig = False
    start = 0
    for x, has_ink in enumerate(ink_cols):
        if has_ink and not in_fig:
            in_fig = True; start = x
        elif not has_ink and in_fig:
            # Small gap — keep going
            ahead = ink_cols[x:x+gap]
            if ahead.any():
                continue
            in_fig = False
            # Check pixel count
            region = band_arr[:, start:x]
            rgb2 = region[:,:,:3].astype(np.int32)
            n = (~((rgb2[:,:,0]>WHITE)&(rgb2[:,:,1]>WHITE)&(rgb2[:,:,2]>WHITE))).sum()
            if n > min_pixels:
                figures.append((start, x))
            start = x
    if in_fig:
        figures.append((start, len(ink_cols)))
    return figures

def find_row_split(arr):
    """Find the horizontal gap between body rows and face rows."""
    rgb = arr[:,:,:3].astype(np.int32)
    ink_rows = np.any(
        ~((rgb[:,:,0]>WHITE)&(rgb[:,:,1]>WHITE)&(rgb[:,:,2]>WHITE)),
        axis=1
    )
    h = arr.shape[0]
    # Look for a gap (empty rows) in the middle third of the image
    mid_start = h // 3
    mid_end   = 2 * h // 3
    gap_start = None
    for y in range(mid_start, mid_end):
        if not ink_rows[y] and gap_start is None:
            gap_start = y
        if ink_rows[y] and gap_start is not None:
            return (gap_start + y) // 2
    return h // 2

def crop_tight(img_arr, pad=15):
    rgb = img_arr[:,:,:3].astype(np.int32)
    ink = ~((rgb[:,:,0]>WHITE)&(rgb[:,:,1]>WHITE)&(rgb[:,:,2]>WHITE))
    rows = np.any(ink, axis=1)
    cols = np.any(ink, axis=0)
    if not rows.any():
        return img_arr
    y0, y1 = np.where(rows)[0][[0,-1]]
    x0, x1 = np.where(cols)[0][[0,-1]]
    h, w = img_arr.shape[:2]
    return img_arr[max(0,y0-pad):min(h,y1+pad), max(0,x0-pad):min(w,x1+pad)]

def main():
    sheet_path = Path(sys.argv[1]) if len(sys.argv) > 1 else \
                 Path("assets/characters/fullbody_ref/sheet.png")
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else \
              Path("assets/characters/neighbor_adult")
    out_dir.mkdir(parents=True, exist_ok=True)

    img = Image.open(sheet_path).convert("RGBA")
    arr = np.array(img)
    h, w = arr.shape[:2]
    print(f"Sheet: {w}x{h}")

    split_y = find_row_split(arr)
    print(f"Row split at y={split_y}")

    body_band = arr[:split_y, :, :]
    face_band = arr[split_y:, :, :]

    body_figs = find_figures(body_band)
    face_figs = find_figures(face_band)
    print(f"Body figures: {len(body_figs)}, Face figures: {len(face_figs)}")

    pad = 15

    # Save body views
    for i, (x0, x1) in enumerate(body_figs):
        crop = arr[:split_y, max(0,x0-pad):min(w,x1+pad), :]
        crop = crop_tight(crop, pad=pad)
        crop = remove_white(crop)
        out = out_dir / f"view_{i:02d}.png"
        Image.fromarray(crop, "RGBA").save(out)
        print(f"  view_{i:02d}.png  {crop.shape[1]}x{crop.shape[0]}")

    # Save face expressions
    for i, (x0, x1) in enumerate(face_figs):
        crop = arr[split_y:, max(0,x0-pad):min(w,x1+pad), :]
        crop = crop_tight(crop, pad=pad)
        crop = remove_white(crop)
        out = out_dir / f"face_{i:02d}.png"
        Image.fromarray(crop, "RGBA").save(out)
        print(f"  face_{i:02d}.png  {crop.shape[1]}x{crop.shape[0]}")

    # Front view = first body figure
    if body_figs:
        out = out_dir / "reference_front.png"
        front = Image.open(out_dir / "view_00.png")
        print(f"\nFront view: {front.size}")
        print("Next: run slice_character_parts.py on reference_front.png")
    else:
        print("WARNING: no body figures found — check the sheet layout")

if __name__ == "__main__":
    main()
