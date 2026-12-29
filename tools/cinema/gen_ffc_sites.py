#!/usr/bin/env python3
"""Generate src/cinema_hud/cinema_ffc_sites.h: Cinema HUD "Focus Frame" sites (offline, read-only).

Reads the ILCE-7M3 FW 4.04 av-cam image and pulls out what the Focus Frame option needs:
  - the two run tables MapGen draws the idle (grey) AF frame from (docs/FOCUS_FRAME_COLOR_RESEARCH.md):
      thick, OSD type 0x1e, VA 0x64743d88;  thin, OSD types 0x1f / 0x24 / 0x25, VA 0x647439b8.
    A run is 8 bytes (row, first column, last column, RGBA4444 colour); 0xffff ends the table. The mod checks every
    byte of both tables (outline included) and changes only the runs whose colour is the idle grey 0xaaaf.
  - the four MapGen stubs that point at those tables (ldr r2,[pc,#4]; add r2,pc; b.w drawer; literal), 12 bytes each,
    so the mod can check the code that reads the tables is the 4.04 code (read-only).
Every fact is checked against the image; the script stops on any mismatch. PA = VA - 0x60000000.
"""
import argparse
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_AVCAM = ROOT.parent / "emulator" / "a7m3_inputs" / "av-cam.bin"
OUT = ROOT / "src" / "cinema_hud" / "cinema_ffc_sites.h"
BASE = 0x635C6000
PA_DELTA = 0x60000000
AVCAM_SIZE = 18449784
MEMRSV_LO, MEMRSV_HI = 0x02E68000, 0x048C6000          # av-cam memory reservation (og_avcam_sites.h)
FORBIDDEN = [0x6433CCAC, 0x635D6106, 0x63957D66, 0x63957FE2, 0x63957624, 0x63689922]
STOCK_COL = 0xAAAF
OUTLINE = 0x000F
# (name, table VA, [(stub VA, OSD type), ...])
# (name, table VA, [(stub VA, OSD type, drawer), ...]). The three corner drawers read the colour from run +6 on every
# draw: 0x63cc401c (ldrh r3,[r7,#6] at +0x2c and +0x8c), 0x63cc3f4e (ldrh.w fp,[r6,#6] at +0x28, ldrh.w sl,[r5,#6]
# at +0x7c), 0x63cc3e66 (ldrh r3,[r6,#6] at +0x38, ldrh.w sb,[r5,#6] at +0x94); each then stores it with 0x63cc37dc.
TABLES = [("thick", 0x64743D88, [(0x63765F5C, 0x1E, 0x63CC401C)]),
          ("thin", 0x647439B8, [(0x63765F50, 0x1F, 0x63CC401C), (0x63765F08, 0x24, 0x63CC3F4E),
                                (0x63765EE4, 0x25, 0x63CC3E66)])]
DRAWER_COLOUR_LOADS = {0x63CC401C: [(0x2C, "fb88"), (0x8C, "fb88")],
                       0x63CC3F4E: [(0x28, "b6f806b0"), (0x7C, "b5f806a0")],
                       0x63CC3E66: [(0x38, "f388"), (0x94, "b5f80690")]}
# OSD type -> its draw routine, from the GOT (MapGen's switch at 0x63765c08)
GOT = 0x647538B4
TYPE_GOT_OFF = {0x1E: 0x5E50, 0x1F: 0x2A8C, 0x24: 0x1D8C, 0x25: 0x0914}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avcam", default=str(DEFAULT_AVCAM))
    ap.add_argument("--check", action="store_true", help="fail if the header on disk differs")
    a = ap.parse_args()
    d = pathlib.Path(a.avcam).read_bytes()
    if len(d) != AVCAM_SIZE:
        sys.exit(f"FAIL: av-cam size {len(d)} != {AVCAM_SIZE} (not the 4.04 image)")

    def u16(va): return struct.unpack_from("<H", d, va - BASE)[0]
    def u32(va): return struct.unpack_from("<I", d, va - BASE)[0]

    # each drawer reads the colour from run +6 on every draw
    for dva, loads in DRAWER_COLOUR_LOADS.items():
        for off, hx in loads:
            if d[dva - BASE + off:dva - BASE + off + len(hx) // 2] != bytes.fromhex(hx):
                sys.exit(f"FAIL: drawer {dva:#x} +{off:#x} is not the colour load {hx}")
    tabs, stubs = [], []
    for name, tva, users in TABLES:
        runs, p = [], tva
        while u16(p) != 0xFFFF:
            runs.append(struct.unpack_from("<4H", d, p - BASE))
            p += 8
            if len(runs) > 64:
                sys.exit(f"FAIL: {name} table has no end")
        length = p + 2 - tva
        cols = [i for i, r in enumerate(runs) if r[3] == STOCK_COL]
        others = {r[3] for r in runs} - {STOCK_COL}
        if len(runs) != 46 or len(cols) != 14 or others != {OUTLINE}:
            sys.exit(f"FAIL: {name} table: {len(runs)} runs, {len(cols)} grey runs, other colours {others}")
        pa = tva - PA_DELTA
        if not (MEMRSV_LO <= pa and pa + length <= MEMRSV_HI):
            sys.exit(f"FAIL: {name} table outside the av-cam memrsv")
        if any(tva <= f < tva + length for f in FORBIDDEN):
            sys.exit(f"FAIL: {name} table holds a forbidden address")
        for sva, osd, drawer in users:
            raw = d[sva - BASE:sva - BASE + 12]
            ldr, add = struct.unpack_from("<HH", raw, 0)
            lit = struct.unpack_from("<I", raw, 8)[0]
            if ldr != 0x4A01 or add != 0x447A or ((sva + 2 + 4 + lit) & 0xFFFFFFFF) != tva:
                sys.exit(f"FAIL: stub {sva:#x} does not load the {name} table")
            h1, h2 = struct.unpack_from("<HH", raw, 4)                      # b.w drawer
            s = (h1 >> 10) & 1
            off = (s << 24) | ((1 - (((h2 >> 13) & 1) ^ s)) << 23) | ((1 - (((h2 >> 11) & 1) ^ s)) << 22) \
                | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
            if s:
                off -= 1 << 25
            if (h1 & 0xF800) != 0xF000 or (h2 & 0xD000) != 0x9000 or sva + 4 + 4 + off != drawer:
                sys.exit(f"FAIL: stub {sva:#x} does not branch to the drawer")
            if (u32(GOT + TYPE_GOT_OFF[osd]) & ~1) != sva:
                sys.exit(f"FAIL: OSD type {osd:#x} is not drawn by stub {sva:#x}")
            stubs.append((sva - PA_DELTA, raw, osd, name))
        tabs.append((name, pa, length, d[tva - BASE:tva - BASE + length], [8 * i + 6 for i in cols]))
    pages = {pa & ~0xFFF for _, pa, n, _, _ in tabs} | {(pa + n - 1) & ~0xFFF for _, pa, n, _, _ in tabs}
    spages = {pa & ~0xFFF for pa, _, _, _ in stubs} | {(pa + 11) & ~0xFFF for pa, _, _, _ in stubs}
    if len(pages) != 1 or len(spages) != 1:
        sys.exit(f"FAIL: expected one table page and one code page, got {pages} {spages}")
    page, spage = pages.pop(), spages.pop()

    o = ["/* cinema_ffc_sites.h: GENERATED by tools/cinema/gen_ffc_sites.py from the ILCE-7M3 FW 4.04 av-cam image.",
         " * Do not edit. Cinema HUD \"Focus Frame\": MapGen's idle (grey) AF frame run tables, and the four MapGen stubs",
         " * that point at them (docs/FOCUS_FRAME_COLOR_RESEARCH.md). PA = VA - 0x60000000. */",
         "#define FFC_PAGE      0x%08xu   /* both tables (read/write) */" % page,
         "#define FFC_CODE_PAGE 0x%08xu   /* the four stubs (read only) */" % spage,
         "#define FFC_NT        %du" % len(tabs),
         "#define FFC_NCOL      14u        /* grey runs per table */",
         "#define FFC_NSTUB     %du" % len(stubs),
         "#define FFC_STOCK_COL 0x%04xu    /* Sony's idle grey, RGBA4444 */" % STOCK_COL,
         "#define FFC_TAB_LEN   %du" % tabs[0][2]]
    assert all(t[2] == tabs[0][2] for t in tabs)
    o.append("static const struct ffc_tab {")
    o.append("    uint32_t off;              /* offset in FFC_PAGE */")
    o.append("    uint16_t col[FFC_NCOL];    /* offsets of the grey colour halfwords inside the table */")
    o.append("    uint8_t stock[FFC_TAB_LEN + 2u];")
    o.append("} FFC_TABS[FFC_NT] __attribute__((aligned(4))) = {")
    for name, pa, n, raw, cols in tabs:
        o.append("    { 0x%03xu, /* %s, PA 0x%08x, %d bytes */" % (pa - page, name, pa, n))
        o.append("      { " + ", ".join("%d" % c for c in cols) + " },")
        o.append("      {")
        for i in range(0, n, 16):
            o.append("        " + " ".join("0x%02x," % b for b in raw[i:i + 16]))
        o.append("      } },")
    o.append("};")
    o.append("static const struct ffc_stub { uint32_t off; uint8_t b[12]; } FFC_STUBS[FFC_NSTUB] "
             "__attribute__((aligned(4))) = {")
    for pa, raw, osd, name in stubs:
        o.append("    { 0x%03xu, { %s } },   /* OSD type 0x%02x -> %s table */"
                 % (pa - spage, ", ".join("0x%02x" % b for b in raw), osd, name))
    o.append("};")
    o.append("_Static_assert(FFC_PAGE >= 0x%08xu && FFC_PAGE + 0x1000u <= 0x%08xu, \"inside the av-cam memrsv\");"
             % (MEMRSV_LO, MEMRSV_HI))
    o.append("_Static_assert(FFC_CODE_PAGE >= 0x%08xu && FFC_CODE_PAGE + 0x1000u <= 0x%08xu, \"inside the av-cam memrsv\");"
             % (MEMRSV_LO, MEMRSV_HI))
    text = "\n".join(o) + "\n"
    if a.check:
        if OUT.read_text() != text:
            sys.exit("FAIL: cinema_ffc_sites.h differs from the image")
        print("OK: cinema_ffc_sites.h matches the image")
        return
    OUT.write_text(text)
    print("wrote", OUT.relative_to(ROOT), "page", hex(page), "code page", hex(spage),
          "colour halfwords", sum(len(t[4]) for t in tabs))


if __name__ == "__main__":
    main()
