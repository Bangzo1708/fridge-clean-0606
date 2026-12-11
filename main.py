#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A leftover birthday cake quietly throws itself a tiny birthday party
inside a dark fridge at 3 a.m. -- one candle, a tilted party hat,
confetti, a single balloon, and every other food fast asleep.

Pure standard library: the PNG is encoded by hand with struct + zlib
and every shape is rasterised by the small primitive set below.
Rendered at 2x and box-downsampled for clean edges.
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024          # final image is SIZE x SIZE
SS = 2               # supersampling factor
W = SIZE * SS
H = SIZE * SS


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def _span(self, y, x0, x1, rgb, alpha):
        """Fill one horizontal run on row y (canvas coordinates)."""
        if y < 0 or y >= H:
            return
        if x0 < 0:
            x0 = 0
        if x1 >= W:
            x1 = W - 1
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(rgb) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = rgb
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def rect(self, x, y, w, h, rgb, alpha=255):
        x0, x1 = int(x * SS), int((x + w) * SS) - 1
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x0, x1, rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self._span(yy, int(cx - dx), int(cx + dx), rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=255):
        self.ellipse(cx, cy, r, r, rgb, alpha)

    def polygon(self, pts, rgb, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= yy < max(y0, y1):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i]), int(nodes[i + 1]), rgb, alpha)

    def line(self, x0, y0, x1, y1, width, rgb, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * SS))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, rgb, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb, alpha=255):
        """Elliptical arc, angles in degrees (0 = right, 90 = down)."""
        steps = max(8, int(abs(a1 - a0) * 1.5))
        r = width / 2.0
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + rx * math.cos(a), cy + ry * math.sin(a),
                        r, rgb, alpha)

    def rounded_rect(self, x, y, w, h, rad, rgb, alpha=255):
        self.rect(x + rad, y, w - 2 * rad, h, rgb, alpha)
        self.rect(x, y + rad, w, h - 2 * rad, rgb, alpha)
        for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                       (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
            self.circle(cx, cy, rad, rgb, alpha)

    def vgradient(self, x, y, w, h, top, bottom):
        rows = int(h * SS)
        for i in range(rows):
            t = i / max(1, rows - 1)
            rgb = tuple(int(top[c] + (bottom[c] - top[c]) * t)
                        for c in range(3))
            self._span(int(y * SS) + i, int(x * SS),
                       int((x + w) * SS) - 1, rgb, 255)


# ---------------------------------------------------------------- palette

INK      = (10, 22, 38)      # fridge shadow
WALL_TOP = (24, 58, 88)
WALL_BOT = (10, 30, 52)
SIDE     = (13, 36, 58)
SHELF    = (86, 140, 175)
LAMP     = (205, 240, 255)
CONE     = (150, 210, 240)
CREAM    = (255, 243, 222)
FROST    = (255, 183, 197)   # pink frosting
FROST_D  = (240, 138, 162)
SPONGE   = (247, 203, 132)
CHOC     = (112, 66, 46)
CHERRY   = (214, 40, 70)
FLAME_O  = (255, 145, 30)
FLAME_Y  = (255, 214, 90)
TEAL     = (38, 196, 190)
GOLD     = (255, 196, 64)
VIOLET   = (146, 110, 230)
FACE     = (62, 36, 30)
SLEEPY   = (120, 165, 200)   # dimmed background foods


# ---------------------------------------------------------------- scene

def draw_fridge(c):
    # outer darkness, then the lit interior box
    c.rect(0, 0, SIZE, SIZE, (4, 10, 20))
    c.vgradient(96, 56, 832, 900, WALL_TOP, WALL_BOT)
    # side walls in perspective
    c.polygon([(96, 56), (176, 128), (176, 884), (96, 956)], SIDE)
    c.polygon([(928, 56), (848, 128), (848, 884), (928, 956)], SIDE)
    c.polygon([(96, 56), (928, 56), (848, 128), (176, 128)],
              (34, 74, 108))
    # cold lamp on the ceiling + its cone of light
    c.rounded_rect(452, 74, 120, 26, 12, LAMP)
    c.polygon([(470, 100), (554, 100), (800, 800), (224, 800)], CONE, 34)
    c.polygon([(492, 100), (532, 100), (690, 800), (334, 800)], CONE, 30)
    # glass shelves
    for y in (330, 806):
        c.rect(176, y, 672, 10, SHELF, 150)
        c.rect(176, y, 672, 3, LAMP, 110)
    # door frame edge
    c.rect(84, 44, 12, 924, (40, 84, 120))
    c.rect(928, 44, 12, 924, (40, 84, 120))
    c.rect(84, 44, 856, 12, (40, 84, 120))
    c.rect(84, 956, 856, 12, (40, 84, 120))


def draw_sleeping_neighbours(c):
    """Dim foods asleep on the top shelf -- nobody came to the party."""
    # milk carton, left
    c.polygon([(238, 330), (238, 238), (268, 206), (318, 206), (318, 330)],
              (150, 190, 220))
    c.polygon([(238, 238), (268, 206), (318, 206), (318, 238)], (110, 152, 190))
    c.arc(262, 282, 13, 9, 15, 165, 6, INK)          # closed eye
    c.arc(298, 282, 13, 9, 15, 165, 6, INK)
    # jam jar, right
    c.rounded_rect(700, 240, 92, 90, 14, (120, 70, 110))
    c.rounded_rect(694, 218, 104, 28, 10, (90, 52, 86))
    c.arc(728, 288, 12, 8, 15, 165, 6, INK)
    c.arc(764, 288, 12, 8, 15, 165, 6, INK)
    # a sleepy cheese wedge beside the jar
    c.polygon([(598, 330), (598, 272), (682, 330)], (196, 158, 74))
    c.circle(626, 312, 10, (160, 124, 52))
    c.circle(652, 322, 7, (160, 124, 52))
    c.arc(622, 296, 11, 8, 15, 165, 5, INK)
    # drifting "z" puffs as plain dots rising from the sleepers
    for x, y, r in ((330, 196, 7), (352, 168, 10), (380, 134, 13),
                    (676, 196, 7), (654, 166, 10), (628, 132, 13)):
        c.circle(x, y, r, LAMP, 90)


def draw_clock(c):
    """Wall clock showing 3:00 -- the only 'text' the joke needs."""
    cx, cy, r = 806, 512, 50
    c.circle(cx, cy, r + 7, (40, 84, 120))
    c.circle(cx, cy, r, (226, 240, 250))
    for k in range(12):
        a = math.radians(k * 30)
        c.circle(cx + (r - 11) * math.sin(a), cy - (r - 11) * math.cos(a),
                 4, INK)
    c.line(cx, cy, cx + 30, cy, 9, INK)              # hour hand -> 3
    c.line(cx, cy, cx, cy - 40, 7, INK)              # minute hand -> 12
    c.circle(cx, cy, 7, CHERRY)


def draw_bunting(c):
    """A sagging string of party flags across the top shelf."""
    x0, x1, ytop, sag = 196, 828, 352, 64
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((x0 + (x1 - x0) * t,
                    ytop + sag * 4 * t * (1 - t)))
    for a, b in zip(pts, pts[1:]):
        c.line(a[0], a[1], b[0], b[1], 4, (200, 220, 240), 200)
    colours = [CHERRY, GOLD, TEAL, VIOLET, FROST_D]
    for i in range(9):
        t = (i + 0.5) / 9
        x = x0 + (x1 - x0) * t
        y = ytop + sag * 4 * t * (1 - t)
        slope = sag * 4 * (1 - 2 * t) / (x1 - x0)
        dx, dy = 26, 26 * slope
        c.polygon([(x - dx, y - dy), (x + dx, y + dy), (x, y + 52)],
                  colours[i % len(colours)], 235)


def draw_balloon(c):
    """One lonely teal balloon tied to the plate."""
    bx, by = 182, 532
    # wavy string down to the plate edge
    prev = (bx, by + 92)
    for i in range(1, 25):
        t = i / 24
        p = (bx + 46 * t + 16 * math.sin(t * 9), by + 92 + 128 * t)
        c.line(prev[0], prev[1], p[0], p[1], 4, (210, 228, 245), 220)
        prev = p
    c.ellipse(bx, by, 66, 82, TEAL)
    c.ellipse(bx - 24, by - 34, 20, 30, (190, 250, 246), 170)
    c.polygon([(bx - 12, by + 78), (bx + 12, by + 78), (bx, by + 100)], TEAL)
    # its hopeful little face, looking at the cake
    c.circle(bx + 18, by - 6, 7, INK)
    c.circle(bx + 44, by - 6, 7, INK)
    c.arc(bx + 31, by + 8, 14, 11, 20, 160, 6, INK)


def draw_cake(c):
    cx = 512
    # plate + soft shadow on the shelf
    c.ellipse(cx, 812, 330, 40, (4, 12, 24), 160)
    c.ellipse(cx, 788, 322, 54, (214, 232, 246))
    c.ellipse(cx, 780, 272, 42, (176, 204, 228))

    # cake body: sponge layers with a chocolate band
    c.rounded_rect(272, 560, 480, 216, 26, SPONGE)
    c.rect(272, 668, 480, 40, CHOC)
    c.rect(272, 708, 480, 14, CREAM)
    # piped cream dots along the lower sponge so it is not a blank slab
    for dx in range(-204, 205, 51):
        c.circle(cx + dx, 748, 13, CREAM)
        c.circle(cx + dx, 748, 5, FROST_D)
    # top surface
    c.ellipse(cx, 562, 240, 62, FROST)
    c.ellipse(cx, 556, 214, 50, (255, 205, 216))
    # frosting dripping over the front edge
    for i, dx in enumerate(range(-216, 217, 48)):
        depth = 34 + (26 if i % 2 else 0)
        c.rounded_rect(cx + dx - 22, 548, 44, depth + 30, 20, FROST)
    c.ellipse(cx, 556, 214, 50, (255, 205, 216))    # tidy the top again
    # sprinkles on top
    sprinkle = [CHERRY, TEAL, GOLD, VIOLET, (70, 160, 255)]
    spots = [(-150, -18), (-96, 8), (-40, -28), (24, -34), (88, -16),
             (150, 4), (-178, 10), (182, -22), (-64, 26), (58, 22),
             (122, 28), (-124, 30)]
    for i, (dx, dy) in enumerate(spots):
        c.line(cx + dx - 9, 556 + dy, cx + dx + 9, 556 + dy - 6, 8,
               sprinkle[i % len(sprinkle)])
    # cherries around the rim
    for dx, dy in ((-196, 6), (-120, -34), (196, 6), (120, -34), (0, -46)):
        c.circle(cx + dx, 556 + dy, 19, CHERRY)
        c.circle(cx + dx - 6, 550 + dy, 6, (255, 170, 185))

    # face: blissful closed eyes, tiny smile, rosy cheeks
    c.arc(cx - 92, 616, 34, 24, 15, 165, 11, FACE)
    c.arc(cx + 92, 616, 34, 24, 15, 165, 11, FACE)
    c.arc(cx, 640, 28, 22, 25, 155, 10, FACE)
    c.ellipse(cx - 156, 644, 29, 16, FROST_D, 190)
    c.ellipse(cx + 156, 644, 29, 16, FROST_D, 190)

    # stubby arms raised in celebration
    c.line(288, 700, 214, 624, 30, SPONGE)
    c.circle(210, 618, 24, SPONGE)
    c.line(736, 700, 810, 624, 30, SPONGE)
    c.circle(814, 618, 24, SPONGE)

    # tilted party hat with stripes and a pompom
    c.polygon([(392, 512), (478, 506), (404, 372)], VIOLET)
    c.polygon([(404, 470), (466, 464), (452, 428), (418, 432)], GOLD)
    c.polygon([(420, 404), (444, 402), (434, 372), (416, 374)], TEAL)
    c.circle(402, 362, 24, GOLD)
    c.circle(394, 354, 8, (255, 230, 160))

    # the one candle it lit for itself
    c.rounded_rect(546, 428, 34, 104, 8, CREAM)
    for i in range(4):
        y = 448 + i * 24
        c.polygon([(546, y), (580, y - 12), (580, y), (546, y + 12)], CHERRY)
    c.line(563, 428, 563, 408, 6, FACE)
    # warm halo as many faint rings so it fades out instead of ending
    # in one hard-edged disc, then the flame itself
    for r in range(124, 30, -8):
        c.circle(563, 378, r, FLAME_O, 11)
    c.ellipse(563, 376, 27, 44, FLAME_O)
    c.ellipse(563, 388, 15, 27, FLAME_Y)
    c.ellipse(563, 398, 7, 13, (255, 246, 205))


def draw_confetti_and_extras(c):
    colours = [CHERRY, GOLD, TEAL, VIOLET, FROST_D, (70, 160, 255)]
    pieces = [(300, 452, 18), (700, 470, -24), (356, 392, 40),
              (664, 386, 12), (268, 470, -36), (716, 566, 28),
              (430, 330, 20), (612, 322, -18), (520, 286, 34)]
    for i, (x, y, ang) in enumerate(pieces):
        a = math.radians(ang)
        dx, dy = 17 * math.cos(a), 17 * math.sin(a)
        px, py = -7 * math.sin(a), 7 * math.cos(a)
        c.polygon([(x - dx - px, y - dy - py), (x + dx - px, y + dy - py),
                   (x + dx + px, y + dy + py), (x - dx + px, y - dy + py)],
                  colours[i % len(colours)])
    for i, (x, y) in enumerate([(262, 452), (742, 420), (392, 300),
                                (648, 300), (846, 676), (168, 700)]):
        c.circle(x, y, 9, colours[(i + 2) % len(colours)])
    # an empty second plate + fork: a guest was hoped for
    c.ellipse(806, 788, 86, 24, (190, 214, 236))
    c.ellipse(806, 784, 62, 16, (160, 190, 218))
    c.line(700, 800, 742, 764, 7, (200, 220, 240))
    for k in (-9, 0, 9):
        c.line(742 + k, 764, 748 + k, 742, 5, (200, 220, 240))
    # party horn resting on the plate, already blown: gold cone with a
    # red rolled-paper curl at the wide end
    c.polygon([(188, 802), (188, 766), (282, 784)], GOLD)
    c.circle(296, 784, 17, CHERRY)
    c.circle(296, 784, 9, CREAM)
    c.circle(296, 784, 4, CHERRY)


def render():
    c = Canvas()
    draw_fridge(c)
    draw_sleeping_neighbours(c)
    draw_clock(c)
    draw_bunting(c)
    draw_balloon(c)
    draw_cake(c)
    draw_confetti_and_extras(c)
    return c


# ---------------------------------------------------------------- PNG out

def downsample(c):
    """Box-average the 2x canvas down to SIZE x SIZE RGB rows."""
    rows = []
    px = c.px
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        top = (2 * y) * W * 3
        bot = (2 * y + 1) * W * 3
        for x in range(SIZE):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = bytearray()
    prev = bytes(SIZE * 3)
    for row in rows:
        # Up filter: each row stored as its difference from the row above,
        # which keeps this mostly-flat illustration far under 1 MiB.
        raw.append(2)
        raw.extend((a - b) & 0xFF for a, b in zip(row, prev))
        prev = row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main(argv):
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    if len(argv) > 1:
        out = argv[1]
    rows = downsample(render())
    size = write_png(out, rows)
    print(f"wrote {out}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main(sys.argv)
