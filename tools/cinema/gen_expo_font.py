#!/usr/bin/env python3
"""Generate src/cinema_hud/expo_font.h: the Exposure Info fonts as GPU rectangles.

Our own geometric cinema OSD glyphs rasterised at three sizes:
cap 14 px / stroke 2 px (micro line, EV label), cap 16 px / stroke 3 px (layout H values),
and cap 12 px / stroke 2 px (the top bar). Each glyph uses an optimal overlapping rectangle
cover over its exact pixel mask, and each 1 px black outline (h18 see-through) uses an
optimal overlapping cover over its 1 px grown silhouette — cutting per-frame GL fillRect
draw calls roughly in half while keeping crisp rounded strokes and full contrast over bright scenes.
'*' in a C string stands for the middle dot separator.

Usage: python3 gen_expo_font.py [out.h]
"""
import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("gen_expo_design", HERE / "gen_expo_design.py")
gd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gd)

SIZES = ((14, 2), (16, 3), (12, 2))
CHARS = "0123456789/.+-\"FISOAUT *WBDYHECLNGKP%:M"  # '*' = middle dot; W..K: WB labels; '%': top bar; ':': rec timer; 'M': Pro 422 bitrate
WIDTHS = {12: 7, 14: 8, 16: 10}
NARROW = {"1": 6, ".": 3, ":": 3, "I": 3, "\"": 6, "*": 2, " ": 4, "/": 6}


def min_overlap_cover(allowed):
    """Smallest greedy cover of `allowed` using axis-aligned rectangles inside `allowed` (overlap allowed)."""
    if not allowed:
        return []
    left = set(allowed)
    out = []
    xs_all = sorted({x for x, _ in allowed})
    ys_all = sorted({y for _, y in allowed})
    x0_min, x0_max = xs_all[0], xs_all[-1]
    y0_min, y0_max = ys_all[0], ys_all[-1]
    cands = []
    for y0 in range(y0_min, y0_max + 1):
        for x0 in range(x0_min, x0_max + 1):
            if (x0, y0) not in allowed:
                continue
            w_max = 0
            while (x0 + w_max, y0) in allowed:
                w_max += 1
                h = 1
                while all((x0 + dx, y0 + h) in allowed for dx in range(w_max)):
                    h += 1
                if not all((x0 + dx, y0 - 1) in allowed for dx in range(w_max)):
                    if (x0 - 1, y0) not in allowed or not all((x0 - 1, y0 + dy) in allowed for dy in range(h)):
                        cands.append((x0, y0, w_max, h, {(x0 + dx, y0 + dy) for dx in range(w_max) for dy in range(h)}))
    while left:
        best = max(cands, key=lambda c: (len(c[4] & left), len(c[4])))
        out.append(best[:4])
        left -= best[4]
    return sorted(out, key=lambda r: (r[1], r[0]))


def glyph_pixels(ch, H, W, t):
    """Crisp rounded-corner cinema OSD pixel bitmap for glyph `ch` at height H, width W, stroke t."""
    px = set()
    r = W - t
    m = H // 2 - t // 2
    mx = (W - t) // 2
    c = 2 if H >= 14 else 1

    def fill(x, y, w, h):
        for yy in range(max(0, y), min(H, y + h)):
            for xx in range(max(0, x), min(W, x + w)):
                px.add((xx, yy))

    def round_box(x0, y0, w, h, corners="TL,TR,BL,BR"):
        fill(x0, y0, w, h)
        if "TL" in corners:
            for d in range(c):
                for e in range(c - d):
                    px.discard((x0 + d, y0 + e))
        if "TR" in corners:
            for d in range(c):
                for e in range(c - d):
                    px.discard((x0 + w - 1 - d, y0 + e))
        if "BL" in corners:
            for d in range(c):
                for e in range(c - d):
                    px.discard((x0 + d, y0 + h - 1 - e))
        if "BR" in corners:
            for d in range(c):
                for e in range(c - d):
                    px.discard((x0 + w - 1 - d, y0 + h - 1 - e))

    def hollow_round(x0, y0, w, h, corners="TL,TR,BL,BR"):
        round_box(x0, y0, w, h, corners)
        ix0, iy0, iw, ih = x0 + t, y0 + t, w - 2 * t, h - 2 * t
        for yy in range(iy0, iy0 + ih):
            for xx in range(ix0, ix0 + iw):
                px.discard((xx, yy))
        if "TL" in corners and c >= 2:
            px.add((ix0, iy0))
        if "TR" in corners and c >= 2:
            px.add((ix0 + iw - 1, iy0))
        if "BL" in corners and c >= 2:
            px.add((ix0, iy0 + ih - 1))
        if "BR" in corners and c >= 2:
            px.add((ix0 + iw - 1, iy0 + ih - 1))

    if ch in ("0", "O"):
        hollow_round(0, 0, W, H)
    elif ch == "1":
        fill(mx, 0, t, H)
        fill(mx - 2, 1, 2, t)
        fill(1, H - t, W - 2, t)
    elif ch == "2":
        fill(1, 0, W - 2, t)
        fill(0, 1, t, 3 if H >= 14 else 2)
        fill(r, 1, t, H // 3)
        steps = 4 if H >= 14 else 3
        y_start, y_end = H // 3, H - t
        for s in range(steps):
            y0 = y_start + (y_end - y_start) * s // steps
            y1 = y_start + (y_end - y_start) * (s + 1) // steps + 1
            x0 = round(W - t - (W - t) * (s / max(1, steps - 1)))
            fill(x0, y0, t + 1 if x0 + t + 1 <= W else t, max(1, y1 - y0))
        fill(0, H - t, W, t)
    elif ch == "3":
        fill(1, 0, W - 2, t)
        fill(0, 1, t, 2)
        fill(1, H - t, W - 2, t)
        fill(0, H - 3, t, 2)
        fill(2, m, W - 3, t)
        fill(r, 1, t, m)
        fill(r, m + t - 1, t, H - m - t - 1)
    elif ch == "4":
        fill(r - 1, 0, t, H)
        fill(0, m + 1, W, t)
        for s in range(4):
            y0 = (m + 1) * s // 4
            y1 = (m + 1) * (s + 1) // 4 + 1
            x0 = round((r - 1) * (3 - s) / 4)
            fill(x0, y0, t, max(1, y1 - y0))
    elif ch == "5":
        fill(0, 0, W, t)
        fill(0, 0, t, m + 1)
        hollow_round(0, m - 1, W, H - m + 1, "TR,BR,BL")
        for yy in range(m + t - 1, H - t):
            for xx in range(0, W - t):
                px.discard((xx, yy))
        fill(0, m, W - 1, t)
    elif ch == "6":
        hollow_round(0, m - 1, W, H - m + 1, "TR,BL,BR")
        fill(0, 2, t, H - m + 1)
        fill(1, 0, W - 2, t)
        fill(0, 1, t + 1, t)
        px.discard((0, 0))
        px.discard((W - 1, 0))
    elif ch == "7":
        fill(0, 0, W, t)
        steps = 4 if H >= 14 else 3
        for s in range(steps):
            y0 = t + (H - t) * s // steps
            y1 = t + (H - t) * (s + 1) // steps + 1
            x0 = round((W - t) - (W - t - 1) * (s / (steps - 1)))
            fill(x0, y0, t, max(1, y1 - y0))
    elif ch == "8":
        hollow_round(0, 0, W, m + t, "TL,TR,BL,BR")
        hollow_round(0, m, W, H - m, "TL,TR,BL,BR")
        fill(1, m, W - 2, t)
    elif ch == "9":
        hollow_round(0, 0, W, m + t + 1, "TL,TR,BL")
        fill(r, 2, t, H - 4)
        fill(1, H - t, W - 2, t)
        px.discard((W - 1, H - 1))
    elif ch == "/":
        steps = 4 if H >= 14 else 3
        for s in range(steps):
            y0 = H * s // steps
            y1 = H * (s + 1) // steps + 1
            x0 = round((W - t) * (steps - 1 - s) / max(1, steps - 1))
            fill(x0, y0, t, max(1, y1 - y0))
    elif ch == ".":
        s = 3 if H >= 14 else 2
        fill(0, H - s, s, s)
    elif ch == ":":
        s = 3 if H >= 14 else 2
        fill(0, H // 4, s, s)
        fill(0, H - s, s, s)
    elif ch == "+":
        fill(mx, H // 2 - W // 2, t, W)
        fill(0, m, W, t)
    elif ch == "-":
        fill(0, m, W, t)
    elif ch == "\"":
        fill(0, 0, t, H // 3 + 1)
        fill(t + 2, 0, t, H // 3 + 1)
    elif ch == "*":
        fill(0, H // 2 - 2, 2, 4)
    elif ch == "F":
        fill(0, 0, W, t)
        fill(0, 0, t, H)
        fill(0, m, W - 1, t)
    elif ch == "I":
        fill(0, 0, t, H)
    elif ch == "S":
        fill(1, 0, W - 2, t)
        fill(0, 1, t, m)
        fill(1, m, W - 2, t)
        fill(r, m + 1, t, H - m - 2)
        fill(1, H - t, W - 2, t)
        fill(r, 1, t, 2)
        fill(0, H - 3, t, 2)
    elif ch == "A":
        fill(mx - 1, 0, t + 2, t)
        fill(0, 2, t, H - 2)
        fill(r, 2, t, H - 2)
        fill(0, m + 1, W, t)
        fill(1, 1, t, 2)
        fill(r - 1, 1, t, 2)
    elif ch == "U":
        fill(0, 0, t, H - 1)
        fill(r, 0, t, H - 1)
        fill(1, H - t, W - 2, t)
    elif ch == "T":
        fill(0, 0, W, t)
        fill(mx, 0, t, H)
    elif ch == "W":
        fill(0, 0, t, H - 1)
        fill(r, 0, t, H - 1)
        fill(mx, m, t, H - m)
        fill(1, H - t, W - 2, t)
    elif ch == "B":
        fill(0, 0, t, H)
        fill(0, 0, W - 1, t)
        fill(0, m, W - 1, t)
        fill(0, H - t, W - 1, t)
        fill(r, 1, t, m)
        fill(r, m + t - 1, t, H - m - t)
    elif ch == "D":
        fill(0, 0, t, H)
        fill(0, 0, W - c, t)
        fill(0, H - t, W - c, t)
        fill(r, c, t, H - 2 * c)
        fill(W - t - 1, 1, t, 2)
        fill(W - t - 1, H - 3, t, 2)
    elif ch == "Y":
        fill(0, 0, t, m // 2 + 2)
        fill(r, 0, t, m // 2 + 2)
        fill(1, m // 2 + 1, W - 2, t)
        fill(mx, m // 2 + 2, t, H - (m // 2 + 2))
    elif ch == "H":
        fill(0, 0, t, H)
        fill(r, 0, t, H)
        fill(0, m, W, t)
    elif ch == "E":
        fill(0, 0, t, H)
        fill(0, 0, W, t)
        fill(0, m, W - 1, t)
        fill(0, H - t, W, t)
    elif ch == "C":
        hollow_round(0, 0, W, H, "TL,TR,BL,BR")
        for yy in range(t + 1, H - t - 1):
            for xx in range(r, W):
                px.discard((xx, yy))
    elif ch == "L":
        fill(0, 0, t, H)
        fill(0, H - t, W, t)
    elif ch == "N":
        fill(0, 0, t, H)
        fill(r, 0, t, H)
        for s in range(3):
            y0 = 1 + (H - 3) * s // 3
            y1 = 1 + (H - 3) * (s + 1) // 3 + 1
            x0 = t - 1 + round((r - t + 1) * s / 3)
            fill(x0, y0, 2, max(1, y1 - y0))
    elif ch == "G":
        hollow_round(0, 0, W, H, "TL,TR,BL,BR")
        for yy in range(t + 1, m):
            for xx in range(r, W):
                px.discard((xx, yy))
        fill(mx, m, W - mx, t)
    elif ch == "K":
        fill(0, 0, t, H)
        fill(t, m, 2, t)
        fill(t + 2, m - 2, 2, 2)
        fill(r - 1, 0, t, m - 1)
        fill(t + 2, m + t, 2, 2)
        fill(r - 1, m + t + 1, t, H - m - t - 1)
    elif ch == "P":
        fill(0, 0, t, H)
        fill(0, 0, W - 1, t)
        fill(0, m, W - 1, t)
        fill(r, 1, t, m)
    elif ch == "%":
        s = 2 if H <= 12 else 3
        fill(0, 1 if H <= 12 else 0, s, s)
        fill(W - s, H - s - (1 if H <= 12 else 0), s, s)
        dt = 1 if H <= 12 else 2
        steps = 4 if H <= 12 else 3
        for st in range(steps):
            y0 = H * st // steps
            y1 = H * (st + 1) // steps + 1
            x0 = 1 + round((W - dt - 2) * (steps - 1 - st) / (steps - 1))
            fill(x0, y0, dt, max(1, y1 - y0))
    elif ch == "M":
        fill(0, 0, t, H)
        fill(r, 0, t, H)
        fill(t, 1, 2, 3)
        fill(r - 2, 1, 2, 3)
        fill(mx, 3, t, H // 3)
    return px


def glyph_rects(ch, CAP, SW):
    w = NARROW.get(ch, WIDTHS[CAP])
    if ch in ("W", "M"):
        w += (1 if CAP == 12 else 2)
    elif ch == "%":
        w += (2 if CAP == 12 else 1)
    if ch == "I" and CAP == 16:
        w = 3
    pset = glyph_pixels(ch, CAP, w, SW)
    rs = min_overlap_cover(pset)
    for x, y, rw, rh in rs:
        assert -8 <= x < 120 and -8 <= y < 120 and 0 < rw < 128 and 0 < rh < 128, (ch, x, y, rw, rh)
    adv = w + (2 if CAP == 12 else 3 if CAP == 16 else 2)
    return adv, rs


def edge_rects(rects):
    """h18 see-through: optimal overlapping cover of the 1 px 8-way grown silhouette."""
    px = {(x + i, y + j) for x, y, w, h in rects for i in range(w) for j in range(h)}
    grown = {(x + dx, y + dy) for x, y in px for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    out = min_overlap_cover(grown)
    for x, y, w, h in out:
        assert -9 <= x < 121 and -9 <= y < 121 and 0 < w < 128 and 0 < h < 128, (x, y, w, h)
    return out


def main():
    out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / "src" / "cinema_hud" / "expo_font.h"
    lines = [
        "/* expo_font.h: GENERATED by tools/cinema/gen_expo_font.py (do not edit). Exposure Info fonts: our own cinema",
        " * OSD font as solid rectangles (x, y, w, h; x/y may be slightly negative), cap 14 px (EXF14_*), 16 px (EXF16_*), 12 px (EXF12_*).",
        " * '*' = middle dot separator. */",
        "#ifndef EXPO_FONT_H",
        "#define EXPO_FONT_H",
        "#include <stdint.h>",
        f"#define EXF_N {len(CHARS)}",
        f"static const char EXF_CHARS[EXF_N + 1] = \"{CHARS.replace(chr(34), chr(92) + chr(34))}\";",
    ]
    for CAP, SW in SIZES:
        offs, flat, advs = [0], [], []
        eoffs, eflat = [0], []
        for ch in CHARS:
            adv, rs = glyph_rects(ch, CAP, SW)
            advs.append(adv)
            for r in rs:
                flat.extend(r)
            offs.append(offs[-1] + len(rs))
            es = edge_rects(rs)
            for r in es:
                eflat.extend(r)
            eoffs.append(eoffs[-1] + len(es))
        pre = f"EXF{CAP}"
        lines += [
            f"/* cap {CAP} px, stroke {SW} px: {offs[-1]} rectangles */",
            f"static const uint8_t {pre}_ADV[EXF_N] = {{ " + ", ".join(str(a) for a in advs) + " };",
            f"static const uint16_t {pre}_OFF[EXF_N + 1] = {{ " + ", ".join(str(o) for o in offs) + " };",
            f"static const int8_t {pre}_RECT[] = {{",
        ]
        for i, ch in enumerate(CHARS):
            a, b = offs[i], offs[i + 1]
            vals = flat[a * 4:b * 4]
            lines.append(f"    /* '{ch}' */ " + ", ".join(str(v) for v in vals) + ("," if vals else ""))
        lines += ["};"]
        lines += [
            f"/* cap {CAP} px, h18 dark edge (glyph grown 1 px, drawn under it): {eoffs[-1]} rectangles */",
            f"static const uint16_t {pre}_EOFF[EXF_N + 1] = {{ " + ", ".join(str(o) for o in eoffs) + " };",
            f"static const int8_t {pre}_ERECT[] = {{",
        ]
        for i, ch in enumerate(CHARS):
            a, b = eoffs[i], eoffs[i + 1]
            vals = eflat[a * 4:b * 4]
            lines.append(f"    /* '{ch}' */ " + ", ".join(str(v) for v in vals) + ("," if vals else ""))
        lines += ["};"]
        print(f"cap {CAP}: {len(CHARS)} glyphs, {offs[-1]} rectangles, edge {eoffs[-1]}")
    lines += ["#endif", ""]
    out.write_text("\n".join(lines))
    print(out)


if __name__ == "__main__":
    main()
