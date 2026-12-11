#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Pure-stdlib rasterizer (zlib + struct PNG writer, own shape drawing).
Scene: a glowing open fridge in a dark kitchen at 3 a.m. Pickles play
poker around a cheese-wheel table, the milk carton keeps lookout with
a finger to its lips, and a bitten cake pretends to be asleep.
Writes exactly one PNG: $OUTPUT_DIR/entry.png (default /output).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for smooth edges
PW, PH = W * SS, H * SS
buf = bytearray(PW * PH * 3)


def C(hexs):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16))


def put(x, y, col, alpha=1.0):
    if 0 <= x < PW and 0 <= y < PH:
        i = (y * PW + x) * 3
        if alpha >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = col
        else:
            buf[i] = int(buf[i] * (1 - alpha) + col[0] * alpha)
            buf[i + 1] = int(buf[i + 1] * (1 - alpha) + col[1] * alpha)
            buf[i + 2] = int(buf[i + 2] * (1 - alpha) + col[2] * alpha)


def span(y, x0, x1, col, alpha=1.0):
    """Fill one supersampled scanline segment."""
    if y < 0 or y >= PH:
        return
    x0 = max(0, x0)
    x1 = min(PW - 1, x1)
    if x1 < x0:
        return
    if alpha >= 1.0:
        i = (y * PW + x0) * 3
        row = bytes(col) * (x1 - x0 + 1)
        buf[i:i + len(row)] = row
    else:
        for x in range(x0, x1 + 1):
            put(x, y, col, alpha)


def bbox(x0, y0, x1, y1):
    return (max(0, int(x0 * SS)), max(0, int(y0 * SS)),
            min(PW - 1, int(x1 * SS)), min(PH - 1, int(y1 * SS)))


def rect(x0, y0, x1, y1, col, alpha=1.0):
    ax, ay, bx, by = bbox(x0, y0, x1, y1)
    for y in range(ay, by + 1):
        span(y, ax, bx, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    _, ay, _, by = bbox(cx - rx, cy - ry, cx + rx, cy + ry)
    for y in range(ay, by + 1):
        dy = (y / SS - cy) / ry
        if abs(dy) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        span(y, int((cx - dx) * SS), int((cx + dx) * SS), col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def rrect(x0, y0, x1, y1, r, col, alpha=1.0):
    _, ay, _, by = bbox(x0, y0, x1, y1)
    for y in range(ay, by + 1):
        fy = y / SS
        if fy < y0 + r:
            dy = fy - (y0 + r)
        elif fy > y1 - r:
            dy = fy - (y1 - r)
        else:
            dy = 0.0
        inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0.0
        span(y, int((x0 + inset) * SS), int((x1 - inset) * SS), col, alpha)


def polygon(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    _, ay, _, by = bbox(0, min(ys), 0, max(ys))
    n = len(pts)
    for y in range(ay, by + 1):
        fy = y / SS
        nodes = []
        j = n - 1
        for i in range(n):
            xi, yi = pts[i]
            xj, yj = pts[j]
            if (yi > fy) != (yj > fy):
                nodes.append(xi + (fy - yi) * (xj - xi) / (yj - yi))
            j = i
        nodes.sort()
        for k in range(0, len(nodes) - 1, 2):
            span(y, int(nodes[k] * SS), int(nodes[k + 1] * SS), col, alpha)


def line(x0, y0, x1, y1, w, col, alpha=1.0):
    r = w / 2
    ax, ay, bx, by = bbox(min(x0, x1) - r, min(y0, y1) - r,
                          max(x0, x1) + r, max(y0, y1) + r)
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy or 1
    for y in range(ay, by + 1):
        fy = y / SS
        for x in range(ax, bx + 1):
            fx = x / SS
            t = max(0.0, min(1.0, ((fx - x0) * dx + (fy - y0) * dy) / L2))
            px, py = x0 + t * dx, y0 + t * dy
            if (fx - px) ** 2 + (fy - py) ** 2 <= r * r:
                put(x, y, col, alpha)


def arc(cx, cy, r, a0, a1, w, col):
    steps = 40
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


def eye(cx, cy, r, look_x=0, look_y=0, outline=False):
    if outline:
        circle(cx, cy, r + 3, C("#33334a"))
    circle(cx, cy, r, C("#ffffff"))
    circle(cx + look_x, cy + look_y, r * 0.48, C("#1c1c28"))
    circle(cx + look_x + r * 0.18, cy + look_y - r * 0.18, r * 0.16,
           C("#ffffff"))


# ---------------------------------------------------------------- scene
def draw():
    # dark kitchen wall, vertical gradient
    for y in range(H):
        t = y / H
        rect(0, y, W, y + 1,
             (int(10 + 14 * t), int(14 + 16 * t), int(38 + 30 * t)))
    rect(0, 930, W, H, C("#141a33"))            # floor
    line(0, 930, W, 930, 4, C("#232c52"))

    # wall clock showing 3:00 (hands only, no numerals)
    circle(128, 138, 78, C("#2a3358"))
    circle(128, 138, 68, C("#dfe6f2"))
    for k in range(12):
        a = k * math.pi / 6
        line(128 + 54 * math.cos(a), 138 + 54 * math.sin(a),
             128 + 62 * math.cos(a), 138 + 62 * math.sin(a), 5, C("#3a4468"))
    line(128, 138, 128, 92, 9, C("#1c2340"))     # minute hand up
    line(128, 138, 172, 138, 11, C("#1c2340"))   # hour hand at 3
    circle(128, 138, 8, C("#e04a4a"))

    # moonlit window on the left wall
    rrect(56, 300, 188, 452, 10, C("#101736"))
    circle(152, 340, 26, C("#f2e3a1"))
    circle(168, 330, 23, C("#101736"))
    rect(118, 300, 126, 452, C("#2a3358"))
    rect(56, 370, 188, 378, C("#2a3358"))
    for sx, sy in ((82, 330), (160, 420), (88, 424)):
        circle(sx, sy, 4, C("#cdd8f5"))

    # warm light spilling from the fridge onto the floor
    polygon([(300, 940), (760, 940), (880, 1024), (190, 1024)],
            C("#ffd873"), alpha=0.32)

    # ---- fridge body
    rrect(248, 58, 806, 946, 26, C("#8fa3b8"))
    rrect(262, 72, 792, 932, 20, C("#c7d5e2"))
    for y in range(92, 916):                     # interior glow gradient
        t = (y - 92) / 824
        rect(286, y, 768, y + 1,
             (int(255 - 40 * t), int(244 - 34 * t), int(196 - 10 * t)))
    ellipse(527, 116, 150, 34, C("#fffbe8"), alpha=0.85)  # bulb glow
    circle(527, 112, 17, C("#ffffff"))

    for sy in (352, 618, 884):                   # shelves
        rect(286, sy, 768, sy + 14, C("#b9c9d6"))
        rect(286, sy, 768, sy + 5, C("#e8f1f7"))

    # open door on the right, angled, bottles asleep inside it
    polygon([(806, 84), (934, 150), (934, 884), (806, 946)], C("#aebfd0"))
    polygon([(822, 116), (916, 168), (916, 852), (822, 906)], C("#d7e3ee"))
    for dy in (330, 560, 790):
        polygon([(828, dy), (912, dy - 34), (912, dy - 16), (828, dy + 18)],
                C("#9fb4c8"))
    for bx, by, bc in ((848, 300, "#e04a4a"), (886, 288, "#f2a03d"),
                       (850, 528, "#7bc47f"), (888, 516, "#5b8dd9"),
                       (852, 758, "#c96fd6"), (888, 746, "#e04a4a")):
        rrect(bx, by - 74, bx + 26, by, 8, C(bc))
        rect(bx + 8, by - 92, bx + 18, by - 72, C(bc))

    # soft contact shadows so the cast sits on its shelves
    for sx, sy, sr in ((386, 354, 62), (588, 354, 52), (715, 354, 48),
                       (352, 620, 56), (527, 620, 150), (702, 620, 56),
                       (444, 886, 124), (690, 886, 76)):
        ellipse(sx, sy, sr, 10, C("#8a7a4a"), alpha=0.35)

    draw_top_shelf()
    draw_poker()
    draw_bottom_shelf()
    line(262, 80, 262, 924, 6, C("#e8f1f7"), alpha=0.7)


def draw_top_shelf():
    # MILK carton on lookout duty, finger to lips: "shh!"
    x0, y1 = 330, 352
    polygon([(x0, 232), (x0 + 28, 188), (x0 + 84, 188), (x0 + 112, 232)],
             C("#3a6fd6"))
    polygon([(x0 + 28, 188), (x0 + 84, 188), (x0 + 84, 210), (x0 + 28, 210)],
             C("#5b8dd9"))
    rrect(x0, 232, x0 + 112, y1, 6, C("#fdfdf8"))
    rect(x0, 232, x0 + 112, 254, C("#3a6fd6"))
    ellipse(x0 + 22, 334, 14, 9, C("#c9d4e2"))    # faint cow spots
    ellipse(x0 + 94, 268, 10, 8, C("#c9d4e2"))
    eye(x0 + 36, 284, 15, look_x=-6, look_y=1, outline=True)
    eye(x0 + 76, 284, 15, look_x=-6, look_y=1, outline=True)
    circle(x0 + 56, 316, 8, C("#33334a"))         # small "o" mouth
    # arms drawn with a blue-grey outline pass so they read on cream
    for wdt, col in ((19, C("#8fa3b8")), (12, C("#fdfdf8"))):
        line(x0 + 110, 302, x0 + 84, 322, wdt, col)       # shh arm
        line(x0 + 84, 322, x0 + 64, 318, wdt - 3, col)
        line(x0 + 2, 298, x0 - 34, 262, wdt, col)         # "quiet!" wave
    circle(x0 + 62, 318, 9, C("#fdfdf8"))
    circle(x0 - 38, 256, 13, C("#fdfdf8"))
    circle(x0 - 38, 256, 13, C("#8fa3b8"), alpha=0.0)

    # jam jar, wide awake
    rrect(540, 252, 636, 352, 16, C("#d63a4e"))
    rrect(532, 228, 644, 256, 8, C("#f2c14e"))
    ellipse(588, 308, 34, 30, C("#f6e8d8"))
    eye(574, 296, 11, look_x=4)
    eye(602, 296, 11, look_x=4)
    circle(588, 320, 7, C("#7a1f2b"))

    # eggs in a tray, the middle one peeking
    rrect(668, 316, 762, 352, 8, C("#c9a877"))
    for ex in (688, 722, 752):
        ellipse(ex, 310, 15, 23, C("#fff6e8"))
    eye(716, 304, 5, look_x=-2)
    eye(728, 304, 5, look_x=-2)


def pickle(cx, top, h, w, look_x):
    """A tall pickle character standing with its base at top+h."""
    rrect(cx - w / 2, top, cx + w / 2, top + h, w / 2, C("#4d9e3f"))
    ellipse(cx - w * 0.18, top + h * 0.42, w * 0.16, h * 0.34, C("#69bd57"))
    for bx, by in ((-0.28, 0.22), (0.3, 0.38), (-0.24, 0.62), (0.26, 0.78),
                   (0.05, 0.9)):
        circle(cx + bx * w, top + by * h, 6, C("#35702a"))
    eye(cx - w * 0.2, top + h * 0.2, 13, look_x=look_x)
    eye(cx + w * 0.2, top + h * 0.2, 13, look_x=look_x)
    arc(cx, top + h * 0.3, 13, math.pi * 0.15, math.pi * 0.85, 5,
        C("#234d1c"))


def draw_poker():
    pickle(527, 392, 168, 92, look_x=0)          # dealer behind the table
    ellipse(527, 566, 196, 62, C("#c98a1e"))      # cheese-wheel table
    ellipse(527, 548, 196, 62, C("#f7c948"))
    for hx, hy, hr in ((440, 536, 20), (610, 560, 16), (540, 576, 13),
                       (478, 572, 11)):
        ellipse(hx, hy, hr, hr * 0.55, C("#e0a52e"))
    rect(500, 596, 554, 618, C("#a86f14"))

    pickle(352, 408, 210, 104, look_x=6)         # side players, big
    pickle(702, 408, 210, 104, look_x=-6)
    line(398, 500, 452, 540, 15, C("#4d9e3f"))   # arms to the table
    circle(456, 542, 13, C("#4d9e3f"))
    line(656, 500, 602, 540, 15, C("#4d9e3f"))
    circle(598, 542, 13, C("#4d9e3f"))
    line(500, 486, 478, 528, 14, C("#4d9e3f"))
    line(554, 486, 578, 528, 14, C("#4d9e3f"))

    # poker faces: sunglasses (right), dealer's visor (left)
    rrect(662, 438, 742, 466, 12, C("#191924"))
    line(662, 446, 640, 438, 7, C("#191924"))
    line(676, 444, 700, 460, 6, C("#5b8dd9"))
    ellipse(352, 420, 58, 20, C("#d63a4e"))
    rrect(316, 392, 388, 424, 14, C("#b02a3c"))

    # playing cards fanned on the table
    for cx, cy, ang in ((470, 540, -0.4), (527, 528, 0.0), (584, 540, 0.4)):
        pts = []
        for dx, dy in ((-26, -36), (26, -36), (26, 36), (-26, 36)):
            pts.append((cx + dx * math.cos(ang) - dy * math.sin(ang),
                        cy + dx * math.sin(ang) + dy * math.cos(ang)))
        polygon(pts, C("#ffffff"))
        circle(cx, cy, 9, C("#d63a4e"))
    # poker chip stacks
    for cx, cy, col in ((410, 574, "#d63a4e"), (644, 574, "#3a6fd6"),
                        (527, 584, "#33334a")):
        for i in range(4):
            ellipse(cx, cy - i * 9, 24, 9, C(col))
            ellipse(cx, cy - i * 9 - 3, 24, 9, C("#ffffff"), alpha=0.25)


def draw_bottom_shelf():
    # Layer CAKE pretending to sleep, a bite already missing
    rrect(322, 742, 566, 884, 18, C("#f6d9a8"))          # sponge body
    rect(322, 796, 566, 820, C("#ef9fbc"))               # jam layer
    ellipse(444, 744, 122, 30, C("#f7b8cf"))             # frosting top
    for fx in (340, 386, 432, 478, 524):                 # frosting drips
        circle(fx, 762, 15, C("#f7b8cf"))
    circle(372, 712, 21, C("#d63a4e"))                   # cherry
    arc(378, 694, 16, math.pi * 1.1, math.pi * 1.9, 5, C("#35702a"))
    # bite notch taken out of the top-right corner (interior-coloured,
    # kept tight to the cake edge so it reads as a bite, not steam)
    for bx, by, br in ((568, 748, 20), (546, 732, 15), (572, 776, 14)):
        circle(bx, by, br, C("#e2dabf"))
    # closed "sleeping" eyes, tiny guilty mouth, crumbs
    arc(402, 842, 16, math.pi * 0.1, math.pi * 0.9, 6, C("#5a3a2a"))
    arc(470, 842, 16, math.pi * 0.1, math.pi * 0.9, 6, C("#5a3a2a"))
    arc(436, 862, 10, math.pi * 1.1, math.pi * 1.9, 5, C("#5a3a2a"))
    for cx, cy in ((548, 878), (520, 866), (574, 856)):
        circle(cx, cy, 6, C("#d9a05b"))

    # leftover container, lid ajar, accusing the cake with a fork
    rrect(618, 756, 762, 884, 14, C("#bfe3ea"))
    polygon([(610, 756), (770, 756), (754, 724), (626, 724)], C("#8fc7d4"))
    ellipse(690, 828, 50, 38, C("#f2a03d"))              # pasta inside
    eye(664, 794, 13, look_x=-5)
    eye(714, 794, 13, look_x=-5)
    arc(690, 828, 13, math.pi * 1.15, math.pi * 1.85, 5, C("#7a4a12"))
    line(622, 816, 584, 788, 13, C("#8fc7d4"))           # arm + fork
    circle(580, 786, 11, C("#8fc7d4"))
    line(580, 786, 552, 744, 8, C("#9aa7b5"))
    for fx in range(3):
        line(540 + fx * 11, 718, 548 + fx * 11, 746, 6, C("#9aa7b5"))


def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        base = (2 * y) * PW * 3
        for x in range(W):
            i = (y * W + x) * 3
            s0 = base + 6 * x
            s1 = s0 + PW * 3
            for ch in range(3):
                out[i + ch] = (buf[s0 + ch] + buf[s0 + 3 + ch] +
                               buf[s1 + ch] + buf[s1 + 3 + ch]) // 4
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    draw()
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
