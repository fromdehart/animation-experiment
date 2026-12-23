#!/usr/bin/env python3
"""
Repaint a Live2D texture atlas by replacing color regions using HSV targeting.
Usage: python3 pipeline/repaint_texture.py <input.png> <output.png>
"""

import sys
import numpy as np
from PIL import Image

def hsv_replace(rgba, h_range, s_range, v_range, target_rgb, blend=1.0):
    """Replace pixels matching HSV range with target color, preserving luminance variation."""
    import colorsys
    r = rgba[:,:,0].astype(float) / 255
    g = rgba[:,:,1].astype(float) / 255
    b = rgba[:,:,2].astype(float) / 255
    a = rgba[:,:,3]

    h = np.zeros_like(r)
    s = np.zeros_like(r)
    v = np.zeros_like(r)
    for y in range(rgba.shape[0]):
        for x in range(rgba.shape[1]):
            if a[y,x] > 10:
                h[y,x], s[y,x], v[y,x] = colorsys.rgb_to_hsv(r[y,x], g[y,x], b[y,x])

    h_deg = h * 360
    s_pct = s * 100
    v_pct = v * 100

    mask = (
        (h_deg >= h_range[0]) & (h_deg <= h_range[1]) &
        (s_pct >= s_range[0]) & (s_pct <= s_range[1]) &
        (v_pct >= v_range[0]) & (v_pct <= v_range[1]) &
        (a > 10)
    )

    out = rgba.copy()
    tr, tg, tb = [c/255.0 for c in target_rgb]
    th, ts, tv = colorsys.rgb_to_hsv(tr, tg, tb)

    ys, xs = np.where(mask)
    for y, x in zip(ys, xs):
        # Preserve value (brightness) variation from original
        orig_v = v[y, x]
        target_v = tv
        # Scale brightness relative to target
        scale = orig_v / (tv + 0.001)
        new_r, new_g, new_b = colorsys.hsv_to_rgb(th, ts, min(1.0, target_v * scale))
        out[y, x, 0] = int(new_r * 255 * blend + rgba[y,x,0] * (1-blend))
        out[y, x, 1] = int(new_g * 255 * blend + rgba[y,x,1] * (1-blend))
        out[y, x, 2] = int(new_b * 255 * blend + rgba[y,x,2] * (1-blend))

    return out, mask.sum()


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else "models/mark_free_en/runtime/mark_free_t04.2048/texture_00.png"
    dst = sys.argv[2] if len(sys.argv) > 2 else "models/neighbor_adult/runtime/mark_free_t04.2048/texture_00.png"

    img = Image.open(src).convert("RGBA")
    rgba = np.array(img, dtype=np.uint8)
    print(f"Loaded: {src} ({img.size})")

    # --- Hair: warm brown → dark grey/salt-and-pepper ---
    rgba, n = hsv_replace(rgba,
        h_range=(15, 35), s_range=(25, 75), v_range=(25, 65),
        target_rgb=(55, 50, 52))   # dark charcoal-brown
    print(f"  Hair recolored: {n} pixels")

    # --- Shirt: red/pink → light blue polo ---
    rgba, n = hsv_replace(rgba,
        h_range=(340, 360), s_range=(30, 100), v_range=(50, 100),
        target_rgb=(110, 160, 210))  # light blue
    print(f"  Shirt (red→blue) recolored: {n} pixels")

    rgba, n = hsv_replace(rgba,
        h_range=(0, 20), s_range=(30, 100), v_range=(50, 100),
        target_rgb=(110, 160, 210))
    print(f"  Shirt (orange-red→blue) recolored: {n} pixels")

    # --- Pants: blue jeans → khaki ---
    rgba, n = hsv_replace(rgba,
        h_range=(195, 240), s_range=(40, 100), v_range=(20, 70),
        target_rgb=(180, 165, 120))  # khaki tan
    print(f"  Pants (blue→khaki) recolored: {n} pixels")

    # --- Yellow/green shoe accent → neutral ---
    rgba, n = hsv_replace(rgba,
        h_range=(55, 90), s_range=(50, 100), v_range=(60, 100),
        target_rgb=(200, 195, 185))  # off-white
    print(f"  Shoe accent recolored: {n} pixels")

    Image.fromarray(rgba, "RGBA").save(dst)
    print(f"Saved: {dst}")


if __name__ == "__main__":
    main()
