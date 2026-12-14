#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot's first sourdough.

Pure standard-library procedural illustration.  A tiny earnest kitchen
robot, white with flour, stands on tiptoe on a warm wooden counter and
hoists a wooden board overhead; its first sourdough is hilariously
lopsided and sags over the board's low edge while steam curls into a
little heart.  Rendered with signed-distance shapes, soft gradients,
rim light and drop shadows, then encoded as a 1024x1024 PNG.
"""
import math
import os
import struct
import zlib

W = H = 1024
img = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t),
            lerp(c1[2], c2[2], t))


def shade(c, f):
    return (clamp(c[0] * f, 0, 255), clamp(c[1] * f, 0, 255),
            clamp(c[2] * f, 0, 255))


def blend(x, y, col, a):
    if a <= 0.0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1.0:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    img[i] = int(img[i] * ia + col[0] * a)
    img[i + 1] = int(img[i + 1] * ia + col[1] * a)
    img[i + 2] = int(img[i + 2] * ia + col[2] * a)


def bbox(cx, cy, r):
    return (max(0, int(cx - r - 2)), max(0, int(cy - r - 2)),
            min(W - 1, int(cx + r + 2)), min(H - 1, int(cy + r + 2)))


def ellipse(cx, cy, rx, ry, col, alpha=1.0, angle=0.0, feather=1.6,
            light=0.0, hi=None):
    """Filled ellipse; light>0 adds a soft top-left highlight falloff."""
    ca, sa = math.cos(angle), math.sin(angle)
    r = max(rx, ry) + feather + 2
    x0, y0, x1, y1 = bbox(cx, cy, r)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            d = math.sqrt(u * u + v * v)
            if d > 1.0 + feather / min(rx, ry):
                continue
            a = alpha * clamp((1.0 - d) * min(rx, ry) / feather + 0.5)
            c = col
            if light:
                f = 1.0 + light * (-0.55 * u - 0.75 * v) \
                    - 0.16 * light * d * d
                c = shade(col, f)
                if hi is not None:
                    g = clamp(1.0 - ((u + 0.38) ** 2 + (v + 0.45) ** 2)
                              * 2.4)
                    c = mix(c, hi, g * 0.55)
            blend(x, y, c, a)


def capsule(x1, y1, x2, y2, rad, col, alpha=1.0, feather=1.6, light=0.0):
    vx, vy = x2 - x1, y2 - y1
    ll = vx * vx + vy * vy or 1.0
    x0 = max(0, int(min(x1, x2) - rad - feather - 2))
    x1b = min(W - 1, int(max(x1, x2) + rad + feather + 2))
    y0 = max(0, int(min(y1, y2) - rad - feather - 2))
    y1b = min(H - 1, int(max(y1, y2) + rad + feather + 2))
    for y in range(y0, y1b + 1):
        for x in range(x0, x1b + 1):
            t = clamp(((x - x1) * vx + (y - y1) * vy) / ll)
            px, py = x1 + vx * t, y1 + vy * t
            d = math.hypot(x - px, y - py)
            if d > rad + feather:
                continue
            a = alpha * clamp((rad - d) / feather + 0.5)
            c = col
            if light:
                # round shading across the limb, lit from upper-left
                nx = (x - px) / rad if rad else 0.0
                ny = (y - py) / rad if rad else 0.0
                c = shade(col, 1.0 + light * (-0.5 * nx - 0.65 * ny)
                          - 0.22 * light * (d / rad) ** 2)
            blend(x, y, c, a)


def rrect(cx, cy, hw, hh, rad, col, alpha=1.0, angle=0.0, feather=1.6,
          light=0.0):
    ca, sa = math.cos(angle), math.sin(angle)
    r = math.hypot(hw, hh) + feather + 2
    x0, y0, x1, y1 = bbox(cx, cy, r)
    for y in range(y0, y1 + 1):
        dy = y - cy
        for x in range(x0, x1 + 1):
            dx = x - cx
            u = dx * ca + dy * sa
            v = -dx * sa + dy * ca
            qx = abs(u) - (hw - rad)
            qy = abs(v) - (hh - rad)
            d = math.hypot(max(qx, 0.0), max(qy, 0.0)) \
                + min(max(qx, qy), 0.0) - rad
            if d > feather:
                continue
            a = alpha * clamp(-d / feather + 0.5)
            c = col
            if light:
                c = shade(col, 1.0 + light * (-0.35 * u / hw
                                              - 0.8 * v / hh))
            blend(x, y, c, a)


def arc(cx, cy, rad, a0, a1, width, col, alpha=1.0, feather=1.6):
    steps = max(8, int(abs(a1 - a0) * rad / 4))
    px = cx + rad * math.cos(a0)
    py = cy + rad * math.sin(a0)
    for i in range(1, steps + 1):
        t = a0 + (a1 - a0) * i / steps
        x = cx + rad * math.cos(t)
        y = cy + rad * math.sin(t)
        capsule(px, py, x, y, width, col, alpha, feather)
        px, py = x, y


def polyline(pts, width, col, alpha=1.0, feather=1.6):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        capsule(x1, y1, x2, y2, width, col, alpha, feather)


def sparkle(cx, cy, r, col, alpha=0.9):
    capsule(cx - r, cy, cx + r, cy, 2.6, col, alpha, 2.2)
    capsule(cx, cy - r, cx, cy + r, 2.6, col, alpha, 2.2)
    ellipse(cx, cy, 5, 5, col, alpha, feather=2.5)


# ---------------------------------------------------------------- palette
CREAM = (252, 238, 214)
ENAMEL = (250, 243, 228)
ENAMEL_SH = (214, 196, 168)
TEAL = (38, 128, 124)
TEAL_DK = (23, 84, 86)
SCREEN = (26, 52, 58)
AMBER = (255, 190, 74)
AMBER_HI = (255, 232, 168)
ROSE = (244, 138, 122)
WOOD = (168, 108, 62)
WOOD_DK = (122, 74, 40)
CRUST = (196, 116, 48)
CRUST_HI = (238, 172, 92)
CRUST_DK = (140, 74, 30)
FLOUR = (255, 252, 246)
WHITE = (255, 255, 255)


def background():
    top, mid, bot = (250, 226, 188), (246, 204, 158), (232, 172, 122)
    for y in range(H):
        t = y / H
        c = mix(top, mid, t * 1.6) if t < 0.62 else \
            mix(mid, bot, (t - 0.62) / 0.38)
        for x in range(W):
            # warm window glow, upper left
            g = clamp(1.0 - math.hypot(x - 210, y - 190) / 640.0)
            cc = mix(c, (255, 246, 216), g * g * 0.55)
            i = (y * W + x) * 3
            img[i], img[i + 1], img[i + 2] = int(cc[0]), int(cc[1]), \
                int(cc[2])
    # arched window, soft and low contrast
    rrect(196, 300, 128, 215, 120, (255, 242, 205), 0.75)
    rrect(196, 300, 112, 199, 104, (255, 248, 224), 0.85)
    capsule(196, 108, 196, 500, 7, (226, 182, 128), 0.55)
    capsule(88, 300, 304, 300, 7, (226, 182, 128), 0.55)
    ellipse(150, 205, 52, 52, (255, 226, 150), 0.8, feather=26)
    # quiet shelf with jars, upper right, clear of the board
    rrect(862, 196, 132, 12, 6, (196, 138, 90), 0.7)
    for jx, jh, jc in ((782, 58, (214, 164, 116)), (858, 76, (198, 150, 104)),
                       (930, 50, (222, 176, 126))):
        rrect(jx, 196 - jh // 2 - 8, 27, jh // 2, 11, jc, 0.6)
        rrect(jx, 196 - jh - 13, 30, 8, 4, (176, 122, 80), 0.6)
    # bunting of soft dots across the top
    for i in range(9):
        bx = 90 + i * 106
        by = 58 + 26 * math.sin(i / 8 * math.pi)
        ellipse(bx, by, 11, 11, (232, 150, 104), 0.5, feather=3)
    # wooden counter
    for y in range(806, H):
        t = (y - 806) / (H - 806)
        c = mix((196, 132, 80), (146, 90, 52), t)
        for x in range(W):
            grain = 0.96 + 0.04 * math.sin(x * 0.011 + y * 0.35)
            i = (y * W + x) * 3
            img[i] = int(c[0] * grain)
            img[i + 1] = int(c[1] * grain)
            img[i + 2] = int(c[2] * grain)
    rrect(512, 810, 540, 12, 6, (222, 160, 102), 0.9)
    for px in (150, 512, 874):
        capsule(px, 826, px, 1020, 3, (120, 72, 40), 0.35)


def flour_puff(cx, cy, r, alpha=0.85):
    for dx, dy, rr in ((0, 0, 1.0), (-0.62, 0.22, 0.66), (0.62, 0.2, 0.7),
                       (-0.3, -0.42, 0.58), (0.34, -0.4, 0.6)):
        ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.82,
                FLOUR, alpha, feather=r * 0.34)


def robot():
    # ground shadow + flour spill underfoot
    ellipse(512, 952, 300, 42, (90, 48, 26), 0.34, feather=30)
    ellipse(512, 940, 262, 34, FLOUR, 0.55, feather=22)
    # legs on tiptoe (one heel kicked up with effort)
    capsule(448, 852, 438, 922, 30, TEAL_DK, light=0.5)
    capsule(578, 852, 606, 904, 30, TEAL_DK, light=0.5)
    ellipse(432, 934, 52, 20, (64, 64, 72), light=0.55)          # flat foot
    ellipse(632, 918, 50, 19, (64, 64, 72), angle=-0.5, light=0.55)
    ellipse(432, 926, 40, 12, FLOUR, 0.75, feather=7)             # floury toes
    ellipse(626, 906, 36, 11, FLOUR, 0.7, angle=-0.5, feather=7)
    # arms reaching up to the board (behind body, in front of bg);
    # teal sleeves so the raised arms read against the cream wall
    for sx, ex, hx, hy in ((386, 292, 336, 356), (638, 738, 694, 300)):
        capsule(sx, 716, ex, 540, 36, TEAL, light=0.55)
        capsule(ex, 540, hx, hy + 30, 30, (196, 208, 204), light=0.6)
        ellipse(ex, 540, 39, 39, TEAL_DK, light=0.5)              # elbow joint
        ellipse(ex, 540, 16, 16, AMBER, light=0.4)
        ellipse(sx, 716, 46, 46, TEAL_DK, light=0.5)              # shoulder
        ellipse(sx, 716, 18, 18, AMBER, light=0.4)
    # chubby body, with a soft shaded rim so it separates from the wall
    ellipse(512, 780, 184, 152, ENAMEL_SH, light=0.4)
    ellipse(512, 772, 178, 148, ENAMEL, light=0.62, hi=WHITE)
    ellipse(512, 772, 178, 148, ENAMEL_SH, 0.0)
    # apron, dusted white, with a pocket and a flour handprint heart
    ellipse(512, 796, 128, 118, (250, 246, 236), light=0.4)
    capsule(414, 716, 610, 716, 10, TEAL, 0.9)
    rrect(512, 868, 58, 34, 13, (238, 228, 208), light=0.3)
    capsule(456, 838, 568, 838, 4, (206, 188, 158), 0.8)
    for dx, dy, r in ((-64, 6, 32), (58, -30, 40), (70, 44, 26)):
        ellipse(512 + dx, 796 + dy, r, r * 0.8, FLOUR, 0.8, feather=13)
    # little heart pressed into the flour on the apron, clear of the pocket
    ellipse(496, 764, 16, 16, (240, 160, 140), 0.9, feather=4)
    ellipse(528, 764, 16, 16, (240, 160, 140), 0.9, feather=4)
    polyline([(483, 772), (512, 806), (541, 772)], 14, (240, 160, 140),
             0.9, 4)
    # neck ring
    rrect(512, 656, 62, 20, 10, TEAL, light=0.5)
    # big round head, shaded rim first for a clean silhouette
    ellipse(512, 536, 202, 176, ENAMEL_SH, light=0.4)
    ellipse(512, 528, 196, 172, ENAMEL, light=0.66, hi=WHITE)
    # ear caps
    ellipse(318, 540, 34, 52, TEAL, light=0.55)
    ellipse(706, 540, 34, 52, TEAL, light=0.55)
    ellipse(318, 540, 15, 26, AMBER, light=0.4)
    ellipse(706, 540, 15, 26, AMBER, light=0.4)
    # face screen
    ellipse(512, 540, 158, 132, SCREEN, light=0.35, hi=(90, 140, 140))
    ellipse(452, 452, 74, 34, WHITE, 0.20, angle=-0.5, feather=18)
    # left eye: glowing happy squint, squeezed shut with pride
    arc(446, 548, 44, math.pi * 1.08, math.pi * 1.92, 17, AMBER, 0.35, 9)
    arc(446, 548, 44, math.pi * 1.08, math.pi * 1.92, 10, AMBER_HI, 1.0, 3)
    # right eye: round, glancing up at the sagging loaf
    ellipse(584, 522, 34, 40, AMBER, 0.35, feather=12)
    ellipse(584, 522, 27, 33, AMBER_HI, light=0.3)
    ellipse(574, 506, 13, 16, (70, 44, 20))
    ellipse(568, 498, 5, 6, WHITE)
    # proud little open smile + tongue
    arc(514, 566, 40, math.pi * 0.18, math.pi * 0.82, 9, AMBER_HI)
    ellipse(514, 600, 20, 12, ROSE, 0.95, feather=3)
    # rosy cheek vents
    for cx in (392, 636):
        ellipse(cx, 592, 30, 19, ROSE, 0.75, feather=9)
        for k in range(3):
            capsule(cx - 14 + k * 14, 584, cx - 14 + k * 14, 600, 3,
                    (214, 104, 92), 0.7)
    # flour dusted across the head shell (lost the fight with the bag);
    # kept off the face screen so the expression stays readable
    for cx, cy, r, a in ((402, 408, 42, 0.85), (512, 378, 48, 0.75),
                         (356, 470, 26, 0.7), (672, 462, 24, 0.7),
                         (452, 672, 36, 0.6)):
        ellipse(cx, cy, r, r * 0.72, FLOUR, a, feather=15)
    # tiny chef hat perched on the right side of the head, clear of the
    # board, tilted with effort and dusted white
    for dx, dy, r in ((-44, -30, 40), (2, -46, 49), (46, -26, 38)):
        ellipse(694 + dx, 434 + dy, r, r * 0.86, (206, 198, 186), light=0.35)
    for dx, dy, r in ((-44, -30, 38), (2, -46, 47), (46, -26, 36)):
        ellipse(694 + dx, 428 + dy, r, r * 0.86, WHITE, light=0.42,
                 hi=WHITE)
    ellipse(694, 434, 76, 27, (214, 206, 194), angle=0.42, light=0.35)
    ellipse(694, 428, 74, 26, WHITE, angle=0.42, light=0.45)
    ellipse(676, 392, 34, 20, FLOUR, 0.85, feather=11)


def loaf_and_board():
    ang = -0.115  # board tilts: left side low, loaf slides that way
    # soft shadow the board casts on the robot's head
    ellipse(512, 402, 300, 40, (96, 58, 34), 0.20, feather=30)
    # wooden board with handle
    rrect(512, 322, 348, 30, 28, WOOD, angle=ang, light=0.55)
    rrect(512, 312, 348, 20, 18, (196, 138, 84), angle=ang, light=0.5)
    for gx in (-240, -90, 70, 230):
        x = 512 + gx * math.cos(ang)
        y = 318 + gx * math.sin(ang)
        capsule(x - 46, y + 6, x + 46, y - 5, 3, WOOD_DK, 0.4)
    ellipse(866, 282, 44, 26, WOOD, angle=ang, light=0.5)   # handle
    ellipse(884, 278, 13, 10, (96, 58, 34), angle=ang)      # hanging hole
    # flour scattered on the board
    for cx, cy, r in ((300, 352, 52), (470, 322, 66), (660, 292, 48)):
        ellipse(cx, cy, r, 13, FLOUR, 0.8, angle=ang, feather=9)
    # --- the hilariously lopsided sourdough ---
    # main dome, leaning left, built from overlapping masses
    ellipse(560, 238, 238, 108, CRUST, angle=-0.06, light=0.72,
            hi=CRUST_HI)
    ellipse(430, 252, 168, 96, CRUST, angle=0.10, light=0.7, hi=CRUST_HI)
    ellipse(668, 222, 150, 84, CRUST, angle=-0.14, light=0.72,
            hi=CRUST_HI)
    # the sag: a heavy lobe slumping over the board's low left edge,
    # stretched pale where it pulls, ending in a soft rounded belly
    ellipse(272, 296, 102, 88, CRUST, angle=0.32, light=0.66, hi=CRUST_HI)
    ellipse(230, 356, 70, 72, CRUST, angle=0.18, light=0.62, hi=CRUST_HI)
    ellipse(228, 408, 48, 46, CRUST, light=0.6, hi=CRUST_HI)
    capsule(306, 264, 244, 372, 56, CRUST, light=0.4)
    ellipse(252, 330, 40, 62, (240, 196, 138), 0.55, angle=0.25, feather=16)
    # one soft fold line where the dough bends over the board's edge
    arc(322, 286, 66, math.pi * 0.72, math.pi * 1.28, 6, CRUST_DK, 0.28, 7)
    # darker baked shading tucked along the loaf's bottom edge
    ellipse(540, 322, 220, 30, CRUST_DK, 0.35, angle=-0.05, feather=16)
    # scored ear: a pale slash hugging the dome's curve, crisp lip above
    def dome_pts(rx, ry, cy):
        return [(548 + rx * math.cos(math.pi * (1.13 + 0.66 * i / 24)),
                 cy + ry * math.sin(math.pi * (1.13 + 0.66 * i / 24)))
                for i in range(25)]
    polyline(dome_pts(214, 128, 292), 17, (246, 214, 162), 0.95, 7)
    polyline(dome_pts(220, 136, 292), 8, (158, 88, 36), 0.9, 4)
    for t in (0.26, 0.46, 0.66):  # little cross scores across the slash
        a = math.pi * (1.13 + 0.66 * t)
        x = 548 + 214 * math.cos(a)
        y = 292 + 128 * math.sin(a)
        capsule(x - 15, y + 13, x + 17, y - 13, 6, (246, 214, 162), 0.85, 4)
    # flour dusting on the crust + a few blistered bubbles
    for cx, cy, r, a in ((420, 196, 74, 0.55), (620, 168, 62, 0.5),
                         (300, 268, 44, 0.55), (716, 208, 40, 0.45)):
        ellipse(cx, cy, r, r * 0.55, FLOUR, a, feather=18)
    for cx, cy, r in ((486, 286, 13), (606, 262, 10), (384, 300, 9),
                      (690, 252, 8), (252, 352, 9)):
        ellipse(cx, cy, r, r * 0.8, CRUST_DK, 0.5, feather=4)
        ellipse(cx - 3, cy - 4, r * 0.5, r * 0.4, CRUST_HI, 0.8, feather=3)
    # one brave crumb about to fall from the droop
    ellipse(222, 482, 13, 16, CRUST_HI, light=0.5)
    ellipse(218, 476, 6, 6, FLOUR, 0.8, feather=3)
    # mitten hands gripping the board's front edge, fingers curled over
    # the top so both hoisting arms read clearly
    for hx, hy in ((336, 368), (694, 308)):
        ellipse(hx, hy, 44, 36, ENAMEL, light=0.6, hi=WHITE)
        for k in range(3):
            ellipse(hx - 26 + k * 26, hy - 34, 14, 20, ENAMEL, light=0.55)
        ellipse(hx, hy + 6, 31, 20, FLOUR, 0.8, feather=9)


def steam_and_extras():
    # steam curls rising into a tiny heart above the loaf
    for sx, ph in ((440, 0.0), (566, 1.4), (678, 2.6)):
        pts = []
        for i in range(25):
            t = i / 24
            pts.append((sx + 20 * math.sin(ph + t * 5.2) * (0.4 + t),
                        138 - t * 78))
        polyline(pts, 8, WHITE, 0.42, 8)
        polyline(pts, 4, WHITE, 0.6, 4)
    hx, hy = 556, 44
    ellipse(hx - 15, hy, 16, 16, (246, 170, 150), 0.9, feather=4)
    ellipse(hx + 15, hy, 16, 16, (246, 170, 150), 0.9, feather=4)
    polyline([(hx - 27, hy + 8), (hx, hy + 40), (hx + 27, hy + 8)], 14,
             (246, 170, 150), 0.9, 4)
    # flour bag slumped at the left, mouth open, spill pouring out;
    # a wheat-stalk patch (no words) says what it held
    ellipse(158, 946, 132, 28, (90, 48, 26), 0.3, feather=20)
    rrect(152, 868, 82, 76, 24, (238, 222, 192), angle=0.22, light=0.45)
    ellipse(178, 796, 66, 30, (222, 200, 164), angle=0.22, light=0.4)
    ellipse(182, 790, 54, 22, FLOUR, 0.98, angle=0.22, feather=8)
    ellipse(252, 884, 92, 28, FLOUR, 0.95, feather=14)
    capsule(196, 812, 246, 876, 17, FLOUR, 0.9, 10)
    rrect(146, 876, 46, 40, 10, (246, 236, 214), angle=0.22, light=0.3)
    capsule(146, 902, 146, 852, 4, (196, 150, 84), 0.95)
    for k in range(4):
        wy = 892 - k * 13
        capsule(146, wy, 128, wy - 12, 5, (222, 176, 102), 0.95, 3)
        capsule(146, wy, 164, wy - 12, 5, (222, 176, 102), 0.95, 3)
    flour_puff(282, 862, 40, 0.75)
    # rolling pin resting on the counter at the right
    ellipse(878, 974, 150, 18, (90, 48, 26), 0.3, feather=14)
    capsule(798, 952, 956, 928, 29, (206, 152, 98), light=0.55)
    capsule(768, 957, 802, 952, 13, WOOD_DK, light=0.5)
    capsule(952, 929, 988, 923, 13, WOOD_DK, light=0.5)
    ellipse(878, 932, 88, 15, FLOUR, 0.55, angle=-0.15, feather=10)
    # flour cloud puffs drifting around the robot
    flour_puff(252, 640, 52, 0.55)
    flour_puff(782, 606, 58, 0.5)
    flour_puff(330, 452, 38, 0.45)
    flour_puff(716, 440, 34, 0.4)
    flour_puff(512, 968, 46, 0.45)
    # sparkles of pride
    for cx, cy, r in ((238, 196, 20), (818, 150, 24), (880, 420, 17),
                      (150, 430, 15), (806, 700, 14)):
        sparkle(cx, cy, r, (255, 214, 120), 0.85)


def vignette():
    for y in range(H):
        for x in range(W):
            d = math.hypot(x - 512, y - 500) / 760.0
            f = 1.0 - 0.20 * clamp(d - 0.55) ** 2 * 2.2
            if f < 0.999:
                i = (y * W + x) * 3
                img[i] = int(img[i] * f)
                img[i + 1] = int(img[i + 1] * f)
                img[i + 2] = int(img[i + 2] * f)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += img[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    background()
    robot()
    loaf_and_board()
    steam_and_extras()
    vignette()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
