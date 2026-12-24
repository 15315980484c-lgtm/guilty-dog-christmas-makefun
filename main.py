#!/usr/bin/env python3
"""Caught Red-Pawed: a guilty Christmas dog, drawn with pure stdlib.

A tiny supersampling rasterizer (scanline polygons / rotated ellipses /
thick strokes) renders a 1024x1024 PNG. No third-party code, no assets.
Output path: argv[1], else $OUTPUT_PATH, else /output/entry.png.
"""
import math
import os
import struct
import sys
import zlib

SIZE = 1024
SS = 2  # supersample factor, downsampled for anti-aliasing

# --- warm Christmas palette -------------------------------------------------
WALL_TOP = (24, 62, 58)
WALL_BOT = (46, 92, 74)
FLOOR = (122, 74, 44)
FLOOR_DK = (96, 56, 32)
RUG = (150, 34, 42)
RUG_IN = (178, 52, 54)
CREAM = (250, 240, 214)
GOLD = (238, 183, 74)
RED = (196, 38, 44)
RED_DK = (150, 26, 34)
GREEN = (36, 116, 62)
GREEN_DK = (24, 86, 46)
GREEN_LT = (64, 150, 82)
BROWN = (110, 66, 36)
DOG = (222, 166, 96)
DOG_DK = (176, 116, 58)
DOG_LT = (246, 214, 160)
EAR = (128, 78, 40)
NOSE = (44, 30, 30)
GRAVY = (122, 72, 28)
GRAVY_LT = (158, 98, 40)
TURKEY = (166, 96, 44)
TURKEY_DK = (128, 66, 30)
SILVER = (206, 214, 220)
SILVER_DK = (150, 162, 172)
SILHOUETTE = (30, 34, 52)
PEA = (88, 178, 74)
PEA_DK = (58, 138, 52)
WHITE = (255, 252, 244)
BLACK = (26, 22, 22)
PINK = (238, 138, 140)


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB canvas in design units (1024), stored at SS resolution."""

    def __init__(self, size=SIZE, ss=SS):
        self.size = size
        self.ss = ss
        self.w = size * ss
        self.h = size * ss
        self.px = bytearray(self.w * self.h * 3)

    def _row_span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        start = (y * self.w + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        s = self.ss
        for yy in range(int(y * s), int((y + h) * s)):
            self._row_span(yy, int(x * s), int((x + w) * s) - 1, color)

    def polygon(self, points, color):
        s = self.ss
        pts = [(x * s, y * s) for x, y in points]
        ys = [p[1] for p in pts]
        y_lo, y_hi = int(min(ys)), int(max(ys))
        n = len(pts)
        for yy in range(y_lo, y_hi + 1):
            cy = yy + 0.5
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= cy < y2) or (y2 <= cy < y1):
                    nodes.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row_span(yy, int(nodes[i]), int(nodes[i + 1]), color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        if rot == 0.0:
            s = self.ss
            for yy in range(int((cy - ry) * s), int((cy + ry) * s) + 1):
                dy = (yy + 0.5) / s - cy
                t = 1.0 - (dy / ry) ** 2
                if t < 0:
                    continue
                dx = rx * math.sqrt(t)
                self._row_span(yy, int((cx - dx) * s), int((cx + dx) * s), color)
        else:
            a = math.radians(rot)
            pts = []
            for i in range(56):
                th = 2 * math.pi * i / 56
                ex, ey = rx * math.cos(th), ry * math.sin(th)
                pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                            cy + ex * math.sin(a) + ey * math.cos(a)))
            self.polygon(pts, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def line(self, x1, y1, x2, y2, width, color):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def polyline(self, points, width, color):
        for i in range(len(points) - 1):
            self.line(*points[i], *points[i + 1], width, color)

    def blob(self, cx, cy, r, color, seed=0):
        """Irregular splat made of overlapping circles."""
        self.circle(cx, cy, r, color)
        for i in range(7):
            a = seed + i * 2.39996  # golden angle spread
            d = r * (0.55 + 0.13 * ((i * 37) % 4))
            self.circle(cx + d * math.cos(a), cy + d * math.sin(a) * 0.72,
                        r * (0.34 + 0.07 * ((i * 53) % 3)), color)

    def star(self, cx, cy, r, color, rot=-90):
        pts = []
        for i in range(10):
            a = math.radians(rot + i * 36)
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color)

    def downsample(self):
        s, w = self.ss, self.w
        out = bytearray(self.size * self.size * 3)
        src = self.px
        for y in range(self.size):
            for x in range(self.size):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * w + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                o = (y * self.size + x) * 3
                n = s * s
                out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
        return bytes(out)


def write_png(path, size, rgb):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# --- scene pieces ------------------------------------------------------------

def background(c):
    for y in range(0, 780, 4):
        c.rect(0, y, SIZE, 4, mix(WALL_TOP, WALL_BOT, y / 780))
    c.rect(0, 780, SIZE, SIZE - 780, FLOOR)
    for i, y in enumerate(range(812, SIZE, 44)):  # floor planks
        c.rect(0, y, SIZE, 5, FLOOR_DK)
        for x in range((i * 197) % 340, SIZE, 340):
            c.rect(x, y - 40, 5, 40, FLOOR_DK)
    c.rect(0, 768, SIZE, 14, mix(WALL_BOT, BLACK, 0.35))  # skirting
    # rug
    c.ellipse(512, 918, 452, 96, RUG)
    c.ellipse(512, 918, 398, 78, RUG_IN)
    c.ellipse(512, 918, 330, 58, RUG)
    # window with snowy night, top-left
    c.rect(66, 92, 196, 252, (26, 44, 74))
    c.rect(66, 92, 196, 252, (26, 44, 74))
    for (x, y, r) in [(100, 140, 5), (150, 118, 4), (214, 156, 5), (120, 220, 4),
                      (196, 252, 5), (92, 286, 4), (232, 300, 4), (164, 196, 3)]:
        c.circle(x, y, r, WHITE)
    c.circle(222, 132, 24, (244, 230, 178))
    c.circle(212, 124, 21, (26, 44, 74))
    c.polygon([(66, 344), (140, 286), (206, 330), (262, 300), (262, 344)], WHITE)
    c.rect(58, 84, 212, 14, BROWN)
    c.rect(58, 340, 212, 14, BROWN)
    c.rect(58, 84, 14, 270, BROWN)
    c.rect(256, 84, 14, 270, BROWN)
    c.rect(157, 84, 12, 270, BROWN)
    # wreath, top-right
    c.circle(852, 196, 92, GREEN_DK)
    c.circle(852, 196, 66, GREEN)
    c.circle(852, 196, 44, mix(WALL_TOP, WALL_BOT, 0.25))
    for i in range(12):
        a = i * math.pi / 6
        c.circle(852 + 79 * math.cos(a), 196 + 79 * math.sin(a), 9,
                 RED if i % 2 else GOLD)
    c.polygon([(852, 292), (816, 330), (846, 338)], RED)
    c.polygon([(852, 292), (888, 330), (858, 338)], RED)
    c.circle(852, 292, 13, RED_DK)
    # string lights sagging across the top
    bulb_cols = [RED, GOLD, (96, 200, 220), PINK, GREEN_LT]
    sag, y0 = 64, 14
    pts = [(x, y0 + sag * math.sin(math.pi * x / SIZE)) for x in range(0, SIZE + 1, 32)]
    c.polyline(pts, 4, (18, 40, 36))
    for i, x in enumerate(range(44, SIZE, 86)):
        y = y0 + sag * math.sin(math.pi * x / SIZE)
        c.line(x, y, x, y + 12, 4, (18, 40, 36))
        c.circle(x, y + 23, 16, mix(bulb_cols[i % 5], WALL_TOP, 0.6))  # glow
        c.circle(x, y + 23, 10, bulb_cols[i % 5])
        c.circle(x - 3, y + 19, 3, WHITE)


def table_and_chaos(c):
    # dining table behind the dog, cloth askew
    c.rect(120, 600, 784, 26, BROWN)
    c.polygon([(120, 560), (904, 560), (876, 668), (700, 640), (520, 676),
               (330, 642), (148, 672)], CREAM)
    c.polygon([(120, 560), (904, 560), (896, 592), (128, 592)], (238, 224, 192))
    for x in (168, 828):
        c.rect(x, 626, 22, 176, BROWN)
    # surviving place settings at both ends
    for cx in (216, 812):
        c.ellipse(cx, 572, 58, 15, WHITE)
        c.ellipse(cx, 570, 42, 10, (226, 232, 236))
    # toppled candle + wax pool, left; wine glass knocked over, right
    c.line(300, 556, 348, 540, 17, RED)
    c.ellipse(366, 552, 34, 8, (246, 226, 196))
    c.blob(366, 552, 12, (246, 226, 196), seed=1.2)
    c.ellipse(726, 548, 30, 13, (196, 222, 228), rot=-24)
    c.line(748, 560, 776, 572, 6, (196, 222, 228))
    c.blob(700, 566, 15, (150, 30, 48), seed=2.6)  # spilled wine
    # empty chairs: one upright right, one fallen left
    c.rect(884, 470, 16, 150, BROWN)
    c.rect(958, 470, 16, 150, BROWN)
    c.rect(884, 470, 90, 16, BROWN)
    c.rect(884, 522, 90, 13, BROWN)
    c.rect(876, 614, 106, 18, BROWN)
    c.rect(884, 632, 16, 170, BROWN)
    c.rect(958, 632, 16, 170, BROWN)
    c.polygon([(38, 806), (176, 742), (196, 770), (60, 838)], BROWN)      # fallen seat
    c.line(66, 820, 30, 902, 15, BROWN)
    c.line(160, 762, 150, 668, 15, BROWN)
    c.line(178, 754, 206, 664, 15, BROWN)
    c.line(154, 700, 198, 692, 12, BROWN)


def family(c):
    """Shocked silhouettes cropped at both edges."""
    col = SILHOUETTE
    # left adult, both hands clutching head in horror
    c.line(24, 512, 2, 424, 30, col)
    c.line(92, 512, 104, 420, 30, col)
    c.polygon([(-10, 800), (2, 478), (104, 478), (126, 800)], col)
    c.rect(34, 446, 38, 44, col)  # neck
    c.circle(53, 416, 47, col)
    c.circle(2, 416, 17, col)    # hands on head
    c.circle(106, 412, 17, col)
    # right adult pointing at the culprit
    c.line(932, 518, 832, 472, 29, col)
    c.polygon([(902, 800), (922, 470), (1034, 470), (1034, 800)], col)
    c.rect(954, 438, 38, 44, col)  # neck
    c.circle(973, 408, 45, col)
    c.circle(826, 470, 16, col)
    c.line(826, 470, 794, 464, 11, col)  # accusing finger
    # (shock is carried by the clutching hands and the accusing finger)


def toppled_tree(c):
    """Mini Christmas tree knocked flat, bottom-left foreground."""
    c.line(84, 958, 316, 838, 30, BROWN)  # trunk diagonal
    # jagged fir layers lying flat, tips pointing up-right
    for i, (cx, cy, w, h) in enumerate([(138, 936, 150, 96), (196, 900, 128, 86),
                                        (250, 868, 104, 74), (296, 842, 78, 60)]):
        col = GREEN_DK if i % 2 else GREEN
        c.polygon([(cx - w, cy + h * 0.4), (cx - w * 0.35, cy - h * 0.25),
                   (cx + w * 0.55, cy - h), (cx + w * 0.3, cy - h * 0.1),
                   (cx + w, cy + h * 0.25), (cx, cy + h * 0.55)], col)
    for (x, y, col) in [(112, 912, RED), (188, 874, GOLD), (256, 842, RED),
                        (160, 940, GOLD), (300, 822, PINK), (222, 902, GOLD)]:
        c.circle(x, y, 11, col)
        c.circle(x - 3, y - 3, 3, WHITE)
    c.star(352, 798, 30, GOLD, rot=-64)  # star knocked sideways
    c.ellipse(84, 966, 44, 15, RED_DK)   # pot on its side
    c.ellipse(52, 966, 14, 26, RED)


def turkey_disaster(c):
    """Overturned platter + escaped turkey, bottom-right foreground."""
    c.ellipse(778, 926, 168, 40, mix(RUG, BLACK, 0.3))          # shadow
    c.blob(730, 916, 52, GRAVY, seed=0.7)                        # gravy lake
    c.blob(852, 938, 34, GRAVY_LT, seed=2.1)
    c.ellipse(786, 900, 158, 44, SILVER_DK)                      # platter rim
    c.ellipse(786, 892, 158, 44, SILVER)
    c.ellipse(786, 892, 124, 32, (228, 234, 238))
    # turkey body, one bite clearly missing (rug-coloured notch)
    c.ellipse(776, 848, 118, 74, TURKEY, rot=-8)
    c.ellipse(748, 822, 74, 42, mix(TURKEY, GOLD, 0.35), rot=-14)
    # pale carved-meat patch where a chunk has clearly been torn off
    c.ellipse(862, 830, 34, 26, (240, 214, 170), rot=-20)
    c.ellipse(846, 818, 20, 14, (248, 228, 192), rot=-20)
    # drumsticks: one still on, one flung away with bone showing
    c.ellipse(690, 812, 46, 30, TURKEY_DK, rot=32)
    c.line(656, 788, 626, 758, 15, WHITE)
    c.circle(620, 750, 14, WHITE)
    c.circle(640, 744, 13, WHITE)
    c.ellipse(926, 952, 40, 25, TURKEY_DK, rot=-18)
    c.line(958, 938, 986, 912, 13, WHITE)
    c.circle(992, 904, 12, WHITE)
    c.circle(972, 898, 11, WHITE)
    c.blob(760, 856, 26, GRAVY_LT, seed=4.0)                     # gravy on turkey
    # cranberry splat + broken plate shards
    c.blob(612, 948, 30, (168, 26, 44), seed=1.6)
    for pts in [[(560, 884), (612, 900), (578, 922)],
                [(640, 958), (692, 946), (668, 980)],
                [(896, 872), (942, 892), (902, 908)]]:
        c.polygon(pts, WHITE)
        c.polygon([(x + 4, y + 3) for x, y in pts], (222, 230, 234))


def scatter(c):
    peas = [(420, 940), (466, 962), (372, 972), (516, 946), (596, 918),
            (330, 928), (556, 978), (452, 902), (640, 886), (286, 972),
            (700, 968), (392, 892), (610, 972), (250, 906)]
    for i, (x, y) in enumerate(peas):
        c.circle(x, y + 4, 12, mix(RUG, BLACK, 0.25))
        c.circle(x, y, 12, PEA if i % 3 else PEA_DK)
        c.circle(x - 4, y - 4, 3, WHITE)
    for (x, y, col) in [(356, 846, RED), (646, 838, GOLD), (452, 986, GOLD),
                        (180, 856, RED), (842, 790, RED)]:
        c.circle(x, y + 5, 17, mix(RUG, BLACK, 0.25))
        c.circle(x, y, 17, col)
        c.circle(x - 6, y - 6, 5, WHITE)
        c.rect(x - 5, y - 22, 10, 8, GOLD)


def dog(c):
    # tail thumping guiltily behind, left
    c.polyline([(356, 806), (268, 856), (196, 838)], 46, DOG_DK)
    c.circle(192, 836, 30, DOG_LT)
    # sitting haunches + body
    c.ellipse(512, 884, 216, 62, mix(RUG, BLACK, 0.3))           # shadow
    c.ellipse(388, 812, 108, 92, DOG_DK, rot=18)                 # haunch L
    c.ellipse(640, 812, 108, 92, DOG_DK, rot=-18)                # haunch R
    c.ellipse(512, 700, 178, 210, DOG)                           # torso
    c.ellipse(512, 738, 116, 152, DOG_LT)                        # belly
    # hind feet splayed, gravy paw-print trail leading in
    c.ellipse(356, 900, 66, 30, DOG, rot=14)
    c.ellipse(668, 900, 66, 30, DOG, rot=-14)
    for x in (322, 356, 390):
        c.line(x, 884, x - 4, 906, 7, DOG_DK)
    for x in (634, 668, 702):
        c.line(x, 884, x + 4, 906, 7, DOG_DK)
    for (x, y, r) in [(724, 856, 15), (772, 820, 13), (812, 776, 11)]:
        c.ellipse(x, y, r, r * 0.8, GRAVY)
        for dx in (-r, 0, r):
            c.circle(x + dx * 0.8, y - r * 0.95, r * 0.36, GRAVY)
    # left front leg planted IN the gravy; right paw raised in surrender
    c.line(438, 700, 428, 872, 72, DOG_DK)
    c.line(438, 700, 428, 872, 58, DOG)
    c.ellipse(428, 886, 54, 29, DOG_DK)
    c.ellipse(428, 884, 50, 26, DOG)
    c.blob(428, 892, 30, GRAVY, seed=3.3)
    c.line(596, 668, 712, 540, 60, DOG)                          # raised arm
    c.ellipse(734, 514, 54, 62, DOG, rot=24)                     # raised paw
    for (x, y) in [(700, 462), (734, 448), (766, 460), (788, 488)]:
        c.ellipse(x, y, 15, 22, DOG, rot=18)                     # toes up
    c.ellipse(734, 522, 26, 32, PINK, rot=24)                    # paw pad
    for (x, y) in [(706, 486), (736, 478), (764, 490)]:
        c.circle(x, y, 10, PINK)
    c.blob(708, 552, 12, GRAVY, seed=5.1)                        # gravy on raised paw
    c.line(706, 566, 704, 588, 7, GRAVY)                         # drip
    c.circle(704, 594, 6, GRAVY)
    # ears: one up in alarm, one flat with shame
    c.ellipse(352, 330, 62, 128, EAR, rot=24)
    c.ellipse(362, 344, 34, 88, mix(EAR, PINK, 0.35), rot=24)
    c.ellipse(676, 392, 58, 118, EAR, rot=-38)
    c.ellipse(664, 402, 30, 78, mix(EAR, PINK, 0.35), rot=-38)
    # head
    c.ellipse(512, 392, 196, 172, DOG)
    c.ellipse(512, 322, 150, 96, mix(DOG, DOG_LT, 0.45))         # forehead light
    c.blob(512, 238, 34, DOG)                                    # tuft
    # collar + bell, half-hidden by chin
    c.ellipse(512, 548, 128, 40, RED)
    c.ellipse(512, 534, 128, 40, DOG)
    c.circle(512, 574, 24, GOLD)
    c.line(496, 582, 528, 582, 6, BROWN)
    c.circle(512, 592, 6, BROWN)
    # muzzle with gravy beard
    c.ellipse(512, 478, 118, 82, DOG_LT)
    c.blob(512, 522, 44, GRAVY, seed=0.4)
    c.blob(452, 500, 26, GRAVY_LT, seed=2.9)
    c.blob(574, 498, 24, GRAVY, seed=4.4)
    c.line(486, 548, 484, 584, 11, GRAVY)
    c.circle(484, 592, 9, GRAVY)
    c.line(540, 550, 544, 580, 10, GRAVY_LT)
    c.circle(544, 588, 8, GRAVY_LT)
    # nose + guilty wobbly mouth, tongue tip sneaking out
    c.ellipse(512, 442, 44, 32, NOSE)
    c.ellipse(496, 430, 15, 9, (120, 104, 104), rot=-18)
    c.line(512, 474, 512, 492, 7, NOSE)
    c.polyline([(452, 500), (478, 490), (506, 500), (534, 490), (562, 500)], 7, NOSE)
    c.ellipse(578, 512, 20, 30, PINK, rot=28)
    c.line(572, 492, 586, 530, 5, mix(PINK, RED, 0.4))
    # side-eye: big whites, pupils slid hard left toward the witnesses
    for cx in (428, 596):
        c.ellipse(cx, 372, 46, 52, WHITE)
        c.ellipse(cx, 372, 46, 52, WHITE)
    for cx in (428, 596):
        c.circle(cx - 26, 358, 21, BLACK)
        c.circle(cx - 33, 350, 7, WHITE)
    # raised worried brows, tilted in the middle
    c.polyline([(384, 306), (424, 288), (466, 300)], 13, EAR)
    c.polyline([(558, 300), (600, 288), (640, 306)], 13, EAR)
    # sweat drops of pure innocence
    for (x, y) in [(322, 268), (700, 300)]:
        c.polygon([(x, y - 26), (x - 13, y + 8), (x + 13, y + 8)], (150, 210, 232))
        c.circle(x, y + 8, 13, (150, 210, 232))
        c.circle(x - 4, y + 2, 4, WHITE)
    # Santa hat askew, flopped right; crooked halo for extra innocence
    c.polygon([(404, 238), (512, 104), (648, 154), (700, 248), (612, 270),
               (470, 270)], RED)
    c.polygon([(512, 104), (648, 154), (700, 248), (640, 226), (560, 156)], RED_DK)
    c.ellipse(512, 256, 138, 32, WHITE, rot=-7)
    c.circle(706, 260, 34, WHITE)
    c.circle(694, 248, 12, (232, 236, 240))
    for i in range(36):  # halo ring, tilted
        a = 2 * math.pi * i / 36
        x = 362 + 70 * math.cos(a)
        y = 156 + 18 * math.sin(a) - 13 * math.cos(a)
        c.circle(x, y, 6, GOLD)


def render():
    c = Canvas()
    background(c)
    table_and_chaos(c)
    family(c)
    toppled_tree(c)
    dog(c)
    turkey_disaster(c)
    scatter(c)
    # a few sparkles of fake innocence around the halo
    for (x, y, r) in [(268, 150, 20), (452, 96, 15), (786, 420, 16), (238, 470, 14)]:
        c.star(x, y, r, GOLD)
    return c.downsample()


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    path = argv[0] if argv else os.environ.get("OUTPUT_PATH", "/output/entry.png")
    size = write_png(path, SIZE, render())
    print(f"wrote {path} ({SIZE}x{SIZE}, {size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
