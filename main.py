#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M. -- "Caught mid-party".

The door opens at 3 a.m. and the food is frozen mid-celebration:
party hats, raised arms, wide eyes staring straight at whoever
opened the door. Pure stdlib: a tiny scanline rasterizer draws the
scene at 2x supersample, box-downsamples to 1024x1024, and writes
one PNG to /output/entry.png (<= 1 MiB).
"""

import math
import os
import struct
import sys
import zlib

S = 2                      # supersample factor
W = H = 1024 * S           # internal canvas
OUT = 1024                 # final image size


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- palette
NAVY_TOP = C("#070b1d")
NAVY_BOT = C("#1b2447")
FLOOR = C("#121830")
FLOOR_LINE = C("#232c52")
WINDOW = C("#101c3f")
MOON = C("#f6ead0")
STAR = C("#cdd8ff")
CLOCK_FACE = C("#e8e2d2")
CLOCK_RIM = C("#3a4666")
INK = C("#1c2138")
FRIDGE_OUT = C("#39496b")
FRIDGE_EDGE = C("#55688f")
FRIDGE_DARK = C("#26334f")
GLOW_HI = C("#fff6dc")
GLOW_MID = C("#ffe9b8")
GLOW_LO = C("#ffd98c")
SHELF = C("#f3dfae")
SHELF_EDGE = C("#d9b96f")
DOOR_IN = C("#46587c")
DOOR_SHELF = C("#5a6f99")
MILK_BODY = C("#fdfbf4")
MILK_BLUE = C("#3f7fbf")
MILK_DARK = C("#2c5d8f")
CHEESE = C("#ffb627")
CHEESE_DARK = C("#e08e00")
KETCHUP = C("#d93a2b")
KETCHUP_DARK = C("#a82318")
CREAM = C("#fff3d6")
CARROT = C("#f2762e")
CARROT_DARK = C("#c6531a")
LEAF = C("#3fae5a")
LEAF_DARK = C("#2b7d40")
CAKE_PINK = C("#ff8fab")
CAKE_DARK = C("#e05d82")
CHERRY = C("#c9184a")
EGG = C("#fdf6e3")
EGG_SHADE = C("#ecd9ae")
CARTON = C("#b08968")
CARTON_DARK = C("#8a6642")
PICKLE = C("#5a9367")
PICKLE_DARK = C("#3c6b47")
JAR_GLASS = C("#cfe8d8")
LID = C("#c9a227")
SODA_TEAL = C("#2ec4b6")
SODA_PURPLE = C("#7b5ea7")
CHEEK = C("#ffb3a0")
WHITE = C("#ffffff")
BLACK = C("#141824")
CAT = C("#0d1020")
CONFETTI = [C("#ff5964"), C("#ffd23f"), C("#3ec1d3"), C("#ff8fab"),
            C("#95d65c"), C("#b388ff"), C("#ff9f45")]
LIGHTS = [C("#ffd23f"), C("#ff5964"), C("#3ec1d3"), C("#95d65c"),
          C("#ff8fab")]


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    # -- low level -----------------------------------------------------
    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def span_alpha(self, y, x0, x1, color, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        buf = self.buf
        ia = 1.0 - alpha
        r, g, b = color
        i = (y * W + x0) * 3
        for _ in range(x0, x1 + 1):
            buf[i] = int(buf[i] * ia + r * alpha)
            buf[i + 1] = int(buf[i + 1] * ia + g * alpha)
            buf[i + 2] = int(buf[i + 2] * ia + b * alpha)
            i += 3

    # -- shapes (coords in final-image space) --------------------------
    def rect(self, x, y, w, h, color):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, color)

    def rect_alpha(self, x, y, w, h, color, alpha):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span_alpha(yy, x * S, (x + w) * S - 1, color, alpha)

    def gradient_v(self, x, y, w, h, top, bot):
        rows = int(h * S)
        for i in range(rows):
            t = i / max(1, rows - 1)
            self.span(int(y * S) + i, x * S, (x + w) * S - 1,
                      mix(top, bot, t))

    def rrect(self, x, y, w, h, r, color):
        x0, y0, x1, y1 = x * S, y * S, (x + w) * S, (y + h) * S
        rr = r * S
        for yy in range(int(y0), int(y1)):
            cy = min(max(yy, y0 + rr), y1 - rr)
            dy = yy - cy
            dx = math.sqrt(max(0.0, rr * rr - dy * dy)) if abs(dy) < rr else rr
            self.span(yy, x0 + rr - dx, x1 - rr + dx - 1, color)

    def rrect_outline(self, x, y, w, h, r, thick, color):
        self.rrect(x, y, w, h, r, color)
        # caller re-fills interior; used only over flat interiors

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, cx - dx, cx + dx, color)

    def ellipse_alpha(self, cx, cy, rx, ry, color, alpha):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span_alpha(yy, cx - dx, cx + dx, color, alpha)

    def ellipse_ring(self, cx, cy, rx, ry, thick, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        irx, iry = rx - thick * S, ry - thick * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            ti = (yy - cy) / iry if iry > 0 else 2
            if abs(ti) < 1:
                dxi = irx * math.sqrt(1 - ti * ti)
                self.span(yy, cx - dx, cx - dxi, color)
                self.span(yy, cx + dxi, cx + dx, color)
            else:
                self.span(yy, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, pts, color):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(yy, nodes[i], nodes[i + 1], color)

    def poly_alpha(self, pts, color, alpha):
        p = [(x * S, y * S) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span_alpha(yy, nodes[i], nodes[i + 1], color, alpha)

    def line(self, x1, y1, x2, y2, width, color):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln * width / 2, dx / ln * width / 2
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, width / 2, color)
        self.circle(x2, y2, width / 2, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * r / 1.6))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width / 2, color)


cv = Canvas()


# ---------------------------------------------------------------- helpers
def shadow(cx, cy, rx):
    cv.ellipse_alpha(cx, cy, rx, rx * 0.16, C("#8a5a1e"), 0.35)


def face(cx, cy, scale=1.0, mouth="o", look=(0, 0), brows=True):
    """Wide caught-in-the-act eyes staring at the viewer."""
    ex = 17 * scale
    for sgn in (-1, 1):
        cv.ellipse(cx + sgn * ex, cy, 11 * scale, 13 * scale, WHITE)
        cv.circle(cx + sgn * ex + look[0] * scale,
                  cy + 1 * scale + look[1] * scale, 5.2 * scale, INK)
        cv.circle(cx + sgn * ex + 2 * scale + look[0] * scale,
                  cy - 2 * scale + look[1] * scale, 1.8 * scale, WHITE)
        if brows:  # raised brows = busted
            cv.arc(cx + sgn * ex, cy - 12 * scale, 10 * scale,
                   math.radians(200), math.radians(340),
                   3.4 * scale, INK)
    cv.ellipse_alpha(cx - 30 * scale, cy + 15 * scale,
                     9 * scale, 5.5 * scale, CHEEK, 0.75)
    cv.ellipse_alpha(cx + 30 * scale, cy + 15 * scale,
                     9 * scale, 5.5 * scale, CHEEK, 0.75)
    my = cy + 21 * scale
    if mouth == "o":
        cv.ellipse(cx, my, 6.5 * scale, 8 * scale, C("#7a2e1d"))
        cv.ellipse(cx, my + 3.5 * scale, 4 * scale, 3.4 * scale,
                   C("#c65b4a"))
    elif mouth == "grin":  # frozen mid-laugh grin
        cv.poly([(cx - 13 * scale, my - 4 * scale),
                 (cx + 13 * scale, my - 4 * scale),
                 (cx + 8 * scale, my + 9 * scale),
                 (cx - 8 * scale, my + 9 * scale)], C("#7a2e1d"))
        cv.rect(cx - 13 * scale, my - 4 * scale, 26 * scale,
                4.5 * scale, WHITE)
    elif mouth == "wobble":
        pts = [(cx - 12 * scale + i * 6 * scale,
                my + (3.5 if i % 2 else -3.5) * scale) for i in range(5)]
        for i in range(4):
            cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                    3.2 * scale, INK)


def party_hat(cx, cy, w, h, color, tilt=0):
    tip = (cx + tilt, cy - h)
    cv.poly([(cx - w / 2, cy), (cx + w / 2, cy), tip], color)
    for t in (0.35, 0.62):
        y = cy - h * t
        half = w / 2 * (1 - t)
        cxm = cx + tilt * t
        cv.line(cxm - half, y, cxm + half, y - h * 0.1, 5, WHITE)
    cv.circle(tip[0], tip[1], 8, WHITE)
    cv.ellipse(cx, cy, w / 2, 6, mix(color, BLACK, 0.18))


def arm(x1, y1, x2, y2, color, width=11):
    cv.line(x1, y1, x2, y2, width, color)
    cv.circle(x2, y2, width * 0.72, color)  # mitten hand


def shoe(cx, cy, color, flip=1):
    cv.ellipse(cx, cy, 17, 8, color)
    cv.rect(cx - 17, cy, 34, 5, color)
    cv.ellipse(cx + flip * 12, cy - 2, 8, 6, color)


def confetti(x, y, w, h, n, seed):
    rnd = seed
    for i in range(n):
        rnd = (rnd * 1103515245 + 12345) % 2147483648
        px = x + (rnd % 1000) / 1000 * w
        rnd = (rnd * 1103515245 + 12345) % 2147483648
        py = y + (rnd % 1000) / 1000 * h
        rnd = (rnd * 1103515245 + 12345) % 2147483648
        col = CONFETTI[rnd % len(CONFETTI)]
        kind = rnd % 3
        if kind == 0:
            cv.circle(px, py, 4.5, col)
        elif kind == 1:
            a = (rnd % 180) * math.pi / 180
            dx, dy = 8 * math.cos(a), 8 * math.sin(a)
            cv.line(px - dx, py - dy, px + dx, py + dy, 5, col)
        else:
            cv.poly([(px, py - 7), (px + 6, py + 5), (px - 6, py + 5)], col)


def music_note(x, y, scale, color):
    cv.ellipse(x, y, 10 * scale, 7.5 * scale, color)
    cv.line(x + 9 * scale, y - 2 * scale, x + 9 * scale,
            y - 34 * scale, 4 * scale, color)
    cv.poly([(x + 9 * scale, y - 34 * scale),
             (x + 24 * scale, y - 27 * scale),
             (x + 24 * scale, y - 14 * scale),
             (x + 9 * scale, y - 21 * scale)], color)


def sparkle(x, y, r, color=WHITE):
    cv.poly([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
             (x + r * 0.28, y + r * 0.28), (x, y + r),
             (x - r * 0.28, y + r * 0.28), (x - r, y),
             (x - r * 0.28, y - r * 0.28)], color)


# ---------------------------------------------------------------- scene
def background():
    cv.gradient_v(0, 0, 1024, 1024, NAVY_TOP, NAVY_BOT)
    # floor
    cv.rect(0, 918, 1024, 106, FLOOR)
    for i in range(6):
        cv.line(0, 936 + i * 17, 1024, 936 + i * 17, 2, FLOOR_LINE)
    cv.line(0, 918, 1024, 918, 3, C("#2c3866"))
    # window with moon, top-left
    cv.rrect(34, 66, 158, 214, 14, C("#2a3760"))
    cv.rrect(46, 78, 134, 190, 10, WINDOW)
    for sx, sy in [(70, 110), (150, 96), (96, 210), (162, 240), (66, 250)]:
        sparkle(sx, sy, 6, STAR)
    cv.circle(128, 138, 30, MOON)
    cv.circle(142, 128, 26, WINDOW)  # crescent bite
    cv.line(113, 78, 113, 268, 7, C("#2a3760"))
    cv.line(46, 173, 180, 173, 7, C("#2a3760"))
    cv.rrect(28, 272, 170, 12, 5, C("#2a3760"))
    # wall clock reading 3:00, below the window
    cx, cy = 112, 392
    cv.circle(cx, cy, 58, CLOCK_RIM)
    cv.circle(cx, cy, 49, CLOCK_FACE)
    for k in range(12):
        a = k * math.pi / 6
        r1 = 40 if k % 3 == 0 else 43
        cv.line(cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                cx + 46 * math.cos(a), cy + 46 * math.sin(a),
                4 if k % 3 == 0 else 2.5, INK)
    cv.line(cx, cy, cx, cy - 34, 6, INK)          # minute hand up
    cv.line(cx, cy, cx + 26, cy, 8, INK)          # hour hand on 3
    cv.circle(cx, cy, 6, KETCHUP)
    # warm halo spilling from the fridge onto the dark kitchen
    for r, a in [(580, 0.028), (500, 0.034), (425, 0.042), (355, 0.05)]:
        cv.ellipse_alpha(512, 520, r, r * 1.05, C("#ffca7a"), a)


def fridge_shell():
    # body + open door (right, angled toward viewer)
    cv.rrect(226, 84, 578, 852, 38, FRIDGE_DARK)
    cv.rrect(234, 92, 562, 836, 34, FRIDGE_OUT)
    cv.rrect(234, 92, 562, 26, 13, FRIDGE_EDGE)
    # cavity glow
    cv.rrect(264, 122, 502, 778, 24, GLOW_LO)
    cv.gradient_v(264, 122, 502, 778, GLOW_HI, GLOW_LO)
    # re-round the cavity corners over the gradient
    for cx, cy in [(288, 146), (742, 146), (288, 876), (742, 876)]:
        pass
    # bulb glow centre-top of cavity
    for r, a in [(300, 0.16), (215, 0.20), (140, 0.24)]:
        cv.ellipse_alpha(515, 210, r, r * 0.8, WHITE, a)
    cv.rrect(492, 122, 46, 20, 8, C("#ffe6a3"))
    cv.circle(515, 146, 13, C("#fff8e1"))
    sparkle(515, 146, 30, C("#fff2c4"))
    # side shading inside cavity
    cv.rect_alpha(264, 122, 26, 778, C("#d99a3d"), 0.35)
    cv.rect_alpha(740, 122, 26, 778, C("#d99a3d"), 0.35)
    # shelves
    for sy in (404, 698):
        cv.rect(264, sy, 502, 15, SHELF)
        cv.rect(264, sy + 15, 502, 7, SHELF_EDGE)
        cv.rect_alpha(264, sy + 22, 502, 20, C("#d99a3d"), 0.25)
    cv.rect(264, 884, 502, 16, SHELF_EDGE)  # cavity floor


def string_lights():
    # two swags of party lights across the top of the cavity
    for x0, x1, sag in [(276, 512, 46), (512, 754, 46)]:
        pts = []
        for i in range(41):
            t = i / 40
            x = x0 + (x1 - x0) * t
            y = 138 + sag * 4 * t * (1 - t)
            pts.append((x, y))
        for i in range(40):
            cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                    3, C("#7a5a20"))
        for i in range(1, 10):
            x, y = pts[i * 4]
            col = LIGHTS[i % len(LIGHTS)]
            cv.ellipse_alpha(x, y + 12, 17, 17, col, 0.30)
            cv.line(x, y, x, y + 7, 3.5, C("#7a5a20"))
            cv.circle(x, y + 13, 7.5, col)
            cv.circle(x - 2.5, y + 10, 2.4, WHITE)
    # bunting under the first shelf
    cols = CONFETTI
    for i in range(9):
        x = 292 + i * 52
        y = 432 + 14 * math.sin(i / 8 * math.pi)
        cv.poly([(x, y), (x + 40, y + 4), (x + 20, y + 38)],
                cols[i % len(cols)])


def disco_ball(cx, cy, r):
    cv.line(cx, 128, cx, cy - r, 3, C("#7a5a20"))
    cv.circle(cx, cy, r, C("#b9c6e4"))
    for i, t in enumerate((-0.66, -0.33, 0, 0.33, 0.66)):
        wdt = r * math.sqrt(1 - t * t)
        cv.line(cx - wdt, cy + t * r, cx + wdt, cy + t * r, 3,
                C("#8494bd"))
        cv.line(cx + t * r, cy - wdt, cx + t * r, cy + wdt, 3,
                C("#8494bd"))
    for dx, dy in [(-18, -14), (12, -22), (20, 8), (-8, 16), (2, -4)]:
        cv.circle(cx + dx, cy + dy, 6, WHITE)
    sparkle(cx - r - 16, cy - 10, 13, C("#ffe9a8"))
    sparkle(cx + r + 18, cy + 16, 10, C("#ffe9a8"))
    sparkle(cx + 6, cy - r - 18, 9, WHITE)


# ------------------------------------------------------------- characters
def cheese(cx, base):
    shadow(cx, base + 4, 88)
    # wedge body, tip pointing right-down, dancing lean
    cv.poly([(cx - 88, base), (cx - 88, base - 168),
             (cx + 92, base - 26), (cx + 92, base)], CHEESE)
    cv.poly([(cx - 88, base - 168), (cx - 58, base - 192),
             (cx + 92, base - 52), (cx + 92, base - 26)], CHEESE_DARK)
    cv.poly([(cx - 88, base), (cx - 88, base - 168),
             (cx - 58, base - 192), (cx - 58, base - 24),
             (cx - 58, base)], mix(CHEESE, CHEESE_DARK, 0.45))
    for hx, hy, hr in [(-52, -52, 15), (6, -38, 11), (52, -20, 8),
                       (-30, -108, 10)]:
        cv.circle(cx + hx, base + hy, hr, CHEESE_DARK)
        cv.circle(cx + hx, base + hy - 3, hr - 3,
                  mix(CHEESE, CHEESE_DARK, 0.55))
    # arms: one up waving, one holding a tiny cup that is spilling
    arm(cx - 84, base - 96, cx - 128, base - 168, CHEESE_DARK)
    arm(cx + 60, base - 70, cx + 118, base - 108, CHEESE_DARK)
    cv.poly([(cx + 106, base - 132), (cx + 140, base - 132),
             (cx + 134, base - 100), (cx + 112, base - 100)], WHITE)
    cv.rect(cx + 106, base - 132, 34, 8, C("#ff5964"))
    for dx, dy in [(148, -116), (158, -96), (150, -74)]:
        cv.circle(cx + dx, base + dy, 5, C("#ff5964"))
    # sunglasses pushed up on the forehead
    for sgn in (-1, 1):
        cv.rrect(cx - 6 + sgn * 30 - 24, base - 190, 48, 30, 12, INK)
        cv.line(cx - 6 + sgn * 30 - 14, base - 184, cx - 6 + sgn * 30 + 4,
                base - 166, 5, C("#5a6f99"))
    cv.line(cx - 14, base - 178, cx + 2, base - 178, 6, INK)
    face(cx - 6, base - 128, 1.05, mouth="grin")
    shoe(cx - 52, base + 2, C("#3ec1d3"), -1)
    shoe(cx + 46, base - 12, C("#3ec1d3"), 1)  # mid-kick


def ketchup(cx, base):
    shadow(cx, base + 4, 62)
    arm(cx - 44, base - 120, cx - 96, base - 196, KETCHUP_DARK)
    arm(cx + 44, base - 120, cx + 92, base - 176, KETCHUP_DARK)
    # bottle body + shoulders + neck + cap
    cv.rrect(cx - 52, base - 196, 104, 196, 30, KETCHUP)
    cv.poly([(cx - 52, base - 176), (cx + 52, base - 176),
             (cx + 24, base - 228), (cx - 24, base - 228)], KETCHUP)
    cv.rect(cx - 24, base - 248, 48, 24, KETCHUP)
    cv.rrect(cx - 27, base - 276, 54, 32, 8, CREAM)
    cv.rect(cx - 27, base - 252, 54, 7, KETCHUP_DARK)
    cv.rect_alpha(cx - 40, base - 190, 16, 176, WHITE, 0.28)
    # label
    cv.rrect(cx - 52, base - 118, 104, 74, 10, CREAM)
    cv.circle(cx, base - 96, 17, KETCHUP)
    cv.poly([(cx - 4, base - 116), (cx + 10, base - 124),
             (cx + 2, base - 108)], LEAF)
    # bowtie under the chin, just above the label
    cv.poly([(cx, base - 128), (cx - 28, base - 141),
             (cx - 28, base - 115)], C("#2ec4b6"))
    cv.poly([(cx, base - 128), (cx + 28, base - 141),
             (cx + 28, base - 115)], C("#2ec4b6"))
    cv.circle(cx, base - 128, 7.5, C("#1f8a7d"))
    party_hat(cx + 8, base - 272, 52, 62, C("#3ec1d3"), tilt=12)
    face(cx, base - 158, 1.0, mouth="o")
    shoe(cx - 34, base + 2, INK, -1)
    shoe(cx + 38, base - 16, INK, 1)


def pickle_jar(cx, base):
    shadow(cx, base + 4, 56)
    arm(cx - 46, base - 92, cx - 88, base - 150, PICKLE_DARK, 10)
    # glass jar, then the pickles visible inside it
    cv.rrect(cx - 54, base - 156, 108, 156, 16, JAR_GLASS)
    for dx, tilt in [(-27, -8), (0, 4), (27, 10)]:
        cv.rrect(cx + dx - 14, base - 140, 28, 134, 14, PICKLE)
        cv.rrect(cx + dx - 14, base - 140, 11, 134, 5, PICKLE_DARK)
        for dy in (-112, -78, -44):
            cv.circle(cx + dx + tilt // 3, base + dy, 3.5, PICKLE_DARK)
    cv.rect_alpha(cx - 54, base - 156, 108, 156, WHITE, 0.16)
    cv.rect_alpha(cx - 44, base - 148, 14, 140, WHITE, 0.45)
    cv.line(cx - 54, base - 140, cx - 54, base - 16, 5,
            mix(JAR_GLASS, PICKLE_DARK, 0.45))
    cv.line(cx + 54, base - 140, cx + 54, base - 16, 5,
            mix(JAR_GLASS, PICKLE_DARK, 0.45))
    cv.rrect(cx - 58, base - 182, 116, 30, 8, LID)
    cv.rect(cx - 58, base - 160, 116, 6, mix(LID, BLACK, 0.25))
    party_hat(cx - 16, base - 180, 46, 54, C("#ff8fab"), tilt=-10)
    face(cx, base - 96, 0.9, mouth="wobble")
    shoe(cx - 30, base + 2, C("#ff5964"), -1)
    shoe(cx + 32, base + 2, C("#ff5964"), 1)


def milk(cx, base):
    """The hero: caught centre-stage, arms up, one foot kicked out."""
    shadow(cx, base + 6, 104)
    # legs mid-dance
    cv.line(cx - 34, base - 26, cx - 44, base - 2, 15, MILK_DARK)
    cv.line(cx + 34, base - 26, cx + 74, base - 40, 15, MILK_DARK)
    shoe(cx - 48, base + 2, C("#ff5964"), -1)
    shoe(cx + 88, base - 38, C("#ff5964"), 1)
    # arms thrown up
    arm(cx - 78, base - 196, cx - 138, base - 292, MILK_DARK, 14)
    arm(cx + 78, base - 196, cx + 132, base - 268, MILK_DARK, 14)
    # carton body
    cv.rrect(cx - 84, base - 252, 168, 232, 14, MILK_BODY)
    cv.rect_alpha(cx + 52, base - 252, 32, 232, MILK_BLUE, 0.18)
    # gable top
    cv.poly([(cx - 84, base - 252), (cx + 84, base - 252),
             (cx + 40, base - 312), (cx - 40, base - 312)], MILK_BLUE)
    cv.poly([(cx - 40, base - 312), (cx + 40, base - 312),
             (cx + 40, base - 330), (cx - 40, base - 330)], MILK_DARK)
    cv.line(cx - 84, base - 252, cx - 40, base - 312, 5, MILK_DARK)
    cv.line(cx + 84, base - 252, cx + 40, base - 312, 5, MILK_DARK)
    # label band + cow spot badge
    cv.rect(cx - 84, base - 96, 168, 58, MILK_BLUE)
    cv.circle(cx, base - 67, 24, WHITE)
    cv.circle(cx - 8, base - 74, 8, INK)
    cv.circle(cx + 10, base - 60, 6, INK)
    cv.circle(cx + 2, base - 80, 4.5, INK)
    for dx in (-58, 58):
        cv.circle(cx + dx, base - 67, 7, WHITE)
    # party hat perched on the gable slope
    party_hat(cx - 48, base - 292, 56, 72, C("#ffd23f"), tilt=-14)
    # party blower frozen mid-toot, drooping
    cv.line(cx + 16, base - 150, cx + 62, base - 134, 9, C("#ff5964"))
    cv.poly([(cx + 62, base - 146), (cx + 90, base - 130),
             (cx + 60, base - 120)], C("#ffd23f"))
    face(cx, base - 176, 1.35, mouth="o")
    # sweat drops of panic
    for dx, dy in [(-104, -268), (108, -240)]:
        cv.poly([(cx + dx, base + dy - 14), (cx + dx + 8, base + dy + 6),
                 (cx + dx - 8, base + dy + 6)], C("#7fd4f7"))
        cv.circle(cx + dx, base + dy + 6, 8, C("#7fd4f7"))


def carrot(cx, base):
    shadow(cx, base + 4, 52)
    arm(cx - 34, base - 140, cx - 84, base - 204, CARROT_DARK, 10)
    arm(cx + 30, base - 128, cx + 78, base - 84, CARROT_DARK, 10)
    # tapered body, tip down, leaning into the dance
    cv.poly([(cx - 44, base - 216), (cx + 44, base - 216),
             (cx + 10, base - 18), (cx - 6, base - 18)], CARROT)
    cv.ellipse(cx, base - 216, 44, 13, mix(CARROT, WHITE, 0.18))
    for dy, wdt in [(-176, 34), (-132, 27), (-90, 20), (-52, 13)]:
        cv.line(cx - wdt, base + dy, cx + wdt - 8, base + dy + 7, 6,
                CARROT_DARK)
    # leafy top
    for dx, dy, ln in [(-26, -262, 58), (0, -282, 74), (26, -260, 56)]:
        cv.line(cx + dx // 3, base - 222, cx + dx, base + dy, 13, LEAF)
        cv.ellipse(cx + dx, base + dy, 13, 20, LEAF)
        cv.ellipse(cx + dx - 4, base + dy - 5, 6, 11, LEAF_DARK)
    party_hat(cx - 34, base - 232, 44, 56, C("#95d65c"), tilt=-16)
    face(cx, base - 168, 0.95, mouth="grin")
    shoe(cx - 22, base - 8, C("#7b5ea7"), -1)
    shoe(cx + 30, base + 2, C("#7b5ea7"), 1)


def cake(cx, base):
    shadow(cx, base + 4, 84)
    arm(cx - 58, base - 92, cx - 108, base - 150, CAKE_DARK, 10)
    arm(cx + 62, base - 84, cx + 112, base - 128, CAKE_DARK, 10)
    # slice: layered wedge on a plate
    cv.ellipse(cx, base - 6, 96, 16, WHITE)
    cv.ellipse(cx, base - 10, 96, 15, C("#dfe7f5"))
    cv.poly([(cx - 78, base - 14), (cx + 80, base - 14),
             (cx + 80, base - 150), (cx - 78, base - 66)], CREAM)
    cv.poly([(cx - 78, base - 14), (cx + 80, base - 14),
             (cx + 80, base - 52), (cx - 78, base - 30)], CAKE_PINK)
    cv.poly([(cx - 78, base - 66), (cx + 80, base - 150),
             (cx + 80, base - 118), (cx - 78, base - 40)], CAKE_PINK)
    # frosting drips down the tall side
    for dx, ln in [(58, 34), (76, 52)]:
        cv.rrect(cx + dx - 9, base - 150, 18, ln, 9, CAKE_PINK)
    cv.poly([(cx - 78, base - 66), (cx + 80, base - 150),
             (cx + 80, base - 164), (cx - 78, base - 80)],
            mix(CAKE_PINK, WHITE, 0.25))
    # cherry + sparkler on top
    cv.circle(cx + 52, base - 160, 17, CHERRY)
    cv.circle(cx + 46, base - 166, 5.5, WHITE)
    cv.arc(cx + 52, base - 174, 16, math.radians(270),
           math.radians(360), 4, LEAF_DARK)
    cv.line(cx - 6, base - 118, cx - 22, base - 176, 5, C("#8a6642"))
    sparkle(cx - 24, base - 186, 17, C("#ffd23f"))
    sparkle(cx - 44, base - 166, 9, C("#ffb627"))
    sparkle(cx - 4, base - 204, 8, WHITE)
    face(cx + 6, base - 86, 0.95, mouth="o")
    shoe(cx - 44, base + 4, C("#3ec1d3"), -1)
    shoe(cx + 52, base + 4, C("#3ec1d3"), 1)


def eggs(cx, base):
    shadow(cx, base + 6, 150)
    # carton
    cv.poly([(cx - 158, base - 62), (cx + 158, base - 62),
             (cx + 138, base), (cx - 138, base)], CARTON)
    cv.rect(cx - 158, base - 74, 316, 16, CARTON_DARK)
    for i in range(5):
        x = cx - 126 + i * 63
        cv.poly([(x, base - 58), (x + 30, base - 58),
                 (x + 22, base - 8), (x + 8, base - 8)], CARTON_DARK)
    # four eggs mid-bounce, each with its own tiny party gear
    gears = ["hat", "bow", "hat", "shades"]
    for i in range(4):
        x = cx - 112 + i * 75
        bounce = (0, -16, -6, -22)[i]
        y = base - 118 + bounce
        if i in (0, 3):
            arm(x - 30, y + 6, x - 62, y - 34, EGG_SHADE, 9)
        if i in (1, 2):
            arm(x + 30, y + 6, x + 60, y - 40, EGG_SHADE, 9)
        cv.ellipse(x, y, 36, 46, EGG)
        cv.ellipse_alpha(x + 16, y + 8, 17, 34, EGG_SHADE, 0.55)
        face(x, y - 8, 0.62, mouth=("o", "grin", "o", "wobble")[i],
             brows=False)
        g = gears[i]
        if g == "hat":
            party_hat(x + 6, y - 40, 40, 48,
                      CONFETTI[i * 2 % len(CONFETTI)], tilt=10)
        elif g == "bow":
            cv.poly([(x, y - 44), (x - 24, y - 56), (x - 24, y - 32)],
                    C("#ff5964"))
            cv.poly([(x, y - 44), (x + 24, y - 56), (x + 24, y - 32)],
                    C("#ff5964"))
            cv.circle(x, y - 44, 7, C("#d93a2b"))
        else:
            for sgn in (-1, 1):
                cv.rrect(x + sgn * 17 - 15, y - 52, 30, 19, 8, INK)
            cv.line(x - 4, y - 44, x + 4, y - 44, 5, INK)


def sodas(cx, base):
    for dx, col, dark, h in [(-52, SODA_TEAL, C("#1f8a7d"), 150),
                             (44, SODA_PURPLE, C("#5b4380"), 168)]:
        x = cx + dx
        shadow(x, base + 4, 44)
        arm(x - 34, base - h + 56, x - 74, base - h - 6, dark, 9)
        cv.rrect(x - 38, base - h, 76, h, 12, col)
        cv.ellipse(x, base - h + 4, 38, 10, mix(col, WHITE, 0.35))
        cv.ellipse(x, base - h + 4, 20, 6, mix(col, WHITE, 0.55))
        cv.rect(x - 38, base - h + 44, 76, 30, WHITE)
        cv.circle(x, base - h + 59, 11, col)
        cv.rect_alpha(x - 30, base - h + 8, 13, h - 16, WHITE, 0.30)
        # bendy straw
        cv.line(x + 12, base - h, x + 26, base - h - 44, 9,
                C("#ff5964"))
        cv.line(x + 26, base - h - 44, x + 52, base - h - 52, 9,
                C("#ff5964"))
        face(x, base - h + 104, 0.72, mouth="grin", brows=False)
        shoe(x - 22, base + 2, WHITE, -1)
        shoe(x + 26, base - 10, WHITE, 1)


def leftovers(cx, base):
    # a tub of leftovers wearing the lid as a hat, far left bottom
    shadow(cx, base + 4, 66)
    arm(cx - 52, base - 66, cx - 96, base - 118, C("#7a8aa8"), 10)
    cv.rrect(cx - 62, base - 118, 124, 118, 14, C("#dfe7f5"))
    cv.rect_alpha(cx - 62, base - 118, 124, 40, C("#f2b879"), 0.8)
    cv.rect(cx - 62, base - 82, 124, 8, C("#b9c6e4"))
    cv.rrect(cx - 68, base - 138, 136, 24, 10, C("#3ec1d3"))
    party_hat(cx + 26, base - 134, 42, 50, C("#ff5964"), tilt=14)
    face(cx, base - 52, 0.85, mouth="wobble")
    shoe(cx - 36, base + 2, C("#ffd23f"), -1)
    shoe(cx + 40, base + 2, C("#ffd23f"), 1)


def door_and_hand():
    # open door panel angled out on the right
    cv.poly([(796, 104), (952, 168), (952, 872), (796, 928)], FRIDGE_DARK)
    cv.poly([(806, 122), (938, 180), (938, 856), (806, 908)], DOOR_IN)
    # door shelves with jars, squashed by perspective
    for sy in (330, 540, 748):
        cv.poly([(814, sy), (930, sy - 26), (930, sy - 8),
                 (814, sy + 18)], DOOR_SHELF)
    jars = [(848, 330, C("#ff8fab")), (898, 318, C("#ffd23f")),
            (848, 540, C("#95d65c")), (900, 528, C("#ff5964")),
            (850, 748, C("#3ec1d3")), (902, 736, C("#b388ff"))]
    for jx, jy, col in jars:
        cv.rrect(jx - 20, jy - 74, 40, 74, 9, col)
        cv.rrect(jx - 22, jy - 90, 44, 18, 6, CREAM)
        cv.rect_alpha(jx - 14, jy - 66, 9, 58, WHITE, 0.4)
    # egg tray on the top door shelf
    for i in range(3):
        cv.ellipse(838 + i * 34, 238 - i * 4, 15, 19, EGG)
    cv.poly([(812, 252), (930, 230), (930, 246), (812, 268)], DOOR_SHELF)
    # a hand gripping the door edge -- the one who caught them
    hx, hy = 946, 640
    cv.ellipse(hx + 26, hy + 66, 52, 74, C("#e8a87c"))       # palm/back
    for i, fy in enumerate((-58, -20, 18, 54)):               # fingers
        cv.rrect(hx - 30, hy + fy - 15, 62, 30, 15, C("#f0b98e"))
        cv.ellipse(hx - 28, hy + fy, 12, 14, C("#f6c9a3"))
    cv.rrect(hx - 6, hy + 96, 58, 34, 16, C("#e8a87c"))       # thumb side
    cv.poly([(952, 700), (1024, 736), (1024, 1024), (952, 1024)],
            C("#2c3866"))                                     # pyjama sleeve
    cv.poly([(952, 700), (1024, 736), (1024, 792), (952, 758)],
            C("#3a4a80"))
    for sx, sy in [(982, 830), (1006, 900), (976, 960)]:
        sparkle(sx, sy, 9, C("#ffd23f"))


def cat():
    # silhouette cat sitting in the light spill, watching the show
    cx, base = 128, 946
    cv.ellipse(cx, base - 52, 52, 58, CAT)                    # body
    cv.circle(cx + 6, base - 128, 38, CAT)                    # head
    cv.poly([(cx - 26, base - 152), (cx - 34, base - 196),
             (cx - 2, base - 164)], CAT)                      # ears
    cv.poly([(cx + 16, base - 166), (cx + 38, base - 198),
             (cx + 42, base - 150)], CAT)
    cv.arc(cx - 52, base - 30, 44, math.radians(300),
           math.radians(430), 15, CAT)                        # tail curl
    cv.ellipse(cx + 34, base - 8, 30, 12, CAT)                # front paws
    for dx in (-14, 20):                                      # glowing eyes
        cv.ellipse(cx + 6 + dx, base - 132, 6.5, 9, C("#ffd23f"))
        cv.ellipse(cx + 6 + dx, base - 132, 2.2, 7, BLACK)
    # rim light from the fridge on the cat's right side
    cv.arc(cx + 6, base - 128, 37, math.radians(-70),
           math.radians(50), 5, C("#ffca7a"))
    cv.arc(cx, base - 52, 51, math.radians(-60),
           math.radians(40), 5, C("#ffca7a"))


def foreground():
    # light spill trapezoid on the floor
    cv.poly_alpha([(300, 936), (760, 936), (880, 1024), (180, 1024)],
                  C("#ffca7a"), 0.20)
    cv.poly_alpha([(380, 936), (700, 936), (780, 1024), (290, 1024)],
                  C("#ffd98c"), 0.16)
    # a dropped party cup and confetti trail on the floor
    cv.poly([(618, 972), (652, 966), (646, 992), (622, 996)], WHITE)
    cv.line(618, 972, 652, 966, 7, C("#ff5964"))
    cv.ellipse_alpha(588, 990, 34, 8, C("#ff5964"), 0.55)
    confetti(240, 944, 560, 66, 26, 987654)


def render():
    background()
    fridge_shell()
    string_lights()
    disco_ball(496, 244, 40)
    # top shelf row (base = shelf top 404)
    cheese(402, 404)
    ketchup(612, 404)
    pickle_jar(716, 404)
    # middle shelf row (base = 698)
    carrot(372, 698)
    milk(532, 698)
    cake(688, 698)
    # bottom row (base = cavity floor 884)
    leftovers(348, 884)
    eggs(528, 884)
    sodas(712, 884)
    # party debris inside the cavity
    confetti(284, 150, 460, 700, 72, 1234567)
    music_note(330, 262, 1.0, C("#7a4a9e"))
    music_note(706, 300, 0.85, C("#c9184a"))
    music_note(300, 560, 0.8, C("#1f8a7d"))
    music_note(736, 512, 0.95, C("#e08e00"))
    sparkle(316, 196, 12, C("#ffe9a8"))
    sparkle(730, 196, 10, WHITE)
    sparkle(452, 470, 9, C("#ffe9a8"))
    door_and_hand()
    cat()
    foreground()
    return downsample()


def downsample():
    src, out = cv.buf, bytearray(OUT * OUT * 3)
    stride = W * 3
    for y in range(OUT):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * OUT * 3
        for x in range(OUT):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3]) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1]
                          + src[j + 4]) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2]
                          + src[j + 5]) >> 2
            o += 3
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    row = OUT * 3
    for y in range(OUT):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    rgb = render()
    if len(sys.argv) > 1:
        target = sys.argv[1]
        os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    else:
        try:
            os.makedirs("/output", exist_ok=True)
            target = "/output/entry.png"
        except OSError:
            os.makedirs("output", exist_ok=True)
            target = os.path.join("output", "entry.png")
    size = write_png(target, rgb)
    print(f"wrote {target} {OUT}x{OUT} {size} bytes")


if __name__ == "__main__":
    main()
