#!/usr/bin/env python3
"""Generate arri_curves_tables.h for Arri Curves v2 (Sony A7 III ILCE-7M3 FW 4.04).

The A7 III S-Log3 movie gamma is EC record 31: 96 u16 knots at PA 0x03E7D90C, each a 10-bit output code << 6
(E0868). This script writes four 96-word tables, each proved against its source before it is emitted:

  AC_STOCK       stock record 31, read from av-cam.bin (must occur exactly once in the image)
  AC_ARRI        ARRI Classic, the table the shipped ArriCurves.mod writes on ON (sha-pinned mod)
  AC_ARRI_LEG    the older ARRI table the shipped mod still recognises (and restores from) on OFF
  AC_SCINE       S-Cinetone, from Sony's whitepaper tone-curve graphs (see below)

S-Cinetone: the curve is not in A7 III firmware (the A7 III has no S-Cinetone). It is taken from Sony's own
tone-curve graphs in the S-Cinetone Whitepaper v1 (pro.sony, 2020, page 4), digitized into
research/s_cinetone_sony_measured.csv (method and calibration check in that file's header). Points used:
  - input <= 20 % from the low-light graph (10.3 px per %), 25..450 % from the middle-range graph,
    460 % (end of the curve = Sony's 460 % dynamic range) from the full-range graph
  - black 1.5 % at 0 (Sony whitepaper text and graphs agree)
  - top 109.09 % at 460 %, held flat above; codes capped at 1019 (top of the 10-bit range)
Input % = scene level with 100 = white and 18 = grey, i.e. knot_lin * 100 (Rec.709 crosses 100 % video at input
~100 in the same graph, which confirms the axis). Interpolation: monotone cubic (PCHIP) on u = log2(L + U_EPS).
Upstream prism-research has only an analytical "S-Cinetone" (fit_presets.py AnalyticalSCinetoneCube) whose
tone curve puts black near 23 % and grey near 70 %, so it is not used.

Knot abscissae: upstream's affine fit of knot position to S-Log3-decoded stock codes (fit_phantom_g4.py
compute_knot_linear_grid), recomputed here from the A7 III stock table itself.
"""
import hashlib
import math
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
AVCAM = __import__("pathlib").Path(__import__("os").path.expanduser(__import__("os").environ.get("A7M3_WORK", "~/A7M3_WORK"))) / "emulator" / "a7m3_inputs" / "av-cam.bin"
AVCAM_LOAD_PA = 0x035C6000
REC31_PA = 0x03E7D90C
ARRI_MOD = ROOT / "components" / "ArriCurves.mod"
ARRI_MOD_SHA = "24e9c3d38b42989a313b55ef023e4a7a45727e8574c36246d3604439c3b76440"
ARRI_MOD_OFF = {"legacy": 0x234, "arri": 0x2F4, "stock": 0x3B4}   # proved by disassembly of its apply routine
OUT = HERE / "arri_curves_tables.h"

STARTS = (0, 32, 64, 128, 256, 512, 1024, 2048, 4096)
EXTENTS = (32, 32, 64, 128, 256, 512, 1024, 2048, 4096)
EXPONENTS = (3, 3, 4, 4, 3, 3, 3, 4, 3)
POSITIONS = [min(8191, s + (e >> x) * i) for s, e, x in zip(STARTS, EXTENTS, EXPONENTS)
             for i in range(1, 1 + (1 << x))]

SCINE_CSV = HERE / "research" / "s_cinetone_sony_measured.csv"
SCINE_TOP_CODE = 1019  # 10-bit maximum


def scine_points():
    """(reflectance, video level %) from Sony's graphs: low-light graph <= 20 %, middle graph 25..450 %, full 460 %."""
    pts = [(0.0, 1.5)]
    for line in SCINE_CSV.read_text().splitlines():
        if not line or line.startswith("#") or line.startswith("input"):
            continue
        x, lo, mid, full = (line.split(",") + ["", "", ""])[:4]
        x = float(x)
        v = lo if x <= 20 else (mid or full)
        if v:
            pts.append((x / 100.0, float(v)))
    if any(b[0] <= a[0] or b[1] <= a[1] for a, b in zip(pts, pts[1:])):
        raise SystemExit("measured S-Cinetone points are not strictly increasing")
    if not (len(pts) >= 40 and abs(pts[-1][0] - 4.6) < 1e-9 and 108.5 < pts[-1][1] < 109.5):
        raise SystemExit("measured S-Cinetone CSV does not look like the digitized whitepaper curve")
    return pts


U_EPS = 0.004   # interpolation axis u = log2(L + U_EPS): log-like above the toe, finite at L = 0


def slog3_decode(code):
    y = code / 1023.0
    if y >= 171.2102946929 / 1023.0:
        return 10.0 ** ((y * 1023.0 - 420.0) / 261.5) * 0.19 - 0.01
    return (y * 1023.0 - 95.0) * 0.01125 / (171.2102946929 - 95.0)


def knot_lin(stock_codes):
    pts = [(POSITIONS[i], slog3_decode(stock_codes[i])) for i in range(96) if i < 87 and POSITIONS[i] > 64]
    n = len(pts)
    mx = sum(p for p, _ in pts) / n
    my = sum(v for _, v in pts) / n
    slope = sum((p - mx) * (v - my) for p, v in pts) / sum((p - mx) ** 2 for p, _ in pts)
    off = my - slope * mx
    worst = max(abs(slope * p + off - v) / max(v, 1e-3) for p, v in pts)
    if worst > 0.03:
        raise SystemExit(f"knot fit too loose ({worst:.4f})")
    return [slope * p + off for p in POSITIONS], slope, off


def pchip(xs, ys):
    """Fritsch-Carlson monotone cubic; returns f(x) clamped to the end values outside [xs[0], xs[-1]]."""
    n = len(xs)
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])

    def f(x):
        if x <= xs[0]:
            return ys[0]
        if x >= xs[-1]:
            return ys[-1]
        i = max(k for k in range(n - 1) if xs[k] <= x)
        t = (x - xs[i]) / h[i]
        h00, h10 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t
        h01, h11 = -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
        return h00 * ys[i] + h10 * h[i] * m[i] + h01 * ys[i + 1] + h11 * h[i] * m[i + 1]
    return f


def code_of(level):
    return 64.0 + level / 100.0 * 876.0


def level_of(code):
    return (code - 64.0) / 876.0 * 100.0


def scinetone(klin):
    pts = scine_points()
    f = pchip([math.log2(L + U_EPS) for L, _ in pts], [v for _, v in pts])
    codes = [min(SCINE_TOP_CODE, int(round(code_of(f(math.log2(max(L, 0.0) + U_EPS)))))) for L in klin]
    for i in range(1, 96):
        codes[i] = max(codes[i], codes[i - 1])
    return codes


def table(blob, off):
    words = struct.unpack_from("<96H", blob, off)
    if any(w & 0x3F for w in words) or any(words[i] > words[i + 1] for i in range(95)):
        raise SystemExit(f"table at {off:#x} is not a monotone code<<6 table")
    return [w >> 6 for w in words]


def main():
    img = AVCAM.read_bytes()
    stock = table(img, REC31_PA - AVCAM_LOAD_PA)
    if img.count(struct.pack("<96H", *[c << 6 for c in stock])) != 1:
        raise SystemExit("stock record 31 is not unique in av-cam.bin")
    mod = ARRI_MOD.read_bytes()
    if hashlib.sha256(mod).hexdigest() != ARRI_MOD_SHA:
        raise SystemExit("components/ArriCurves.mod is not the pinned shipped build")
    if table(mod, ARRI_MOD_OFF["stock"]) != stock:
        raise SystemExit("shipped ArriCurves.mod stock table differs from av-cam.bin")
    arri, leg = table(mod, ARRI_MOD_OFF["arri"]), table(mod, ARRI_MOD_OFF["legacy"])
    klin, slope, off = knot_lin(stock)
    sc = scinetone(klin)
    tabs = {"AC_STOCK": stock, "AC_ARRI": arri, "AC_ARRI_LEG": leg, "AC_SCINE": sc}
    names = list(tabs)
    for a in range(4):
        for b in range(a + 1, 4):
            if tabs[names[a]] == tabs[names[b]]:
                raise SystemExit(f"{names[a]} == {names[b]}")
    if not (0 <= min(sc) and max(sc) <= 1023):
        raise SystemExit("S-Cinetone codes out of range")

    lines = ["/* Generated by gen_curves.py - do not edit. 96 u16 knots (10-bit code << 6) of A7 III EC record 31.",
             f" * knot_lin = {slope:.10f} * position + {off:.10f} (reflectance, 0.18 = grey)",
             f" * AC_SCINE from research/s_cinetone_sony_measured.csv sha256 {hashlib.sha256(SCINE_CSV.read_bytes()).hexdigest()[:16]} */",
             "#ifndef ARRI_CURVES_TABLES_H", "#define ARRI_CURVES_TABLES_H", "#include <stdint.h>", ""]
    for n, t in tabs.items():
        lines.append(f"static const uint16_t {n}[96] = {{")
        for r in range(0, 96, 12):
            lines.append("    " + ", ".join(f"0x{c << 6:04x}" for c in t[r:r + 12]) + ",")
        lines.append("};")
    lines += ["", "#endif", ""]
    OUT.write_text("\n".join(lines))

    print(f"knot_lin = {slope:.8f}*pos + {off:.8f}")
    print(" knot  refl%   stock(%)  ARRI(%)  S-Cine(%)")
    for i in list(range(0, 96, 4)) + [95]:
        print(f"  {i:2d} {klin[i] * 100:7.1f}  {level_of(stock[i]):6.1f}  {level_of(arri[i]):7.1f}  {level_of(sc[i]):7.1f}")
    print("wrote", OUT, hashlib.sha256(OUT.read_bytes()).hexdigest()[:16])
    return tabs, klin


if __name__ == "__main__":
    sys.exit(main() and 0)
