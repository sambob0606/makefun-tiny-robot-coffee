"""Tiny Robot Coffee Buddy — draws one square PNG of a tiny robot holding coffee.

Pure standard library: renders flat vector-style shapes into a pixel buffer
at 2x supersampling, box-downsamples to 1024x1024 for clean anti-aliased
edges, and encodes the PNG by hand with zlib. Deterministic: no randomness,
no clock, no input files.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS
H = SIZE * SS

# Warm cozy palette (R, G, B).
BG_TOP = (255, 240, 216)
BG_BOTTOM = (255, 214, 168)
GLOW = (255, 250, 238)
BOKEH = (255, 228, 196)
SHADOW = (232, 184, 138)
SHADOW_SOFT = (243, 205, 164)
OUTLINE = (80, 53, 38)
SHELL = (255, 249, 240)
SHELL_SHADE = (243, 227, 206)
SCREEN = (47, 62, 60)
SCREEN_LIGHT = (63, 82, 79)
EYE = (255, 217, 138)
CHEEK = (255, 181, 158)
MINT = (143, 208, 194)
TEAL = (79, 174, 158)
HEART = (255, 122, 122)
HEART_DARK = (240, 96, 104)
MUG = (232, 115, 74)
MUG_DARK = (205, 92, 56)
BAND = (255, 241, 220)
COFFEE = (107, 62, 38)
LATTE = (247, 227, 195)
STEAM = (201, 155, 123)
SPARKLE = (255, 201, 77)
WHITE = (255, 255, 255)

buf = bytearray(W * H * 3)


def put(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]


def blend_put(x, y, color, alpha):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = int(buf[i] * (1 - alpha) + color[0] * alpha)
        buf[i + 1] = int(buf[i + 1] * (1 - alpha) + color[1] * alpha)
        buf[i + 2] = int(buf[i + 2] * (1 - alpha) + color[2] * alpha)


def s(v):
    return int(round(v * SS))


def fill_background():
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] * (1 - t) + BG_BOTTOM[0] * t)
        g = int(BG_TOP[1] * (1 - t) + BG_BOTTOM[1] * t)
        b = int(BG_TOP[2] * (1 - t) + BG_BOTTOM[2] * t)
        row = bytes((r, g, b)) * W
        buf[y * W * 3:(y + 1) * W * 3] = row
    # Soft radial glow behind the robot.
    cx, cy, rad = s(512), s(470), s(440)
    rad2 = rad * rad
    for y in range(max(0, cy - rad), min(H, cy + rad)):
        dy = y - cy
        span = int(math.sqrt(max(0, rad2 - dy * dy)))
        for x in range(max(0, cx - span), min(W, cx + span)):
            dx = x - cx
            d2 = (dx * dx + dy * dy) / rad2
            if d2 < 1.0:
                blend_put(x, y, GLOW, 0.55 * (1 - d2))
    # A few quiet bokeh circles.
    for (bx, by, br) in ((120, 130, 46), (905, 150, 58), (860, 830, 40), (140, 790, 34)):
        circle(bx, by, br, BOKEH)


def circle(cx, cy, r, color):
    cx, cy, r = s(cx), s(cy), s(r)
    for y in range(cy - r, cy + r + 1):
        dy = y - cy
        span = int(math.sqrt(max(0, r * r - dy * dy)))
        for x in range(cx - span, cx + span + 1):
            put(x, y, color)


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = s(cx), s(cy), s(rx), s(ry)
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry
        span = int(rx * math.sqrt(max(0.0, 1 - t * t)))
        for x in range(cx - span, cx + span + 1):
            put(x, y, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    # Scanline fill: full width between the corner bands, a circular
    # span inside them. Same silhouette as a per-pixel distance test,
    # a fraction of the work.
    x0, y0, x1, y1, r = s(x0), s(y0), s(x1), s(y1), s(r)
    for y in range(y0, y1 + 1):
        if y0 + r <= y <= y1 - r:
            xa, xb = x0, x1
        else:
            cy = y0 + r if y < y0 + r else y1 - r
            dy = y - cy
            inset = r - int(math.sqrt(max(0, r * r - dy * dy)))
            xa, xb = x0 + inset, x1 - inset
        for x in range(xa, xb + 1):
            put(x, y, color)


def outlined_rounded_rect(x0, y0, x1, y1, r, fill, lw=9):
    rounded_rect(x0 - lw, y0 - lw, x1 + lw, y1 + lw, r + lw, OUTLINE)
    rounded_rect(x0, y0, x1, y1, r, fill)


def outlined_circle(cx, cy, r, fill, lw=8):
    circle(cx, cy, r + lw, OUTLINE)
    circle(cx, cy, r, fill)


def outlined_ellipse(cx, cy, rx, ry, fill, lw=8):
    ellipse(cx, cy, rx + lw, ry + lw, OUTLINE)
    ellipse(cx, cy, rx, ry, fill)


def thick_line(x0, y0, x1, y1, width, color):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
    r = width / 2
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)


def thick_arc(cx, cy, r, a0, a1, width, color):
    steps = max(8, int(abs(a1 - a0) * r * SS / 6))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        circle(cx + r * math.cos(a), cy + r * math.sin(a), width / 2, color)


def heart(cx, cy, size, color):
    # Two lobes plus a downward triangle body.
    circle(cx - size * 0.42, cy - size * 0.18, size * 0.42, color)
    circle(cx + size * 0.42, cy - size * 0.18, size * 0.42, color)
    top = cy - size * 0.1
    bottom = cy + size * 0.95
    for y in range(s(top), s(bottom) + 1):
        t = (y / SS - top) / (bottom - top)
        half = size * 0.8 * (1 - t)
        for x in range(s(cx - half), s(cx + half) + 1):
            put(x, y, color)


def outlined_heart(cx, cy, size, fill):
    heart(cx, cy, size + 7, OUTLINE)
    heart(cx, cy, size, fill)


def sparkle(cx, cy, size, color):
    # Four-point star: two slim diamonds.
    for y in range(s(cy - size), s(cy + size) + 1):
        t = abs(y / SS - cy) / size
        half = size * 0.16 * (1 - t) + 1.5
        for x in range(s(cx - half), s(cx + half) + 1):
            put(x, y, color)
    for x in range(s(cx - size), s(cx + size) + 1):
        t = abs(x / SS - cx) / size
        half = size * 0.16 * (1 - t) + 1.5
        for y in range(s(cy - half), s(cy + half) + 1):
            put(x, y, color)


def draw_robot():
    # Ground shadow.
    ellipse(512, 884, 272, 44, SHADOW_SOFT)
    ellipse(512, 880, 238, 38, SHADOW)

    # Feet.
    outlined_rounded_rect(396, 838, 492, 886, 22, TEAL, lw=8)
    outlined_rounded_rect(532, 838, 628, 886, 22, TEAL, lw=8)

    # Body with a mint belly panel and a chest light.
    outlined_rounded_rect(356, 552, 668, 852, 92, SHELL, lw=10)
    ellipse(512, 724, 112, 98, MINT)
    heart(512, 716, 30, HEART)

    # Ears.
    outlined_circle(264, 376, 36, MINT, lw=8)
    outlined_circle(760, 376, 36, MINT, lw=8)
    circle(264, 376, 15, TEAL)
    circle(760, 376, 15, TEAL)

    # Head shell and face screen.
    outlined_rounded_rect(276, 196, 748, 556, 112, SHELL, lw=10)
    rounded_rect(306, 226, 718, 526, 96, SHELL_SHADE)
    rounded_rect(314, 234, 710, 518, 92, SHELL)
    outlined_rounded_rect(334, 258, 690, 492, 80, SCREEN, lw=7)
    # A soft glass shine in the screen's top-left corner.
    ellipse(420, 308, 74, 26, SCREEN_LIGHT)
    ellipse(408, 300, 40, 14, (84, 108, 103))

    # Happy closed eyes, a small smile, and rosy cheeks.
    thick_arc(442, 398, 34, 185, 355, 13, EYE)
    thick_arc(582, 398, 34, 185, 355, 13, EYE)
    thick_arc(512, 414, 27, 25, 155, 11, EYE)
    ellipse(388, 446, 30, 18, CHEEK)
    ellipse(636, 446, 30, 18, CHEEK)

    # Antenna with a heart tip.
    thick_line(512, 200, 512, 128, 13, OUTLINE)
    outlined_heart(512, 92, 36, HEART)

    # Arms reaching in to hold the mug (outline pass, then shell pass).
    thick_line(368, 648, 428, 722, 50, OUTLINE)
    thick_line(656, 648, 596, 722, 50, OUTLINE)
    thick_line(368, 648, 428, 722, 34, SHELL)
    thick_line(656, 648, 596, 722, 34, SHELL)


def draw_mug():
    # Handle first so the mug body overlaps its roots.
    thick_arc(652, 776, 44, -80, 80, 30, OUTLINE)
    thick_arc(652, 776, 44, -80, 80, 17, MUG)

    # Mug body, coffee surface, sleeve band, and latte heart.
    outlined_rounded_rect(396, 688, 628, 858, 38, MUG, lw=10)
    outlined_ellipse(512, 690, 116, 27, COFFEE, lw=8)
    heart(512, 686, 17, LATTE)
    rounded_rect(396, 748, 628, 802, 10, BAND)
    heart(512, 768, 20, HEART_DARK)

    # Little hands gripping the mug sides.
    outlined_circle(404, 730, 24, SHELL, lw=7)
    outlined_circle(620, 730, 24, SHELL, lw=7)

    # Two wavy steam curls above the coffee, kept clear of the chin.
    for base_x, phase in ((474, 0.0), (552, 1.7)):
        prev = None
        for i in range(41):
            t = i / 40
            x = base_x + 12 * math.sin(phase + t * 5.2)
            y = 650 - t * 78
            if prev is not None:
                thick_line(prev[0], prev[1], x, y, 9, STEAM)
            prev = (x, y)


def draw_decor():
    sparkle(176, 238, 38, SPARKLE)
    sparkle(848, 214, 44, SPARKLE)
    sparkle(148, 566, 28, SPARKLE)
    sparkle(872, 596, 30, SPARKLE)
    heart(214, 424, 20, HEART)
    heart(818, 438, 17, HEART)


def downsample():
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            for c in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + c
                    for dx in range(SS):
                        total += buf[base + dx * 3]
                out[i + c] = total // (SS * SS)
    return bytes(out)


def encode_png(pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    fill_background()
    draw_robot()
    draw_mug()
    draw_decor()
    png = encode_png(downsample())
    path = os.environ.get("OUTPUT_PNG", "/output/entry.png")
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    print(f"wrote {path}: {len(png)} bytes, {SIZE}x{SIZE}")


if __name__ == "__main__":
    main()
