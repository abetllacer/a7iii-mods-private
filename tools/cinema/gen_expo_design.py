#!/usr/bin/env python3
"""Draw exposure-strip design previews at the A7 III LCD's 640x480 pixels.

Our own stroke font (no third-party font data). Every pixel we draw is a solid colour, as the
camera's GPU fillRect would draw it; the script also counts the rectangles each design needs.
Usage: gen_expo_design.py <bg_640x427.rgb> <outdir>
"""
import math, struct, subprocess, sys, zlib, os

W, H = 640, 480
PIC_H = 428                     # Open Gate "LV Top": 3:2 picture on rows 0..427
STRIP_Y = 428                   # 52-row info strip below it (where Sony's exposure line sits)

def arc(cx, cy, r, a0, a1, n=24, ry=None):
    ry = r if ry is None else ry
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]

# Glyphs on a 6 x 10 unit box, y down. Each glyph = (advance, [polylines]).
G = {
    '0': (6, [arc(3, 5, 3, 0, 360, 40, ry=5)]),
    '1': (6, [[(1.3, 2.2), (3.7, 0), (3.7, 10)]]),
    '2': (6, [arc(3, 3, 2.8, 195, 380, 20) + [(0.2, 10), (6, 10)]]),
    '3': (6, [arc(3, 2.6, 2.6, 200, 450, 22), arc(3, 7.45, 2.55, 270, 520, 22)]),
    '4': (6, [[(4.6, 10), (4.6, 0), (0, 7), (6, 7)]]),
    '5': (6, [[(5.6, 0), (1.1, 0), (1.07, 4.7)] + arc(3, 7, 3, 230, 520, 26)]),
    '6': (6, [arc(3, 7, 3, 0, 360, 32), [(0.05, 7), (0.6, 3.4), (2.2, 0.9), (4.8, 0.0)]]),
    '7': (6, [[(0, 0), (6, 0), (2, 10)]]),
    '8': (6, [arc(3, 2.55, 2.5, 0, 360, 28), arc(3, 7.3, 2.75, 0, 360, 28)]),
    '9': (6, [arc(3, 3, 3, 0, 360, 32), [(5.95, 3), (5.4, 6.6), (3.8, 9.1), (1.2, 10)]]),
    '/': (5, [[(4.6, 0), (0.4, 10)]]),
    '.': (2.6, [[(1.3, 9.45), (1.3, 9.55)]]),
    '+': (6, [[(3, 2.6), (3, 7.4)], [(0.6, 5), (5.4, 5)]]),
    '-': (6, [[(0.8, 5), (5.2, 5)]]),
    '°': (4.2, [arc(2, 1.7, 1.55, 0, 360, 20)]),
    ' ': (4, []),
    '"': (4.4, [[(1.4, 0), (1.4, 3.4)], [(3.4, 0), (3.4, 3.4)]]),
    '·': (3.2, [[(1.6, 4.6), (1.6, 5.4)]]),
    'A': (6, [[(0, 10), (3, 0), (6, 10)], [(1.05, 6.5), (4.95, 6.5)]]),
    'E': (6, [[(5.5, 0), (0.5, 0), (0.5, 10), (5.5, 10)], [(0.5, 4.9), (4.6, 4.9)]]),
    'F': (6, [[(5.5, 0), (0.5, 0), (0.5, 10)], [(0.5, 4.9), (4.6, 4.9)]]),
    'G': (6, [arc(3, 5, 3, -30, -330, 36, ry=5) + [(5.95, 5.4), (3.3, 5.4)]]),
    'H': (6, [[(0.5, 0), (0.5, 10)], [(5.5, 0), (5.5, 10)], [(0.5, 5), (5.5, 5)]]),
    'I': (2.4, [[(1.2, 0), (1.2, 10)]]),
    'L': (6, [[(0.5, 0), (0.5, 10), (5.5, 10)]]),
    'N': (6, [[(0.5, 10), (0.5, 0), (5.5, 10), (5.5, 0)]]),
    'O': (6, [arc(3, 5, 3, 0, 360, 40, ry=5)]),
    'R': (6, [[(0.5, 10), (0.5, 0), (3.4, 0)] + arc(3.4, 2.6, 2.6, 270, 450, 16) + [(0.5, 5.2)],
              [(3.2, 5.2), (5.8, 10)]]),
    'S': (6, [arc(3, 2.6, 2.6, 340, 90, 22) + arc(3, 7.6, 2.4, 270, 520, 22)[1:]]),
    'T': (6, [[(0, 0), (6, 0)], [(3, 0), (3, 10)]]),
    'U': (6, [[(0.5, 0), (0.5, 7)] + arc(3, 7, 2.5, 180, 0, 16) + [(5.5, 0)]]),
    'V': (6, [[(0, 0), (3, 10), (6, 0)]]),
    'K': (6, [[(0.5, 0), (0.5, 10)], [(5.6, 0), (0.5, 6)], [(2.3, 4.1), (5.7, 10)]]),
    'M': (6.6, [[(0.5, 10), (0.5, 0), (3.3, 6.5), (6.1, 0), (6.1, 10)]]),
    'P': (6, [[(0.5, 10), (0.5, 0), (3.4, 0)] + arc(3.4, 2.6, 2.6, 270, 450, 16) + [(0.5, 5.2)]]),
    'B': (6, [[(0.5, 0), (0.5, 10)], [(0.5, 0), (3.3, 0)] + arc(3.3, 2.4, 2.4, 270, 450, 14) + [(0.5, 4.8)],
              [(0.5, 4.8), (3.2, 4.8)] + arc(3.2, 7.4, 2.6, 270, 450, 14) + [(0.5, 10)]]),
    'W': (7, [[(0, 0), (1.7, 10), (3.5, 3.4), (5.3, 10), (7, 0)]]),
    'C': (6, [arc(3, 5, 3, -40, -320, 32, ry=5)]),
    'D': (6, [[(0.5, 0), (0.5, 10)], [(0.5, 0), (2.4, 0)] + arc(2.4, 5, 3.2, 270, 450, 20, ry=5) + [(0.5, 10)]]),
    'X': (6, [[(0, 0), (6, 10)], [(6, 0), (0, 10)]]),
    'Y': (6, [[(0, 0), (3, 5.2)], [(6, 0), (3, 5.2), (3, 10)]]),
    '%': (6.4, [[(5.4, 0), (1.0, 10)], arc(1.5, 1.8, 1.3, 0, 360, 16), arc(4.9, 8.2, 1.3, 0, 360, 16)]),
    ':': (2.6, [[(1.3, 2.9), (1.3, 3.0)], [(1.3, 9.45), (1.3, 9.55)]]),
}
GAP = 1.9                                   # units between glyphs


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
    qx, qy = ax + t * dx - px, ay + t * dy - py
    return math.hypot(qx, qy)


def text_width(s, cap):
    u = (cap) / 10.0
    return sum(G[c][0] * u for c in s) + GAP * u * (len(s) - 1)


def draw_text(px, s, x0, y0, cap, sw, col):
    """Rasterise s with its cap height = cap px, top-left at (x0, y0). 4x4 supersampling, 1-bit."""
    u = (cap - sw) / 10.0
    x = x0
    for c in s:
        adv, lines = G[c]
        segs = []
        for pl in lines:
            for (ax, ay), (bx, by) in zip(pl, pl[1:]):
                segs.append((x + sw / 2 + ax * u, y0 + sw / 2 + ay * u, x + sw / 2 + bx * u, y0 + sw / 2 + by * u))
        if segs:
            minx = int(min(min(a, c2) for a, b, c2, d in segs) - sw); maxx = int(max(max(a, c2) for a, b, c2, d in segs) + sw) + 1
            miny = int(min(min(b, d) for a, b, c2, d in segs) - sw); maxy = int(max(max(b, d) for a, b, c2, d in segs) + sw) + 1
            r = sw / 2
            for yy in range(max(0, miny), min(H, maxy + 1)):
                for xx in range(max(0, minx), min(W, maxx + 1)):
                    hit = 0
                    for sy in range(4):
                        for sx in range(4):
                            qx, qy = xx + (sx + 0.5) / 4, yy + (sy + 0.5) / 4
                            if any(seg_dist(qx, qy, *sg) <= r for sg in segs):
                                hit += 1
                    if hit >= (6 if cap < 18 else 8):   # small text: keep thin strokes whole
                        px[(xx, yy)] = col
        x += adv * (cap / 10.0) + GAP * (cap / 10.0)
    return x


def text_centered(px, s, cx, y0, cap, sw, col):
    draw_text(px, s, round(cx - text_width(s, cap) / 2), y0, cap, sw, col)


def fill(px, x, y, w, h, col):
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            px[(xx, yy)] = col


def count_rects(px):
    """Greedy: per colour, merge each row's runs, then stack identical runs on consecutive rows."""
    rects = 0
    by_col = {}
    for (x, y), c in px.items():
        by_col.setdefault(c, set()).add((x, y))
    for c, pts in by_col.items():
        rows = {}
        for x, y in pts:
            rows.setdefault(y, []).append(x)
        runs_by_row = {}
        for y, xs in rows.items():
            xs.sort(); runs = []; s = p = xs[0]
            for x in xs[1:]:
                if x == p + 1: p = x; continue
                runs.append((s, p)); s = p = x
            runs.append((s, p)); runs_by_row[y] = set(runs)
        for y in sorted(runs_by_row):
            for run in runs_by_row[y]:
                if run not in runs_by_row.get(y - 1, ()):   # starts a new rectangle
                    rects += 1
    return rects


WHITE, GREY, DIM, AMBER, BLACK = (236, 236, 236), (140, 140, 140), (58, 58, 58), (255, 178, 40), (0, 0, 0)


def design_a(px, strip_y=STRIP_Y):
    """Cine bar: four labelled columns."""
    fill(px, 0, strip_y, W, 52, BLACK)
    cells = [("SHUTTER", "1/50"), ("IRIS", "F2.8"), ("ISO", "800"), ("EV", "+0.3")]
    for i, (lab, val) in enumerate(cells):
        cx = 80 + 160 * i
        text_centered(px, lab, cx, strip_y + 5, 10, 1.7, GREY)
        text_centered(px, val, cx, strip_y + 22, 23, 3.2, WHITE)
        if i: fill(px, 160 * i, strip_y + 8, 1, 38, DIM)


def design_b(px, strip_y=STRIP_Y):
    """Clean line: big values only; auto ISO in amber."""
    fill(px, 0, strip_y, W, 52, BLACK)
    text_centered(px, "1/50", 110, strip_y + 12, 28, 3.6, WHITE)
    text_centered(px, "F2.8", 300, strip_y + 12, 28, 3.6, WHITE)
    x = draw_text(px, "ISO ", 410, strip_y + 12, 28, 3.6, WHITE)
    draw_text(px, "A1250", round(x), strip_y + 12, 28, 3.6, AMBER)


def design_c(px, strip_y=STRIP_Y):
    """Inline labels; shutter shown as an angle. Four groups spread evenly across the strip."""
    fill(px, 0, strip_y, W, 52, BLACK)
    items = [("ANGLE", "180°"), ("IRIS", "F2.8"), ("ISO", "800"), ("EV", "+0.3")]
    for i, (lab, val) in enumerate(items):
        wl, wv = text_width(lab, 10), text_width(val, 23)
        x = round(80 + 160 * i - (wl + 5 + wv) / 2)
        x = draw_text(px, lab, x, strip_y + 21, 10, 1.7, GREY)
        draw_text(px, val, round(x + 5), strip_y + 15, 23, 3.2, WHITE)


def design_d(px, strip_y=STRIP_Y):
    """Micro line: small values, centred, dot separators."""
    fill(px, 0, strip_y, W, 52, BLACK)
    parts = ["1/50", "F2.8", "ISO 800", "+0.3"]
    sep = "  ·  "
    s = sep.join(parts)
    x = round(W / 2 - text_width(s, 14) / 2)
    for i, p in enumerate(parts):
        x = draw_text(px, p, x, strip_y + 19, 14, 2.4, WHITE)
        if i < len(parts) - 1:
            x = draw_text(px, sep, round(x), strip_y + 19, 14, 2.4, GREY)


def design_e(px, strip_y=STRIP_Y):
    """Split corners: shutter + iris bottom left, ISO + EV bottom right."""
    fill(px, 0, strip_y, W, 52, BLACK)
    x = draw_text(px, "1/50", 16, strip_y + 19, 15, 2.5, WHITE)
    draw_text(px, "F2.8", round(x + 18), strip_y + 19, 15, 2.5, WHITE)
    r = "ISO 800"; e = "+0.3"
    xe = W - 16 - text_width(e, 15)
    draw_text(px, e, round(xe), strip_y + 19, 15, 2.5, WHITE)
    draw_text(px, r, round(xe - 18 - text_width(r, 15)), strip_y + 19, 15, 2.5, WHITE)


def design_f(px, strip_y=STRIP_Y):
    """Values with tiny grey units, right-aligned group."""
    fill(px, 0, strip_y, W, 52, BLACK)
    items = [("180", "°", None), ("F", None, "2.8"), ("800", "ISO", None), ("+0.3", "EV", None)]
    groups = [("180°", ""), ("F2.8", ""), ("800", "ISO"), ("+0.3", "EV")]
    widths = [text_width(v, 15) + (4 + text_width(u, 10) if u else 0) for v, u in groups]
    gap = 22
    x = W - 16 - (sum(widths) + gap * (len(groups) - 1))
    for (v, u), w in zip(groups, widths):
        xe = draw_text(px, v, round(x), strip_y + 19, 15, 2.5, WHITE)
        if u:
            draw_text(px, u, round(xe + 4), strip_y + 24, 10, 1.7, GREY)
        x += w + gap


# ---- original status layouts for the normal 16:9 movie screen (picture rows 60..419) ----
TOP_Y, BOT_Y = 0, 420


def battery(px, x, y, level, col=GREY):
    """Battery outline 22 x 11 with its nub, filled to level (0..1)."""
    fill(px, x, y, 22, 1, col); fill(px, x, y + 10, 22, 1, col)
    fill(px, x, y, 1, 11, col); fill(px, x + 21, y, 1, 11, col)
    fill(px, x + 22, y + 3, 2, 5, col)
    fill(px, x + 2, y + 2, max(1, round(18 * level)), 7, col)


def line_parts(px, parts, x, y, cap, sw, col, sepcol, sep="  ·  "):
    for i, p in enumerate(parts):
        x = draw_text(px, p, round(x), y, cap, sw, col)
        if i < len(parts) - 1:
            x = draw_text(px, sep, round(x), y, cap, sw, sepcol)
    return x


def parts_width(parts, cap, sep="  ·  "):
    return text_width(sep.join(parts), cap)


def design_g(px):
    """Twin line: the micro line twice. Top: recording format in grey, battery right. Bottom: exposure in white."""
    fill(px, 0, TOP_Y, W, 60, BLACK); fill(px, 0, BOT_Y, W, 60, BLACK)
    top = ["4K 24P", "200M 4:2:2 10BIT", "PP8 S-LOG3"]
    line_parts(px, top, W / 2 - parts_width(top, 12) / 2, 26, 12, 2.2, GREY, DIM)
    draw_text(px, "1H 24M", 16, 26, 12, 2.2, GREY)
    battery(px, W - 16 - 24 - 6 - round(text_width("72%", 12)), 26, 0.72)
    draw_text(px, "72%", W - 16 - round(text_width("72%", 12)), 26, 12, 2.2, GREY)
    bot = ["1/50", "F2.8", "ISO 800", "+0.3", "5600K"]
    line_parts(px, bot, W / 2 - parts_width(bot, 14) / 2, BOT_Y + 23, 14, 2.4, WHITE, GREY)


def design_h(px):
    """EV scale: shutter + iris left, ISO + WB right, a -3..+3 exposure scale between them (amber marker)."""
    fill(px, 0, TOP_Y, W, 60, BLACK); fill(px, 0, BOT_Y, W, 60, BLACK)
    line_parts(px, ["4K 24P", "200M 4:2:2 10BIT"], 16, 26, 12, 2.2, GREY, DIM)
    r = "PP8 S-LOG3"
    xb = W - 16 - 24 - 6 - round(text_width("72%", 12))
    draw_text(px, r, round(xb - 22 - text_width(r, 12)), 26, 12, 2.2, GREY)
    battery(px, xb, 26, 0.72)
    draw_text(px, "72%", W - 16 - round(text_width("72%", 12)), 26, 12, 2.2, GREY)
    y = BOT_Y + 24
    x = draw_text(px, "1/50", 18, y, 16, 2.6, WHITE)
    draw_text(px, "F2.8", round(x + 20), y, 16, 2.6, WHITE)
    wb = "5600K"; iso = "ISO 800"
    xw = W - 18 - text_width(wb, 16)
    draw_text(px, wb, round(xw), y, 16, 2.6, WHITE)
    draw_text(px, iso, round(xw - 20 - text_width(iso, 16)), y, 16, 2.6, WHITE)
    cx, half, ly = 320, 90, BOT_Y + 34                     # scale: 30 px per EV, ticks every 1/3 EV
    fill(px, cx - half, ly, 2 * half + 1, 1, GREY)
    for k in range(-9, 10):
        tx = cx + round(k * 10)
        if k % 3 == 0:
            fill(px, tx, ly - 5, 1, 11, WHITE if k == 0 else GREY)
        else:
            fill(px, tx, ly - 2, 1, 5, DIM)
    ev = 1                                                 # +0.3 EV
    mx = cx + ev * 10
    for i in range(5):                                     # small amber triangle under the scale, pointing up
        fill(px, mx - i, ly + 8 + i, 2 * i + 1, 1, AMBER)
    t = "+0.3"
    draw_text(px, t, round(mx - text_width(t, 11) / 2), BOT_Y + 9, 11, 2.0, AMBER)
    draw_text(px, "-", cx - half - 14, ly - 5, 11, 2.0, GREY)
    draw_text(px, "+", cx + half + 6, ly - 5, 11, 2.0, GREY)


def design_i(px):
    """Two tiers, bottom only (Sony's top icons stay): big shutter / iris / ISO, small context underneath."""
    fill(px, 0, BOT_Y, W, 60, BLACK)
    y1, y2 = BOT_Y + 9, BOT_Y + 40
    x = draw_text(px, "1/50", 18, y1, 22, 3.0, WHITE)
    draw_text(px, "F2.8", round(x + 24), y1, 22, 3.0, WHITE)
    line_parts(px, ["4K 24P", "S-LOG3"], 18, y2, 11, 2.0, GREY, DIM)
    iso = "ISO 800"
    draw_text(px, iso, round(W - 18 - text_width(iso, 22)), y1, 22, 3.0, WHITE)
    sub = ["+0.3 EV", "5600K"]
    line_parts(px, sub, W - 18 - parts_width(sub, 11), y2, 11, 2.0, GREY, DIM)


def render(bg, px, sixteen_nine=False):
    img = bytearray(W * H * 3)                      # black screen
    if sixteen_nine:                                # normal 16:9 movie: picture on rows 60..419
        for y in range(360):
            sy = 34 + round(y * 360 / 360)          # centre 640x360 crop of the 640x428 frame
            img[(60 + y) * W * 3:(61 + y) * W * 3] = bg[sy * W * 3:(sy + 1) * W * 3]
    else:
        img[:PIC_H * W * 3] = bg[:PIC_H * W * 3] if len(bg) >= PIC_H * W * 3 else bg + bytes(PIC_H * W * 3 - len(bg))
    for (x, y), c in px.items():
        o = (y * W + x) * 3; img[o:o + 3] = bytes(c)
    return img


def write_png(path, rgb, w, h):
    raw = b''.join(b'\x00' + bytes(rgb[y * w * 3:(y + 1) * w * 3]) for y in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def main():
    bg = open(sys.argv[1], 'rb').read(); out = sys.argv[2]
    jobs = [("A_cine_bar", design_a, False), ("B_clean_line", design_b, False),
            ("C_inline_angle", design_c, False), ("A_cine_bar_16x9", design_a, True),
            ("D_micro_line", design_d, False), ("E_split_corners", design_e, False),
            ("F_tiny_units", design_f, False), ("D_micro_line_16x9", design_d, True),
            ("G_twin_line", design_g, True), ("H_ev_scale", design_h, True), ("I_two_tier", design_i, True)]
    only = sys.argv[3:] or None
    jobs = [j for j in jobs if not only or j[0] in only]
    for name, fn, sn in jobs:
        px = {}
        fn(px)
        print(f"{name}: {count_rects(px)} rectangles")
        write_png(os.path.join(out, name + ".png"), render(bg, px, sn), W, H)


if __name__ == "__main__":
    main()
