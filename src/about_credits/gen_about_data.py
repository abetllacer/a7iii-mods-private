#!/usr/bin/env python3
"""Generate packed greedy-RLE 5x7 font & 5-page Privacy-Notice text tables for AboutCredits.mod."""
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "about_data.h"

FONT_5X7 = {
    ' ': (0x00,0x00,0x00,0x00,0x00),
    '!': (0x00,0x00,0x5f,0x00,0x00),
    '#': (0x14,0x7f,0x14,0x7f,0x14),
    '%': (0x23,0x13,0x08,0x64,0x62),
    '&': (0x36,0x49,0x55,0x22,0x50),
    '(': (0x00,0x1c,0x22,0x41,0x00),
    ')': (0x00,0x41,0x22,0x1c,0x00),
    '+': (0x08,0x08,0x3e,0x08,0x08),
    ',': (0x00,0x50,0x30,0x00,0x00),
    '-': (0x08,0x08,0x08,0x08,0x08),
    '.': (0x00,0x60,0x60,0x00,0x00),
    '/': (0x20,0x10,0x08,0x04,0x02),
    '0': (0x3e,0x51,0x49,0x45,0x3e),
    '1': (0x00,0x42,0x7f,0x40,0x00),
    '2': (0x42,0x61,0x51,0x49,0x46),
    '3': (0x21,0x41,0x45,0x4b,0x31),
    '4': (0x18,0x14,0x12,0x7f,0x10),
    '5': (0x27,0x45,0x45,0x45,0x39),
    '6': (0x3c,0x4a,0x49,0x49,0x30),
    '7': (0x01,0x71,0x09,0x05,0x03),
    '8': (0x36,0x49,0x49,0x49,0x36),
    '9': (0x06,0x49,0x49,0x29,0x1e),
    ':': (0x00,0x36,0x36,0x00,0x00),
    '@': (0x32,0x49,0x79,0x41,0x3e),
    'A': (0x7e,0x11,0x11,0x11,0x7e),
    'B': (0x7f,0x49,0x49,0x49,0x36),
    'C': (0x3e,0x41,0x41,0x41,0x22),
    'D': (0x7f,0x41,0x41,0x22,0x1c),
    'E': (0x7f,0x49,0x49,0x49,0x41),
    'F': (0x7f,0x09,0x09,0x09,0x01),
    'G': (0x3e,0x41,0x49,0x49,0x7a),
    'H': (0x7f,0x08,0x08,0x08,0x7f),
    'I': (0x00,0x41,0x7f,0x41,0x00),
    'J': (0x20,0x40,0x41,0x3f,0x01),
    'K': (0x7f,0x08,0x14,0x22,0x41),
    'L': (0x7f,0x40,0x40,0x40,0x40),
    'M': (0x7f,0x02,0x0c,0x02,0x7f),
    'N': (0x7f,0x04,0x08,0x10,0x7f),
    'O': (0x3e,0x41,0x41,0x41,0x3e),
    'P': (0x7f,0x09,0x09,0x09,0x06),
    'Q': (0x3e,0x41,0x51,0x21,0x5e),
    'R': (0x7f,0x09,0x19,0x29,0x46),
    'S': (0x46,0x49,0x49,0x49,0x31),
    'T': (0x01,0x01,0x7f,0x01,0x01),
    'U': (0x3f,0x40,0x40,0x40,0x3f),
    'V': (0x1f,0x20,0x40,0x20,0x1f),
    'W': (0x3f,0x40,0x38,0x40,0x3f),
    'X': (0x63,0x14,0x08,0x14,0x63),
    'Y': (0x07,0x08,0x70,0x08,0x07),
    'Z': (0x61,0x51,0x49,0x45,0x43),
}

COL_WHITE, COL_MUTED, COL_AMBER, COL_CYAN = 0, 1, 2, 3

PAGES = [
    [
        (COL_AMBER, "A7 III FW 4.04 - MODS PACK V7"),
        (COL_WHITE, "ABET LLACER (@ABETLLACER):"),
        (COL_MUTED, "  BUILT 1080P OPENGATE, LV DESQUEEZE,"),
        (COL_MUTED, "  HDMI BOTH SCREENS, PRO422, CINE VIEW,"),
        (COL_MUTED, "  FALSE COLOR, 120P AF & PACK V7."),
    ],
    [
        (COL_AMBER, "CORE LOADER & 4K OPENGATE"),
        (COL_WHITE, "IVICA00 & ALPHAPRISM (MIT):"),
        (COL_MUTED, "  BUILT MLV2, RAM SCRIPTS, MODS TAB"),
        (COL_MUTED, "  & ORIGINAL ARRI CURVES."),
        (COL_WHITE, "ALEXAZARCOYA97:"),
        (COL_MUTED, "  BUILT 4K OPENGATE 3:2."),
    ],
    [
        (COL_AMBER, "OPEN GATE K2 & COLOR MODS"),
        (COL_WHITE, "ARCANELANTERN:"),
        (COL_MUTED, "  DID K2 & EARLY A7III RESEARCH."),
        (COL_WHITE, "NOLAN2628 & VOXIVOID (GPL-3.0):"),
        (COL_MUTED, "  MADE FILMSIMS (56) & RECIPELAB (77)."),
    ],
    [
        (COL_AMBER, "4K HDMI PATCH, USB & REPO"),
        (COL_WHITE, "KLAUCKTER (GPL-3.0):"),
        (COL_MUTED, "  FOUND 4K HDMI INFO & FACE FIXES."),
        (COL_WHITE, "MA1CO (MIT):"),
        (COL_MUTED, "  BUILT SONY-PMCA USB STACK."),
        (COL_CYAN,  "GITHUB.COM/ABETLLACER/A7III-MODS-PRIVATE"),
    ],
    [
        (COL_AMBER, "SAFETY (AS-IS, NO WARRANTY)"),
        (COL_MUTED, "RAM-ONLY USB. NO FLASH WRITES."),
        (COL_MUTED, "ZERO THREADS OR /SETTING EDITS."),
        (COL_WHITE, "COLD RESET TO 100% STOCK:"),
        (COL_MUTED, " 1. POWER OFF, PULL BATTERY."),
        (COL_MUTED, " 2. ON 5S, OFF 10S, REINSERT."),
    ],
]


def greedy_rle(cols):
    px = {(cx, cy) for cx in range(5) for cy in range(7) if (cols[cx] >> cy) & 1}
    left, out = set(px), []
    while left:
        x0, y0 = min(left, key=lambda p: (p[1], p[0]))
        xr = x0
        while (xr + 1, y0) in px:
            xr += 1
        xl = x0
        while (xl - 1, y0) in px:
            xl -= 1
        best = None
        for xs in range(xl, x0 + 1):
            for xe in range(x0, xr + 1):
                h = 0
                while all((x, y0 + h) in px for x in range(xs, xe + 1)):
                    h += 1
                gain = sum(1 for x in range(xs, xe + 1) for y in range(y0, y0 + h) if (x, y) in left)
                if best is None or gain > best[0]:
                    best = (gain, xs, y0, xe - xs + 1, h)
        _, rx, ry, rw, rh = best
        out.append((rx, ry, rw, rh))
        left -= {(x, y) for x in range(rx, rx + rw) for y in range(ry, ry + rh)}
    return out


def main():
    rle = {ch: greedy_rle(cols) for ch, cols in FONT_5X7.items()}
    # Verify per-page rect count <= 800
    for pidx, lines in enumerate(PAGES):
        rects = 10  # frame + 4 borders + header + orange rule + track + thumb + footer + fborder
        for s in ("ABOUT & CREDITS", f"PAGE {pidx + 1}/5", "L/R: PAGE   SET/MENU: CLOSE"):
            rects += sum(len(rle[c]) for c in s)
        for _, line in lines:
            rects += sum(len(rle[c]) for c in line)
        assert rects <= 800, f"Page {pidx + 1} exceeds 800 rects ({rects})"

    packed_rects = []
    meta = []
    for code in range(0x20, 0x60):  # ASCII 32..95 (64 entries; no lowercase needed)
        ch = chr(code)
        rl = rle.get(ch, ())
        off = len(packed_rects)
        assert off <= 65535 and len(rl) <= 255
        for rx, ry, rw, rh in rl:
            packed_rects.append((rx, ry, rw, rh))
        meta.append((off, len(rl)))

    text_pool = bytearray()
    lines_meta = []
    page_ranges = []
    for lines in PAGES:
        start = len(lines_meta)
        for col_idx, txt in lines:
            toff = len(text_pool)
            b = txt.encode("ascii")
            assert len(b) <= 44
            text_pool.extend(b)
            text_pool.append(0)
            lines_meta.append((toff, col_idx))
        page_ranges.append((start, len(lines)))

    assert len(text_pool) <= 65535
    out = [
        "/* Auto-generated by gen_about_data.py — do not edit by hand. */",
        "#ifndef ABOUT_DATA_H",
        "#define ABOUT_DATA_H",
        "#include <stdint.h>",
        "",
        f"#define ABOUT_NUM_PAGES {len(PAGES)}u",
        "enum { AB_COL_WHITE = 0, AB_COL_MUTED = 1, AB_COL_AMBER = 2, AB_COL_CYAN = 3 };",
        "",
        "typedef struct { uint8_t x, y, w, h; } ab_rle_t;",
        "typedef struct { uint16_t off; uint8_t cnt, pad; } ab_glyph_t;",
        "typedef struct { uint16_t text_off; uint8_t col, pad; } ab_line_t;",
        "typedef struct { uint8_t start_line, count, dy, y0; } ab_page_t;",
        "",
        f"__attribute__((visibility(\"hidden\"))) const ab_rle_t about_glyph_rects[{len(packed_rects)}] = {{",
    ]
    for i in range(0, len(packed_rects), 8):
        chunk = ", ".join(f"{{{x},{y},{w},{h}}}" for x, y, w, h in packed_rects[i:i + 8])
        out.append(f"    {chunk},")
    out += ["};", "", f"__attribute__((visibility(\"hidden\"))) const ab_glyph_t about_glyph_meta[{len(meta)}] = {{"]
    for i in range(0, len(meta), 8):
        chunk = ", ".join(f"{{{o},{c},0}}" for o, c in meta[i:i + 8])
        out.append(f"    {chunk},")
    out += ["};", "", f"__attribute__((visibility(\"hidden\"))) const char about_text_pool[{len(text_pool)}] = {{"]
    for i in range(0, len(text_pool), 16):
        chunk = ", ".join(str(x) for x in text_pool[i:i + 16])
        out.append(f"    {chunk},")
    out += ["};", "", f"__attribute__((visibility(\"hidden\"))) const ab_line_t about_lines[{len(lines_meta)}] = {{"]
    for toff, col in lines_meta:
        out.append(f"    {{{toff}u, {col}u, 0u}},")
    out += ["};", "", f"__attribute__((visibility(\"hidden\"))) const ab_page_t about_pages[{len(page_ranges)}] = {{"]
    for start, cnt in page_ranges:
        dy = 52 if cnt <= 5 else 46
        y0 = 92 if cnt <= 5 else 86
        out.append(f"    {{{start}u, {cnt}u, {dy}u, {y0}u}},")
    out += ["};", "", "#endif /* ABOUT_DATA_H */", ""]
    OUT.write_text("\n".join(out))
    print(f"Wrote {OUT}: {len(packed_rects)} glyph rects, {len(text_pool)}B text, {len(PAGES)} pages")


if __name__ == "__main__":
    main()
