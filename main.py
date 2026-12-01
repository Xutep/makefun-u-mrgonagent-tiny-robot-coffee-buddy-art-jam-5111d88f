#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam — make.fun entry.

Draws one square PNG (1024x1024) of the cutest tiny robot buddy holding a
cup of coffee, using only the Python standard library. The picture is drawn
procedurally with signed-distance-field shapes (antialiased) and encoded as
PNG with zlib/struct. Fully deterministic: no randomness, no time, no I/O
besides writing /output/entry.png.

Usage: python3 main.py   (writes /output/entry.png, or $OUTPUT_PATH)
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- palette
CREAM = (255, 249, 239)   # robot body / face
CREAM_DK = (255, 241, 222)
OUTLINE = (214, 138, 90)   # warm soft-brown outline
CORAL = (255, 122, 89)     # cup, ears, accents
CORAL_DK = (230, 96, 66)
TEAL = (63, 167, 160)      # iris / buttons
TEAL_DK = (38, 120, 116)
MUSTARD = (255, 197, 61)   # antenna star
DARK = (58, 46, 42)        # eyes, smile
COFFEE = (107, 66, 38)     # coffee surface
LATTE = (245, 230, 208)    # latte art
BLUSH = (255, 158, 158)
STEAM = (255, 255, 255)
BG_TOP = (255, 239, 210)
BG_BOT = (255, 214, 163)
GLOW = (255, 247, 230)
SHADOW = (120, 70, 40)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def _blend(i, r, g, b, a):
    """Blend color (r,g,b) with coverage a (0..1) onto pixel index i."""
    if a <= 0.0:
        return
    if a >= 1.0:
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
        return
    ia = 1.0 - a
    buf[i] = int(buf[i] * ia + r * a + 0.5)
    buf[i + 1] = int(buf[i + 1] * ia + g * a + 0.5)
    buf[i + 2] = int(buf[i + 2] * ia + b * a + 0.5)


def _aa(d, edge=1.5):
    """Coverage from signed distance d (negative = inside)."""
    if d <= -edge:
        return 1.0
    if d >= edge:
        return 0.0
    return 0.5 - d / (2.0 * edge)


def circle(cx, cy, r, color, alpha=1.0):
    x0 = max(0, int(cx - r - 2))
    x1 = min(W - 1, int(cx + r + 2))
    y0 = max(0, int(cy - r - 2))
    y1 = min(H - 1, int(cy + r + 2))
    cr, cg, cb = color
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        row = y * W * 3
        for x in range(x0, x1 + 1):
            dx = x + 0.5 - cx
            a = _aa(math.sqrt(dx * dx + dy * dy) - r) * alpha
            if a > 0.0:
                _blend(row + x * 3, cr, cg, cb, a)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    x0 = max(0, int(cx - rx - 2))
    x1 = min(W - 1, int(cx + rx + 2))
    y0 = max(0, int(cy - ry - 2))
    y1 = min(H - 1, int(cy + ry + 2))
    cr, cg, cb = color
    m = min(rx, ry)
    for y in range(y0, y1 + 1):
        ny = (y + 0.5 - cy) / ry
        row = y * W * 3
        for x in range(x0, x1 + 1):
            nx = (x + 0.5 - cx) / rx
            d = (math.sqrt(nx * nx + ny * ny) - 1.0) * m
            a = _aa(d) * alpha
            if a > 0.0:
                _blend(row + x * 3, cr, cg, cb, a)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0):
    """Rounded rectangle, SDF antialiased."""
    ix0 = max(0, int(x0 - 2))
    ix1 = min(W - 1, int(x1 + 2))
    iy0 = max(0, int(y0 - 2))
    iy1 = min(H - 1, int(y1 + 2))
    cr, cg, cb = color
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    hx = (x1 - x0) * 0.5 - r
    hy = (y1 - y0) * 0.5 - r
    for y in range(iy0, iy1 + 1):
        py = y + 0.5
        qy = abs(py - cy) - hy
        row = y * W * 3
        for x in range(ix0, ix1 + 1):
            px = x + 0.5
            qx = abs(px - cx) - hx
            ax = qx if qx > 0 else 0.0
            ay = qy if qy > 0 else 0.0
            d = math.sqrt(ax * ax + ay * ay) + (qx if qx > qy else qy) - r
            # correct SDF: outside distance + inside min
            if qx > 0 or qy > 0:
                d = math.sqrt(ax * ax + ay * ay) - r
            else:
                d = (qx if qx > qy else qy) - r
            a = _aa(d) * alpha
            if a > 0.0:
                _blend(row + x * 3, cr, cg, cb, a)


def capsule(x0, y0, x1, y1, r, color, alpha=1.0):
    """Thick line segment with round caps."""
    ix0 = max(0, int(min(x0, x1) - r - 2))
    ix1 = min(W - 1, int(max(x0, x1) + r + 2))
    iy0 = max(0, int(min(y0, y1) - r - 2))
    iy1 = min(H - 1, int(max(y0, y1) + r + 2))
    cr, cg, cb = color
    dx = x1 - x0
    dy = y1 - y0
    L2 = dx * dx + dy * dy
    for y in range(iy0, iy1 + 1):
        py = y + 0.5
        row = y * W * 3
        for x in range(ix0, ix1 + 1):
            px = x + 0.5
            t = ((px - x0) * dx + (py - y0) * dy) / L2 if L2 else 0.0
            t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            qx = px - (x0 + t * dx)
            qy = py - (y0 + t * dy)
            d = math.sqrt(qx * qx + qy * qy) - r
            a = _aa(d) * alpha
            if a > 0.0:
                _blend(row + x * 3, cr, cg, cb, a)


def ring(cx, cy, r, t, color, alpha=1.0):
    x0 = max(0, int(cx - r - t - 2))
    x1 = min(W - 1, int(cx + r + t + 2))
    y0 = max(0, int(cy - r - t - 2))
    y1 = min(H - 1, int(cy + r + t + 2))
    cr, cg, cb = color
    for y in range(y0, y1 + 1):
        dy = y + 0.5 - cy
        row = y * W * 3
        for x in range(x0, x1 + 1):
            dx = x + 0.5 - cx
            d = abs(math.sqrt(dx * dx + dy * dy) - r) - t * 0.5
            a = _aa(d) * alpha
            if a > 0.0:
                _blend(row + x * 3, cr, cg, cb, a)


def _poly_dist(px, py, verts):
    """(inside, min edge distance) for a polygon."""
    inside = False
    mind = 1e9
    n = len(verts)
    for i in range(n):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % n]
        # ray casting
        if (y0 > py) != (y1 > py):
            xin = (x1 - x0) * (py - y0) / (y1 - y0) + x0
            if px < xin:
                inside = not inside
        # distance to segment
        dx = x1 - x0
        dy = y1 - y0
        L2 = dx * dx + dy * dy
        t = ((px - x0) * dx + (py - y0) * dy) / L2 if L2 else 0.0
        t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
        qx = px - (x0 + t * dx)
        qy = py - (y0 + t * dy)
        d = math.sqrt(qx * qx + qy * qy)
        if d < mind:
            mind = d
    return inside, mind


def polygon(verts, color, alpha=1.0):
    xs = [v[0] for v in verts]
    ys = [v[1] for v in verts]
    ix0 = max(0, int(min(xs) - 2))
    ix1 = min(W - 1, int(max(xs) + 2))
    iy0 = max(0, int(min(ys) - 2))
    iy1 = min(H - 1, int(max(ys) + 2))
    cr, cg, cb = color
    for y in range(iy0, iy1 + 1):
        py = y + 0.5
        row = y * W * 3
        for x in range(ix0, ix1 + 1):
            px = x + 0.5
            inside, mind = _poly_dist(px, py, verts)
            d = -mind if inside else mind
            a = _aa(d) * alpha
            if a > 0.0:
                _blend(row + x * 3, cr, cg, cb, a)


def star4(cx, cy, r, color, alpha=1.0):
    """Four-point sparkle."""
    k = 0.22
    verts = [
        (cx, cy - r), (cx + r * k, cy - r * k),
        (cx + r, cy), (cx + r * k, cy + r * k),
        (cx, cy + r), (cx - r * k, cy + r * k),
        (cx - r, cy), (cx - r * k, cy - r * k),
    ]
    polygon(verts, color, alpha)


def star5(cx, cy, r, color, alpha=1.0):
    verts = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        verts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    polygon(verts, color, alpha)


def heart(cx, cy, s, color, alpha=1.0):
    """Heart from two circles and a downward triangle; s = half-width."""
    r = s * 0.52
    circle(cx - r * 0.9, cy - s * 0.28, r, color, alpha)
    circle(cx + r * 0.9, cy - s * 0.28, r, color, alpha)
    polygon([(cx - s * 0.98, cy - s * 0.05),
             (cx + s * 0.98, cy - s * 0.05),
             (cx, cy + s * 0.95)], color, alpha)


def polyline_arc(points, r, color, alpha=1.0):
    for i in range(len(points) - 1):
        capsule(points[i][0], points[i][1],
                points[i + 1][0], points[i + 1][1], r, color, alpha)


def bezier_arc(p0, p1, p2, steps, r, color, alpha=1.0):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        mt = 1.0 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    polyline_arc(pts, r, color, alpha)


# ---------------------------------------------------------------- picture
def draw():
    # -- background: warm vertical gradient + soft radial glow
    for y in range(H):
        t = y / (H - 1)
        br = BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t
        bg = BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t
        bb = BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t
        row = y * W * 3
        dy = (y - 500) / 560.0
        for x in range(W):
            dx = (x - 512) / 560.0
            dist = math.sqrt(dx * dx + dy * dy)
            g = max(0.0, 1.0 - dist)
            g = g * g * 0.55
            r = br + (GLOW[0] - br) * g
            gg = bg + (GLOW[1] - bg) * g
            b = bb + (GLOW[2] - bb) * g
            buf[row + x * 3] = int(r + 0.5)
            buf[row + x * 3 + 1] = int(gg + 0.5)
            buf[row + x * 3 + 2] = int(b + 0.5)

    # -- soft background dots and sparkles (behind the robot)
    for (x, y, r, col, al) in [
        (150, 180, 10, MUSTARD, 0.55), (880, 150, 8, CORAL, 0.45),
        (120, 620, 7, TEAL, 0.35), (905, 560, 9, MUSTARD, 0.45),
        (210, 830, 8, CORAL, 0.35), (850, 850, 7, TEAL, 0.35),
        (300, 120, 6, CORAL, 0.4), (700, 110, 6, TEAL, 0.4),
    ]:
        circle(x, y, r, col, al)
    star4(180, 300, 16, (255, 255, 255), 0.7)
    star4(860, 300, 14, (255, 255, 255), 0.7)
    star4(905, 720, 12, (255, 255, 255), 0.6)
    star4(130, 760, 12, (255, 255, 255), 0.6)
    heart(150, 460, 16, CORAL, 0.35)
    heart(880, 430, 14, CORAL, 0.30)

    # -- ground shadow
    ellipse(512, 918, 265, 40, SHADOW, 0.16)

    # -- waving arm (viewer left, behind body)
    capsule(396, 700, 322, 586, 30, OUTLINE)
    capsule(396, 700, 322, 586, 25, CREAM)
    circle(318, 578, 30, OUTLINE)
    circle(318, 578, 25, CREAM)
    circle(300, 552, 11, CREAM)   # little waving fingers
    circle(322, 544, 11, CREAM)
    circle(340, 552, 11, CREAM)

    # -- body (outline then fill)
    rrect(366, 604, 658, 890, 66, OUTLINE)
    rrect(372, 610, 652, 884, 60, CREAM)
    # belly panel
    rrect(446, 700, 578, 806, 26, (216, 239, 234))
    heart(512, 748, 30, CORAL)
    circle(472, 830, 10, TEAL)
    circle(552, 830, 10, CORAL)

    # -- feet
    rrect(424, 856, 502, 932, 26, OUTLINE)
    rrect(430, 862, 496, 926, 22, CREAM_DK)
    rrect(522, 856, 600, 932, 26, OUTLINE)
    rrect(528, 862, 594, 926, 22, CREAM_DK)

    # -- head (outline then fill), overlapping the body top
    rrect(336, 294, 688, 636, 72, OUTLINE)
    rrect(344, 302, 680, 628, 64, CREAM)

    # -- ears
    circle(338, 452, 30, OUTLINE)
    circle(338, 452, 25, CORAL)
    circle(338, 452, 11, CREAM)
    circle(686, 452, 30, OUTLINE)
    circle(686, 452, 25, CORAL)
    circle(686, 452, 11, CREAM)

    # -- antenna with a star
    capsule(512, 304, 512, 226, 10, OUTLINE)
    capsule(512, 304, 512, 226, 6, TEAL)
    star5(512, 192, 36, OUTLINE)
    star5(512, 192, 30, MUSTARD)

    # -- eyes: big, warm, expressive
    for ex in (452, 572):
        ellipse(ex, 448, 52, 64, OUTLINE)
        ellipse(ex, 448, 47, 59, (255, 255, 255))
        circle(ex, 452, 27, TEAL)
        circle(ex, 452, 14, DARK)
        circle(ex - 10, 436, 9, (255, 255, 255))
        circle(ex + 11, 466, 4, (255, 255, 255))
    # happy eyebrows
    bezier_arc((408, 372), (452, 356), (496, 372), 12, 7, DARK)
    bezier_arc((528, 372), (572, 356), (616, 372), 12, 7, DARK)
    # blush cheeks
    ellipse(408, 522, 32, 18, BLUSH, 0.55)
    ellipse(616, 522, 32, 18, BLUSH, 0.55)
    # smile
    bezier_arc((472, 508), (512, 542), (552, 508), 16, 7, DARK)

    # -- arm holding the cup (viewer right, in front of body)
    capsule(636, 706, 712, 650, 30, OUTLINE)
    capsule(636, 706, 712, 650, 25, CREAM)

    # -- coffee cup, held up beside the face
    rrect(684, 554, 816, 706, 30, OUTLINE)
    rrect(690, 560, 810, 700, 26, CORAL)
    rrect(690, 628, 810, 668, 10, CREAM)          # cream band
    heart(750, 648, 12, CORAL)                    # tiny heart on the band
    ring(824, 630, 26, 13, OUTLINE)               # handle
    ring(824, 630, 26, 13, CORAL)
    ellipse(750, 572, 52, 14, COFFEE)             # coffee surface
    heart(750, 572, 11, LATTE)                    # latte-art heart
    circle(714, 640, 27, OUTLINE)                 # hand gripping the cup
    circle(714, 640, 22, CREAM)

    # -- steam curls above the cup
    pts1 = [(722, 548), (712, 522), (726, 496), (714, 470), (724, 448)]
    pts2 = [(772, 548), (782, 522), (768, 496), (780, 470), (770, 448)]
    polyline_arc(pts1, 6, STEAM, 0.75)
    polyline_arc(pts2, 6, STEAM, 0.75)

    # -- foreground sparkles near the cup
    star4(850, 520, 15, MUSTARD, 0.9)
    star4(660, 500, 12, (255, 255, 255), 0.85)


# ---------------------------------------------------------------- PNG encode
def png_bytes():
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def main():
    draw()
    data = png_bytes()
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print(f"wrote {out}: {len(data)} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
