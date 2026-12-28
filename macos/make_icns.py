#!/usr/bin/env python3
"""Generate ClipVault.iconset PNGs for macOS iconutil using Pillow."""

from pathlib import Path
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).resolve().parent / "ClipVault.iconset"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def draw_icon(size: int) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = max(2, int(s * 0.0625))
    rad = max(3, int(s * 0.22))
    bw = max(1, int(s * 0.04))

    d.rounded_rectangle([pad, pad, s - pad, s - pad], radius=rad, fill=(16, 24, 40, 255), outline=(0, 212, 255, 255), width=bw)
    d.rounded_rectangle([int(s * 0.34), int(s * 0.15), int(s * 0.66), int(s * 0.28)], radius=max(2, int(s * 0.06)), fill=(0, 212, 255, 255))
    d.rounded_rectangle([int(s * 0.23), int(s * 0.23), int(s * 0.77), int(s * 0.84)], radius=max(2, int(s * 0.09)), outline=(159, 179, 214, 255), width=max(1, int(s * 0.035)))
    lh = max(2, int(s * 0.05))
    lr = max(1, lh // 2)
    d.rounded_rectangle([int(s * 0.34), int(s * 0.40), int(s * 0.66), int(s * 0.40) + lh], radius=lr, fill=(0, 212, 255, 255))
    d.rounded_rectangle([int(s * 0.34), int(s * 0.52), int(s * 0.60), int(s * 0.52) + lh], radius=lr, fill=(34, 227, 161, 255))
    d.rounded_rectangle([int(s * 0.34), int(s * 0.64), int(s * 0.52), int(s * 0.64) + lh], radius=lr, fill=(159, 179, 214, 255))
    return img


SIZES = [
    ("icon_16x16.png", 16),
    ("icon_16x16@2x.png", 32),
    ("icon_32x32.png", 32),
    ("icon_32x32@2x.png", 64),
    ("icon_128x128.png", 128),
    ("icon_128x128@2x.png", 256),
    ("icon_256x256.png", 256),
    ("icon_256x256@2x.png", 512),
    ("icon_512x512.png", 512),
    ("icon_512x512@2x.png", 1024),
]

for filename, px in SIZES:
    draw_icon(px).save(OUT_DIR / filename)

print(f"Generated {len(SIZES)} icons in {OUT_DIR}")
