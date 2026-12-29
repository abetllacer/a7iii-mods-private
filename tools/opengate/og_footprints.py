#!/usr/bin/env python3
"""Open Gate 3:2 (OpenGate7M3.mod) address-overlap report against the other mods of the Cinema Update pack.

Read-only: parses the generated Open Gate tables (src/opengate_7m3/og_avcam_sites.h) and every other mod's own site
table, then reports, per Open Gate mode (R726, R731, R739, A3rL17; 59.94 Hz, RC fit Auto):
  write/write   bytes both mods store                          -> one would overwrite the other
  og_check      bytes another mod stores inside a segment Open Gate checks before writing (its own segments and
                the other modes' segments, "xsegs")           -> Open Gate refuses (not_stock) while that mod is ON
  their_check   bytes Open Gate stores inside another mod's stock-or-target check -> that mod refuses while OG is ON
  same_page     4 KiB pages both touch (informational only: every store is unit-granular)

Footprints of the other mods come from their sources (address tables) or, for Arri Curves (binary only, no A7 III
source in this tree), from tools/opengate/trace_devmem_mod.py run against the 4.04 av-cam.bin.
Mods that never write av-cam memory (Recipe Lab, Full Touch Menu, Mods Tab Look, Remove NTSC/PAL Banner) are listed
with their reason. Cinema HUD writes av-cam only for its Focus Frame option (h13: two MapGen run tables, whole tables
checked, 28 halfwords written). Output: JSON on stdout, or --markdown for the docs table.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
PA_DELTA = 0x60000000
NTSC = 1
RCFIT_BIT = 0x80
MODES = {"R726": 0x8000, "R731": 0x4000, "R739": 0x2000, "A3rL17": 0x0800, "FHD24": 0x0040, "FHD120": 0x0400}   # a14z: + HD 120p
OG_CLS_RCFIT, OG_CLS_RCCODE = 5, 6
FORBIDDEN = [0x6433CCAC, 0x635D6106, 0x63957D66, 0x63957FE2, 0x63957624, 0x63689922]


def og_tables():
    h = (SRC / "opengate_7m3" / "og_avcam_sites.h").read_text()
    units = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), sys=int(s), modes=int(m, 16),
                  cls=int(k), name=n.strip())
             for a, b, c, w, s, m, k, n in re.findall(
                 r"\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (\d), (\d), 0x([0-9a-f]+), (\d)\}, /\* ([^*]*)\*/",
                 h)]
    segs = [dict(pa=int(a, 16), fnv=int(f, 16), len=int(n), sys=int(s), modes=int(m, 16), u_first=int(uf),
                 u_count=int(uc))
            for a, f, n, s, m, uf, uc in re.findall(
                r"\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (\d+)u, (\d), 0x([0-9a-f]+), (\d+)u, (\d+)u\}", h)]
    n_units = int(re.search(r"#define OG_AV_N_UNITS (\d+)u", h).group(1))
    n_segs = int(re.search(r"#define OG_AV_N_SEGS (\d+)u", h).group(1))
    assert len(units) == n_units and len(segs) == n_segs, (len(units), len(segs))
    return units, segs


def unit_on(u, bit, sys):
    """Same rule as opengate_7m3.c unit_on(): mode bit, TV system, RC-fit classes only with RC fit Auto."""
    if not (u["modes"] & (bit & 0xFF7F)):
        return False
    if u["sys"] not in (0, sys):
        return False
    if u["cls"] in (OG_CLS_RCFIT, OG_CLS_RCCODE) and not (bit & RCFIT_BIT):
        return False
    return True


def seg_on(s, bit, sys):
    return bool(s["modes"] & (bit & 0xFF7F)) and s["sys"] in (0, sys)


def og_footprint(mode):
    units, segs = og_tables()
    bit = MODES[mode] | RCFIT_BIT
    writes = set()
    for u in units:
        if unit_on(u, bit, NTSC):
            writes.update(range(u["pa"], u["pa"] + u["width"]))
    own, other = set(), set()
    for s in segs:
        rng = range(s["pa"], s["pa"] + s["len"])
        if seg_on(s, bit, NTSC):
            own.update(rng)
        elif s["sys"] in (0, NTSC):
            other.update(rng)
    return writes, own | other, own, other


def blocks_from_table(path, array):
    text = path.read_text()
    body = text[text.index(array):]
    body = body[:body.index("};")]
    return [(int(va, 16) - PA_DELTA, int(ln)) for va, _off, ln in
            re.findall(r"\{\s*0x([0-9a-f]+)u,\s*(\d+)u,\s*(\d+)u", body)]


def other_mods():
    """Byte footprints (PA) of the mods that write av-cam memory, with where each footprint comes from."""
    out = {}
    p4a = blocks_from_table(SRC / "pro_422_advanced" / "p422a_table.h", "P4A_BLK[")
    out["Pro 422 Advanced"] = (p4a, "src/pro_422_advanced/p422a_table.h P4A_BLK (all 198 blocks, every variant)")
    sixk = blocks_from_table(SRC / "sixk_2430" / "sixk_blocks.h", "BLK[")
    out["6K 24p/30p"] = (sixk, "src/sixk_2430/sixk_blocks.h BLK (41 blocks)")
    f120 = [(int(pa, 16), int(ln)) for pa, ln in
            re.findall(r"\{ 0x([0-9a-f]+)u, (\d), \{", (SRC / "face_120p" / "face_120p.c").read_text())]
    out["Face Track 120p"] = (f120, "src/face_120p/face_120p.c RTOS_P (5 av-cam code patches; libObj/libSysDef "
                                    "patches are im.elf memory)")
    shm = (SRC / "film_sims_3d" / "zvp_color_shm.h").read_text()
    g = lambda n: int(re.search(rf"#define {n}\s+0x([0-9A-Fa-f]+)U", shm).group(1), 16)
    kit_lo = g("ZVP_COLOR_SHM_VMA") - PA_DELTA
    kit_hi = g("ZVP_COLOR_CODE_VMA") - PA_DELTA + g("ZVP_COLOR_CODE_SIZE")
    fs3d = [(kit_lo, kit_hi - kit_lo), (g("ZVP_COLOR_CC_VTABLE_A_VA") - PA_DELTA, 8 * 4),
            (g("ZVP_COLOR_CC_VTABLE_B_VA") - PA_DELTA, 24 * 4), (g("ZVP_COLOR_EC_DIR_VA") - PA_DELTA, 72 * 4)]
    out["Film Sims 3D"] = (fs3d, "src/film_sims_3d/zvp_color_shm.h: kit SHM+code window, CC vtables A (8 words) / "
                                 "B (24 words), EC_DIR (72 words)")
    fs3d_guard = [(kit_lo - 0x10000, kit_hi - kit_lo + 0x20000)]
    out["Film Sims 3D (guard check)"] = (fs3d_guard, "film_sims_3d.c KIT_LO..KIT_HI (64 KiB read-only guard each "
                                                     "side, checked before install)")
    ffc = (SRC / "cinema_hud" / "cinema_ffc_sites.h").read_text()
    page = int(re.search(r"#define FFC_PAGE\s+0x([0-9a-f]+)u", ffc).group(1), 16)
    tlen = int(re.search(r"#define FFC_TAB_LEN\s+(\d+)u", ffc).group(1))
    out["Cinema HUD Focus Frame"] = ([(page + int(o, 16), tlen) for o in re.findall(r"\{ 0x([0-9a-f]+)u, /\*", ffc)],
                                     "src/cinema_hud/cinema_ffc_sites.h FFC_TABS (two whole run tables: checked; "
                                     "28 colour halfwords written)")
    out["Arri Curves"] = ([(0x03E7D90D, 0x03E7D9CB - 0x03E7D90D + 1)],
                          "measured: tools/opengate/trace_devmem_mod.py components/ArriCurves.mod (165 bytes changed "
                          "in page 0x03E7D000; binary only, no A7 III source here)")
    return out


NO_AVCAM = {
    "Recipe Lab": "Sony camera-setting calls + PRH1 banner; libObj hook 0x06b23f88; display-plane maps only",
    "Full Touch Menu": "libObj hooks 0x068a6dd8 / 0x068a6ee4 (im.elf code)",
    "Mods Tab Look": "libObj hook 0x06ad59fe (im.elf code)",
    "Remove NTSC/PAL Banner": "im.elf memory only, no /dev/mem",
}


def bytes_of(blocks):
    s = set()
    for pa, ln in blocks:
        s.update(range(pa, pa + ln))
    return s


def ranges(byteset):
    out, run = [], None
    for b in sorted(byteset):
        if run and b == run[1] + 1:
            run[1] = b
        else:
            if run:
                out.append(run)
            run = [b, b]
    if run:
        out.append(run)
    return [f"0x{a:08x}-0x{b:08x}" if a != b else f"0x{a:08x}" for a, b in out]


def report():
    res = {"modes": {}, "forbidden": {}, "no_avcam": NO_AVCAM}
    mods = other_mods()
    units, _ = og_tables()
    all_og = set()
    for u in units:
        all_og.update(range(u["pa"], u["pa"] + u["width"]))
    res["forbidden"] = {f"0x{f:08x}": bool(set(range(f - PA_DELTA, f - PA_DELTA + 4)) & all_og) for f in FORBIDDEN}
    for mode in MODES:
        w, chk, own, other = og_footprint(mode)
        pages = {b >> 12 for b in w | chk}
        row = {"og_write_bytes": len(w), "og_check_bytes": len(chk), "og_own_seg_bytes": len(own),
               "og_xseg_bytes": len(other), "per_mod": {}}
        for name, (blocks, src) in mods.items():
            mb = bytes_of(blocks)
            guard_only = "guard check" in name
            row["per_mod"][name] = {
                "source": src,
                "bytes": len(mb),
                "write_write": [] if guard_only else ranges(mb & w),
                "og_check": [] if guard_only else ranges(mb & chk),
                "their_check": ranges(w & mb),
                "same_page": sorted(f"0x{p << 12:08x}" for p in pages & {b >> 12 for b in mb}),
            }
        res["modes"][mode] = row
    return res


def markdown(res):
    lines = ["| Open Gate mode | Other mod | Write/write | Inside OG checks | OG inside their check | Shared pages |",
             "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for mode, row in res["modes"].items():
        for name, r in row["per_mod"].items():
            f = lambda k: ", ".join(r[k]) if r[k] else "none"
            lines.append(f"| {mode} | {name} | {f('write_write')} | {f('og_check')} | {f('their_check')} | "
                         f"{', '.join(r['same_page']) or 'none'} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    res = report()
    print(markdown(res) if a.markdown else json.dumps(res, indent=1))
    return 2 if any(res["forbidden"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
