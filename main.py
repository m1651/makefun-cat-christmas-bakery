#!/usr/bin/env python3
"""A Cat Secretly Running a Christmas Bakery.

Pure standard-library raster illustration: a small supersampled canvas
(span-filled shapes), box downscale, and a zlib/struct PNG encoder.
Writes one 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import random
import struct
import zlib

SIZE = 1024          # logical/output size
SS = 2               # supersampling factor for smooth edges
W = SIZE * SS

# ---------------------------------------------------------------- palette
INK = (62, 36, 28)          # warm dark brown outlines
TEAL_D = (16, 56, 50)
TEAL = (23, 79, 69)
TEAL_L = (38, 104, 90)
CREAM = (252, 240, 214)
CREAM_D = (238, 216, 176)
GOLD = (240, 183, 84)
RED = (190, 52, 48)
RED_D = (146, 36, 38)
GREEN = (46, 112, 62)
GREEN_D = (30, 82, 46)
GREEN_L = (84, 148, 84)
WOOD = (146, 92, 54)
WOOD_D = (104, 62, 36)
WOOD_L = (196, 140, 88)
CAT = (238, 148, 62)        # ginger tabby
CAT_D = (204, 108, 40)
CAT_L = (252, 196, 124)
PINK = (244, 150, 150)
NIGHT = (24, 42, 84)
NIGHT_L = (52, 84, 138)
SNOW = (240, 248, 255)
GINGER = (166, 102, 52)
GINGER_D = (128, 74, 36)
WHITE = (255, 252, 244)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.buf = bytearray(W * W * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self._span(yy, x0, x1, color)

    def gradient_rect(self, x, y, w, h, top, bottom):
        for i in range(int(h)):
            t = i / max(1, h - 1)
            self.rect(x, y + i, w, 1.05, lerp(top, bottom, t))

    def rrect(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color)

    def ellipse(self, cx, cy, rx, ry, color):
        if rx <= 0 or ry <= 0:
            return
        y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, pts, color):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), color)

    def line(self, x1, y1, x2, y2, w, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, color)

    def curve(self, p0, p1, p2, w, color):
        steps = 60
        prev = p0
        for i in range(1, steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            self.line(prev[0], prev[1], x, y, w, color)
            prev = (x, y)

    def arc(self, cx, cy, rx, ry, a0, a1, w, color):
        steps = max(8, int(abs(a1 - a0) * 40))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], w, color)
            prev = p

    def blend_rect(self, x, y, w, h, color, alpha):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS), int((y + h) * SS)
        buf = self.buf
        ia = 1.0 - alpha
        for yy in range(max(0, y0), min(W, y1)):
            i = (yy * W + max(0, x0)) * 3
            for _ in range(max(0, x0), min(W, x1)):
                buf[i] = int(buf[i] * ia + color[0] * alpha)
                buf[i + 1] = int(buf[i + 1] * ia + color[1] * alpha)
                buf[i + 2] = int(buf[i + 2] * ia + color[2] * alpha)
                i += 3

    def glow(self, cx, cy, rx, ry, color, base, layers=64):
        """Soft radial glow approximated with concentric lerped ellipses."""
        for i in range(layers, 0, -1):
            t = i / layers
            c = lerp(color, base, t ** 1.25)
            self.ellipse(cx, cy, rx * t, ry * t, c)


# ---------------------------------------------------------------- text
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(cv, s, cx, y, scale, color):
    x = cx - text_width(s, scale) / 2
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.rect(x + col * scale, y + row * scale,
                            scale * 0.92, scale * 0.92, color)
        x += 6 * scale


# ---------------------------------------------------------------- helpers
def gingerbread_man(cv, cx, cy, s):
    """Little gingerbread figure, s = overall height."""
    cv.line(cx - s * 0.30, cy - s * 0.05, cx + s * 0.30, cy - s * 0.05,
            s * 0.20, GINGER)                                   # arms
    cv.line(cx - s * 0.10, cy + s * 0.12, cx - s * 0.20, cy + s * 0.46,
            s * 0.20, GINGER)                                   # legs
    cv.line(cx + s * 0.10, cy + s * 0.12, cx + s * 0.20, cy + s * 0.46,
            s * 0.20, GINGER)
    cv.rrect(cx - s * 0.17, cy - s * 0.16, s * 0.34, s * 0.42, s * 0.14, GINGER)
    cv.circle(cx, cy - s * 0.34, s * 0.19, GINGER)              # head
    cv.circle(cx - s * 0.07, cy - s * 0.38, s * 0.028, WHITE)   # eyes
    cv.circle(cx + s * 0.07, cy - s * 0.38, s * 0.028, WHITE)
    cv.arc(cx, cy - s * 0.33, s * 0.08, s * 0.06, 0.3, math.pi - 0.3,
           s * 0.03, WHITE)                                     # smile
    for i, c in enumerate((RED, GREEN_L, GOLD)):                # buttons
        cv.circle(cx, cy - s * 0.04 + i * s * 0.11, s * 0.035, c)
    for sx in (-1, 1):                                          # icing cuffs
        cv.circle(cx + sx * s * 0.30, cy - s * 0.05, s * 0.05, WHITE)
        cv.circle(cx + sx * s * 0.20, cy + s * 0.46, s * 0.05, WHITE)


def mince_pie(cv, cx, cy, r):
    cv.ellipse(cx, cy + r * 0.18, r, r * 0.62, GINGER_D)        # tin shadow
    cv.ellipse(cx, cy, r, r * 0.66, (214, 158, 92))             # crust
    for i in range(12):                                         # crimped edge
        a = i / 12 * 2 * math.pi
        cv.circle(cx + r * 0.92 * math.cos(a), cy + r * 0.60 * math.sin(a),
                  r * 0.13, (226, 176, 108))
    cv.ellipse(cx, cy, r * 0.72, r * 0.46, (150, 84, 44))       # filling top
    for dx, dy in ((-0.3, -0.1), (0.25, 0.12), (0.05, -0.22), (-0.1, 0.2)):
        cv.circle(cx + dx * r, cy + dy * r, r * 0.09, (110, 52, 40))
    cv.circle(cx, cy - r * 0.05, r * 0.10, SNOW)                # sugar dust


def cupcake(cv, cx, cy, s, frosting):
    cv.poly([(cx - s * 0.42, cy), (cx + s * 0.42, cy),
             (cx + s * 0.30, cy + s * 0.62), (cx - s * 0.30, cy + s * 0.62)],
            (196, 84, 84))
    for dx in (-0.22, 0.0, 0.22):
        cv.line(cx + dx * s, cy + s * 0.06, cx + dx * s * 0.8,
                cy + s * 0.56, s * 0.05, RED_D)
    cv.ellipse(cx, cy - s * 0.08, s * 0.46, s * 0.30, frosting)
    cv.ellipse(cx, cy - s * 0.34, s * 0.32, s * 0.24, frosting)
    cv.circle(cx, cy - s * 0.58, s * 0.13, RED)                 # cherry
    cv.circle(cx - s * 0.04, cy - s * 0.62, s * 0.04, SNOW)


def jar(cv, cx, cy, w, h, fill, lid):
    cv.rrect(cx - w / 2, cy - h, w, h, 8, (226, 238, 238))
    cv.rrect(cx - w / 2 + 4, cy - h * 0.72, w - 8, h * 0.68, 6, fill)
    cv.rrect(cx - w / 2 - 2, cy - h - 10, w + 4, 14, 5, lid)
    cv.rect(cx - w / 2 + 7, cy - h + 12, 6, h - 26, SNOW)


def paw_print(cv, cx, cy, s, color):
    cv.ellipse(cx, cy, s * 0.52, s * 0.42, color)
    for dx, dy in ((-0.55, -0.42), (-0.19, -0.62), (0.19, -0.62), (0.55, -0.42)):
        cv.ellipse(cx + dx * s, cy + dy * s, s * 0.17, s * 0.23, color)


def wreath(cv, cx, cy, r):
    rng = random.Random(7)
    for i in range(46):
        a = i / 46 * 2 * math.pi
        rr = r * (0.86 + 0.16 * rng.random())
        cv.circle(cx + rr * math.cos(a), cy + rr * math.sin(a),
                  r * 0.30, GREEN_D if i % 2 else GREEN)
    for i in range(30):
        a = i / 30 * 2 * math.pi + 0.1
        cv.circle(cx + r * 0.92 * math.cos(a), cy + r * 0.92 * math.sin(a),
                  r * 0.20, GREEN_L if i % 3 == 0 else GREEN)
    for i in range(11):                                         # berries
        a = i / 11 * 2 * math.pi + 0.4
        cv.circle(cx + r * 0.95 * math.cos(a), cy + r * 0.95 * math.sin(a),
                  r * 0.09, RED)
        cv.circle(cx + r * 0.95 * math.cos(a) - 2,
                  cy + r * 0.95 * math.sin(a) - 2, r * 0.03, SNOW)
    # bow at the bottom
    bx, by = cx, cy + r * 1.02
    cv.poly([(bx, by), (bx - r * 0.42, by - r * 0.22),
             (bx - r * 0.40, by + r * 0.24)], RED)
    cv.poly([(bx, by), (bx + r * 0.42, by - r * 0.22),
             (bx + r * 0.40, by + r * 0.24)], RED)
    cv.circle(bx, by, r * 0.14, RED_D)
    cv.line(bx - 4, by + 6, bx - r * 0.22, by + r * 0.52, r * 0.16, RED)
    cv.line(bx + 4, by + 6, bx + r * 0.22, by + r * 0.52, r * 0.16, RED)


def bulb(cv, x, y, color):
    cv.glow(x, y + 8, 19, 19, lerp(color, CREAM, 0.55), TEAL, layers=16)
    cv.rect(x - 3, y - 6, 6, 8, INK)
    cv.ellipse(x, y + 9, 7, 10, color)
    cv.circle(x - 3, y + 5, 3, SNOW)


def stocking(cv, x, y, color):
    cv.poly([(x, y), (x + 44, y), (x + 44, y + 62),
             (x + 78, y + 88), (x + 72, y + 118), (x + 34, y + 116),
             (x, y + 96)], color)
    cv.rrect(x - 4, y - 8, 52, 20, 8, CREAM)
    cv.circle(x + 22, y + 44, 9, SNOW)
    cv.circle(x + 22, y + 44, 4, GOLD)
    cv.ellipse(x + 58, y + 102, 17, 13, CREAM)


# ---------------------------------------------------------------- scene
def draw_scene(cv):
    rng = random.Random(20261223)

    # --- wall + floor -------------------------------------------------
    cv.gradient_rect(0, 0, SIZE, 900, TEAL, TEAL_D)
    for _ in range(90):                       # faint wallpaper stars
        x, y = rng.uniform(10, 1014), rng.uniform(10, 700)
        cv.circle(x, y, 2.2, TEAL_L)
    cv.gradient_rect(0, 892, SIZE, 132, (150, 96, 58), (112, 68, 40))
    for i in range(7):                        # floor planks
        cv.line(0, 906 + i * 19, SIZE, 906 + i * 19, 3, WOOD_D)
    for i in range(9):
        cv.line(i * 128 + 40, 892, i * 128 - 30, 1024, 3, (124, 78, 46))

    # warm halo behind the cat (deliberate focal lighting)
    cv.glow(512, 470, 360, 380, (252, 204, 138), TEAL)

    # --- hanging sign: MEOW BAKERY ------------------------------------
    cv.line(392, 0, 420, 44, 5, INK)
    cv.line(632, 0, 604, 44, 5, INK)
    cv.rrect(322, 42, 380, 66, 16, WOOD_D)
    cv.rrect(330, 50, 364, 50, 12, CREAM)
    draw_text(cv, "MEOW BAKERY", 512, 63, 3.4, RED_D)
    for sx in (348, 676):
        cv.circle(sx, 75, 7, GOLD)

    # --- snowy window (left) ------------------------------------------
    cv.rrect(48, 128, 296, 352, 26, WOOD_D)
    cv.rrect(62, 142, 268, 324, 18, NIGHT)
    cv.gradient_rect(70, 150, 252, 308, NIGHT_L, NIGHT)
    cv.circle(268, 206, 30, (250, 238, 196))          # moon
    cv.circle(254, 196, 26, NIGHT_L)
    for _ in range(46):                               # stars + snow
        cv.circle(rng.uniform(76, 316), rng.uniform(156, 380),
                  rng.uniform(1.6, 3.6), SNOW)
    # rooftops silhouette with lit windows
    cv.poly([(62, 466), (62, 402), (130, 366), (196, 402), (196, 466)], (18, 30, 62))
    cv.poly([(180, 466), (180, 416), (258, 380), (330, 416), (330, 466)], (14, 24, 52))
    cv.rect(62, 440, 268, 26, SNOW)
    for wx, wy in ((104, 416), (150, 428), (228, 428), (282, 416)):
        cv.rect(wx, wy, 13, 16, GOLD)
    for _ in range(60):                               # falling snow, denser
        cv.circle(rng.uniform(70, 322), rng.uniform(150, 452),
                  rng.uniform(2.0, 4.4), SNOW)
    cv.rect(188, 142, 12, 324, WOOD_D)                 # muntins
    cv.rect(62, 296, 268, 12, WOOD_D)
    cv.rrect(40, 472, 312, 22, 8, WOOD)               # sill + snow
    cv.rrect(46, 464, 300, 16, 8, SNOW)
    # CLOSED sign hanging in the window: the humans are away
    cv.line(150, 308, 138, 356, 3.5, INK)
    cv.line(242, 308, 254, 356, 3.5, INK)
    cv.rrect(112, 354, 168, 54, 10, WOOD_D)
    cv.rrect(119, 361, 154, 40, 8, CREAM)
    draw_text(cv, "CLOSED", 196, 370, 3.2, RED_D)
    wreath(cv, 196, 222, 52)                          # wreath on the window

    # --- shelves (right) ----------------------------------------------
    for sy in (252, 384, 516):
        cv.rrect(688, sy, 284, 16, 6, WOOD_D)
        cv.rrect(688, sy, 284, 7, 3, WOOD_L)
        cv.poly([(706, sy + 16), (722, sy + 16), (706, sy + 40)], WOOD_D)
        cv.poly([(940, sy + 16), (956, sy + 16), (956, sy + 40)], WOOD_D)
    jar(cv, 736, 252, 52, 78, RED, GOLD)
    jar(cv, 806, 252, 46, 64, (240, 200, 120), RED)
    gingerbread_man(cv, 884, 210, 92)
    # tiny tree on the top shelf
    cv.poly([(944, 168), (920, 216), (968, 216)], GREEN)
    cv.poly([(944, 196), (914, 252), (974, 252)], GREEN_D)
    cv.rect(938, 248, 12, 12, WOOD_D)
    for tx, ty, tc in ((944, 196, GOLD), (932, 226, RED), (956, 232, GOLD)):
        cv.circle(tx, ty, 5, tc)
    cv.circle(944, 164, 7, GOLD)
    # middle shelf: mince pies + cookbooks
    for px in (742, 812):
        cv.ellipse(px, 380, 42, 10, CREAM_D)
        mince_pie(cv, px, 366, 34)
    for i, c in enumerate((RED, TEAL_L, GOLD, GREEN)):
        cv.rrect(876 + i * 24, 384 - 74 + (i % 2) * 8, 20,
                 74 - (i % 2) * 8, 3, c)
        cv.rect(876 + i * 24 + 3, 384 - 62 + (i % 2) * 8, 14, 5, CREAM)
    # bottom shelf: cupcakes + candy jar
    cupcake(cv, 742, 478, 62, PINK)
    cupcake(cv, 816, 478, 62, CREAM)
    jar(cv, 916, 516, 62, 88, (232, 120, 130), RED_D)
    for _ in range(14):
        cv.circle(rng.uniform(892, 940), rng.uniform(462, 506), 6,
                  rng.choice((RED, GOLD, GREEN_L, SNOW)))

    # --- oven (left, behind counter) ----------------------------------
    cv.rect(128, 452, 34, 96, (90, 58, 48))           # stovepipe
    cv.rrect(118, 440, 54, 18, 6, INK)
    cv.rrect(64, 536, 252, 224, 20, (140, 70, 54))   # brick body
    for row in range(6):
        for col in range(4):
            bx = 76 + col * 62 + (30 if row % 2 else 0)
            if bx < 300:
                cv.rrect(bx, 548 + row * 34, 52, 24, 5,
                         (156, 82, 62) if (row + col) % 2 else (128, 62, 48))
    cv.rrect(56, 524, 268, 26, 10, WOOD_D)            # oven top
    cv.ellipse(190, 664, 86, 92, INK)                 # firebox arch
    cv.ellipse(190, 664, 74, 80, (70, 30, 22))
    cv.glow(190, 686, 68, 66, (255, 182, 90), (70, 30, 22), layers=28)
    for fx, fh, fc in ((152, 84, (244, 120, 44)), (190, 112, (250, 160, 52)),
                       (228, 78, (244, 120, 44))):    # flames
        cv.poly([(fx - 20, 726), (fx, 726 - fh), (fx + 20, 726)], fc)
        cv.poly([(fx - 10, 726), (fx, 726 - fh * 0.62), (fx + 10, 726)],
                (255, 214, 120))
    cv.line(140, 730, 240, 718, 15, WOOD_D)           # logs
    cv.line(146, 716, 234, 732, 13, (84, 50, 30))
    cv.arc(190, 664, 86, 92, math.pi, 2 * math.pi, 9, GOLD)   # brass trim
    cv.circle(190, 566, 13, GOLD)                     # temperature dial
    cv.line(190, 566, 198, 558, 4, RED_D)
    # kettle steaming on top
    cv.ellipse(116, 510, 31, 25, INK)
    cv.ellipse(116, 508, 28, 22, (148, 160, 172))
    cv.ellipse(106, 500, 12, 8, (196, 206, 214))
    cv.circle(116, 484, 7, INK)
    cv.arc(116, 502, 25, 24, math.pi * 1.05, math.pi * 1.95, 6, INK)
    cv.poly([(140, 498), (166, 480), (152, 516)], (148, 160, 172))
    cv.line(140, 498, 166, 480, 5, INK)
    for sx, sy in ((162, 452), (154, 430), (166, 408)):
        cv.arc(sx, sy, 10, 14, -0.4, 2.6, 4, (178, 204, 204))

    # --- the cat's tail (curls up beside the counter) ------------------
    cv.curve((636, 742), (768, 736), (788, 612), 40, INK)
    cv.curve((636, 742), (768, 736), (788, 612), 32, CAT)
    cv.curve((788, 612), (794, 556), (762, 528), 32, CAT)
    cv.ellipse(762, 530, 15, 18, CAT_L)                    # cream tail tip
    for tx, ty in ((748, 716), (780, 668), (788, 612)):
        cv.line(tx - 14, ty - 12, tx + 14, ty + 12, 9, CAT_D)

    # --- cat body -------------------------------------------------------
    cv.ellipse(512, 668, 158, 178, INK)
    cv.ellipse(512, 664, 150, 170, CAT)
    cv.ellipse(512, 700, 104, 128, CAT_L)             # belly
    # apron
    cv.poly([(424, 584), (600, 584), (634, 820), (390, 820)], INK)
    cv.poly([(430, 590), (594, 590), (626, 814), (398, 814)], CREAM)
    cv.line(452, 590, 470, 540, 13, CREAM)            # straps
    cv.line(572, 590, 554, 540, 13, CREAM)
    cv.rrect(430, 590, 164, 16, 7, RED)               # waistband
    for sx in range(448, 584, 18):                    # stitched border
        cv.line(sx, 622, sx + 9, 622, 4, RED)
    cv.rrect(466, 664, 92, 64, 12, (246, 226, 190))   # pocket
    cv.rrect(466, 664, 92, 16, 7, RED)
    gingerbread_man(cv, 512, 650, 58)                 # peeking from pocket
    draw_text(cv, "MEOW", 512, 690, 2.0, RED_D)
    paw_print(cv, 446, 692, 24, (232, 214, 186))      # floury paw on apron
    # neckerchief
    cv.poly([(448, 538), (576, 538), (512, 612)], RED)
    cv.poly([(462, 542), (562, 542), (512, 600)], RED_D)
    cv.circle(512, 548, 15, RED)
    cv.circle(512, 548, 7, GOLD)

    # --- left arm holding a tray of gingerbread -------------------------
    cv.curve((404, 612), (330, 600), (308, 540), 52, INK)
    cv.curve((404, 612), (330, 600), (308, 540), 42, CAT)
    cv.line(352, 588, 330, 560, 10, CAT_D)
    cv.ellipse(300, 522, 118, 26, INK)                # tray
    cv.ellipse(300, 518, 112, 23, (178, 186, 194))
    cv.ellipse(300, 514, 96, 17, (206, 214, 220))
    gingerbread_man(cv, 244, 468, 86)
    gingerbread_man(cv, 322, 462, 96)
    mince_pie(cv, 378, 500, 30)
    cv.ellipse(306, 540, 30, 20, CAT)                 # paw under tray
    for tx in (-14, 0, 14):
        cv.line(306 + tx, 528, 306 + tx, 542, 4, CAT_D)

    # --- right arm: paw to lips, "shh!" ---------------------------------
    cv.curve((622, 616), (672, 578), (622, 514), 52, INK)
    cv.curve((622, 616), (672, 578), (622, 514), 42, CAT)
    cv.line(648, 566, 636, 540, 10, CAT_D)

    # --- head -------------------------------------------------------------
    for sx in (-1, 1):                                # ears
        ex = 512 + sx * 104
        cv.poly([(ex - 58, 356), (ex + sx * 30, 224), (ex + 62, 330)], INK)
        cv.poly([(ex - 48, 348), (ex + sx * 26, 240), (ex + 52, 326)], CAT)
        cv.poly([(ex - 26, 336), (ex + sx * 18, 268), (ex + 32, 320)], PINK)
    cv.circle(512, 412, 146, INK)
    cv.circle(512, 408, 138, CAT)
    # forehead + cheek stripes
    for dx, ln in ((-52, 40), (-18, 52), (18, 52), (52, 40)):
        cv.line(512 + dx, 282, 512 + dx * 0.92, 282 + ln, 11, CAT_D)
    for sx in (-1, 1):
        cv.line(512 + sx * 128, 420, 512 + sx * 96, 432, 10, CAT_D)
        cv.line(512 + sx * 124, 458, 512 + sx * 94, 462, 10, CAT_D)
    # baker hat, tilted jauntily
    for hx, hy, hr in ((428, 252, 52), (486, 222, 62), (548, 240, 54),
                       (592, 272, 40)):
        cv.circle(hx, hy, hr + 5, INK)
    for hx, hy, hr in ((428, 252, 52), (486, 222, 62), (548, 240, 54),
                       (592, 272, 40)):
        cv.circle(hx, hy, hr, WHITE)
    cv.arc(486, 232, 44, 40, 0.4, 2.4, 6, (226, 222, 208))
    cv.arc(548, 250, 36, 32, 0.4, 2.4, 6, (226, 222, 208))
    cv.poly([(404, 282), (620, 262), (624, 308), (408, 330)], INK)
    cv.poly([(410, 286), (614, 267), (618, 303), (414, 324)], CREAM)
    cv.line(412, 306, 616, 288, 7, RED)
    # muzzle
    cv.ellipse(476, 482, 52, 40, CAT_L)
    cv.ellipse(548, 482, 52, 40, CAT_L)
    cv.ellipse(512, 508, 34, 24, CAT_L)
    cv.poly([(494, 460), (530, 460), (512, 482)], (232, 104, 118))   # nose
    cv.line(512, 482, 512, 496, 5, INK)
    cv.arc(496, 496, 17, 13, 0.2, math.pi * 0.95, 5, INK)            # mouth
    cv.arc(528, 496, 17, 13, 0.05 * math.pi, math.pi - 0.2, 5, INK)
    cv.ellipse(512, 522, 16, 10, PINK)                               # tongue tip
    # eyes glancing sideways: caught in the act
    for sx in (-1, 1):
        ex = 512 + sx * 58
        cv.ellipse(ex, 410, 34, 40, INK)
        cv.ellipse(ex, 410, 30, 36, WHITE)
        cv.ellipse(ex - 16, 412, 19, 25, (84, 148, 84))              # iris
        cv.ellipse(ex - 19, 412, 8, 17, INK)                         # pupil
        cv.circle(ex - 24, 400, 6, SNOW)
        cv.circle(ex - 8, 426, 3.5, SNOW)
        cv.arc(ex, 402, 33, 38, math.pi * 1.08, math.pi * 1.92, 8, INK)
    # raised guilty eyebrows
    cv.arc(454, 356, 34, 20, math.pi * 1.12, math.pi * 1.88, 8, CAT_D)
    cv.arc(570, 356, 34, 20, math.pi * 1.12, math.pi * 1.88, 8, CAT_D)
    # blush
    cv.ellipse(414, 470, 26, 15, (246, 170, 150))
    cv.ellipse(610, 470, 26, 15, (246, 170, 150))
    # whiskers
    for sx in (-1, 1):
        for dy, bend in ((-14, -26), (2, -4), (18, 20)):
            cv.curve((512 + sx * 62, 478 + dy), (512 + sx * 128, 472 + dy + bend * 0.4),
                     (512 + sx * 166, 466 + dy + bend), 4, CREAM)
    # shushing paw over the right cheek
    cv.ellipse(612, 502, 33, 39, INK)
    cv.ellipse(612, 500, 28, 34, CAT)
    for tx in (-15, 0, 15):
        cv.line(612 + tx, 472, 612 + tx, 494, 4.5, CAT_D)
    cv.ellipse(612, 524, 16, 12, PINK)                # paw pad

    # flour dust sparkles around the cat
    for _ in range(42):
        x = rng.uniform(250, 790)
        y = rng.uniform(300, 700)
        cv.circle(x, y, rng.uniform(1.8, 3.8), (255, 244, 220))

    # --- counter ----------------------------------------------------------
    cv.rrect(36, 712, 952, 44, 12, WOOD_D)
    cv.rrect(36, 712, 952, 18, 9, WOOD_L)
    for gx in range(90, 960, 120):                    # wood grain
        cv.curve((gx, 738), (gx + 34, 732), (gx + 68, 738), 3.5, WOOD)
    cv.rect(60, 756, 904, 196, (122, 44, 44))         # burgundy front
    cv.gradient_rect(60, 756, 904, 196, (140, 54, 50), (104, 36, 38))
    # glass display panels full of bakes
    for px in (104, 628):
        cv.rrect(px, 786, 292, 132, 14, WOOD_D)
        cv.rrect(px + 10, 796, 272, 112, 10, (88, 52, 40))
        cv.rect(px + 10, 848, 272, 7, WOOD_L)         # inner shelf
        mince_pie(cv, px + 62, 830, 36)
        cupcake(cv, px + 150, 792, 58, PINK)
        gingerbread_man(cv, px + 232, 812, 76)
        cupcake(cv, px + 70, 856, 52, CREAM)
        mince_pie(cv, px + 168, 888, 34)
        cupcake(cv, px + 248, 856, 52, (160, 200, 160))
        cv.blend_rect(px + 10, 796, 272, 112, (196, 226, 236), 0.20)
        cv.line(px + 58, 884, px + 122, 806, 6, (226, 242, 248))
        cv.blend_rect(px + 10, 796, 272, 112, (196, 226, 236), 0.10)
    # centre panel with a floury paw print
    cv.rrect(428, 786, 168, 132, 14, WOOD_D)
    cv.rrect(440, 798, 144, 108, 10, (122, 44, 44))
    paw_print(cv, 512, 862, 44, CREAM_D)
    # garland swag along the counter front
    for gx in range(70, 970, 26):
        sag = 16 * math.sin((gx - 70) / 900 * math.pi * 4)
        cv.circle(gx, 766 + sag, 17, GREEN_D if (gx // 26) % 2 else GREEN)
    for i, gx in enumerate(range(96, 960, 72)):
        sag = 16 * math.sin((gx - 70) / 900 * math.pi * 4)
        cv.circle(gx, 772 + sag, 7, RED if i % 2 else GOLD)
    stocking(cv, 150, 770, RED)
    stocking(cv, 812, 770, GREEN)

    # --- on the counter top -----------------------------------------------
    # rolling pin + flour bowl (left)
    cv.ellipse(168, 720, 92, 11, (240, 228, 204))     # spilled flour
    cv.line(104, 708, 236, 700, 27, WOOD_L)
    cv.line(78, 710, 108, 709, 13, WOOD_D)
    cv.line(232, 700, 262, 698, 13, WOOD_D)
    cv.poly([(316, 676), (392, 676), (378, 714), (330, 714)], TEAL_L)
    cv.ellipse(354, 676, 40, 11, SNOW)
    cv.ellipse(354, 672, 26, 9, WHITE)
    # plate of mince pies
    cv.ellipse(756, 706, 62, 14, CREAM_D)
    mince_pie(cv, 726, 688, 34)
    mince_pie(cv, 782, 690, 36)
    mince_pie(cv, 754, 672, 32)
    # gingerbread house (right)
    hx, hy = 876, 712
    cv.rrect(hx - 66, hy - 92, 132, 92, 8, GINGER)
    cv.poly([(hx - 82, hy - 88), (hx, hy - 156), (hx + 82, hy - 88)], GINGER_D)
    cv.poly([(hx - 82, hy - 88), (hx, hy - 156), (hx + 82, hy - 88),
             (hx + 66, hy - 88), (hx, hy - 140), (hx - 66, hy - 88)], SNOW)
    for i in range(7):                                # icing roof dots
        t = i / 6
        cv.circle(hx - 70 + 140 * t, hy - 92 - 52 * (1 - abs(2 * t - 1)),
                  6, RED if i % 2 else GOLD)
    cv.rrect(hx - 20, hy - 58, 40, 58, 16, GINGER_D)  # door
    cv.circle(hx + 11, hy - 28, 4.5, GOLD)
    for wx in (hx - 48, hx + 48):                     # windows
        cv.rrect(wx - 14, hy - 66, 28, 28, 6, GOLD)
        cv.line(wx, hy - 66, wx, hy - 38, 4, GINGER_D)
        cv.line(wx - 14, hy - 52, wx + 14, hy - 52, 4, GINGER_D)
    cv.circle(hx, hy - 112, 11, SNOW)
    cv.circle(hx, hy - 112, 6, RED)

    # --- foreground: flour sack + paw-print trail --------------------------
    cv.ellipse(512, 990, 470, 34, (96, 58, 34))       # floor shadow
    cv.poly([(66, 1006), (78, 902), (104, 868), (168, 868), (192, 902),
             (200, 1006)], (222, 200, 164))
    cv.poly([(104, 868), (168, 868), (176, 896), (96, 896)], (204, 180, 140))
    cv.ellipse(136, 870, 34, 12, SNOW)
    paw_print(cv, 136, 948, 34, (176, 140, 104))
    cv.ellipse(232, 1004, 66, 14, (240, 228, 204))    # spilled flour
    cv.ellipse(282, 996, 40, 10, (244, 234, 214))
    cv.ellipse(196, 994, 34, 9, (244, 234, 214))
    for px, py, ps in ((330, 982, 24), (428, 1002, 26), (532, 980, 24),
                       (638, 1002, 26), (742, 982, 24), (848, 1000, 26)):
        paw_print(cv, px, py, ps, (244, 234, 212))

    # --- string lights across the top --------------------------------------
    bulb_colors = [(244, 90, 80), GOLD, (120, 210, 140), (110, 180, 240),
                   (244, 150, 190)]
    for swag in range(3):
        x0 = -20 + swag * 356
        p0, p1, p2 = (x0, 84), (x0 + 178, 200), (x0 + 356, 84)
        prev = p0
        for i in range(1, 41):
            t = i / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            cv.line(prev[0], prev[1], x, y, 4, INK)
            prev = (x, y)
        for i in range(6):
            t = (i + 0.5) / 6
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            bulb(cv, x, y + 4, bulb_colors[(i + swag * 2) % len(bulb_colors)])


# ---------------------------------------------------------------- output
def downscale(buf):
    """Box-downscale the supersampled buffer to SIZE x SIZE RGB bytes."""
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * SIZE * 3
        for x in range(SIZE):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw_scene(cv)
    data = png_bytes(downscale(cv.buf))
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as f:
            f.write(data)
    except OSError:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")
        with open(path, "wb") as f:
            f.write(data)
    print(f"wrote {path}: {len(data)} bytes, {SIZE}x{SIZE}")


if __name__ == "__main__":
    main()
