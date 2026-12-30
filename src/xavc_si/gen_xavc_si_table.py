#!/usr/bin/env python3
"""Generate xavc_si_table.h and xavc_si_submenu.json for XavcSI.mod (Sony A7 III FW 4.04).

All-in-one XAVC S-I preset across the 6 NTSC XAVC S rows:
  1. Mode (+0x1c M [u8], +0x1e N [u16], +0x20 IDR [u16]):
       0 = Stock GOP (internal OFF variant)
       1 = All-I (N=1)     : M=1, N=1, IDR=1  (default; every frame standalone IDR)
       2 = Short GOP (N=4) : M=1, N=4, IDR=4  (IPPP no B-frames, lighter fallback)
  2. Automatic High 4:2:2 10-bit coding (+0x25 avc, ch descriptor):
       Identical verified bytes to Pro422Advanced on all 6 modes (4k30, 4k24, hd120, hd60, hd30, hd24).
  3. Bitrate (+0x38 br, +0x3c c1, +0x44 c2) — 200-300 Mbps options only:
       0 = 4K300M / HD200M (default: 4K 300M @ 400M NAL, HD 24/30/60/120p 200M @ 200M NAL)
       1 = 200M (Safe)     (all 6 modes 200M @ 200M NAL — safe fallback / V30-friendly)
       2 = 300M (All V90)  (all 6 modes 300M @ 400M NAL — requires fast UHS-II V90 Slot 1)

Role groups (xsi_blk_t.role):
  0 = GOP (6 blocks: 4k30, 4k24, hd120, hd60, hd30, hd24)
  1 = 4:2:2 + rate for non-6K modes (4k30, 4k24, hd120 — 15 blocks)
  2 = 4:2:2 + rate for 6K-shared HD modes (hd60, hd30, hd24 — 15 blocks; keeps 6K's 194M var=3 when 6K active)
"""
import os
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
AVCAM = Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
AVCAM_BASE = 0x635C6000
FORBIDDEN = {0x6433ccac, 0x635d6106, 0x63957d66, 0x63957fe2, 0x63957624, 0x63689922}

# (key, row_base_va, stock_gop, avc_stock, avc_422, ch_va, ch_stock, ch_422, br_stock, c1_stock, c2_stock, role_422)
ROWS = [
    ("4k30",  0x63e34054, "03000f001e00", "643301000507", "7a3302010406", 0x63e389f4, "000101030507", "010201030406", "68201700", "07", "05", 1),
    ("4k24",  0x63e341e4, "03000c001800", "643301000507", "7a3302010406", 0x63e38a94, "000101030507", "010201030406", "68201700", "07", "05", 1),
    ("hd120", 0x63e342ac, "02003c007800", "643301000107", "7a3302010006", 0x63e38ae4, "000101020107", "010201020006", "68201700", "07", "05", 1),
    ("hd60",  0x63e3443c, "03001e003c00", "642a01000507", "7a2a02010406", 0x63e38b84, "000101030507", "010201030406", "c1eb0b00", "06", "04", 2),
    ("hd30",  0x63e34504, "03000f001e00", "642901000507", "7a2902010406", 0x63e38bd4, "000101030507", "010201030406", "c1eb0b00", "06", "04", 2),
    ("hd24",  0x63e345cc, "03000c001800", "642901000507", "7a2902010406", 0x63e38c24, "000101030507", "010201030406", "c1eb0b00", "06", "04", 2),
]

GOP_VARIANTS = [
    ("Stock GOP", None),
    ("All-I",     "010001000100"),
    ("Short GOP", "010004000400"),
]

# Menu Bitrate options: (label, is_4k_300, is_hd_300)
RATE_MENU = [
    ("200M/194M (Safe)", False, False),  # default 0: 4K/HD120=200M, HD24/30/60=194M
    ("4K300M / HD200M",  True,  False),  # 1
    ("300M (All V90)",   True,  True),   # 2
]

R194 = ("d1402e00", "08", "06")
R200 = ("08af2f00", "08", "06")
R300 = ("8b864700", "09", "07")

# Verify stock bytes against av-cam.bin 4.04
if AVCAM.is_file():
    av = AVCAM.read_bytes()
    for key, row_va, sgop, savc, _a4, ch_va, sch, _c4, sbr, sc1, sc2, _role in ROWS:
        def ck(va, hx):
            o = va - AVCAM_BASE
            n = len(hx) // 2
            assert av[o : o + n].hex() == hx, f"av-cam mismatch {key} @ {va:#x}"
        ck(row_va + 0x1c, sgop)
        ck(row_va + 0x25, savc)
        ck(ch_va, sch)
        ck(row_va + 0x38, sbr)
        ck(row_va + 0x3c, sc1)
        ck(row_va + 0x44, sc2)

blocks = []  # (name, va, role, [variant hex...])

# First 6: GOP blocks (role=0)
# Hardware encoder limit on A7 III FW 4.04: N=1 aborts on 50/60p (max I every 2) and 100/120p (max I every 4).
for key, row_va, sgop, *_ in ROWS:
    all_i = "010002000200" if key == "hd60" else ("010004000400" if key == "hd120" else "010001000100")
    vs = [sgop, all_i, "010004000400"]
    blocks.append((f"{key}_gop", row_va + 0x1c, 0, vs))

# Next 15: non-6K (role=1), then 15: 6K-shared HD (role=2)
for target_role in (1, 2):
    for key, row_va, _sgop, savc, a422, ch_va, sch, c422, sbr, sc1, sc2, role in ROWS:
        if role != target_role:
            continue
        blocks.append((f"{key}_avc", row_va + 0x25, role, [savc, a422]))
        if role == 1:
            blocks.append((f"{key}_br", row_va + 0x38, role, [sbr, R200[0], R300[0]]))
            blocks.append((f"{key}_c1", row_va + 0x3c, role, [sc1, R200[1], R300[1]]))
            blocks.append((f"{key}_c2", row_va + 0x44, role, [sc2, R200[2], R300[2]]))
        else:
            # var 3 = 194M (Sixk2430 TARGET)
            blocks.append((f"{key}_br", row_va + 0x38, role, [sbr, R200[0], R300[0], R194[0]]))
            blocks.append((f"{key}_c1", row_va + 0x3c, role, [sc1, R200[1], R300[1], R194[1]]))
            blocks.append((f"{key}_c2", row_va + 0x44, role, [sc2, R200[2], R300[2], R194[2]]))
        blocks.append((f"{key}_ch", ch_va, role, [sch, c422]))

assert len(blocks) == 36, len(blocks)

spans = []
for name, va, _role, vs in blocks:
    n = len(vs[0]) // 2
    assert all(len(v) // 2 == n for v in vs), name
    for f in FORBIDDEN:
        assert not (va <= f < va + n), f"forbidden {name}"
    spans.append((va, va + n, name))
spans.sort()
for (a0, a1, n0), (b0, b1, n1) in zip(spans, spans[1:]):
    assert a1 <= b0, f"overlap {n0} {n1}"

pool = bytearray()
blk_rows = []
for name, va, role, vs in blocks:
    off = len(pool)
    for v in vs:
        pool += bytes.fromhex(v)
    blk_rows.append(f"    {{ 0x{va:08x}u, {off:3d}u, {len(vs[0]) // 2}u, {len(vs)}u, {role}u }}, /* {name} */")

MAX_LEN = max(len(vs[0]) // 2 for _, _, _, vs in blocks)


def carr(b):
    return "\n".join("    " + ", ".join(f"0x{x:02x}" for x in b[i:i + 16]) + "," for i in range(0, len(b), 16))


out_h = HERE / "xavc_si_table.h"
out_h.write_text(f"""/* AUTO-GENERATED by gen_xavc_si_table.py — do not edit by hand. */
#pragma once
#include <stdint.h>

#define XSI_N_BLOCKS    {len(blocks)}
#define XSI_GOP_COUNT   6
#define XSI_ROLE1_FIRST 6
#define XSI_ROLE2_FIRST 21
#define XSI_MAX_LEN     {MAX_LEN}
#define XSI_POOL        {len(pool)}
#define XSI_N_GOP_OPTS  {len(GOP_VARIANTS)}
#define XSI_N_GOP_MENU  {len(GOP_VARIANTS) - 1}
#define XSI_N_RATE_OPTS {len(RATE_MENU)}
#define XSI_DFLT_GOP    0u
#define XSI_DFLT_RATE   0u

typedef struct {{ uint32_t va; uint16_t off; uint8_t len; uint8_t nvar; uint8_t role; }} xsi_blk_t;

static const xsi_blk_t XSI_BLK[XSI_N_BLOCKS] = {{
{chr(10).join(blk_rows)}
}};

static const uint8_t XSI_POOLB[XSI_POOL] = {{
{carr(pool)}
}};
""")

submenu = [
    "Mode:0:" + "|".join(g[0] for g in GOP_VARIANTS[1:]),
    "Bitrate:0:" + "|".join(r[0] for r in RATE_MENU),
]
assert all(len(opt) <= 17 for it in submenu for opt in it.split(":", 2)[2].split("|")), submenu
(HERE / "xavc_si_submenu.json").write_text(json.dumps(submenu, indent=1) + "\n")
print(f"wrote {out_h.name}: {len(blocks)} blocks, pool {len(pool)} B")
