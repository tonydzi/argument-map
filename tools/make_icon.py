#!/usr/bin/env python3
"""Draw assets/icon.png (512x512 RGBA argument-map glyph) with the Python standard library only.

What it does: paints a dark rounded card with two columns of bars (green = arguments for, red = arguments
against) and a four-step tier meter with one highlighted step, then writes the pixel buffer as a PNG through
zlib (IHDR + IDAT + IEND chunks).
Why stdlib: the repo has no dependencies, and the icon must be reproducible by anyone with Python 3.9+.
Usage: python tools/make_icon.py [out.png]   (default: assets/icon.png next to this repo)
Does NOT: anti-alias, read fonts, or need Pillow.
"""
import os
import struct
import sys
import zlib

W = H = 512
BG = (0, 0, 0, 0)
CARD = (25, 28, 35, 255)
FOR = (26, 152, 80, 255)
AGAINST = (215, 48, 39, 255)
STEP = (58, 63, 75, 255)
MARK = (253, 174, 97, 255)

# Bar widths per row: the two columns are uneven on purpose, like a real map.
FOR_WIDTHS = (168, 120, 152)
AGAINST_WIDTHS = (136, 168, 96)


def inside_round_rect(x, y, x0, y0, x1, y1, r):
    """True if pixel (x, y) is inside the rectangle [x0, x1) x [y0, y1) with corner radius r."""
    if not (x0 <= x < x1 and y0 <= y < y1):
        return False
    cx = min(max(x, x0 + r), x1 - 1 - r)
    cy = min(max(y, y0 + r), y1 - 1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def pixel(x, y):
    """Colour of one pixel of the glyph (layers from top to bottom)."""
    if not inside_round_rect(x, y, 40, 40, 472, 472, 56):
        return BG
    for row in range(3):  # three argument bars per column
        y0 = 96 + row * 76
        if inside_round_rect(x, y, 76, y0, 76 + FOR_WIDTHS[row], y0 + 48, 14):
            return FOR
        if inside_round_rect(x, y, 268, y0, 268 + AGAINST_WIDTHS[row], y0 + 48, 14):
            return AGAINST
    for step in range(4):  # tier meter: four steps, the third one is lit
        x0 = 76 + step * 92
        if inside_round_rect(x, y, x0, 356, x0 + 80, 420, 14):
            return MARK if step == 2 else STEP
    return CARD


def png(width, height, rows):
    """Encode RGBA rows (lists of 4-tuples) as PNG bytes."""
    raw = b"".join(b"\x00" + bytes(c for px in r for c in px) for r in rows)  # filter type 0 per row

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def main():
    """Write the icon to the path given as the first argument, or to assets/icon.png, and print the path."""
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "assets", "icon.png")
    with open(out, "wb") as f:
        f.write(png(W, H, [[pixel(x, y) for x in range(W)] for y in range(H)]))
    print(out)


if __name__ == "__main__":
    main()
