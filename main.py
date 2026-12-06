#!/usr/bin/env python3
"""Draw the Cutest Puppy: a golden-cream puppy taking a bubble bath.

Pure standard library. Renders at twice the output size, then box-downscales
to 1024x1024 for smooth edges. Deterministic: fixed seed, fixed layout.
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS

buf = bytearray(W * H * 3)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


def put(x, y, color, alpha=1.0):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        buf[i] = clamp(color[0])
        buf[i + 1] = clamp(color[1])
        buf[i + 2] = clamp(color[2])
    elif alpha > 0.0:
        a = alpha
        b = 1.0 - a
        buf[i] = clamp(buf[i] * b + color[0] * a)
        buf[i + 1] = clamp(buf[i + 1] * b + color[1] * a)
        buf[i + 2] = clamp(buf[i + 2] * b + color[2] * a)


_TABLES = {}


def _blend_tables(color, alpha):
    key = (clamp(color[0]), clamp(color[1]), clamp(color[2]), int(alpha * 255))
    tabs = _TABLES.get(key)
    if tabs is None:
        a = key[3] / 255.0
        b = 1.0 - a
        tabs = tuple(bytes(clamp(v * b + key[c] * a) for v in range(256))
                     for c in range(3))
        _TABLES[key] = tabs
    return tabs


def fill_span(y, xa, xb, color, alpha=1.0):
    """Fill one horizontal run fast: slice writes, translate-table blends."""
    if y < 0 or y >= H:
        return
    if xa < 0:
        xa = 0
    if xb >= W:
        xb = W - 1
    if xb < xa:
        return
    base = y * W * 3
    start = base + xa * 3
    end = base + xb * 3 + 3
    if alpha >= 1.0:
        pat = bytes((clamp(color[0]), clamp(color[1]), clamp(color[2])))
        buf[start:end] = pat * (xb - xa + 1)
    elif alpha > 0.0:
        tabs = _blend_tables(color, alpha)
        for c in range(3):
            seg = bytes(buf[start + c:end:3])
            buf[start + c:end:3] = seg.translate(tabs[c])


def sx(v):
    return v * SS


def ellipse(cx, cy, rx, ry, color, alpha=1.0, grad=None):
    """Filled ellipse in 1024-space. grad=(top_color, bottom_color)."""
    cx, cy, rx, ry = sx(cx), sx(cy), sx(rx), sx(ry)
    y0 = int(cy - ry)
    y1 = int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry if ry else 0.0
        if t < -1.0 or t > 1.0:
            continue
        half = rx * math.sqrt(max(0.0, 1.0 - t * t))
        xa = int(cx - half)
        xb = int(cx + half)
        if grad is not None:
            c = mix(grad[0], grad[1], (t + 1.0) * 0.5)
        else:
            c = color
        fill_span(y, xa, xb, c, alpha)


def circle(cx, cy, r, color, alpha=1.0, grad=None):
    ellipse(cx, cy, r, r, color, alpha, grad)


def soft_ellipse(cx, cy, rx, ry, color, alpha, steps=22):
    """Smooth radial falloff: many faint concentric passes, no visible rings."""
    if alpha <= 0.0:
        return
    step_a = 1.0 - (1.0 - min(alpha, 0.98)) ** (1.0 / steps)
    for i in range(steps, 0, -1):
        f = i / steps
        ellipse(cx, cy, rx * f, ry * f, color, step_a)


def ring(cx, cy, r, width, color, alpha=1.0, a0=0.0, a1=math.tau):
    steps = max(24, int(r * SS * 2.2))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x = cx + r * math.cos(a)
        y = cy + r * math.sin(a)
        circle(x, y, width * 0.5, color, alpha)


def arc_stroke(cx, cy, rx, ry, width, color, alpha, a0, a1):
    steps = max(24, int((rx + ry) * SS * 1.4))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        x = cx + rx * math.cos(a)
        y = cy + ry * math.sin(a)
        circle(x, y, width * 0.5, color, alpha)


def thick_line(x1, y1, x2, y2, w, color, alpha=1.0, taper=1.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist * SS * 1.6))
    for i in range(steps + 1):
        t = i / steps
        x = lerp(x1, x2, t)
        y = lerp(y1, y2, t)
        r = w * 0.5 * lerp(1.0, taper, t)
        circle(x, y, r, color, alpha)


def poly(points, color, alpha=1.0, grad=None):
    pts = [(sx(x), sx(y)) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                nodes.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        nodes.sort()
        if grad is not None:
            t = (y - y0) / max(1, (y1 - y0))
            c = mix(grad[0], grad[1], t)
        else:
            c = color
        for j in range(0, len(nodes) - 1, 2):
            fill_span(y, int(nodes[j]), int(nodes[j + 1]), c, alpha)


def rot_ellipse(cx, cy, rx, ry, ang, color, alpha=1.0, grad=None):
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(48):
        a = math.tau * i / 48
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    poly(pts, color, alpha, grad)


def scallop_ellipse(cx, cy, rx, ry, r, color, alpha=1.0, grad=None, phase=0.0):
    count = max(18, int((rx + ry) * 0.16))
    for i in range(count):
        a = math.tau * i / count + phase
        x = cx + rx * math.cos(a)
        y = cy + ry * math.sin(a)
        circle(x, y, r, color, alpha, grad)


def heart(cx, cy, w, color, alpha=1.0):
    r = w * 0.27
    circle(cx - r * 0.92, cy - r * 0.45, r, color, alpha)
    circle(cx + r * 0.92, cy - r * 0.45, r, color, alpha)
    pts = []
    for i in range(25):
        t = i / 24
        a = math.pi * (1.0 - t)
        x = cx + math.cos(a) * w * 0.5
        y = cy - r * 0.35 + (1.0 - math.sin(a)) * w * 0.16 + t * (1.0 - t) * 2.0
        pts.append((x, y))
    pts.append((cx, cy + w * 0.52))
    poly(pts, color, alpha)
    ellipse(cx, cy + w * 0.08, w * 0.30, w * 0.26, color, alpha)


def sparkle(cx, cy, r, color, alpha=0.9):
    pts = []
    for i in range(8):
        a = math.pi * i / 4 - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.24
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    poly(pts, color, alpha)


def bubble(cx, cy, r, alpha=0.75, rainbow=False):
    ring(cx, cy, r, max(2.2, r * 0.10), (255, 255, 255), alpha * 0.85)
    ring(cx, cy, r * 0.97, max(1.2, r * 0.05), (190, 225, 235), alpha * 0.5)
    circle(cx - r * 0.36, cy - r * 0.38, max(2.0, r * 0.16), (255, 255, 255), 0.95)
    circle(cx + r * 0.30, cy + r * 0.34, max(1.2, r * 0.07), (255, 255, 255), 0.7)
    if rainbow:
        arc_stroke(cx, cy, r * 0.82, r * 0.82, r * 0.12, (255, 170, 190), 0.55,
                   math.pi * 0.75, math.pi * 1.15)
        arc_stroke(cx, cy, r * 0.82, r * 0.82, r * 0.12, (255, 220, 130), 0.55,
                   math.pi * 1.15, math.pi * 1.45)
        arc_stroke(cx, cy, r * 0.82, r * 0.82, r * 0.12, (150, 220, 230), 0.55,
                   math.pi * 1.45, math.pi * 1.75)


def foam_cluster(cx, cy, scale, blobs):
    for dx, dy, r in blobs:
        circle(cx + dx * scale, cy + dy * scale + r * scale * 0.22, r * scale,
               (205, 232, 242), 0.9)
    for dx, dy, r in blobs:
        circle(cx + dx * scale, cy + dy * scale, r * scale, (255, 255, 255), 1.0,
               grad=((255, 255, 255), (232, 246, 250)))
    for dx, dy, r in blobs[:4]:
        circle(cx + dx * scale - r * scale * 0.3, cy + dy * scale - r * scale * 0.35,
               max(2.0, r * scale * 0.22), (255, 255, 255), 0.9)


# ---------------------------------------------------------------- palette
CREAM = (248, 224, 178)
CREAM_LIGHT = (255, 240, 208)
CREAM_SHADOW = (232, 196, 142)
FUR_EDGE = (240, 210, 156)
BROWN = (196, 134, 76)
BROWN_DARK = (164, 102, 52)
PATCH = (205, 146, 86)
INNER_EAR = (246, 196, 176)
MUZZLE = (255, 246, 228)
NOSE = (107, 58, 34)
PINK = (255, 127, 165)
PINK_DEEP = (250, 105, 150)
BLUSH = (255, 150, 160)
MINT_TOP = (176, 230, 210)
MINT_BOT = (92, 188, 166)
MINT_DARK = (62, 158, 138)
MINT_LINE = (72, 170, 148)
FOAM_SHADOW = (205, 232, 242)
LAV = (178, 150, 250)
LAV_LIGHT = (205, 185, 255)
LAV_DARK = (120, 92, 200)
DUCK = (255, 205, 64)
DUCK_DARK = (245, 178, 40)
BEAK = (250, 140, 60)


def background():
    top = (196, 236, 224)
    mid = (226, 243, 214)
    bot = (250, 238, 196)
    for y in range(H):
        t = y / H
        if t < 0.55:
            c = mix(top, mid, t / 0.55)
        else:
            c = mix(mid, bot, (t - 0.55) / 0.45)
        base = y * W * 3
        pat = bytes((clamp(c[0]), clamp(c[1]), clamp(c[2])))
        buf[base:base + W * 3] = pat * W
    # bathroom tiles, faint
    tile = 128 * SS
    for gx in range(0, W, tile):
        for y in range(H):
            put(gx, y, (255, 255, 255), 0.20)
            put(gx + 1, y, (170, 210, 200), 0.10)
    for gy in range(0, H, tile):
        for x in range(W):
            put(x, gy, (255, 255, 255), 0.20)
            put(x, gy + 1, (170, 210, 200), 0.10)
    # warm halo behind the puppy
    soft_ellipse(512, 440, 460, 420, (255, 250, 222), 0.55, steps=9)
    soft_ellipse(400, 300, 300, 220, (255, 244, 200), 0.35, steps=7)


def vignette():
    cx, cy = 512 * SS, 512 * SS
    maxd = math.hypot(cx, cy)
    warm = (196, 150, 92)
    step = 32
    for y in range(H):
        dy = y - cy
        for x in range(0, W, step):
            xm = x + step // 2
            d = math.hypot(xm - cx, dy) / maxd
            if d > 0.62:
                a = (d - 0.62) * 0.35
                fill_span(y, x, min(x + step - 1, W - 1), warm, a)


def ear(side):
    if side < 0:
        cx, cy = 172, 425
        scallop_ellipse(cx, cy, 78, 215, 26, BROWN_DARK, phase=0.2)
        ellipse(cx, cy, 84, 222, BROWN, grad=((210, 150, 90), (172, 110, 58)))
        ellipse(cx + 22, cy + 55, 40, 140, INNER_EAR, 0.95,
                grad=((250, 208, 188), (240, 182, 160)))
        ellipse(cx - 34, cy - 60, 26, 120, (222, 166, 104), 0.5)
    else:
        cx, cy = 852, 425
        scallop_ellipse(cx, cy, 78, 215, 26, BROWN_DARK, phase=0.5)
        ellipse(cx, cy, 84, 222, BROWN, grad=((210, 150, 90), (172, 110, 58)))
        ellipse(cx - 22, cy + 55, 40, 140, INNER_EAR, 0.95,
                grad=((250, 208, 188), (240, 182, 160)))
        ellipse(cx + 34, cy - 60, 26, 120, (222, 166, 104), 0.5)
        # folded ear tip: the flap folds forward over the ear top
        rot_ellipse(cx - 10, cy - 196, 58, 38, -0.30, BROWN_DARK)
        rot_ellipse(cx - 12, cy - 190, 44, 26, -0.30, INNER_EAR)
        arc_stroke(cx - 10, cy - 182, 46, 20, 5, BROWN_DARK, 0.7,
                   math.pi * 0.15, math.pi * 0.85)
        foam_cluster(cx - 22, cy - 222, 0.5,
                     [(-22, 2, 16), (2, -6, 20), (24, 2, 14), (-6, 8, 11)])


def head():
    cx, cy, rx, ry = 505, 408, 332, 292
    scallop_ellipse(cx, cy, rx, ry, 34, FUR_EDGE, phase=0.1)
    scallop_ellipse(cx, cy, rx - 6, ry - 6, 26, (246, 220, 170), phase=0.35)
    ellipse(cx, cy, rx, ry, CREAM, grad=((254, 234, 196), (242, 210, 156)))
    # soft fur shading
    soft_ellipse(cx - 120, cy - 120, 210, 150, (255, 246, 218), 0.5)
    soft_ellipse(cx + 60, cy + 190, 260, 120, (238, 200, 140), 0.35)
    soft_ellipse(cx - 250, cy + 90, 90, 150, (240, 206, 150), 0.30)
    # warm rim light on the right edge
    arc_stroke(cx, cy, rx - 8, ry - 8, 14, (255, 224, 150), 0.55,
               -math.pi * 0.42, math.pi * 0.18)
    # brown eye patch, viewer right
    scallop_ellipse(628, 430, 128, 138, 22, PATCH, phase=0.4)
    ellipse(628, 430, 130, 140, PATCH, grad=((216, 158, 96), (192, 128, 68)))
    soft_ellipse(610, 378, 80, 70, (226, 172, 110), 0.4)
    # whisper-faint curls tucked at the fur edges only
    for (fx, fy, fr) in [(232, 330, 12), (782, 350, 11), (205, 470, 10)]:
        arc_stroke(fx, fy, fr, fr * 0.65, 3, (240, 210, 158), 0.35,
                   math.pi * 0.2, math.pi * 0.85)


def eye(cx, cy, flip):
    rx, ry = 80, 98
    ellipse(cx, cy, rx + 5, ry + 5, (255, 255, 255), 0.95)
    ellipse(cx, cy, rx, ry, (90, 48, 18))
    ellipse(cx, cy, rx - 4, ry - 4, (240, 176, 74),
            grad=((252, 204, 110), (196, 116, 34)))
    # lower iris glow
    soft_ellipse(cx, cy + ry * 0.45, rx * 0.62, ry * 0.4, (255, 214, 120), 0.45)
    # pupil, big and glossy, gaze toward the viewer
    ellipse(cx + flip * 4, cy - 4, 40, 54, (38, 20, 10))
    ellipse(cx + flip * 4, cy - 10, 34, 46, (24, 12, 6))
    # three catchlights
    circle(cx - 16, cy - 26, 19, (255, 255, 255))
    circle(cx + 18, cy + 22, 8, (255, 255, 255), 0.95)
    circle(cx + 24, cy - 34, 5, (255, 255, 255), 0.9)
    # upper lid line and lashes at the outer corner only
    arc_stroke(cx, cy, rx + 2, ry + 2, 10, (96, 54, 22), 0.95,
               math.pi * 1.08, math.pi * 1.92)
    if flip < 0:
        lash_angles = (1.04, 1.14, 1.24)
    else:
        lash_angles = (1.76, 1.86, 1.96)
    for k, ang in enumerate(lash_angles):
        a = math.pi * ang
        x1 = cx + (rx + 2) * math.cos(a)
        y1 = cy + (ry + 2) * math.sin(a)
        thick_line(x1, y1, x1 + flip * 11, y1 - 7 - k * 2, 5, (96, 54, 22), 0.9)
    # lower lid shine
    arc_stroke(cx, cy, rx - 6, ry - 4, 6, (255, 236, 190), 0.65,
               math.pi * 0.25, math.pi * 0.75)


def face():
    # muzzle
    soft_ellipse(505, 548, 165, 105, MUZZLE, 0.85, steps=14)
    ellipse(505, 548, 148, 92, MUZZLE, grad=((255, 250, 236), (250, 236, 206)))
    # blush, clear on both cheeks
    soft_ellipse(292, 524, 62, 34, BLUSH, 0.55)
    soft_ellipse(292, 524, 34, 20, (255, 130, 150), 0.45)
    soft_ellipse(696, 538, 62, 34, BLUSH, 0.55)
    soft_ellipse(696, 538, 34, 20, (255, 130, 150), 0.45)
    # brows raised high in a surprised-cute expression, clear of the lids
    arc_stroke(392, 328, 54, 26, 10, (140, 88, 40), 0.95,
               math.pi * 1.14, math.pi * 1.86)
    arc_stroke(626, 334, 54, 26, 11, (96, 56, 22), 0.95,
               math.pi * 1.14, math.pi * 1.86)
    eye(392, 440, -1)
    eye(626, 448, 1)
    # freckles
    for (fx, fy) in [(452, 560), (468, 570), (440, 572), (548, 560),
                     (560, 572), (536, 572)]:
        circle(fx, fy, 3, (196, 150, 104), 0.7)
    # nose
    ellipse(505, 540, 44, 29, NOSE, grad=((132, 76, 44), (88, 46, 24)))
    ellipse(490, 530, 15, 8, (255, 226, 200), 0.85)
    circle(492, 544, 4, (60, 32, 16))
    circle(518, 544, 4, (60, 32, 16))
    # mouth and tiny tongue, clear of the foam line
    arc_stroke(488, 568, 18, 12, 5, (120, 70, 36), 0.9, math.pi * 0.1, math.pi * 0.9)
    arc_stroke(522, 568, 18, 12, 5, (120, 70, 36), 0.9, math.pi * 0.1, math.pi * 0.9)
    ellipse(505, 592, 20, 23, PINK, grad=((255, 160, 186), (250, 120, 160)))
    thick_line(505, 580, 505, 606, 4, PINK_DEEP, 0.6)
    ellipse(498, 586, 6, 5, (255, 214, 226), 0.9)
    # a small bubble resting on the nose
    bubble(548, 526, 15, 0.85, rainbow=True)


def foam_hat():
    blobs = [(-150, 18, 34), (-108, -4, 42), (-58, -18, 46), (-4, -24, 50),
             (52, -20, 47), (104, -8, 43), (148, 14, 35), (-80, 16, 30),
             (24, 12, 32), (86, 18, 28), (-126, 26, 24), (128, 28, 22)]
    foam_cluster(505, 146, 1.0, blobs)
    # one large bubble with a soft rainbow sheen, above the foam
    bubble(438, 74, 54, 0.9, rainbow=True)
    bubble(600, 58, 22, 0.7)
    # foam clinging to cheek and forehead
    foam_cluster(258, 476, 0.8, [(-18, 0, 20), (6, -10, 24), (24, 6, 16), (0, 10, 14)])
    foam_cluster(742, 308, 0.6, [(-14, 0, 16), (8, -6, 18), (20, 6, 12)])
    foam_cluster(316, 222, 0.42, [(-8, 0, 11), (6, -3, 13), (15, 5, 8)])


def butterfly(cx, cy, s=1.0):
    # soft shadow on the foam
    soft_ellipse(cx, cy + 26 * s, 52 * s, 12 * s, (190, 220, 232), 0.5)
    # upper wings, open and soft
    rot_ellipse(cx - 46 * s, cy - 18 * s, 48 * s, 32 * s, -0.5, LAV,
                grad=(LAV_LIGHT, LAV))
    rot_ellipse(cx + 46 * s, cy - 18 * s, 48 * s, 32 * s, 0.5, LAV,
                grad=(LAV_LIGHT, LAV))
    # lower wings
    rot_ellipse(cx - 36 * s, cy + 18 * s, 34 * s, 24 * s, 0.45, (196, 170, 252))
    rot_ellipse(cx + 36 * s, cy + 18 * s, 34 * s, 24 * s, -0.45, (196, 170, 252))
    # wing rims and dots
    for sgn in (-1, 1):
        circle(cx + sgn * 58 * s, cy - 30 * s, 7 * s, (255, 255, 255), 0.9)
        circle(cx + sgn * 34 * s, cy - 12 * s, 5 * s, (255, 255, 255), 0.85)
        circle(cx + sgn * 44 * s, cy + 18 * s, 5 * s, (255, 255, 255), 0.8)
        circle(cx + sgn * 70 * s, cy - 8 * s, 4 * s, (255, 255, 255), 0.75)
    # body and head
    ellipse(cx, cy, 10 * s, 30 * s, (72, 54, 120))
    circle(cx, cy - 32 * s, 11 * s, (72, 54, 120))
    # antennae: two slim curves rising from the head, dot tips
    thick_line(cx - 4 * s, cy - 40 * s, cx - 20 * s, cy - 54 * s, 4 * s, (72, 54, 120), 0.95)
    thick_line(cx - 20 * s, cy - 54 * s, cx - 32 * s, cy - 56 * s, 4 * s, (72, 54, 120), 0.95)
    thick_line(cx + 4 * s, cy - 40 * s, cx + 20 * s, cy - 54 * s, 4 * s, (72, 54, 120), 0.95)
    thick_line(cx + 20 * s, cy - 54 * s, cx + 32 * s, cy - 56 * s, 4 * s, (72, 54, 120), 0.95)
    circle(cx - 34 * s, cy - 56 * s, 5 * s, (72, 54, 120))
    circle(cx + 34 * s, cy - 56 * s, 5 * s, (72, 54, 120))


def tub():
    # contact shadow and little feet tucked under the body
    soft_ellipse(512, 936, 360, 26, (150, 160, 120), 0.4)
    ellipse(272, 908, 52, 17, MINT_DARK)
    ellipse(752, 908, 52, 17, MINT_DARK)
    ellipse(272, 904, 50, 14, (84, 176, 152))
    ellipse(752, 904, 50, 14, (84, 176, 152))
    # body: trapezoid with properly rounded bottom corners
    body = [(92, 696), (932, 696), (886, 828)]
    for i in range(1, 9):
        a = math.pi * 0.5 * i / 8
        body.append((816 + 70 * math.cos(a), 828 + 70 * math.sin(a)))
    body.append((208, 898))
    for i in range(1, 9):
        a = math.pi * 0.5 + math.pi * 0.5 * i / 8
        body.append((208 + 70 * math.cos(a), 828 + 70 * math.sin(a)))
    poly(body, MINT_TOP, grad=(MINT_TOP, MINT_BOT))
    # woven richness: alternating horizontal weave rows under the panels
    for row in range(5):
        ry0 = 714 + row * 36
        xa = lerp(106, 148, row / 5)
        xb = lerp(918, 876, row / 5)
        if row % 2 == 0:
            poly([(xa, ry0), (xb, ry0), (xb - 5, ry0 + 36), (xa + 5, ry0 + 36)],
                 (255, 255, 255), 0.12)
        else:
            poly([(xa, ry0), (xb, ry0), (xb - 5, ry0 + 36), (xa + 5, ry0 + 36)],
                 (40, 130, 112), 0.12)
    # warm light wash from the left
    soft_ellipse(240, 780, 220, 130, (255, 240, 190), 0.26)
    soft_ellipse(820, 840, 200, 110, (60, 150, 130), 0.22)
    # vertical panels, alternating soft shading
    panels = 9
    for i in range(panels):
        t0 = i / panels
        t1 = (i + 1) / panels
        x_top0 = lerp(122, 902, t0)
        x_top1 = lerp(122, 902, t1)
        x_bot0 = lerp(210, 814, t0)
        x_bot1 = lerp(210, 814, t1)
        if i % 2 == 0:
            poly([(x_top0, 712), (x_top1, 712), (x_bot1, 888), (x_bot0, 888)],
                 (255, 255, 255), 0.10)
        else:
            poly([(x_top0, 712), (x_top1, 712), (x_bot1, 888), (x_bot0, 888)],
                 (40, 130, 112), 0.10)
        # one soft groove between panels, single-pass so it stays soft
        poly([(x_top1 - 2, 716), (x_top1 + 2, 716), (x_bot1 + 2, 886),
              (x_bot1 - 2, 886)], MINT_LINE, 0.36)
    # broad vertical sheen down each panel centre, single-pass
    for i in range(panels):
        tm = (i + 0.5) / panels
        xm_top = lerp(122, 902, tm)
        xm_bot = lerp(210, 814, tm)
        poly([(xm_top - 16, 724), (xm_top + 16, 724), (xm_bot + 14, 880),
              (xm_bot - 14, 880)], (235, 252, 244), 0.10)
    # horizontal decorative bands, gentle single-pass strips
    for by in (784, 856):
        xa = lerp(122, 210, (by - 712) / 176)
        xb = lerp(902, 814, (by - 712) / 176)
        poly([(xa, by), (xb, by), (xb, by + 4), (xa, by + 4)], MINT_LINE, 0.30)
        poly([(xa, by + 6), (xb, by + 6), (xb, by + 9), (xa, by + 9)],
             (220, 250, 238), 0.25)
    # scallop trim along the lower band
    for i in range(17):
        t = i / 16
        x = lerp(232, 792, t)
        arc_stroke(x, 868, 16, 11, 4, (220, 250, 238), 0.16, 0.0, math.pi)
    # a small paw-print motif at the centre of the tub
    ellipse(512, 818, 30, 24, (66, 162, 142), 0.5)
    for dx, dy in ((-38, -22), (-13, -32), (13, -32), (38, -22)):
        ellipse(512 + dx, 818 + dy, 10, 13, (66, 162, 142), 0.5)
    # rim: shaded ellipse with a bright top highlight
    ellipse(512, 692, 440, 58, (150, 222, 200), grad=((196, 242, 226), (128, 206, 182)))
    ellipse(512, 684, 412, 46, (120, 214, 196), grad=((150, 228, 208), (104, 198, 176)))
    arc_stroke(512, 680, 418, 48, 9, (240, 255, 248), 0.8, math.pi * 1.05, math.pi * 1.95)
    arc_stroke(512, 698, 436, 54, 6, (84, 176, 152), 0.6, math.pi * 0.1, math.pi * 0.9)


def waterline_foam():
    # back row, pale blue
    back = [(128, 692, 27), (186, 676, 38), (252, 688, 30), (322, 672, 40),
            (398, 686, 31), (478, 670, 41), (552, 686, 30), (628, 672, 39),
            (702, 688, 31), (778, 674, 38), (848, 688, 29), (902, 696, 24),
            (222, 694, 20), (440, 696, 21), (665, 696, 20), (815, 694, 19)]
    for x, y, r in back:
        circle(x, y + 8, r, FOAM_SHADOW, 0.95)
        circle(x, y, r, (240, 250, 252))
    # front row, bright white, dense and layered with varied sizes
    front = [(108, 716, 24), (152, 726, 33), (206, 710, 26), (262, 728, 36),
             (326, 712, 28), (392, 730, 35), (458, 714, 27), (524, 730, 36),
             (588, 714, 28), (652, 726, 31), (718, 714, 27), (782, 728, 34),
             (560, 704, 14), (486, 706, 13),
             (844, 712, 26), (902, 724, 23), (136, 740, 18), (296, 744, 21),
             (490, 746, 21), (684, 744, 21), (876, 738, 17), (366, 742, 16),
             (556, 744, 16), (750, 742, 16)]
    for x, y, r in front:
        circle(x, y + 6, r, FOAM_SHADOW, 0.9)
        circle(x, y, r, (255, 255, 255), grad=((255, 255, 255), (236, 248, 252)))
    for x, y, r in front[::3]:
        circle(x - r * 0.3, y - r * 0.35, max(3.0, r * 0.2), (255, 255, 255), 0.95)
    # tiny bubbles sprinkled over the foam surface
    for x, y, r in ((180, 700, 9), (300, 698, 7), (420, 702, 9), (540, 700, 7),
                    (660, 702, 9), (780, 700, 7), (240, 722, 6), (480, 724, 6),
                    (720, 722, 6), (860, 720, 7)):
        circle(x, y, r, (255, 255, 255), 0.9)
        circle(x - r * 0.3, y - r * 0.3, max(1.5, r * 0.3), (255, 255, 255), 0.95)
    # foam drips running down the front wall, slim and uneven
    for x, ln in ((212, 36), (436, 44), (592, 30), (330, 24)):
        thick_line(x + 5, 734, x + 5, 730 + ln, 12, FOAM_SHADOW, 0.55)
        thick_line(x, 730, x, 730 + ln, 13, (255, 255, 255), 0.97)
        circle(x, 730 + ln, 9, (255, 255, 255))


def paw(cx, cy, rx, ry, tilt=0.0):
    # scalloped fluffy border
    count = 26
    for i in range(count):
        a = math.tau * i / count
        x = cx + rx * math.cos(a)
        y = cy + ry * math.sin(a)
        circle(x, y, 17, FUR_EDGE)
    ellipse(cx, cy, rx, ry, CREAM_LIGHT, grad=((255, 246, 222), (250, 232, 196)))
    soft_ellipse(cx - rx * 0.3, cy - ry * 0.35, rx * 0.5, ry * 0.35, (255, 252, 240), 0.5)
    # heart pad
    heart(cx, cy + ry * 0.22, rx * 1.05, PINK)
    ellipse(cx - rx * 0.18, cy + ry * 0.05, rx * 0.16, ry * 0.09, (255, 190, 208), 0.9)
    # four toe beans in an arc
    for dx, dy, r in ((-0.58, -0.52, 0.17), (-0.20, -0.66, 0.19),
                      (0.20, -0.66, 0.19), (0.58, -0.52, 0.17)):
        ellipse(cx + dx * rx, cy + dy * ry, r * rx, r * rx * 1.18, PINK)
        circle(cx + dx * rx - 4, cy + dy * ry - 5, 4, (255, 205, 220), 0.9)


def raised_arm():
    # arm rising from inside the foam; the foam row is drawn over its base
    thick_line(738, 716, 788, 556, 100, CREAM, 1.0, taper=0.84)
    soft_ellipse(758, 630, 36, 66, (255, 244, 214), 0.4)
    # a few soft fur bumps along the outer edge only
    for i in range(5):
        t = i / 4
        x = lerp(782, 824, t)
        y = lerp(690, 580, t)
        circle(x, y, 13, FUR_EDGE, 0.55)


def waving_paw():
    # a full ring of foam around the wrist, where the arm leaves the suds
    foam_cluster(788, 562, 0.95, [(-38, 10, 17), (-18, -6, 21), (6, -12, 23),
                                  (30, -4, 19), (44, 12, 14), (-46, 22, 12),
                                  (16, 14, 15), (-8, 20, 14)])
    # the waving paw itself, high beside the face
    paw(802, 440, 94, 110)
    # two short wave arcs at the paw's upper right, like a friendly wiggle
    arc_stroke(802, 440, 122, 138, 7, (150, 224, 208), 0.6,
               -math.pi * 0.38, -math.pi * 0.10)
    arc_stroke(802, 440, 144, 160, 6, (150, 224, 208), 0.38,
               -math.pi * 0.36, -math.pi * 0.12)


def duck():
    cx, cy = 838, 718
    soft_ellipse(cx, cy + 34, 62, 14, FOAM_SHADOW, 0.7)
    # tail
    rot_ellipse(cx - 52, cy - 12, 20, 12, -0.6, DUCK_DARK)
    # body
    ellipse(cx, cy, 66, 46, DUCK, grad=((255, 220, 100), (248, 188, 48)))
    # wing
    rot_ellipse(cx - 6, cy + 4, 35, 22, -0.25, DUCK_DARK)
    rot_ellipse(cx - 8, cy + 1, 29, 16, -0.25, (255, 200, 70))
    # head
    circle(cx + 40, cy - 38, 33, DUCK, grad=((255, 224, 110), (250, 196, 56)))
    # beak
    ellipse(cx + 72, cy - 32, 19, 11, BEAK)
    ellipse(cx + 68, cy - 36, 13, 5, (255, 176, 110), 0.8)
    # eye
    circle(cx + 48, cy - 45, 5.5, (60, 40, 16))
    circle(cx + 46, cy - 47, 2, (255, 255, 255))
    # tiny foam hat
    foam_cluster(cx + 38, cy - 68, 0.55, [(-15, 2, 14), (2, -4, 17), (17, 2, 12)])


def floating_bubbles():
    spots = [(120, 150, 34, True), (205, 88, 18, False), (880, 130, 38, True),
             (800, 70, 16, False), (930, 250, 20, False), (92, 300, 22, False),
             (150, 820, 18, False), (900, 830, 20, False), (250, 160, 12, False),
             (760, 210, 14, False), (120, 520, 14, False), (940, 520, 16, False),
             (660, 300, 10, False), (320, 90, 14, False)]
    for x, y, r, rb in spots:
        bubble(x, y, r, 0.65, rainbow=rb)
    # a small heart-shaped bubble drifting near the butterfly
    heart(712, 252, 36, (255, 170, 196), 0.4)
    circle(702, 244, 4, (255, 255, 255), 0.9)
    circle(720, 260, 2.5, (255, 255, 255), 0.7)


def sparkles():
    sparkle(215, 220, 16, (255, 255, 255), 0.85)
    sparkle(905, 360, 13, (255, 246, 200), 0.8)
    sparkle(150, 640, 12, (255, 255, 255), 0.7)
    sparkle(735, 120, 11, (255, 255, 255), 0.75)
    sparkle(300, 120, 10, (255, 246, 200), 0.7)


def render():
    background()
    ear(-1)
    ear(1)
    head()
    face()
    foam_hat()
    butterfly(668, 118, 1.18)
    tub()
    raised_arm()
    waterline_foam()
    duck()
    # resting paw on the rim, viewer left, foam tucked at its top corners
    paw(292, 726, 96, 108)
    foam_cluster(208, 706, 0.65, [(-14, 2, 13), (6, -4, 16), (20, 4, 11)])
    foam_cluster(380, 706, 0.65, [(-16, 2, 12), (4, -4, 15), (18, 4, 10)])
    waving_paw()
    floating_bubbles()
    sparkles()
    vignette()


def downscale():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        src = (y * 2) * W * 3
        dst = y * 1024 * 3
        for x in range(1024):
            i = src + x * 6
            j = dst + x * 3
            out[j] = (buf[i] + buf[i + 3] + buf[i + W * 3] + buf[i + W * 3 + 3]) >> 2
            out[j + 1] = (buf[i + 1] + buf[i + 4] + buf[i + W * 3 + 1] + buf[i + W * 3 + 4]) >> 2
            out[j + 2] = (buf[i + 2] + buf[i + 5] + buf[i + W * 3 + 2] + buf[i + W * 3 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    render()
    pixels = downscale()
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    write_png(out, pixels)


if __name__ == "__main__":
    main()
