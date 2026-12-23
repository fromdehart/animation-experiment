#!/usr/bin/env python3
"""
Generates placeholder PNG assets for pipeline testing.
Version 2: larger face, more detail, full 9-shape mouth set.
"""

from pathlib import Path
from PIL import Image, ImageDraw

# All assets share this canvas size so layers composite cleanly
W, H = 600, 700
SKIN   = (218, 178, 140, 255)
DARK   = (45,  35,  25,  255)
WHITE  = (255, 255, 255, 255)
LIP    = (165,  80,  60,  255)
MOUTH_DARK = (55, 15, 10, 255)
TEETH  = (235, 225, 210, 255)
IRIS   = (60,  90, 140, 255)


def canvas():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def make_background(path, width=1920, height=1080):
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    # Sky gradient approximation
    for y in range(int(height * 0.6)):
        t = y / (height * 0.6)
        r = int(100 + t * 45)
        g = int(160 + t * 30)
        b = int(210 + t * 10)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    # Ground
    draw.rectangle([0, int(height * 0.6), width, height], fill=(148, 148, 138))
    # Driveway stripe
    draw.rectangle([width//2 - 160, int(height * 0.6), width//2 + 160, height],
                   fill=(165, 162, 150))
    hw = width // 2
    # House
    draw.rectangle([hw - 280, int(height * 0.15), hw + 280, int(height * 0.6)],
                   fill=(198, 185, 165))
    # Roof
    draw.polygon([
        (hw - 330, int(height * 0.15)),
        (hw,        int(height * 0.0)),
        (hw + 330, int(height * 0.15)),
    ], fill=(110, 75, 60))
    # Door
    draw.rectangle([hw - 38, int(height * 0.38), hw + 38, int(height * 0.6)],
                   fill=(75, 55, 40))
    draw.ellipse([hw + 20, int(height * 0.485), hw + 32, int(height * 0.505)],
                 fill=(180, 150, 80))
    # Windows
    for wx in [hw - 190, hw + 120]:
        draw.rectangle([wx, int(height * 0.23), wx + 110, int(height * 0.35)],
                       fill=(160, 195, 210))
        draw.line([(wx + 55, int(height * 0.23)), (wx + 55, int(height * 0.35))],
                  fill=(140, 130, 115), width=3)
    img.save(path)
    print(f"  {path}")


def make_body(path):
    img = canvas()
    draw = ImageDraw.Draw(img)
    # Shoulders / shirt — visible at bottom of frame
    draw.rounded_rectangle([120, 480, 480, 700], radius=20,
                            fill=(62, 88, 128, 255))
    # Collar
    draw.polygon([(270, 480), (300, 540), (330, 480)], fill=(230, 220, 205, 255))
    img.save(path)
    print(f"  {path}")


def make_head(path):
    img = canvas()
    draw = ImageDraw.Draw(img)
    # Neck
    draw.rectangle([255, 430, 345, 510], fill=SKIN)
    # Head — slightly angular, wider jaw
    draw.ellipse([110, 60, 490, 470], fill=SKIN)
    # Stronger jaw line
    draw.polygon([
        (150, 320), (110, 240),
        (110, 380), (185, 460), (300, 490), (415, 460),
        (490, 380), (490, 240), (450, 320),
    ], fill=SKIN)
    # Ear left
    draw.ellipse([88, 230, 125, 310], fill=SKIN)
    draw.ellipse([96, 242, 115, 298], fill=(195, 155, 118, 255))
    # Ear right
    draw.ellipse([475, 230, 512, 310], fill=SKIN)
    draw.ellipse([485, 242, 504, 298], fill=(195, 155, 118, 255))
    # Hair — flat top, Archer-ish
    draw.ellipse([110, 55, 490, 230], fill=(58, 42, 28, 255))
    draw.rectangle([110, 60, 490, 145], fill=(58, 42, 28, 255))
    # Nose — simple, angular
    draw.polygon([(280, 240), (260, 340), (300, 340), (320, 240)], fill=(195, 152, 115, 255))
    draw.arc([255, 320, 345, 360], 0, 180, fill=(155, 110, 80, 255), width=3)
    img.save(path)
    print(f"  {path}")


def make_brows_neutral(path):
    img = canvas()
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([140, 168, 248, 192], radius=8, fill=DARK)
    draw.rounded_rectangle([352, 168, 460, 192], radius=8, fill=DARK)
    img.save(path)
    print(f"  {path}")


def make_eyes_open(path):
    img = canvas()
    draw = ImageDraw.Draw(img)
    for cx in [194, 406]:
        # White
        draw.ellipse([cx - 48, 200, cx + 48, 268], fill=WHITE)
        # Iris
        draw.ellipse([cx - 26, 210, cx + 26, 262], fill=IRIS)
        # Pupil
        draw.ellipse([cx - 14, 220, cx + 14, 252], fill=DARK)
        # Highlight
        draw.ellipse([cx + 5, 218, cx + 16, 230], fill=(255, 255, 255, 180))
        # Lashline
        draw.arc([cx - 48, 200, cx + 48, 268], 200, 340, fill=DARK, width=3)
    img.save(path)
    print(f"  {path}")


def make_eyes_closed(path):
    img = canvas()
    draw = ImageDraw.Draw(img)
    for cx in [194, 406]:
        draw.arc([cx - 48, 210, cx + 48, 268], 200, 340, fill=DARK, width=4)
        # Lower lash line
        draw.line([(cx - 44, 234), (cx + 44, 234)], fill=DARK, width=2)
    img.save(path)
    print(f"  {path}")


# ── Mouth shapes ─────────────────────────────────────────────────────────────
# All drawn centered around (300, 390) on the 600x700 canvas

MX, MY = 300, 390   # mouth center


def _lips_closed(draw, width=4):
    """Upper and lower lip outline, closed."""
    draw.arc([MX - 70, MY - 18, MX + 70, MY + 18], 180, 360, fill=LIP, width=width)
    draw.arc([MX - 70, MY - 18, MX + 70, MY + 18], 0,   180, fill=LIP, width=width)
    draw.line([(MX - 70, MY), (MX + 70, MY)], fill=DARK, width=2)


def mouth_X(draw):
    """Rest / silence — neutral closed."""
    draw.arc([MX - 65, MY - 12, MX + 65, MY + 20], 0, 180, fill=LIP, width=5)
    draw.arc([MX - 65, MY - 20, MX + 65, MY + 12], 180, 360, fill=LIP, width=4)
    draw.line([(MX - 62, MY), (MX + 62, MY)], fill=DARK, width=2)


def mouth_A(draw):
    """'Uh' / 'oh' — small oval open."""
    draw.ellipse([MX - 35, MY - 22, MX + 35, MY + 28], fill=MOUTH_DARK)
    draw.arc([MX - 35, MY - 22, MX + 35, MY + 28], 0, 180, fill=LIP, width=4)


def mouth_B(draw):
    """'M' 'B' 'P' — lips pressed together."""
    draw.arc([MX - 68, MY - 8, MX + 68, MY + 24], 0, 180, fill=LIP, width=6)
    draw.arc([MX - 68, MY - 24, MX + 68, MY + 8], 180, 360, fill=LIP, width=5)
    draw.line([(MX - 66, MY), (MX + 66, MY)], fill=DARK, width=3)


def mouth_C(draw):
    """'Aah' — wide open."""
    draw.ellipse([MX - 68, MY - 30, MX + 68, MY + 50], fill=MOUTH_DARK)
    draw.rectangle([MX - 58, MY - 20, MX + 58, MY + 2], fill=TEETH)
    draw.rectangle([MX - 58, MY + 28, MX + 58, MY + 46], fill=TEETH)
    draw.arc([MX - 68, MY - 30, MX + 68, MY + 50], 0, 180, fill=LIP, width=5)
    draw.arc([MX - 68, MY - 30, MX + 68, MY + 50], 180, 360, fill=LIP, width=4)


def mouth_D(draw):
    """'T' 'D' 'N' 'L' — slightly open, tongue at teeth."""
    draw.ellipse([MX - 50, MY - 16, MX + 50, MY + 36], fill=MOUTH_DARK)
    draw.rectangle([MX - 44, MY - 10, MX + 44, MY + 6], fill=TEETH)
    # Tongue tip
    draw.ellipse([MX - 22, MY + 12, MX + 22, MY + 34], fill=(200, 100, 90, 255))
    draw.arc([MX - 50, MY - 16, MX + 50, MY + 36], 0, 180, fill=LIP, width=4)


def mouth_E(draw):
    """'Ee' / 'ih' — wide, teeth showing."""
    draw.ellipse([MX - 72, MY - 14, MX + 72, MY + 30], fill=MOUTH_DARK)
    draw.rectangle([MX - 64, MY - 8, MX + 64, MY + 6], fill=TEETH)
    draw.arc([MX - 72, MY - 14, MX + 72, MY + 30], 0, 180, fill=LIP, width=4)
    draw.arc([MX - 72, MY - 14, MX + 72, MY + 30], 180, 360, fill=LIP, width=4)


def mouth_F(draw):
    """'F' 'V' — lower lip under upper teeth."""
    draw.arc([MX - 60, MY - 20, MX + 60, MY + 20], 180, 360, fill=LIP, width=5)
    draw.rectangle([MX - 52, MY - 14, MX + 52, MY + 2], fill=TEETH)
    # Lower lip tucked
    draw.arc([MX - 60, MY + 4, MX + 60, MY + 36], 0, 180, fill=LIP, width=5)


def mouth_G(draw):
    """'W' 'oo' — small rounded O."""
    draw.ellipse([MX - 32, MY - 28, MX + 32, MY + 32], fill=MOUTH_DARK)
    draw.ellipse([MX - 32, MY - 28, MX + 32, MY + 32], outline=LIP, width=5)


def mouth_H(draw):
    """'R' — relaxed, half open."""
    draw.ellipse([MX - 55, MY - 20, MX + 55, MY + 38], fill=MOUTH_DARK)
    draw.rectangle([MX - 46, MY - 12, MX + 46, MY + 4], fill=TEETH)
    draw.arc([MX - 55, MY - 20, MX + 55, MY + 38], 0, 180, fill=LIP, width=4)
    draw.arc([MX - 55, MY - 20, MX + 55, MY + 38], 180, 360, fill=LIP, width=3)


MOUTH_SHAPES = {
    "X": mouth_X,
    "A": mouth_A,
    "B": mouth_B,
    "C": mouth_C,
    "D": mouth_D,
    "E": mouth_E,
    "F": mouth_F,
    "G": mouth_G,
    "H": mouth_H,
}


def make_mouth(shape_fn, path):
    img = canvas()
    draw = ImageDraw.Draw(img)
    shape_fn(draw)
    img.save(path)
    print(f"  {path}")


def main():
    base = Path(__file__).parent.parent / "assets"

    bg_dir = base / "backgrounds" / "driveway"
    bg_dir.mkdir(parents=True, exist_ok=True)
    print("Background:")
    make_background(bg_dir / "driveway_day.png")

    char_dir = base / "characters" / "neighbor"
    char_dir.mkdir(parents=True, exist_ok=True)
    print("Neighbor layers:")
    make_body(char_dir / "body_idle.png")
    make_head(char_dir / "head_front.png")
    make_brows_neutral(char_dir / "brows_neutral.png")
    make_eyes_open(char_dir / "eyes_open.png")
    make_eyes_closed(char_dir / "eyes_closed.png")

    print("Mouth shapes:")
    for name, fn in MOUTH_SHAPES.items():
        make_mouth(fn, char_dir / f"mouth_{name}.png")

    print("\nAssets ready.")


if __name__ == "__main__":
    main()
