#!/usr/bin/env python3
"""One Image: Grandpa Napping Through His Own Birthday Surprise.

Draws a 1024x1024 cartoon of a grandpa fast asleep in his armchair while
his family tiptoes around him with cake, balloons and party hats, frozen
between shouting and whispering. Pure standard library: own rasteriser
and PNG encoder (zlib + struct), no Pillow needed.

Run: python3 -P -s main.py
Writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
OUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

# ---------------------------------------------------------------- palette
WALL      = (255, 228, 200)
WALL_DK   = (244, 210, 178)
WALL_LT   = (255, 240, 222)
FLOOR     = (198, 146, 96)
FLOOR_DK  = (172, 122, 76)
FLOOR_LT  = (216, 168, 118)
BASEBOARD = (238, 214, 186)

CHAIR     = (168, 56, 64)
CHAIR_DK  = (138, 40, 48)
CHAIR_LT  = (198, 88, 92)
CHAIR_HI  = (216, 120, 120)

SKIN      = (255, 214, 170)
SKIN_DK   = (232, 186, 140)
SKIN_LT   = (255, 232, 198)
BLUSH     = (255, 172, 152)

HAIR      = (248, 248, 252)
HAIR_DK   = (214, 218, 228)
BROW      = (228, 230, 238)

CARDIGAN  = (96, 130, 172)
CARDIGAN_DK = (72, 102, 140)
CARDIGAN_LT = (128, 162, 200)
SHIRT     = (252, 250, 244)
TIE       = (198, 64, 58)

SLIPPER   = (142, 96, 62)
SLIPPER_DK = (112, 74, 46)

INK       = (52, 36, 28)
INK_SOFT  = (88, 64, 48)

CAKE      = (255, 248, 236)
CAKE_DK   = (238, 222, 200)
FROSTING  = (255, 182, 193)
FROSTING_DK = (238, 152, 168)
CANDLE    = (255, 244, 180)
FLAME     = (255, 200, 60)
FLAME_LT  = (255, 240, 160)
PLATE     = (220, 228, 238)

BALLOON_R = (238, 72, 72)
BALLOON_B = (72, 128, 238)
BALLOON_Y = (255, 206, 64)
BALLOON_G = (88, 196, 108)
BALLOON_P = (188, 108, 224)
BALLOON_O = (255, 156, 64)
STRING    = (120, 100, 88)

HAT_R     = (238, 72, 72)
HAT_B     = (72, 128, 238)
HAT_Y     = (255, 206, 64)
HAT_G     = (88, 196, 108)
HAT_P     = (188, 108, 224)
HAT_POM   = (255, 255, 255)

PARTY_BLOWER = (255, 206, 64)
BLOWER_CURL  = (238, 72, 72)

BANNER    = (255, 252, 244)
BANNER_DK = (238, 228, 212)
BANNER_TXT = (198, 64, 58)

CONFETTI = [(238,72,72),(72,128,238),(255,206,64),(88,196,108),(188,108,224),(255,156,64)]

ZZZ       = (96, 130, 172)


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        r, g, b = bg
        row = bytes((r, g, b)) * w
        for y in range(h):
            self.px[y * w * 3:(y + 1) * w * 3] = row

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]

    def fill_ellipse(self, cx, cy, rx, ry, color):
        if rx <= 0 or ry <= 0:
            return
        x0 = max(0, int(cx - rx))
        x1 = min(self.w, int(cx + rx) + 1)
        y0 = max(0, int(cy - ry))
        y1 = min(self.h, int(cy + ry) + 1)
        for y in range(y0, y1):
            dy = (y - cy) / ry
            dy2 = dy * dy
            if dy2 > 1.0:
                continue
            dx_max = rx * math.sqrt(1.0 - dy2)
            xa = max(0, int(cx - dx_max))
            xb = min(self.w, int(cx + dx_max) + 1)
            if xb <= xa:
                continue
            base = (y * self.w) * 3
            self.px[base + xa * 3:base + xb * 3] = bytes(color) * (xb - xa)

    def fill_circle(self, cx, cy, r, color):
        self.fill_ellipse(cx, cy, r, r, color)

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(x0)); x1 = min(self.w, int(x1))
        y0 = max(0, int(y0)); y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            base = (y * self.w + x0) * 3
            self.px[base:base + (x1 - x0) * 3] = row

    def fill_poly(self, pts, color):
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h, int(max(ys)) + 1)
        n = len(pts)
        for y in range(y0, y1):
            xs = []
            for i in range(n):
                x1_, y1_ = pts[i]
                x2_, y2_ = pts[(i + 1) % n]
                if (y1_ <= y < y2_) or (y2_ <= y < y1_):
                    t = (y - y1_) / (y2_ - y1_)
                    xs.append(x1_ + t * (x2_ - x1_))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                xa = max(0, int(xs[i]))
                xb = min(self.w, int(xs[i + 1]) + 1)
                if xb <= xa:
                    continue
                base = (y * self.w) * 3
                self.px[base + xa * 3:base + xb * 3] = bytes(color) * (xb - xa)

    def stroke_ellipse(self, cx, cy, rx, ry, color, thick=3):
        steps = max(24, int((rx + ry) * 2))
        for i in range(steps):
            a = 2 * math.pi * i / steps
            x = cx + rx * math.cos(a)
            y = cy + ry * math.sin(a)
            self.fill_circle(int(x), int(y), thick, color)

    def stroke_line(self, x0, y0, x1, y1, color, thick=3):
        dx = x1 - x0
        dy = y1 - y0
        steps = max(abs(dx), abs(dy), 1)
        for i in range(int(steps) + 1):
            t = i / steps
            x = x0 + t * dx
            y = y0 + t * dy
            self.fill_circle(int(x), int(y), thick, color)

    def stroke_arc(self, cx, cy, rx, ry, a0, a1, color, thick=3):
        steps = max(12, int(abs(a1 - a0) * (rx + ry) / 2))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = cx + rx * math.cos(a)
            y = cy + ry * math.sin(a)
            self.fill_circle(int(x), int(y), thick, color)

    def fill_round_rect(self, x0, y0, x1, y1, r, color):
        self.fill_rect(x0 + r, y0, x1 - r, y1, color)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color)
        self.fill_circle(x0 + r, y0 + r, r, color)
        self.fill_circle(x1 - r, y0 + r, r, color)
        self.fill_circle(x0 + r, y1 - r, r, color)
        self.fill_circle(x1 - r, y1 - r, r, color)


def draw_background(c):
    # Wall with subtle vertical gradient bands
    for y in range(0, 720, 4):
        t = y / 720.0
        r = int(WALL[0] + (WALL_DK[0] - WALL[0]) * t * 0.3)
        g = int(WALL[1] + (WALL_DK[1] - WALL[1]) * t * 0.3)
        b = int(WALL[2] + (WALL_DK[2] - WALL[2]) * t * 0.3)
        c.fill_rect(0, y, W, y + 4, (r, g, b))
    # Floor
    c.fill_rect(0, 720, W, H, FLOOR)
    # Floorboard lines
    for y in range(740, H, 56):
        c.fill_rect(0, y, W, y + 3, FLOOR_DK)
    for x in range(0, W, 128):
        off = 28 if (x // 128) % 2 == 0 else 0
        c.fill_rect(x + off, 720, x + off + 3, H, FLOOR_DK)
    # Baseboard
    c.fill_rect(0, 712, W, 728, BASEBOARD)
    c.fill_rect(0, 712, W, 716, WALL_LT)
    # Oval rug under the chair
    c.fill_ellipse(512, 860, 380, 90, (196, 88, 92))
    c.fill_ellipse(512, 860, 360, 78, (216, 120, 120))
    c.fill_ellipse(512, 860, 340, 66, (196, 88, 92))
    c.stroke_ellipse(512, 860, 380, 90, (148, 56, 60), 4)


def draw_balloon(c, cx, cy, r, color, string_len=80, sway=0.0):
    # String
    c.stroke_line(cx, cy + r, cx + sway * 20, cy + r + string_len, STRING, 2)
    # Balloon body
    c.fill_ellipse(cx, cy, r, r * 1.15, color)
    # Highlight
    c.fill_ellipse(cx - r * 0.3, cy - r * 0.35, r * 0.22, r * 0.28, (255, 255, 255))
    # Knot
    c.fill_poly([(cx - 5, cy + r * 1.1), (cx + 5, cy + r * 1.1), (cx, cy + r * 1.25)], color)


def draw_party_hat(c, cx, cy, w, h, color, tilt=0.0):
    # Cone
    pts = [
        (cx - w / 2, cy),
        (cx + w / 2, cy),
        (cx + tilt * h, cy - h),
    ]
    c.fill_poly(pts, color)
    # Stripes
    for i in range(1, 4):
        t = i / 4.0
        y = cy - h * t
        half = (w / 2) * (1 - t)
        c.stroke_line(cx - half, y, cx + half, y, (255, 255, 255), 2)
    # Pom-pom
    c.fill_circle(cx + tilt * h, cy - h, 8, HAT_POM)
    # Outline
    c.stroke_line(cx - w / 2, cy, cx + tilt * h, cy - h, INK, 2)
    c.stroke_line(cx + w / 2, cy, cx + tilt * h, cy - h, INK, 2)


def draw_zzz(c, x, y, size, color):
    # Draw a "Z" shape
    s = size
    c.stroke_line(x, y, x + s, y, color, 3)
    c.stroke_line(x + s, y, x, y + s, color, 3)
    c.stroke_line(x, y + s, x + s, y + s, color, 3)


def draw_grandpa(c):
    cx = 512
    # ---- Armchair (behind grandpa) ----
    # Back rest
    c.fill_round_rect(cx - 220, 280, cx + 220, 640, 60, CHAIR_DK)
    c.fill_round_rect(cx - 200, 300, cx + 200, 620, 50, CHAIR)
    # Back cushion tufts
    for tx in range(cx - 140, cx + 160, 70):
        c.fill_circle(tx, 360, 6, CHAIR_DK)
        c.fill_circle(tx, 480, 6, CHAIR_DK)
    # Armrests
    c.fill_round_rect(cx - 280, 520, cx - 180, 680, 30, CHAIR_DK)
    c.fill_round_rect(cx + 180, 520, cx + 280, 680, 30, CHAIR_DK)
    c.fill_round_rect(cx - 270, 530, cx - 190, 670, 25, CHAIR)
    c.fill_round_rect(cx + 190, 530, cx + 270, 670, 25, CHAIR)
    # Armrest tops (highlight)
    c.fill_ellipse(cx - 230, 540, 45, 18, CHAIR_HI)
    c.fill_ellipse(cx + 230, 540, 45, 18, CHAIR_HI)
    # Seat cushion
    c.fill_round_rect(cx - 200, 620, cx + 200, 720, 30, CHAIR_DK)
    c.fill_round_rect(cx - 190, 625, cx + 190, 710, 25, CHAIR)
    # Chair legs
    c.fill_rect(cx - 190, 720, cx - 170, 780, CHAIR_DK)
    c.fill_rect(cx + 170, 720, cx + 190, 780, CHAIR_DK)
    c.fill_rect(cx - 260, 680, cx - 240, 780, CHAIR_DK)
    c.fill_rect(cx + 240, 680, cx + 260, 780, CHAIR_DK)

    # ---- Grandpa body ----
    # Cardigan torso
    c.fill_ellipse(cx, 580, 130, 110, CARDIGAN)
    # Shirt V
    c.fill_poly([(cx - 40, 500), (cx + 40, 500), (cx, 580)], SHIRT)
    # Tie
    c.fill_poly([(cx - 12, 510), (cx + 12, 510), (cx + 8, 570), (cx, 590), (cx - 8, 570)], TIE)
    # Cardigan buttons
    for by in range(540, 660, 30):
        c.fill_circle(cx, by, 5, CARDIGAN_DK)
    # Cardigan outline
    c.stroke_ellipse(cx, 580, 130, 110, INK, 3)

    # Arms resting on armrests, kept clear of the family
    # Left arm
    c.stroke_line(cx - 100, 540, cx - 185, 575, CARDIGAN, 16)
    c.fill_circle(cx - 195, 580, 15, SKIN)
    c.stroke_ellipse(cx - 195, 580, 15, 15, INK, 2)
    # Right arm
    c.stroke_line(cx + 100, 540, cx + 185, 575, CARDIGAN, 16)
    c.fill_circle(cx + 195, 580, 15, SKIN)
    c.stroke_ellipse(cx + 195, 580, 15, 15, INK, 2)

    # Legs in slippers
    c.fill_ellipse(cx - 60, 740, 40, 25, SLIPPER)
    c.fill_ellipse(cx + 60, 740, 40, 25, SLIPPER)
    c.stroke_ellipse(cx - 60, 740, 40, 25, INK, 2)
    c.stroke_ellipse(cx + 60, 740, 40, 25, INK, 2)
    # Slipper fluff
    c.fill_ellipse(cx - 60, 725, 30, 10, (240, 230, 220))
    c.fill_ellipse(cx + 60, 725, 30, 10, (240, 230, 220))

    # ---- Grandpa head ----
    hy = 420
    # Ears
    c.fill_ellipse(cx - 75, hy + 10, 18, 25, SKIN)
    c.fill_ellipse(cx + 75, hy + 10, 18, 25, SKIN)
    c.stroke_ellipse(cx - 75, hy + 10, 18, 25, INK, 2)
    c.stroke_ellipse(cx + 75, hy + 10, 18, 25, INK, 2)
    # Head (slightly egg-shaped, wider at bottom)
    c.fill_ellipse(cx, hy, 72, 82, SKIN)
    c.stroke_ellipse(cx, hy, 72, 82, INK, 3)
    # Bald top highlight
    c.fill_ellipse(cx - 15, hy - 30, 30, 22, SKIN_LT)
    # White side hair (horseshoe pattern)
    c.fill_ellipse(cx - 62, hy + 5, 22, 35, HAIR)
    c.fill_ellipse(cx + 62, hy + 5, 22, 35, HAIR)
    c.fill_ellipse(cx - 55, hy + 40, 18, 20, HAIR)
    c.fill_ellipse(cx + 55, hy + 40, 18, 20, HAIR)
    # Hair outlines
    c.stroke_ellipse(cx - 62, hy + 5, 22, 35, HAIR_DK, 2)
    c.stroke_ellipse(cx + 62, hy + 5, 22, 35, HAIR_DK, 2)

    # Eyebrows (bushy white, raised in sleep)
    c.stroke_arc(cx - 32, hy - 18, 22, 10, math.pi * 1.1, math.pi * 1.9, BROW, 5)
    c.stroke_arc(cx + 32, hy - 18, 22, 10, math.pi * 1.1, math.pi * 1.9, BROW, 5)

    # Closed eyes (peaceful curved lines, curving down)
    c.stroke_arc(cx - 30, hy + 5, 18, 8, 0.15 * math.pi, 0.85 * math.pi, INK, 3)
    c.stroke_arc(cx + 30, hy + 5, 18, 8, 0.15 * math.pi, 0.85 * math.pi, INK, 3)
    # Eyelashes
    c.stroke_line(cx - 42, hy + 10, cx - 46, hy + 14, INK, 2)
    c.stroke_line(cx + 42, hy + 10, cx + 46, hy + 14, INK, 2)

    # Glasses pushed up on forehead
    c.stroke_ellipse(cx - 30, hy - 42, 20, 14, INK_SOFT, 2)
    c.stroke_ellipse(cx + 30, hy - 42, 20, 14, INK_SOFT, 2)
    c.stroke_line(cx - 10, hy - 42, cx + 10, hy - 42, INK_SOFT, 2)
    c.stroke_line(cx - 50, hy - 42, cx - 65, hy - 38, INK_SOFT, 2)
    c.stroke_line(cx + 50, hy - 42, cx + 65, hy - 38, INK_SOFT, 2)

    # Big round nose
    c.fill_ellipse(cx, hy + 28, 16, 14, SKIN_DK)
    c.stroke_ellipse(cx, hy + 28, 16, 14, INK, 2)
    c.fill_ellipse(cx - 5, hy + 24, 5, 4, SKIN_LT)

    # Rosy cheeks
    c.fill_ellipse(cx - 45, hy + 35, 14, 10, BLUSH)
    c.fill_ellipse(cx + 45, hy + 35, 14, 10, BLUSH)

    # Open snoring mouth (oval, dark inside)
    c.fill_ellipse(cx, hy + 58, 18, 14, (120, 60, 60))
    c.stroke_ellipse(cx, hy + 58, 18, 14, INK, 2)
    # Tongue
    c.fill_ellipse(cx, hy + 64, 10, 6, (228, 120, 120))
    # A little snore bubble from mouth
    c.fill_circle(cx + 30, hy + 70, 5, (200, 220, 255))
    c.fill_circle(cx + 42, hy + 62, 7, (200, 220, 255))
    c.stroke_ellipse(cx + 42, hy + 62, 7, 7, INK_SOFT, 1)

    # ---- Z Z Z floating up ----
    draw_zzz(c, cx + 90, hy - 80, 22, ZZZ)
    draw_zzz(c, cx + 130, hy - 130, 28, ZZZ)
    draw_zzz(c, cx + 180, hy - 195, 36, ZZZ)


def draw_cake(c, cx, cy):
    # Plate
    c.fill_ellipse(cx, cy + 50, 70, 12, PLATE)
    c.stroke_ellipse(cx, cy + 50, 70, 12, INK_SOFT, 2)
    # Cake body (two layers)
    c.fill_rect(cx - 55, cy - 10, cx + 55, cy + 50, CAKE)
    c.fill_rect(cx - 55, cy - 10, cx + 55, cy + 50, CAKE)
    c.stroke_line(cx - 55, cy - 10, cx - 55, cy + 50, INK, 2)
    c.stroke_line(cx + 55, cy - 10, cx + 55, cy + 50, INK, 2)
    c.stroke_line(cx - 55, cy + 50, cx + 55, cy + 50, INK, 2)
    # Frosting drip on top
    c.fill_ellipse(cx, cy - 10, 55, 14, FROSTING)
    for dx in range(-50, 60, 20):
        c.fill_ellipse(cx + dx, cy + 2, 8, 12, FROSTING)
    c.stroke_ellipse(cx, cy - 10, 55, 14, FROSTING_DK, 2)
    # Middle layer line
    c.stroke_line(cx - 55, cy + 20, cx + 55, cy + 20, CAKE_DK, 2)
    # Candles (5)
    for i, dx in enumerate(range(-40, 50, 20)):
        cx_, cy_ = cx + dx, cy - 30
        # Candle stick
        c.fill_rect(cx_ - 3, cy_ - 20, cx_ + 3, cy_ + 10, CANDLE)
        c.stroke_line(cx_ - 3, cy_ - 20, cx_ - 3, cy_ + 10, INK_SOFT, 1)
        c.stroke_line(cx_ + 3, cy_ - 20, cx_ + 3, cy_ + 10, INK_SOFT, 1)
        # Flame
        c.fill_ellipse(cx_, cy_ - 28, 5, 10, FLAME)
        c.fill_ellipse(cx_, cy_ - 30, 3, 6, FLAME_LT)
    # Sprinkles on frosting
    import random
    random.seed(42)
    for _ in range(20):
        sx = cx + random.randint(-45, 45)
        sy = cy - 10 + random.randint(-8, 8)
        col = CONFETTI[random.randint(0, len(CONFETTI) - 1)]
        c.fill_rect(sx, sy, sx + 4, sy + 2, col)


def draw_family_member(c, cx, cy, scale, shirt_color, hat_color, pose="tiptoe", holding=None):
    """Draw a simplified cartoon family member.
    pose: 'tiptoe', 'shhh', 'cake', 'balloons'
    """
    s = scale
    # Legs (on tiptoe)
    c.stroke_line(cx - 12 * s, cy + 60 * s, cx - 15 * s, cy + 100 * s, INK_SOFT, int(8 * s))
    c.stroke_line(cx + 12 * s, cy + 60 * s, cx + 15 * s, cy + 100 * s, INK_SOFT, int(8 * s))
    # Feet (tiptoe - pointed)
    c.fill_ellipse(cx - 18 * s, cy + 105 * s, 12 * s, 6 * s, INK)
    c.fill_ellipse(cx + 18 * s, cy + 105 * s, 12 * s, 6 * s, INK)
    # Body
    c.fill_ellipse(cx, cy + 20 * s, 30 * s, 45 * s, shirt_color)
    c.stroke_ellipse(cx, cy + 20 * s, 30 * s, 45 * s, INK, 2)
    # Head
    hy = cy - 40 * s
    c.fill_circle(cx, hy, 28 * s, SKIN)
    c.stroke_ellipse(cx, hy, 28 * s, 28 * s, INK, 2)
    # Hair
    c.fill_ellipse(cx, hy - 18 * s, 26 * s, 14 * s, (92, 62, 42))
    # Eyes (wide, excited)
    c.fill_circle(cx - 10 * s, hy - 2 * s, 5 * s, (255, 255, 255))
    c.fill_circle(cx + 10 * s, hy - 2 * s, 5 * s, (255, 255, 255))
    c.fill_circle(cx - 10 * s, hy - 2 * s, 2.5 * s, INK)
    c.fill_circle(cx + 10 * s, hy - 2 * s, 2.5 * s, INK)
    # Eyebrows (raised)
    c.stroke_arc(cx - 10 * s, hy - 12 * s, 8 * s, 4 * s, math.pi * 1.1, math.pi * 1.9, INK, 2)
    c.stroke_arc(cx + 10 * s, hy - 12 * s, 8 * s, 4 * s, math.pi * 1.1, math.pi * 1.9, INK, 2)
    # Mouth (open in suppressed cheer)
    c.fill_ellipse(cx, hy + 12 * s, 8 * s, 6 * s, (150, 70, 70))
    c.stroke_ellipse(cx, hy + 12 * s, 8 * s, 6 * s, INK, 1)
    # Cheeks
    c.fill_ellipse(cx - 18 * s, hy + 8 * s, 6 * s, 4 * s, BLUSH)
    c.fill_ellipse(cx + 18 * s, hy + 8 * s, 6 * s, 4 * s, BLUSH)
    # Party hat
    draw_party_hat(c, cx, hy - 22 * s, 36 * s, 50 * s, hat_color, tilt=0.1)

    # Arms based on pose
    if pose == "shhh":
        # One finger to lips
        c.stroke_line(cx - 25 * s, cy + 10 * s, cx - 5 * s, hy + 14 * s, shirt_color, int(10 * s))
        c.fill_circle(cx - 5 * s, hy + 14 * s, 6 * s, SKIN)
        c.stroke_ellipse(cx - 5 * s, hy + 14 * s, 6 * s, 6 * s, INK, 1)
        # Finger
        c.stroke_line(cx - 5 * s, hy + 14 * s, cx, hy + 10 * s, SKIN, int(3 * s))
        # Other arm raised with party blower
        c.stroke_line(cx + 25 * s, cy + 10 * s, cx + 55 * s, cy - 25 * s, shirt_color, int(10 * s))
        c.fill_circle(cx + 55 * s, cy - 25 * s, 6 * s, SKIN)
        c.stroke_ellipse(cx + 55 * s, cy - 25 * s, 6 * s, 6 * s, INK, 1)
        # Party blower: mouthpiece + half-unrolled curled tube
        c.fill_rect(cx + 55 * s, cy - 30 * s, cx + 75 * s, cy - 20 * s, PARTY_BLOWER)
        c.stroke_line(cx + 55 * s, cy - 30 * s, cx + 75 * s, cy - 30 * s, INK, 1)
        c.stroke_line(cx + 55 * s, cy - 20 * s, cx + 75 * s, cy - 20 * s, INK, 1)
        # Curled end (the part that unrolls when blown)
        c.stroke_arc(cx + 85 * s, cy - 25 * s, 12 * s, 10 * s, -0.5 * math.pi, 1.2 * math.pi, BLOWER_CURL, int(4 * s))
        c.stroke_arc(cx + 85 * s, cy - 25 * s, 12 * s, 10 * s, -0.5 * math.pi, 1.2 * math.pi, INK, 1)
    elif pose == "cake":
        # Both arms forward holding cake
        c.stroke_line(cx - 25 * s, cy + 10 * s, cx - 20 * s, cy + 40 * s, shirt_color, int(10 * s))
        c.stroke_line(cx + 25 * s, cy + 10 * s, cx + 20 * s, cy + 40 * s, shirt_color, int(10 * s))
        c.fill_circle(cx - 20 * s, cy + 42 * s, 6 * s, SKIN)
        c.fill_circle(cx + 20 * s, cy + 42 * s, 6 * s, SKIN)
    elif pose == "balloons":
        # One arm up holding balloon strings
        c.stroke_line(cx + 25 * s, cy + 10 * s, cx + 45 * s, cy - 30 * s, shirt_color, int(10 * s))
        c.fill_circle(cx + 45 * s, cy - 30 * s, 6 * s, SKIN)
        # Other arm out
        c.stroke_line(cx - 25 * s, cy + 10 * s, cx - 45 * s, cy + 30 * s, shirt_color, int(10 * s))
        c.fill_circle(cx - 45 * s, cy + 30 * s, 6 * s, SKIN)
    else:  # tiptoe, arms slightly out
        c.stroke_line(cx - 25 * s, cy + 10 * s, cx - 40 * s, cy + 30 * s, shirt_color, int(10 * s))
        c.stroke_line(cx + 25 * s, cy + 10 * s, cx + 40 * s, cy + 30 * s, shirt_color, int(10 * s))
        c.fill_circle(cx - 40 * s, cy + 30 * s, 6 * s, SKIN)
        c.fill_circle(cx + 40 * s, cy + 30 * s, 6 * s, SKIN)


def draw_banner(c):
    # Drooping "HAPPY BIRTHDAY" banner across the top
    x0, y0 = 180, 80
    x1, y1 = 844, 80
    # String
    c.stroke_line(x0, y0 - 20, x1, y1 - 20, INK_SOFT, 2)
    # Banner flags (triangles hanging down)
    colors = [HAT_R, HAT_B, HAT_Y, HAT_G, (188, 108, 224), (255, 156, 64)]
    n = 8
    for i in range(n):
        fx = x0 + (x1 - x0) * i / n
        fx1 = x0 + (x1 - x0) * (i + 1) / n
        col = colors[i % len(colors)]
        # Slight droop in the middle
        mid = (fx + fx1) / 2
        droop = 30 * math.sin(math.pi * i / n)
        pts = [(fx, y0 - 15), (fx1, y0 - 15), (mid, y0 + 40 + droop)]
        c.fill_poly(pts, col)
        c.stroke_line(fx, y0 - 15, mid, y0 + 40 + droop, INK, 1)
        c.stroke_line(fx1, y0 - 15, mid, y0 + 40 + droop, INK, 1)


def draw_confetti(c):
    import random
    random.seed(123)
    for _ in range(60):
        x = random.randint(30, W - 30)
        y = random.randint(120, 700)
        # Avoid the center (grandpa's face area)
        if 380 < x < 650 and 320 < y < 520:
            continue
        col = CONFETTI[random.randint(0, len(CONFETTI) - 1)]
        size = random.randint(3, 6)
        c.fill_rect(x, y, x + size, y + size // 2, col)


# Keep the central sleeper visually quiet against the frozen party.
def render():
    c = Canvas(W, H, WALL)
    draw_background(c)
    draw_banner(c)
    draw_confetti(c)

    # Balloons (behind family, around the scene)
    draw_balloon(c, 120, 280, 40, BALLOON_R, string_len=120, sway=0.3)
    draw_balloon(c, 180, 220, 35, BALLOON_B, string_len=140, sway=-0.2)
    draw_balloon(c, 90, 380, 38, BALLOON_Y, string_len=100, sway=0.1)
    draw_balloon(c, 900, 260, 42, BALLOON_G, string_len=130, sway=-0.3)
    draw_balloon(c, 950, 360, 36, BALLOON_P, string_len=110, sway=0.2)
    draw_balloon(c, 860, 200, 34, BALLOON_O, string_len=150, sway=-0.1)

    # Grandpa (center, the star)
    draw_grandpa(c)

    # Family members around him
    # Left: kid with balloons
    draw_family_member(c, 160, 540, 1.1, (255, 156, 64), HAT_Y, pose="balloons")
    # Left-center: adult holding cake
    draw_family_member(c, 300, 560, 1.15, (88, 196, 108), HAT_G, pose="cake")
    draw_cake(c, 300, 470)
    # Right-center: adult doing "shhh" with party blower
    draw_family_member(c, 740, 560, 1.15, (188, 108, 224), HAT_P, pose="shhh")
    # Right: kid on tiptoe
    draw_family_member(c, 880, 540, 1.1, (72, 128, 238), HAT_B, pose="tiptoe")

    # Encode PNG
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter type 0 (none)
        raw.extend(c.px[y * W * 3:(y + 1) * W * 3])

    compressed = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", compressed)
    png += chunk(b"IEND", b"")

    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    print(f"Wrote {path} ({len(png)} bytes)")


if __name__ == "__main__":
    render()
