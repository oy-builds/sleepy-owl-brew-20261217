#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Stdlib-only deterministic renderer. Shapes are rasterised on a 2x
supersampled canvas, box-downsampled to 1024x1024 and written as a PNG
to /output/entry.png (./entry.png when /output is absent).

Scene: a tiny ruffled owl in a sage cafe apron, one eye half-shut,
leans over the counter pouring steamed milk from a steel pitcher into
an oversized ceramic mug. The foam heart she is so proud of is
hilariously crooked: one lobe huge, the other a nub, tip drooping.
"""
import math
import os
import struct
import zlib

W = 1024
S = 2
N = W * S
INK = (84, 52, 36)


def C(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Canvas:
    def __init__(self):
        self.buf = bytearray(N * N * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= N:
            return
        x0 = max(0, x0)
        x1 = min(N - 1, x1)
        if x1 < x0:
            return
        i = (y * N + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def blend_span(self, y, x0, x1, col, a):
        if y < 0 or y >= N:
            return
        x0 = max(0, x0)
        x1 = min(N - 1, x1)
        b, ia = self.buf, 1.0 - a
        for x in range(x0, x1 + 1):
            i = (y * N + x) * 3
            b[i] = int(b[i] * ia + col[0] * a)
            b[i + 1] = int(b[i + 1] * ia + col[1] * a)
            b[i + 2] = int(b[i + 2] * ia + col[2] * a)

    def rect(self, x0, y0, x1, y1, col, a=1.0):
        for y in range(int(y0 * S), int(y1 * S)):
            if a >= 1.0:
                self.span(y, int(x0 * S), int(x1 * S) - 1, col)
            else:
                self.blend_span(y, int(x0 * S), int(x1 * S) - 1, col, a)

    def vgrad(self, x0, y0, x1, y1, top, bot):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, y1 - y0)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            self.span(yy, int(x0 * S), int(x1 * S) - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0, rot=0.0):
        if rot == 0.0:
            for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
                dy = (yy / S - cy) / ry
                if abs(dy) >= 1.0:
                    continue
                dx = rx * math.sqrt(1.0 - dy * dy)
                if a >= 1.0:
                    self.span(yy, int((cx - dx) * S), int((cx + dx) * S), col)
                else:
                    self.blend_span(yy, int((cx - dx) * S), int((cx + dx) * S), col, a)
            return
        pts = []
        for k in range(72):
            t = 2 * math.pi * k / 72
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * math.cos(rot) - ey * math.sin(rot),
                        cy + ex * math.sin(rot) + ey * math.cos(rot)))
        self.poly(pts, col, a)

    def circle(self, cx, cy, r, col, a=1.0):
        self.ellipse(cx, cy, r, r, col, a)

    def poly(self, pts, col, a=1.0):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
            y = yy / S
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if a >= 1.0:
                    self.span(yy, int(xs[i] * S), int(xs[i + 1] * S), col)
                else:
                    self.blend_span(yy, int(xs[i] * S), int(xs[i + 1] * S), col, a)

    def capsule(self, x1, y1, x2, y2, r, col, a=1.0):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 2))
        for k in range(steps + 1):
            t = k / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, col, a)

    def stroke(self, pts, r, col, a=1.0):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col, a)

    def bezier(self, p0, p1, p2, p3, r, col, a=1.0):
        pts = []
        for k in range(41):
            t = k / 40
            mt = 1 - t
            pts.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] +
                        3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                        mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] +
                        3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
        self.stroke(pts, r, col, a)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, a=1.0):
        pts = []
        for k in range(41):
            t = a0 + (a1 - a0) * k / 40
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.stroke(pts, r, col, a)

    def rrect(self, x0, y0, x1, y1, rad, col, a=1.0):
        self.rect(x0 + rad, y0, x1 - rad, y1, col, a)
        self.rect(x0, y0 + rad, x1, y1 - rad, col, a)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.circle(cx, cy, rad, col, a)


def heart_pts(cx, cy, scale, rot, skew):
    """Parametric heart; skew fattens the left lobe, starves the right."""
    pts = []
    for k in range(90):
        t = 2 * math.pi * k / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        if x > 0:
            x *= (1.0 - skew)          # right lobe shrinks
            y = y * (1.0 - skew * 0.55) - skew * 4
        else:
            x *= (1.0 + skew * 0.45)   # left lobe swells
        x, y = x * scale, -y * scale
        pts.append((cx + x * math.cos(rot) - y * math.sin(rot),
                    cy + x * math.sin(rot) + y * math.cos(rot)))
    return pts


def draw():
    cv = Canvas()

    # ---------- cafe backdrop ----------
    cv.vgrad(0, 0, W, 760, C("f7e3c2"), C("f2cf9f"))          # warm wall
    # arched morning window, left
    cv.rrect(56, 84, 330, 470, 110, C("8a5a3b"))
    cv.rrect(74, 102, 312, 452, 96, C("ffe9b8"))
    cv.circle(150, 205, 66, C("ffcf7d"), a=0.35)
    cv.circle(150, 205, 50, C("ffb84d"))                        # low sun
    cv.ellipse(238, 352, 66, 30, C("f4b183"), a=0.55)           # dawn hills
    cv.ellipse(140, 408, 62, 34, C("e89b6a"), a=0.5)
    cv.rect(186, 110, 200, 452, C("8a5a3b"))                    # mullions
    cv.rect(82, 272, 304, 286, C("8a5a3b"))
    # shelf with cups, upper right (kept small and quiet)
    cv.rrect(742, 196, 972, 214, 8, C("9c6a44"))
    for i, col in enumerate(("c96f4a", "7d9b76", "d9a441")):
        x = 776 + i * 68
        cv.poly([(x, 150), (x + 44, 150), (x + 38, 196), (x + 6, 196)], C(col))
        cv.arc(x + 50, 172, 13, 15, -1.2, 1.2, 5, C(col))
    cv.rrect(742, 320, 972, 338, 8, C("9c6a44"))
    for i, col in enumerate(("a85638", "5f7f8c")):             # bean jars
        x = 786 + i * 96
        cv.rrect(x, 252, x + 58, 320, 10, C("e8d9bd"))
        cv.ellipse(x + 29, 292, 22, 24, C("6b4226"))
        cv.rrect(x + 4, 240, x + 54, 256, 6, C(col))
    # hanging lamp, clear of the shelf
    cv.capsule(652, 0, 652, 58, 4, INK)
    cv.poly([(604, 116), (700, 116), (672, 54), (632, 54)], C("c96f4a"))
    cv.circle(652, 128, 17, C("ffd98f"))
    cv.circle(652, 128, 38, C("ffd98f"), a=0.2)

    # counter
    cv.rect(0, 736, W, W, C("a9744a"))
    cv.vgrad(0, 736, W, W, C("bb8557"), C("8f5c36"))
    cv.rect(0, 736, W, 758, C("c98f5f"))
    for i in range(5):
        cv.capsule(0, 806 + i * 48, W, 800 + i * 48, 3, C("7d4f2c"), a=0.45)
    cv.ellipse(512, 782, 430, 34, C("6e4525"), a=0.28)          # soft shadow

    # ---------- the mug (foreground right, big) ----------
    mx, my = 712, 700            # mug centre / rim centre
    cv.ellipse(mx, 916, 238, 40, C("e8dcc4"))                   # saucer
    cv.ellipse(mx, 908, 238, 40, C("f4ead2"))
    cv.ellipse(mx, 908, 168, 27, C("e2d2b2"))
    # handle behind body
    cv.arc(mx + 196, 800, 62, 78, -1.35, 1.35, 30, INK)
    cv.arc(mx + 196, 800, 62, 78, -1.35, 1.35, 21, C("3e7d86"))
    # body: tapered ceramic
    body = [(mx - 205, my), (mx + 205, my), (mx + 172, 892), (mx - 172, 892)]
    cv.poly([(x + (6 if x > mx else -6), y + 5) for x, y in body], INK)
    cv.poly(body, C("4b939e"))
    cv.poly([(mx - 205, my), (mx - 118, my), (mx - 104, 892), (mx - 172, 892)],
            C("63abb5"))                                        # light side
    cv.poly([(mx + 128, my), (mx + 205, my), (mx + 172, 892), (mx + 108, 892)],
            C("35707b"))                                        # shade side
    cv.ellipse(mx, 892, 172, 26, C("35707b"))
    # little painted sun on the mug
    cv.circle(mx - 8, 812, 30, C("f2c14e"))
    for k in range(8):
        t = k * math.pi / 4
        cv.capsule(mx - 8 + 38 * math.cos(t), 812 + 38 * math.sin(t),
                   mx - 8 + 52 * math.cos(t), 812 + 52 * math.sin(t), 5, C("f2c14e"))
    # rim + coffee surface
    cv.ellipse(mx, my, 212, 62, INK)
    cv.ellipse(mx, my, 204, 56, C("f7efdb"))
    cv.ellipse(mx, my, 188, 49, C("7a4a28"))                    # coffee
    cv.ellipse(mx - 40, my - 8, 120, 30, C("8a5a33"), a=0.7)
    # THE crooked heart: huge left lobe, nub right, drooping tip, tilted,
    # squashed flat so it lies on the coffee surface in perspective
    hp = [(x, my + (y - my) * 0.50)
          for x, y in heart_pts(mx - 10, my + 6, 7.1, rot=-0.32, skew=0.58)]
    cv.poly([(x, y + 4) for x, y in hp], C("d9b98a"))
    cv.poly(hp, C("fff6e3"))
    cv.circle(mx + 96, my + 26, 13, C("fff6e3"))                # runaway foam blob
    cv.circle(mx + 122, my + 34, 7, C("fff6e3"))
    cv.circle(mx - 128, my - 18, 9, C("fff6e3"), a=0.9)
    # steam curls, soft and wavy
    for sx, ph in ((mx - 112, 0.0), (mx + 92, 1.6)):
        pts = [(sx + 30 * math.sin(ph + k / 4.6), my - 62 - k * 8.0)
               for k in range(14)]
        cv.stroke(pts, 5, C("ffffff"), a=0.36)

    # ---------- the owl (centre-left, leaning in) ----------
    ox, oy = 392, 470
    # tiny feet planted on the counter, peeking under the apron hem
    for fx in (ox - 72, ox + 62):
        for toe in (-22, 0, 22):
            cv.capsule(fx, oy + 348, fx + toe, oy + 372, 9, INK)
            cv.capsule(fx, oy + 346, fx + toe, oy + 368, 6, C("e09a3e"))
    # tail feathers peeking left
    for k, ang in enumerate((-0.35, -0.05)):
        cv.ellipse(ox - 188, oy + 212 + k * 34, 66, 23, C("7a4f2e"), rot=ang)
    # body
    cv.ellipse(ox, oy + 128, 196, 238, INK)
    cv.ellipse(ox, oy + 128, 188, 230, C("9a6a42"))
    # ruffled feather scallops on the body sides
    for row in range(4):
        for side in (-1, 1):
            cv.arc(ox + side * (150 - row * 12), oy + 40 + row * 62, 34, 26,
                   0.15 * math.pi, 0.85 * math.pi, 6, C("7a4f2e"), a=0.65)
    # belly
    cv.ellipse(ox, oy + 168, 128, 168, C("f0dcba"))
    for row in range(3):
        for colx in (-52, 0, 52):
            cv.arc(ox + colx, oy + 96 + row * 58, 26, 20,
                   0.15 * math.pi, 0.85 * math.pi, 5, C("d9bd8f"), a=0.8)

    # apron over the belly: narrow bib rising to the neck, flared skirt
    apron = [(ox - 84, oy - 6), (ox + 84, oy - 6), (ox + 118, oy + 84),
             (ox + 140, oy + 300), (ox - 140, oy + 300), (ox - 118, oy + 84)]
    cv.poly([(x + (5 if x > ox else -5), y + 5) for x, y in apron], INK)
    cv.poly(apron, C("7d9b76"))
    cv.poly([(ox - 84, oy - 6), (ox - 30, oy - 6), (ox - 52, oy + 300),
             (ox - 140, oy + 300), (ox - 118, oy + 84)], C("8fae87"))
    cv.poly([(ox - 116, oy + 78), (ox + 116, oy + 78), (ox + 122, oy + 104),
             (ox - 122, oy + 104)], C("68855f"))                # waistband
    cv.circle(ox, oy + 52, 16, C("f4ead2"))                     # stitched badge
    cv.poly([(x, oy + 52 + (y - (oy + 52)) * 0.8)
             for x, y in heart_pts(ox, oy + 54, 0.8, rot=0.0, skew=0.0)],
            C("c96f4a"))
    # pocket with a tiny spoon
    cv.rrect(ox - 58, oy + 196, ox + 58, oy + 282, 14, C("68855f"))
    cv.rrect(ox - 58, oy + 196, ox + 58, oy + 222, 12, C("7d9b76"))
    cv.capsule(ox + 30, oy + 206, ox + 52, oy + 158, 6, C("c9ced4"))
    cv.ellipse(ox + 56, oy + 148, 13, 18, C("dde2e8"), rot=0.5)
    # milk splodge on the apron (first-day evidence)
    cv.circle(ox - 84, oy + 150, 15, C("fff6e3"), a=0.95)
    cv.circle(ox - 66, oy + 166, 8, C("fff6e3"), a=0.95)
    cv.circle(ox - 96, oy + 172, 6, C("fff6e3"), a=0.95)
    # neck strap + bow at the side
    cv.capsule(ox - 80, oy - 2, ox - 52, oy - 78, 11, C("68855f"))
    cv.capsule(ox + 80, oy - 2, ox + 52, oy - 78, 11, C("68855f"))
    cv.ellipse(ox - 168, oy + 92, 34, 20, C("c96f4a"), rot=0.6)
    cv.ellipse(ox - 168, oy + 128, 34, 20, C("c96f4a"), rot=-0.6)
    cv.circle(ox - 146, oy + 110, 14, C("a85638"))

    # head
    hx, hy = ox + 18, oy - 128
    # ruffled ear tufts + one rebellious feather
    for side in (-1, 1):
        for k in range(3):
            bx = hx + side * (108 - k * 26)
            cv.poly([(bx, hy - 96 + k * 8),
                     (bx + side * (52 - k * 10), hy - 196 + k * 34),
                     (bx + side * 58, hy - 84 + k * 10)], C("7a4f2e"))
    cv.bezier((hx - 8, hy - 148), (hx - 34, hy - 212), (hx + 26, hy - 232),
              (hx + 44, hy - 196), 9, C("7a4f2e"))
    cv.circle(hx + 46, hy - 192, 13, C("9a6a42"))
    cv.ellipse(hx, hy, 172, 156, INK)
    cv.ellipse(hx, hy, 164, 148, C("9a6a42"))
    # heart-shaped facial disc
    cv.ellipse(hx - 62, hy - 6, 84, 96, C("f4e3c2"))
    cv.ellipse(hx + 62, hy - 6, 84, 96, C("f4e3c2"))
    cv.poly([(hx - 96, hy + 30), (hx + 96, hy + 30), (hx, hy + 132)], C("f4e3c2"))
    # sleepy brow feathers
    cv.arc(hx - 62, hy - 74, 52, 30, 1.15 * math.pi, 1.85 * math.pi, 8, C("7a4f2e"))
    cv.arc(hx + 62, hy - 74, 52, 30, 1.15 * math.pi, 1.85 * math.pi, 8, C("7a4f2e"))

    # LEFT eye: half-shut, heavy lid, lashes drooping
    ex, ey = hx - 62, hy - 8
    cv.ellipse(ex, ey, 40, 42, C("ffffff"))
    cv.circle(ex + 8, ey + 12, 21, C("3a2a1e"))                 # pupil peeking low
    cv.circle(ex + 15, ey + 4, 7, C("ffffff"))
    # drooping lid: a feather cap following the eye's curve, sagging low
    lid = []
    for k in range(17):
        t = math.pi + math.pi * k / 16          # over the top of the eye
        lid.append((ex + 44 * math.cos(t), ey + 46 * math.sin(t) - 4))
    for k in range(13):
        t = k / 12
        lid.append((ex + 43 - 86 * t,
                    ey - 6 + 20 * math.sin(math.pi * t) + 12 * t))
    cv.poly(lid, C("9a6a42"))
    edge = [(ex + 43 - 86 * (k / 12),
             ey - 6 + 20 * math.sin(math.pi * k / 12) + 12 * (k / 12))
            for k in range(13)]
    cv.stroke(edge, 6, INK)
    for k in range(3):
        lx = ex - 26 + k * 26
        ly = ey + 12 - k * 5
        cv.capsule(lx, ly, lx - 7, ly + 17, 5, INK)
    # RIGHT eye: wide with effort, staring at the heart
    ex2, ey2 = hx + 64, hy - 12
    cv.ellipse(ex2, ey2, 42, 46, INK)
    cv.ellipse(ex2, ey2, 38, 42, C("ffffff"))
    cv.circle(ex2 + 14, ey2 + 16, 22, C("3a2a1e"))
    cv.circle(ex2 + 22, ey2 + 7, 8, C("ffffff"))
    cv.arc(ex2, ey2 - 6, 40, 44, 1.08 * math.pi, 1.92 * math.pi, 7, INK)
    # under-eye sleepy arcs
    cv.arc(ex, ey + 34, 30, 16, 0.2 * math.pi, 0.8 * math.pi, 5, C("c9a876"))
    cv.arc(ex2, ey2 + 40, 30, 16, 0.2 * math.pi, 0.8 * math.pi, 5, C("c9a876"))

    # blush + tiny earnest beak, tongue tip of concentration
    cv.ellipse(hx - 118, hy + 52, 30, 17, C("f0a58a"), a=0.75)
    cv.ellipse(hx + 122, hy + 48, 30, 17, C("f0a58a"), a=0.75)
    cv.poly([(hx - 22, hy + 34), (hx + 26, hy + 34), (hx + 2, hy + 72)], INK)
    cv.poly([(hx - 18, hy + 36), (hx + 22, hy + 36), (hx + 2, hy + 68)], C("e89b3e"))
    cv.ellipse(hx + 16, hy + 66, 11, 8, C("e88a9a"), rot=0.5)   # tongue tip

    # floating Zzz drifting from the droopy side
    def zed(cx, cy, s, col, a):
        cv.stroke([(cx - s, cy - s), (cx + s, cy - s), (cx - s, cy + s),
                   (cx + s, cy + s)], max(3, int(s * 0.34)), col, a=a)
    zed(hx - 204, hy - 84, 16, C("7d9b9e"), 0.95)
    zed(hx - 248, hy - 140, 23, C("7d9b9e"), 0.75)
    zed(hx - 300, hy - 210, 30, C("7d9b9e"), 0.5)

    # left wing pressed to her chest in hope
    cv.ellipse(ox - 138, oy + 130, 52, 104, INK, rot=0.42)
    cv.ellipse(ox - 138, oy + 130, 45, 97, C("8a5c36"), rot=0.42)
    for k in range(3):
        cv.arc(ox - 150 + k * 6, oy + 96 + k * 44, 30, 22,
               0.1 * math.pi, 0.9 * math.pi, 5, C("6e4525"), a=0.7)

    # ---------- pouring arm + pitcher ----------
    # wing reaching right and up to grip the pitcher handle
    cv.bezier((ox + 128, oy + 66), (ox + 214, oy - 2), (548, 478), (578, 528),
              34, INK)
    cv.bezier((ox + 128, oy + 66), (ox + 214, oy - 2), (548, 478), (578, 528),
              27, C("8a5c36"))
    # steel pitcher, tilted hard toward the mug
    px, py = 648, 520
    jug = [(px - 66, py - 74), (px + 58, py - 96), (px + 84, py + 34),
           (px + 40, py + 92), (px - 52, py + 84), (px - 84, py - 6)]
    cv.poly([(x + 5, y + 6) for x, y in jug], INK)
    cv.poly(jug, C("c9ced4"))
    cv.poly([(px - 66, py - 74), (px - 6, py - 86), (px - 14, py + 88),
             (px - 52, py + 84), (px - 84, py - 6)], C("e6eaef"))
    cv.poly([(px + 40, py - 90), (px + 58, py - 96), (px + 84, py + 34),
             (px + 40, py + 92), (px + 22, py + 60)], C("aab2bc"))
    cv.ellipse(px - 4, py - 86, 64, 17, C("8f979f"), rot=-0.17)  # open top
    cv.ellipse(px - 2, py - 87, 55, 13, C("fff6e3"), rot=-0.17)  # milk surface
    # spout lip pointing at the mug
    cv.poly([(px + 52, py - 92), (px + 112, py - 64), (px + 76, py - 34)],
            C("dde2e8"))
    cv.capsule(px + 58, py - 88, px + 110, py - 64, 6, INK)
    # handle arc back to the wing, feather fingers wrapped over it
    cv.arc(px - 78, py + 6, 40, 58, 0.55 * math.pi, 1.5 * math.pi, 13, INK)
    cv.arc(px - 78, py + 6, 40, 58, 0.55 * math.pi, 1.5 * math.pi, 8, C("aab2bc"))
    for k in range(3):
        cv.capsule(562 + k * 6, 500 + k * 22, 592 + k * 4, 512 + k * 22, 10, INK)
        cv.capsule(562 + k * 6, 500 + k * 22, 592 + k * 4, 512 + k * 22, 6,
                   C("8a5c36"))

    # the milk stream: a thin earnest ribbon into the heart
    cv.bezier((px + 108, py - 60), (px + 128, py + 30), (mx - 26, my - 130),
              (mx - 34, my - 26), 8, C("fff6e3"))
    cv.bezier((px + 108, py - 60), (px + 128, py + 30), (mx - 26, my - 130),
              (mx - 34, my - 26), 4, C("ffffff"))
    for dx, dy, r in ((-16, -44, 6), (10, -70, 5), (-2, -104, 4)):
        cv.circle(mx + dx, my + dy, r, C("fff6e3"))             # splash droplets
    cv.ellipse(mx - 34, my - 24, 26, 9, C("fff6e3"), a=0.9)    # landing ripple

    # scattered coffee beans + a croissant on the counter (quiet props)
    for bx, by, rot in ((150, 856, 0.6), (206, 892, -0.4), (116, 944, 0.9)):
        cv.ellipse(bx, by, 22, 15, C("6b4226"), rot=rot)
        cv.capsule(bx - 14 * math.cos(rot), by - 14 * math.sin(rot),
                   bx + 14 * math.cos(rot), by + 14 * math.sin(rot), 4, C("4a2c17"))
    cv.ellipse(168, 812, 76, 20, C("f4ead2"))                   # plate
    cv.ellipse(168, 788, 56, 38, C("d9a441"))                   # cinnamon bun
    cv.ellipse(168, 776, 44, 24, C("e8bc66"))
    cv.arc(168, 786, 36, 22, 0.1 * math.pi, 1.9 * math.pi, 8, C("9c6420"))
    cv.arc(168, 786, 19, 12, 0.3 * math.pi, 2.1 * math.pi, 7, C("9c6420"))
    cv.circle(168, 786, 7, C("7a4a14"))
    cv.ellipse(140, 766, 18, 8, C("fff6e3"), a=0.85)            # icing sheen

    # gentle vignette
    for i in range(26):
        a = 0.012
        cv.rect(0, i * 2, W, i * 2 + 2, C("7a4a28"), a=a)
        cv.rect(0, W - i * 2 - 2, W, W - i * 2, C("7a4a28"), a=a)
    return cv


def write_png(cv, path):
    raw = bytearray()
    b = cv.buf
    for y in range(W):
        raw.append(0)
        row0 = (2 * y) * N * 3
        row1 = (2 * y + 1) * N * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for ch in range(3):
                raw.append((b[i0 + ch] + b[i0 + 3 + ch] +
                            b[i1 + ch] + b[i1 + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = draw()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = write_png(cv, out)
    print(f"wrote {out}: {W}x{W}, {size} bytes")


if __name__ == "__main__":
    main()
