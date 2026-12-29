#!/usr/bin/env python3
"""Generate src/opengate_7m3/og_avcam_sites.h = upstream tables (og_avcam_sites_up.h, unchanged) + mode FHD24.

FHD24 (mode bit 0x40, free since upstream v27): Open Gate for XAVC S HD 24p, 59.94 Hz only. Experimental, offline
derived, NOT camera-tested. Sony drive 0x07 (HD 24p, 47.952 fps readout, timing row 19 {455, 3300, 0, 910, 1154})
reads sensor column 17 of the register list with a 1/3 line skip. FHD24 is the R726 recipe moved to that path:

  - every unit is derived from an R726 unit of the same family (R726 = upstream camera-tested 4K 3:2, +624 rows):
    the same register / record field in the HD block, +X output lines instead of +624 (X = 208 by default);
  - sensor window (reglist column 17): start A 371 -> 59, count B 569 -> 673 (A + 3B = 2078 kept, as A + B for
    4K); block triple at the new start (c = 2*floor(A/164) = 0): 0x002C 4 -> 0, 0x002E 17 -> 21, 0x0012 22 -> 26;
  - DFE descriptor #14 lists (receiver, link, image, offset, mux, transfer, link-wait), the two frame-memory ports
    and the HD driver record 0x63E1579C: every line-count half +X; offset total 65*(1149+X)-1, mux total
    520*(1146+X); transfer period kept at 910 (the HD frame budget allows 82.5 %: no new line period);
  - front-end record 12 (the only record of drives 0x05 / 0x07): input heights +X, quarter fields +X/4, vertical
    step 4096 -> round(4096*(1136+X)/1136); the output height (+0x20A, 1136) is NOT changed, exactly as R726 keeps
    the 4K output (2388): the extra rows are squeezed, everything after the front end keeps stock sizes;
  - timing row 19 V2 1154 -> 1154+X in the ROM table and in its boot-built copy (T14 slot 19, +0x64), H2 kept;
  - D14 defect-mask origin 106 -> OG_FHD_D14 (guess, cosmetic only: see the README);
  - the CalcRC 3:2 byte (tbb[0] 0x0E, class 5) is shared with R726: FHD24 adds its bit to that unit.

Sharing (why FHD24 is refused unless the Record Setting is HD 24p, and the user must stay in HD 24p while ON):
drive 0x05 (HD 30p / 60p, 59.94 fps readout) uses the same descriptor, front-end record, driver record and
column 17; HD 120p (drive 0x46) uses column 17 too. Those modes would exceed their readout time with FHD24 held.

Checks (the script refuses to write on any failure): av-cam.bin sha256 prefix; every stock value read from the file
(the boot-built T14 copy is assumed equal to ROM row 19 and is verified on the camera before any store, as R726
does for slot 28); every R726 delta of a family is one of the known classes; no FHD24 byte lies under a unit of
another mode except the shared CalcRC byte; segments never cross a 4 KiB page.
Usage: gen_og_fhd.py [--avcam PATH] [--rows X] [--check]
"""
import argparse
import hashlib
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "opengate_7m3"
BASE = SRC / "og_avcam_sites_up.h"
OUT = SRC / "og_avcam_sites.h"
AVCAM_DEFAULT = ROOT.parent / "emulator" / "a7m3_inputs" / "av-cam.bin"
AVCAM_SHA = "e1b0f84e8323005a"
VA0 = 0x635C6000
PA_DELTA = 0x60000000
BIT = 0x40
R726 = 0x8000
NTSC = 1
D14_ORIGIN = 0           # guess: stock 106; 106 - 312/3 = 2, minus the 4K block-change term scaled by k = 3

# 4K (R726) block -> HD block (descriptor 0x646EEED4 -> 0x646EF960). None = second channel, no HD counterpart.
LISTS = {
    0x63E1B2CC: (0x63E1E87C, "rcv0"), 0x63E1C500: (None, "rcv1"),
    0x63E1AB1C: (0x63E1DE60, "lnk0"), 0x63E1BA4C: (None, "lnk1"),
    0x63E16A38: (0x63E1A2E8, "img0"), 0x63E17AB4: (None, "img1"),
    0x63E17570: (0x63E1DD20, "of0"), 0x63E1BF00: (0x63E1D688, "mux0"),
    0x63E19CC8: (0x63E1C230, "trs"),
    0x63E1CA38: (0x63E1D9B0, "lnkw_s1"), 0x63E18C54: (None, "lnkw11"),
    0x63E18FFC: (0x63E1B114, "lnkw_s3"), 0x63E1C208: (None, "lnkw31"),
}
PORTS = {0x63E1ADF4: (0x63E1D188, "port5"), 0x63E1BD0C: (None, "port6"), 0x63E17974: (0x63E1E7FC, "port9")}
FE_4K, FE_HD = 0x63E0D798, 0x63E0E218          # FE record 10 (drive 0x1f sub 0x0a) / record 12 (drives 5, 7)
FE_R28 = 0x63E13618                             # FE record 28: record 12's class with vertical scaling (fe_class)
DRV_4K, DRV_HD, DRV_LEN = 0x63E15610, 0x63E1579C, 0xC0
ROM19 = 0x63E20F58 + 0x18 * 19                  # {455, 3300, 0, 910, 1154, 0}
T14_19 = 0x64200008 + 0x78 * 19 + 0x60          # boot-built copy: H2 at +0x60, V2 at +0x64 (slot 28: 0x64200D88)
# HD 60p test (drive 0x05): timing row 18 {455, 2640, 0, 910, 1154, 0} shares the transfer list with row 19, so a
# 60p variant moves both rows. Boot-built twins at the same stride as row 19 (camera-proven); derived bytes
# round(24 * H2 / 455) at 0x64201B6C - (28 - row) * 0x30 (upstream QEMU: rows 24, 25, 26, 28). Stock re-checked
# on the camera before any store (segments below), like row 19.
ROM18 = 0x63E20F58 + 0x18 * 18
T14_18 = 0x64200008 + 0x78 * 18 + 0x60
DERIVED = {18: 0x64201B6C - 10 * 0x30, 19: 0x64201B6C - 9 * 0x30}
HMAX_HD, VMAX_60, P_HD = 455, 2640, 910
# HD 120p test (a14t, drive 0x46): timing row 20 {455, 1320, 0, 455, 1320, 0} (row -> drive table 0x63E20978:
# row 20 = 0x46, 18 = 0x05, 19 = 0x07). DFE descriptor 0x646EFDD4 = the 60p one (0x646EF960) without the transfer
# list (+0x48) and ports 5 / 9 (+0x5C / +0x6C); the link-wait lists come through the same sync sub-objects
# (+0xBC / +0xC4). Front end: records 6 (sub 10) and 1 (sub 25), two 1248-wide stripes like R726's 4K pair 10 / 26;
# they equal record 12 at all 65 R726 offsets except +0x1E4 / +0x1EC (half height, R726 delta 312 = 624 / 2).
# SGC0 (sensor H/V) is programmed from the capture block 0x64326DC4 +0x38 / +0x3C, which 0x63ced432 copies from the
# boot-built T14 row (+0x30 = T14 +0x00: drive, +0x38 / +0x3C = T14 +0x08 / +0x0C; pair 2 +0x68 / +0x6C reaches
# +0x98 / +0x9C), so a timing variant writes T14 row 20 pair 1 and pair 2 and, for any rebuild, ROM row 20.
DESC_60, DESC_120 = 0x646EF960, 0x646EFDD4
FE_120 = ((0x63E0C298, "rec6"), (0x63E0A858, "rec1"))
ROWDRV = 0x63E20978
ROM20 = 0x63E20F58 + 0x18 * 20
T14_20 = 0x64200000 + 0x78 * 20                 # 0x64200960: +0x00 drive 0x46, +0x08 H, +0x0C V, +0x68 H2, +0x6C V2
RT10_20 = 0x64201B6C - 0x24 - 8 * 0x30           # 0x642019C8: +0x12 round(H / 72 * f), +0x18 V multiplier, +0x24 derived
RT18_20, RT40_20 = 0x641FECE8 + 20 * 0x34, 0x641FF674 + 20 * 0x34   # +0x04 round(H*64/9), +0x10 V/2-1, +0x18 V/2 pair
RCV_HD, BLANK_MIN = 1229, 16                     # stock receiver lines (0xFC0A1224); Sony's smallest V - rcv (LV 252 fps)
# a14t camera result: at 120p the engine needs Sony's time after the last received line (1320 - 1229 lines of 455 clocks
# = 41,405 clocks); +64 rows at 455 (12,285 left) looped S-Ele Refresh / AIF busy / ParamSetError 0x2206. a14u rule:
# (1229 + rows) x H <= 1229 x 455, so the readout ends no later than Sony's.
READOUT_END = RCV_HD * 455
# boot-built side tables of timing row 20 as read on the camera (a14t ON log 2026-12-23: rt10=923,1,24
# rt18/rt40=3236,0x293,0x02940294,2135467). v7h (Pro 422 Advanced 194M+v7h, camera-proven) rewrites the same rt_t18 /
# rt_t40 fields (+0x10, +0x18, +0x24) for its row-24 change; +0x24 (frame clocks x 32/9) and rt_t10 +0x24
# (round(24 x H2 / H)) stay here: the frame period and H2 / H do not change.
RT10_F20 = 146.0                                 # ROM 0x63E20398 + 0x20 * 20 + 0x18 (float): rt_t10 +0x12 = round(H*f/72)
REGLIST ={0x0012: 0x646F04D0, 0x002C: 0x646F0650, 0x002E: 0x646F0668,
           0x0728: 0x646F13B8, 0x0729: 0x646F13D0, 0x072A: 0x646F13E8, 0x072B: 0x646F1400, 0x0717: None}
COL = 17
# a14y live-view readout (plan doc 3i): register list rows (pointer + 20 column bytes) from 0x646F0320 to the zero
# pointer; driver mode n reads column u32 [COLTAB + 8n] (0x637B280C copies that column into the sensor shadow). Mode 16
# (drive 0x44, 3:2 full-height live view) = column 5, mode 7 (live view 420 x 1430) = column 7, mode 20 (HD 120p) =
# column 17; column 19 is used by no mode and is all zero. Column 5 receiver lines = 2 x count(0x0024/25) + 94.
REGLIST_BASE, REGLIST_ROW, COLTAB, LV_COL, FREE_COL = 0x646F0320, 24, 0x63E20220, 5, 19
LV_OVERHEAD = 94
REG_SPECIAL = {0xFC0AD314, 0xFC0A7018, 0xFC0A1D14, 0xFC0A1520}


def fnv(data):
    h = 0x811C9DC5
    for b in data:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


class Fw:
    def __init__(self, path):
        self.d = Path(path).read_bytes()
        sha = hashlib.sha256(self.d).hexdigest()
        if not sha.startswith(AVCAM_SHA):
            raise SystemExit(f"FAIL: av-cam.bin sha256 {sha[:16]} is not the 4.04 file ({AVCAM_SHA})")

    def u8(self, va): return self.d[va - VA0]
    def u16(self, va): return struct.unpack_from("<H", self.d, va - VA0)[0]
    def u32(self, va): return struct.unpack_from("<I", self.d, va - VA0)[0]
    def raw(self, va, n): return self.d[va - VA0:va - VA0 + n]

    def entries(self, base):
        out, i = [], 0
        while True:
            r = self.u32(base + 8 * i)
            if r == 0:
                return out
            out.append((r, base + 8 * i + 4))
            i += 1


UNIT_RE = re.compile(r"\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (\d), (\d), 0x([0-9a-f]+), (\d)\}, /\* ([^*]*)\*/")
SEG_RE = re.compile(r"\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (\d+)u, (\d), 0x([0-9a-f]+), (\d+)u, (\d+)u\}, /\* ([^*]*)\*/")


def parse_base(text):
    units = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), sys=int(s), modes=int(m, 16),
                  cls=int(k), name=n.strip()) for a, b, c, w, s, m, k, n in UNIT_RE.findall(text)]
    segs = [dict(pa=int(a, 16), fnv=int(f, 16), len=int(n), sys=int(s), modes=int(m, 16), name=nm.strip())
            for a, f, n, s, m, _uf, _uc, nm in SEG_RE.findall(text)]
    assert len(units) == int(re.search(r"#define OG_AV_N_UNITS (\d+)u", text).group(1))
    assert len(segs) == int(re.search(r"#define OG_AV_N_SEGS (\d+)u", text).group(1))
    return units, segs


def r726_words(units, lo, hi):
    """R726 units inside [lo, hi) (PA space): {va: (stock, target, width)}."""
    out = {}
    for u in units:
        if u["modes"] & R726 and u["sys"] in (0, NTSC) and lo <= u["pa"] < hi:
            out[u["pa"] + PA_DELTA] = (u["stock"], u["target"], u["width"])
    return out


def halves(stock, target):
    return [(0, stock & 0xFFFF, target & 0xFFFF), (16, stock >> 16, target >> 16)]


class Plan:
    def __init__(self, fw, rows):
        self.fw, self.x = fw, rows
        self.words = {}       # va -> [stock, target, width, cls, sys, name]
        self.notes = []

    def set_half(self, va, sh, new, name, cls=0, sys=0):
        w = self.words.setdefault(va, [self.fw.u32(va), self.fw.u32(va), 4, cls, sys, name])
        assert (w[3], w[4]) == (cls, sys), (hex(va), w, cls, sys)
        w[1] = (w[1] & ~(0xFFFF << sh)) | ((new & 0xFFFF) << sh)

    def set_byte(self, va, new, name, cls):
        word = va & ~3
        sh = 8 * (va & 3)
        w = self.words.setdefault(word, [self.fw.u32(word), self.fw.u32(word), 4, cls, 0, name])
        w[1] = (w[1] & ~(0xFF << sh)) | ((new & 0xFF) << sh)

    def line(self, v, what):
        if not 1000 <= v <= 1300:
            raise SystemExit(f"FAIL: {what}: HD value {v} is not an HD line count")
        return v + self.x


def fe_class(fw, o, quarter):
    """Before or after the vertical scaler, for HD FE record 12 field o (u16 offset).

    Record 28 (0x63E13618) is the same record class as record 12 (HD) with vertical scaling on: input 2016 x 1340,
    output 1016 x 1196, V step 4589. A field before the scaler sits 204 rows (51 for quarter fields) above record
    12's value there, a field after it 60 (15). The 4K record 10 used by R726 places its scaler elsewhere, so R726's
    positions alone are not enough on HD: a12r-a12t raised 31 after-scaler fields and every frame came up short."""
    d = fw.u16(FE_R28 + o) - fw.u16(FE_HD + o)
    full, part = (51, 15) if quarter else (204, 60)
    if abs(d - full) <= 4:
        return "in"
    if abs(d - part) <= 4:
        return "out"
    raise SystemExit(f"FAIL: fe+{o:#x}: record 28 differs by {d}, neither before nor after the scaler")


def plan_fhd(fw, units, x, keep_d14=False, test=False, vpad=0, fe_mode="r726", period=None):
    """keep_d14: leave the defect-mask origin at stock (HD bisect test). test: allow x = 0 (HD bisect test only).
    vpad: extra core lines beyond the picture (timing row 19 V2 and the DFE transfer lines), HD margin test only.
    fe: "r726" = every FE field R726 changes (a11-a12t), "fix" = only the fields before the vertical scaler (a12u),
    "stock" = FE record 12 untouched (a12u control).
    period: HD 60p test (drive 0x05, a13t): None = HD 24p only (row 19); else timing rows 18 and 19 both get +x lines
    and transfer pace / H2 = period (910 = stock pace), with the derived bytes; busy <= 98 % of the 60p frame."""
    assert vpad == 0 or test
    assert period is None or 700 <= period <= P_HD
    per = P_HD if period is None else period
    busy = None
    assert fe_mode in ("r726", "fix") or (fe_mode == "stock" and test)
    p = Plan(fw, x)
    if x % 4 or not (0 <= x if test else 0 < x) <= 208:
        raise SystemExit("FAIL: --rows must be a multiple of 4 in 4..208 (quarter fields, sensor start >= 59)")

    # --- front-end record 12 (R726 family fe_rec_0a)
    fe = r726_words(units, FE_4K - PA_DELTA, FE_4K - PA_DELTA + 0x540)
    step_new = round(4096 * (1136 + x) / 1136)
    for va, (st, tg, wd) in sorted(fe.items()):
        assert wd == 4
        if fe_mode == "stock":
            break
        off = va - FE_4K
        for sh, s, t in halves(st, tg):
            if s == t:
                continue
            o = off + sh // 8
            v = fw.u16(FE_HD + o)
            d = t - s
            if o == 0x20E:
                assert (s, t, v) == (5818, 6888, 4096), (s, t, v)
                new = step_new
            elif d == 624:
                new = p.line(v, f"fe+{o:#x}")
            elif d == 312:          # half-height in the 4K two-stripe record; record 12 holds the full height here
                new = p.line(v, f"fe+{o:#x} (4K half)")
            elif d == 156:
                if not 250 <= v <= 320:
                    raise SystemExit(f"FAIL: fe+{o:#x}: quarter field {v}")
                new = v + x // 4
            else:
                raise SystemExit(f"FAIL: fe+{o:#x}: unknown R726 delta {d}")
            if fe_mode == "fix" and o != 0x20E and fe_class(fw, o, d == 156) == "out":
                continue                           # after the scaler: the output keeps 1136 rows
            p.set_half(FE_HD + (o & ~3), 8 * (o & 3), new, "fhd_fe_rec12")
    assert fw.u16(FE_HD + 0x20A) == 1136 and fw.u16(FE_HD + 0x20C) == 4096   # output height / H step: kept

    # --- HD driver record (R726 family dfe_drv), single channel: zero words are the 4K second channel
    drv = r726_words(units, DRV_4K - PA_DELTA, DRV_4K - PA_DELTA + DRV_LEN)
    for va, (st, tg, _w) in sorted(drv.items()):
        off = va - DRV_4K
        hv = fw.u32(DRV_HD + off)
        if hv == 0:
            continue
        for sh, s, t in halves(st, tg):
            if s != t:
                assert t - s == 624, (hex(off), s, t)
                p.set_half(DRV_HD + off, sh, p.line((hv >> sh) & 0xFFFF, f"drv+{off:#x}"), "fhd_dfe_drv")

    # --- DFE lists: same register in the HD list
    lines_hd = {}
    for k4, (khd, name) in LISTS.items():
        lw = r726_words(units, k4 - PA_DELTA, k4 - PA_DELTA + 0x400)
        e4 = {va: r for r, va in fw.entries(k4)}
        for va, (st, tg, wd) in sorted(lw.items()):
            if va not in e4:
                continue                           # unit belongs to a later block that starts inside the window
            reg = e4[va]
            if khd is None:
                assert reg & 0xF000 == 0x2000 or name.startswith(("lnkw11", "lnkw31")), (name, hex(reg))
                continue
            hits = [hva for r, hva in fw.entries(khd) if r == reg]
            if len(hits) != 1:
                raise SystemExit(f"FAIL: {name}: register {reg:#x} found {len(hits)} times in the HD list")
            hva = hits[0]
            hv = fw.u32(hva)
            nm = f"fhd_dfe_{name}"
            if reg == 0xFC0AD314:                  # offset total = (W/8) * (port lines) - 1
                assert hv == 65 * 1149 - 1, hv
                p.words[hva] = [hv, 65 * (1149 + x) - 1, 4, 0, 0, nm]
            elif reg == 0xFC0A7018:                # mux total = 520 * FE input height
                assert hv == 520 * 1146, hv
                p.words[hva] = [hv, 520 * (1146 + x), 4, 0, 0, nm]
            elif reg == 0xFC0A1D14:                # defect-mask origin (guess)
                assert hv == 0x006A0101, hex(hv)
                if not keep_d14:
                    p.words[hva] = [hv, (D14_ORIGIN << 16) | 0x0101, 4, 0, 0, nm]
            elif reg == 0xFC0A1520:                # transfer: hi period-1 (kept 909), lo lines
                assert hv == ((P_HD - 1) << 16 | 1153), hex(hv)
                p.words[hva] = [hv, ((per - 1) << 16) | (1153 + x + vpad), 4, 0, NTSC, nm]
            else:
                for sh, s, t in halves(st, tg):
                    if s == t:
                        continue
                    if t - s not in (624, 312):
                        raise SystemExit(f"FAIL: {name} {reg:#x}: R726 delta {t - s}")
                    w = p.words.get(hva)
                    cur = (w[1] if w else hv) >> sh & 0xFFFF
                    # 0xFC0A1564 hi = the transfer line count of 0xFC0A1520 lo (R726 moves both alike): spare too
                    pad = vpad if reg == 0xFC0A1564 and sh == 16 else 0
                    p.set_half(hva, sh, p.line(cur, f"{name} {reg:#x}") + pad, nm, 0, NTSC if name == "trs" else 0)
            lines_hd.setdefault(name, []).append(reg)
    for k4, (khd, name) in PORTS.items():
        if khd is None:
            continue
        assert [fw.u16(khd + 2 * i) for i in range(6)] == [2080, 0, 0, 2080, 1149, 0], name
        p.set_half(khd + 8, 0, 1149 + x, f"fhd_dfe_{name}")

    # --- timing row 19 V2 (ROM + boot-built copy), H2 kept
    assert [fw.u32(ROM19 + 4 * i) for i in range(6)] == [455, 3300, 0, 910, 1154, 0]
    assert 910 * (1154 + x + vpad) < 455 * 3300                   # core frame inside the 47.952 Hz sensor frame
    p.words[ROM19 + 0x10] = [1154, 1154 + x + vpad, 4, 0, NTSC, "fhd_timing_rom19"]
    p.words[T14_19 + 4] = [1154, 1154 + x + vpad, 4, 2, NTSC, "fhd_timing_rt19"]
    if period is not None:                                        # HD 60p: row 18 too, and the pace on both rows
        assert [fw.u32(ROM18 + 4 * i) for i in range(6)] == [HMAX_HD, VMAX_60, 0, P_HD, 1154, 0]
        busy = per * (1154 + x + vpad) / (HMAX_HD * VMAX_60)
        if busy > 0.98:
            raise SystemExit(f"FAIL: 60p core frame {busy:.1%} busy (period {per}, {1154 + x + vpad} lines)")
        p.words[ROM18 + 0x10] = [1154, 1154 + x + vpad, 4, 0, NTSC, "fhd_timing_rom18"]
        p.words[T14_18 + 4] = [1154, 1154 + x + vpad, 4, 2, NTSC, "fhd_timing_rt18"]
        if per != P_HD:
            d0, d1 = round(24 * P_HD / HMAX_HD), round(24 * per / HMAX_HD)
            for rom, t14, r in ((ROM18, T14_18, 18), (ROM19, T14_19, 19)):
                p.words[rom + 0xC] = [P_HD, per, 4, 0, NTSC, f"fhd_timing_rom{r}"]
                p.words[t14] = [P_HD, per, 4, 2, NTSC, f"fhd_timing_rt{r}"]
                p.words[DERIVED[r]] = [d0, d1, 1, 3, NTSC, f"fhd_timing_derived{r}"]

    # --- sensor register list, column 17
    def col(reg):
        return REGLIST[reg] + 4 + COL
    stock = {r: fw.u8(col(r)) for r in REGLIST if REGLIST[r]}
    a0 = stock[0x0728] | stock[0x0729] << 8
    b0 = stock[0x072A] | stock[0x072B] << 8
    assert (a0, b0, stock[0x0012], stock[0x002C], stock[0x002E]) == (371, 569, 22, 4, 17), (a0, b0, stock)
    b1 = b0 + x // 2
    a1 = 2078 - 3 * b1
    assert a1 == a0 - 3 * (x // 2) and a1 >= 59, a1
    c = 2 * (a1 // 164)
    want = {0x0012: 27 - c - 1, 0x002C: c, 0x002E: 21 - c, 0x0728: a1 & 0xFF, 0x0729: a1 >> 8,
            0x072A: b1 & 0xFF, 0x072B: b1 >> 8}
    for r, v in want.items():
        if v != stock[r]:
            p.set_byte(col(r), v, "fhd_reglist", 1)
    p.notes.append(f"sensor window A {a0}->{a1} B {b0}->{b1} c 4->{c}; "
                   + (f"FE step 4096->{step_new}" if fe_mode != "stock" else "FE step kept") + f"; rows +{x}"
                   + ("; D14 kept" if keep_d14 else "") + (f"; core V +{vpad} spare" if vpad else "")
                   + {"r726": "", "fix": "; FE before-scaler fields only", "stock": "; FE record stock"}[fe_mode]
                   + (f"; HD 60p rows 18+19 pace {per} {busy:.1%} busy" if period is not None else ""))
    p.hd60 = period is not None
    return p


def reglist_rows(fw):
    rows, va = [], REGLIST_BASE
    while fw.u32(va):
        rows.append((fw.u16(fw.u32(va) - 2), va))
        va += REGLIST_ROW
    return rows


def plan_hd120(fw, units, x, timing=None, stripe_full=False, lv=False):
    """HD 120p test variant (a14t): +x rows on drive 0x46 with the a13u recipe (FE fields before the vertical scaler,
    D14 origin kept at stock), on the 120p front-end stripes (records 6 + 1) and the 120p DFE lists; no transfer list, no
    ports. timing = (H, V) for timing row 20 (exact 119.88 Hz frame, H2 = H, V2 = V: Sony's 120p row has pair 2 =
    pair 1, so the derived byte round(24 * H2 / H) stays 24); None = Sony's 455 / 1320.
    stripe_full (a14v): every field R726 changes in the 4K stripe records, as R726 does (full +x, half +x/2, quarter
    +x/4). In every scaled stripe record (2, 10, 20, 26) R726's extra 26 fields sit before the scaler; only single
    records (12, 28, 4, 7, 22, 24) have them after. a14t / a14u kept them (single-record rule) and failed."""
    p = Plan(fw, x)
    if x % 4 or not 4 <= x <= 208:
        raise SystemExit("FAIL: 120p rows must be a multiple of 4 in 4..208")
    assert [fw.u32(ROWDRV + 4 * r) for r in (18, 19, 20)] == [0x05, 0x07, 0x46], "row -> drive table"
    assert [fw.u32(ROM20 + 4 * i) for i in range(6)] == [455, 1320, 0, 455, 1320, 0]
    h, v = timing or (455, 1320)
    if h * v != 455 * 1320 or v % 2 or not 385 <= h <= 462:
        raise SystemExit(f"FAIL: 120p timing {h} x {v}: not an exact 119.88 Hz frame with even V and H 385..462")
    if lv and (h, v) != (420, 1430):
        raise SystemExit("FAIL: the live-view readout runs at Sony's live-view 120p timing 420 x 1430 only (mode 7)")
    blank = v - (RCV_HD + x)
    if blank < BLANK_MIN + 1:
        raise SystemExit(f"FAIL: 120p +{x} rows at V {v}: {blank} blank lines (Sony's smallest is {BLANK_MIN})")
    if not stripe_full and (RCV_HD + x) * h > READOUT_END:      # a14u rule, refuted on the camera (a14u failed)
        raise SystemExit(f"FAIL: 120p +{x} rows at H {h}: readout ends at {(RCV_HD + x) * h} clocks, after Sony's "
                         f"{READOUT_END} (a14t: the engine then misses the next frame)")
    assert struct.unpack("<f", fw.raw(0x63E20398 + 0x20 * 20 + 0x18, 4))[0] == RT10_F20
    assert fw.u32(0x63E20398 + 0x20 * 20 + 0x10) >> 16 == 1, "row 20 V multiplier 1"
    assert round(455 * RT10_F20 / 72) == 923 and round(455 * 64 / 9) == 3236 and round(600600 * 32 / 9) == 2135467
    # descriptors are 0xC8 bytes: the mode tables 0x646EF3C8 / 0x646F0250 point at D + 0xC8, a second part that R726
    # (4K) and a13u (60p) never change
    assert [fw.u32(t + 4) for t in (0x646EF3C8, 0x646F0250)] == [DESC_60 + 0xC8] * 2
    assert [fw.u32(t + 8) for t in (0x646EF3C8, 0x646F0250)] == [DESC_120 + 0xC8] * 2
    w60 = [fw.u32(DESC_60 + 4 * i) for i in range(0xC8 // 4)]
    w120 = [fw.u32(DESC_120 + 4 * i) for i in range(0xC8 // 4)]
    assert [i for i in range(0xC8 // 4) if w60[i] != w120[i]] == [0x48 // 4, 0x5C // 4, 0x6C // 4], "120p descriptor"
    assert w120[0x48 // 4] == w120[0x5C // 4] == w120[0x6C // 4] == 0

    # --- front-end stripes: record 12's before-scaler fields (a13u "fix"), half-height fields +x/2; stripe_full: all
    # of R726's fields (the 26 "after-scaler" fields of record 12 sit before the scaler in stripe records)
    fe = r726_words(units, FE_4K - PA_DELTA, FE_4K - PA_DELTA + 0x540)
    step_new = round(4096 * (1136 + x) / 1136)
    n_in = 0
    for rec, rname in FE_120:
        assert fw.u16(rec + 0x20A) == 1136 and fw.u16(rec + 0x20C) == 4096 and fw.u16(rec) == 1248, rname
        for va, (st, tg, wd) in sorted(fe.items()):
            off = va - FE_4K
            for sh, s, t in halves(st, tg):
                if s == t:
                    continue
                o = off + sh // 8
                vs, v12, d = fw.u16(rec + o), fw.u16(FE_HD + o), t - s
                if o == 0x20E:
                    assert (s, t, vs) == (5818, 6888, 4096), (rname, s, t, vs)
                    new = step_new
                else:
                    if fe_class(fw, o, d == 156) == "out":
                        assert vs == v12, (rname, hex(o))   # same stock value as record 12
                        if not stripe_full:
                            continue                         # a14t / a14u: record 12's meaning, output keeps 1136
                    if d == 156:                             # quarter-height field (R726: 624 / 4)
                        if not 250 <= vs <= 320:
                            raise SystemExit(f"FAIL: {rname}+{o:#x}: quarter field {vs}")
                        new = vs + x // 4
                    elif d == 312:                             # two-stripe half-height field (R726: 624 / 2)
                        assert 2 * vs - v12 in range(-2, 32) and vs != v12, (rname, hex(o), vs, v12)
                        new = vs + x // 2
                    elif d == 624:
                        assert vs == v12, (rname, hex(o), vs, v12)
                        new = p.line(vs, f"{rname}+{o:#x}")
                    else:
                        raise SystemExit(f"FAIL: {rname}+{o:#x}: R726 delta {d} before the scaler")
                    n_in += 1
                p.set_half(rec + (o & ~3), 8 * (o & 3), new, f"fhd_fe_{rname}")
    assert n_in == 2 * (64 if stripe_full else 38), n_in

    # --- HD driver record (60p / 24p, resource 0x3b): 120p (resource 0x39) has no driver record; kept in step
    drv = r726_words(units, DRV_4K - PA_DELTA, DRV_4K - PA_DELTA + DRV_LEN)
    for va, (st, tg, _w) in sorted(drv.items()):
        off = va - DRV_4K
        hv = fw.u32(DRV_HD + off)
        if hv == 0:
            continue
        for sh, s, t in halves(st, tg):
            if s != t:
                p.set_half(DRV_HD + off, sh, p.line((hv >> sh) & 0xFFFF, f"drv+{off:#x}"), "fhd_dfe_drv")

    # --- DFE lists of the 120p descriptor (the transfer list is 60p-only)
    for k4, (khd, name) in LISTS.items():
        if khd is None or name == "trs":
            continue
        lw = r726_words(units, k4 - PA_DELTA, k4 - PA_DELTA + 0x400)
        e4 = {va: r for r, va in fw.entries(k4)}
        for va, (st, tg, wd) in sorted(lw.items()):
            if va not in e4:
                continue
            reg = e4[va]
            hits = [hva for r, hva in fw.entries(khd) if r == reg]
            if len(hits) != 1:
                raise SystemExit(f"FAIL: {name}: register {reg:#x} found {len(hits)} times in the HD list")
            hva, hv, nm = hits[0], fw.u32(hits[0]), f"fhd_dfe_{name}"
            if reg == 0xFC0AD314:
                assert hv == 65 * 1149 - 1, hv
                p.words[hva] = [hv, 65 * (1149 + x) - 1, 4, 0, 0, nm]
            elif reg == 0xFC0A7018:
                assert hv == 520 * 1146, hv
                p.words[hva] = [hv, 520 * (1146 + x), 4, 0, 0, nm]
            elif reg == 0xFC0A1D14:                # defect-mask origin: kept at stock (a13t +128 precedent)
                assert hv == 0x006A0101, hex(hv)
            else:
                assert reg not in (0xFC0A1520, 0xFC0A1564), hex(reg)
                for sh, s, t in halves(st, tg):
                    if s == t:
                        continue
                    if t - s not in (624, 312):
                        raise SystemExit(f"FAIL: {name} {reg:#x}: R726 delta {t - s}")
                    w = p.words.get(hva)
                    cur = (w[1] if w else hv) >> sh & 0xFFFF
                    p.set_half(hva, sh, p.line(cur, f"{name} {reg:#x}"), nm)
    rcv = [p.words[va][1] & 0xFFFF for r, va in fw.entries(0x63E1E87C) if r == 0xFC0A1224 and va in p.words]
    assert rcv == [RCV_HD + x], rcv

    # --- timing row 20 (timing variants only): ROM + boot-built T14 pair 1 (SGC0) and pair 2
    if timing:
        for i, val in ((0, h), (1, v), (3, h), (4, v)):
            p.words[ROM20 + 4 * i] = [fw.u32(ROM20 + 4 * i), val, 4, 0, NTSC, "fhd_timing_rom20"]
        for o, st, val in ((0x08, 455, h), (0x0C, 1320, v), (0x68, 455, h), (0x6C, 1320, v)):
            p.words[T14_20 + o] = [st, val, 4, 2, NTSC, "fhd_timing_rt20"]
        # a14u: the boot-built side tables follow (stock values as read on the camera)
        p.words[RT10_20 + 0x12] = [923, round(h * RT10_F20 / 72), 2, 2, NTSC, "fhd_timing_rt10_20"]
        for base, nm in ((RT18_20, "rt18"), (RT40_20, "rt40")):
            p.words[base + 0x04] = [3236, round(h * 64 / 9), 4, 2, NTSC, f"fhd_timing_{nm}_20 line"]
            p.words[base + 0x10] = [659, v // 2 - 1, 2, 2, NTSC, f"fhd_timing_{nm}_20 vm1"]
            p.words[base + 0x18] = [660 | 660 << 16, (v // 2) | (v // 2) << 16, 4, 2, NTSC, f"fhd_timing_{nm}_20 vpair"]

    aspect = 16 / 9 * 1146 / (1146 + x)
    if lv:
        # --- a14y: drive 0x46 on the live-view readout. Column 19 (free) := column 5 with the window count cut so the
        # sensor sends rcv + 1 lines (2 x count + 94 is even, 1229 + x odd: one spare line after the receiver's last,
        # never one short); mode 20's column word 17 -> 19. Column 17 (HD 24p / 30p / 60p) is not touched.
        rows = reglist_rows(fw)
        assert len(rows) == 229 and len({r for r, _ in rows}) == 229, len(rows)
        modes_cols = [fw.u32(COLTAB + 8 * n) for n in range(47)]
        assert modes_cols[16] == LV_COL and modes_cols[7] == 7 and modes_cols[20] == COL, modes_cols
        assert FREE_COL not in modes_cols and all(fw.u32(COLTAB + 8 * n + 4) == 0 for n in range(47))
        assert all(fw.u8(va + 4 + FREE_COL) == 0 for _, va in rows), "column 19 not free"
        byreg = {r: va for r, va in rows}
        c5 = lambda r: fw.u8(byreg[r] + 4 + LV_COL)
        assert (c5(0x0001), c5(0x0022), c5(0x0023), c5(0x0024) | c5(0x0025) << 8) == (4, 65, 0, 672)
        diff7 = sorted(r for r, va in rows if fw.u8(va + 4 + LV_COL) != fw.u8(va + 4 + 7))
        assert diff7 == [0x0001, 0x0005, 0x000B, 0x0022, 0x0024, 0x0025], [hex(r) for r in diff7]
        count = (RCV_HD + x - LV_OVERHEAD + 1) // 2
        assert 2 * count + LV_OVERHEAD == RCV_HD + x + 1 and count < 672, count
        want = {r: fw.u8(va + 4 + LV_COL) for r, va in rows}
        want[0x0024], want[0x0025] = count & 0xFF, count >> 8
        for r, val in want.items():
            if val:
                p.set_byte(byreg[r] + 4 + FREE_COL, val, "fhd_lv_reglist", 1)
        p.words[COLTAB + 8 * 20] = [COL, FREE_COL, 4, 1, 0, "fhd_lv_coltab20"]
        fe_lines = 1146 + x
        p.notes.append(f"HD 120p LIVE-VIEW readout rows +{x} ({aspect:.3f}:1) R726 stripe set timing {h}x{v} blank "
                       f"{blank}; sensor column 19 = column 5 (mode 4, 1/3 x 1/3) count 672->{count} (sends "
                       f"{2 * count + LV_OVERHEAD} lines, receiver {RCV_HD + x}); mode 20 column 17->19; FE "
                       f"{fe_lines} lines ~{fe_lines / 1352 * 100:.0f}% of 3:2; FE stripes step 4096->{step_new}")
        p.hd60, p.hd120, p.timing, p.lv = False, True, (h, v), True
        return p

    # --- sensor register list, column 17 (shared with HD 24p / 30p / 60p): the a13u window rule
    def col(reg):
        return REGLIST[reg] + 4 + COL
    stock = {r: fw.u8(col(r)) for r in REGLIST if REGLIST[r]}
    a0, b0 = stock[0x0728] | stock[0x0729] << 8, stock[0x072A] | stock[0x072B] << 8
    assert (a0, b0, stock[0x0012], stock[0x002C], stock[0x002E]) == (371, 569, 22, 4, 17)
    b1 = b0 + x // 2
    a1 = 2078 - 3 * b1
    assert a1 >= 59, a1
    c = 2 * (a1 // 164)
    want = {0x0012: 26 - c, 0x002C: c, 0x002E: 21 - c, 0x0728: a1 & 0xFF, 0x0729: a1 >> 8,
            0x072A: b1 & 0xFF, 0x072B: b1 >> 8}
    for r, val in want.items():
        if val != stock[r]:
            p.set_byte(col(r), val, "fhd_reglist", 1)
    p.notes.append(f"HD 120p rows +{x} ({aspect:.3f}:1) {'R726 stripe set' if stripe_full else 'rec12 rule'} "
                   f"timing {h}x{v} blank {blank} readout end "
                   f"{(RCV_HD + x) * h}/{READOUT_END}; sensor window A {a0}->{a1} "
                   f"B {b0}->{b1} c 4->{c}; FE stripes step 4096->{step_new}")
    p.hd60, p.hd120, p.timing = False, True, (h, v)
    return p


class TbbOnly:
    """HD bisect test: the shared CalcRC 3:2 byte alone, no own unit."""
    def __init__(self):
        self.words, self.notes, self.x = {}, ["CalcRC 3:2 byte only"], 0


variants_plans = []
PUBLIC = False   # a14z: the public header (FHD 0x40 + HD 120p 0x400), set by main


def build(fw, units, segs, variants):
    """variants: [(mode bit, spec, label)]. Default [(0x40, "208", None)] = FHD24. Test builds: several bits; spec
    "N" = N extra rows, "Nd" = N rows with the defect-mask origin kept, "tbb" = the CalcRC 3:2 byte alone. The
    variants write the same HD sites (only one is ever applied), so they share the new segments."""
    base_units = units
    units = [dict(u) for u in units]
    tbb = [u for u in units if u["cls"] == 5 and u["target"] == 0x0E]
    assert len(tbb) == 1 and tbb[0]["modes"] & R726
    # a14w: the CalcRC 15:9 case byte (0x33, class 5, shared with upstream's A3 modes; data only like 0x0E). FitAspect
    # keeps the largest 15:9 window of the FE output, so a 120p input of ~1.68:1 keeps its full height and 99% of the
    # width (the 3:2 byte cut it to 1.5/1.683 = 0.891 on the camera, plan doc 3f).
    tbb159 = [u for u in units if u["cls"] == 5 and u["target"] == 0x33 and u["pa"] == tbb[0]["pa"]]
    assert len(tbb159) == 1 and not tbb159[0]["modes"] & (0x40 | 0x400 | 0x1000)
    all_bits = 0
    new_units, p = [], None
    test = len(variants) > 1 and not PUBLIC
    for bit, spec, label in variants:
        assert bit in (0x40, 0x400, 0x1000) and not bit & all_bits, hex(bit)   # v27 frees bits 6, 10, 12 only
        all_bits |= bit
        m120 = re.fullmatch(r"(\d+)q(s?)(w?)(l?)(?:h(\d+)v(\d+))?", spec)
        rc159 = False
        if spec == "tbb":
            assert test
            pv = TbbOnly()
        elif m120:                                         # a14t: HD 120p variant (a14z: also the public 0x400)
            assert test or (PUBLIC and bit == 0x400)
            pv = plan_hd120(fw, base_units, int(m120.group(1)),
                            (int(m120.group(5)), int(m120.group(6))) if m120.group(5) else None,
                            stripe_full=bool(m120.group(2)), lv=bool(m120.group(4)))
            rc159 = bool(m120.group(3))                    # "w" = the CalcRC 15:9 byte instead of 3:2
            if rc159:
                pv.notes[0] = "CalcRC 15:9; " + pv.notes[0]
        else:
            m = re.fullmatch(r"(\d+)(d?)([fs]?)(?:v(\d+))?(?:p(\d+))?", spec)
            assert m, spec
            x = int(m.group(1))
            pv = plan_fhd(fw, base_units, x, keep_d14=bool(m.group(2)), test=test, vpad=int(m.group(4) or 0),
                          fe_mode={"": "r726", "f": "fix", "s": "stock"}[m.group(3)],
                          period=int(m.group(5)) if m.group(5) else None)
        p = p if p and p.x >= pv.x else pv
        tag = "fhd_" if not test and bit == 0x40 else f"fhd{bit:x}_"
        mine = []
        for va, (st, tg, wd, cls, sys_, name) in sorted(pv.words.items()):
            if st == tg:
                continue
            if cls not in (2, 3):                       # 2 / 3 = boot-built (zero in the file)
                assert fw.u32(va) == st, hex(va)
            mine.append(dict(pa=va - PA_DELTA, stock=st, target=tg, width=wd, sys=sys_, modes=bit, cls=cls,
                             name=name.replace("fhd_", tag, 1) if name.startswith("fhd_") else tag + name))
        # no FHD byte under another mode's unit (the CalcRC byte is handled below by sharing its unit)
        for nu in mine:
            for u in base_units:
                if u["pa"] < nu["pa"] + nu["width"] and nu["pa"] < u["pa"] + u["width"]:
                    raise SystemExit(f"FAIL: FHD unit {nu['pa']:#x} overlaps {u['name']} {u['pa']:#x}")
        (tbb159 if rc159 else tbb)[0]["modes"] |= bit
        new_units += mine
        pv.bit, pv.n, pv.label = bit, len(mine), label
        variants_plans.append(pv)
    BIT_ALL = all_bits
    units += new_units

    # segments: existing ones (+bits where FHD units now lie), new blocks for the HD tables (shared by the variants)
    segs = [dict(s) for s in segs]
    for s in segs:
        for u in units:                                  # new units and the shared CalcRC unit
            if u["modes"] & all_bits and s["pa"] <= u["pa"] < s["pa"] + s["len"]:
                s["modes"] |= u["modes"] & all_bits
    hd120 = any(getattr(v, "hd120", False) for v in variants_plans)
    hdx = any(not getattr(v, "hd120", False) for v in variants_plans)
    if hd120 and hdx:                                             # a14z: only the public header mixes them
        assert PUBLIC, "a 120p test build holds 120p variants only"
    blocks = []
    if hd120:                                                     # a14t HD 120p sites
        blocks += [(rec, 0x540, f"fhd_fe_{rn}", 0) for rec, rn in FE_120] + [(DRV_HD, DRV_LEN, "fhd_dfe_drv", 0)]
        for k4, (khd, name) in LISTS.items():
            if khd is not None and name != "trs":
                blocks.append((khd, 8 * len(fw.entries(khd)), f"fhd_dfe_{name}", 0))
        blocks.append((ROM20, 0x14, "fhd_timing_rom20", NTSC))
        if any(getattr(v, "lv", False) for v in variants_plans):   # a14y: mode 20's column word (the column table
            blocks.append((COLTAB + 8 * 20, 4, "fhd_lv_coltab20", 0))   # is in no upstream segment; the register list is)
        blocks.append((T14_20 + 0x08, 8, "fhd_timing_rt20 pair 1 (boot-built)", NTSC, struct.pack("<II", 455, 1320)))
        blocks.append((T14_20 + 0x68, 8, "fhd_timing_rt20 pair 2 (boot-built)", NTSC, struct.pack("<II", 455, 1320)))
        blocks.append((RT10_20 + 0x12, 2, "fhd_timing_rt10_20 (boot-built)", NTSC, struct.pack("<H", 923)))
        for base, nm in ((RT18_20, "rt18"), (RT40_20, "rt40")):
            blocks.append((base + 0x04, 4, f"fhd_timing_{nm}_20 line (boot-built)", NTSC, struct.pack("<I", 3236)))
            blocks.append((base + 0x10, 2, f"fhd_timing_{nm}_20 vm1 (boot-built)", NTSC, struct.pack("<H", 659)))
            blocks.append((base + 0x18, 4, f"fhd_timing_{nm}_20 vpair (boot-built)", NTSC,
                           struct.pack("<HH", 660, 660)))
    if hdx:                                                       # Sony's HD 24p / 30p / 60p sites
        blocks += [(FE_HD, 0x540, "fhd_fe_rec12", 0), (DRV_HD, DRV_LEN, "fhd_dfe_drv", 0)]
        for k4, (khd, name) in LISTS.items():
            if khd is not None:
                blocks.append((khd, 8 * len(fw.entries(khd)), f"fhd_dfe_{name}", NTSC if name == "trs" else 0))
        for k4, (khd, name) in PORTS.items():
            if khd is not None:
                blocks.append((khd, 12, f"fhd_dfe_{name}", 0))
        blocks.append((ROM19 + 0xC, 8, "fhd_timing_rom19", NTSC))
        blocks.append((T14_19, 8, "fhd_timing_rt19 (boot-built)", NTSC, struct.pack("<II", P_HD, 1154)))
    hd60 = any(getattr(v, "hd60", False) for v in variants_plans)
    if hd60:                                                      # HD 60p test builds only
        blocks.append((ROM18 + 0xC, 8, "fhd_timing_rom18", NTSC))
        blocks.append((T14_18, 8, "fhd_timing_rt18 (boot-built)", NTSC, struct.pack("<II", P_HD, 1154)))
        for r in (18, 19):
            blocks.append((DERIVED[r], 1, f"fhd_timing_derived{r} (boot-built)", NTSC,
                           bytes([round(24 * P_HD / HMAX_HD)])))
    uniq = []                                                     # a14z: blocks both site sets share (drive, lists)
    for b in blocks:
        same = [c for c in uniq if c[0] == b[0]]
        if same:
            assert same[0][1] == b[1] and same[0][3] == b[3] and same[0][4:] == b[4:], b[2]
            continue
        for c in uniq:
            assert not (b[0] < c[0] + c[1] and c[0] < b[0] + b[1]), (b[2], c[2])
        uniq.append(b)
    blocks = uniq
    for va, ln, name, sys_, *boot in blocks:
        pa = va - PA_DELTA
        while ln:
            part = min(ln, 0x1000 - (pa & 0xFFF))
            if boot:                                              # boot-built: the predicted stock bytes
                data = boot[0]
                assert part == ln == len(data) and "boot-built" in name
            else:
                data = fw.raw(pa + PA_DELTA, part)
            segs.append(dict(pa=pa, fnv=fnv(data), len=part, sys=sys_, modes=BIT_ALL, name=name))
            pa += part
            ln -= part
    # order: units by (class, PA), stable; segments by PA; unit ranges contiguous per segment
    units.sort(key=lambda u: (u["cls"], u["pa"]))
    segs.sort(key=lambda s: s["pa"])
    for s in segs:
        idx = [i for i, u in enumerate(units) if s["pa"] <= u["pa"] < s["pa"] + s["len"]]
        assert idx == list(range(idx[0], idx[-1] + 1)) if idx else True, s["name"]
        assert all(units[i]["modes"] & s["modes"] for i in idx), s["name"]
        s["u_first"], s["u_count"] = (idx[0], len(idx)) if idx else (0, 0)
        for i in idx:
            u = units[i]
            assert u["pa"] + u["width"] <= s["pa"] + s["len"], (s["name"], hex(u["pa"]))
    for u in units:
        assert sum(1 for s in segs if s["pa"] <= u["pa"] < s["pa"] + s["len"]) == 1, hex(u["pa"])
    return units, segs, new_units, p


def render(base_text, units, segs, new_units, p, x, out_name="og_avcam_sites.h"):
    head, rest = base_text.split("static const og_unit_t OG_AV_UNITS", 1)
    code = rest[rest.index("/* av-cam Thumb code blocks"):]
    body = "".join(f"{u['pa']:#x}{u['stock']:#x}{u['target']:#x}{u['width']}{u['sys']}{u['modes']:#x}{u['cls']}"
                   for u in units) + "".join(f"{s['pa']:#x}{s['fnv']:#x}{s['len']}{s['sys']}{s['modes']:#x}"
                                             for s in segs)
    sha = hashlib.sha256(body.encode()).hexdigest()[:16]
    head = re.sub(r'#define OG_AV_TABLE_SHA "[0-9a-f]+"', f'#define OG_AV_TABLE_SHA "{sha}"', head)
    head = re.sub(r"#define OG_AV_N_UNITS \d+u", f"#define OG_AV_N_UNITS {len(units)}u", head)
    head = re.sub(r"#define OG_AV_N_SEGS \d+u", f"#define OG_AV_N_SEGS {len(segs)}u", head)
    if PUBLIC:
        banner = ("/* og_avcam_sites.h: generated by tools/opengate/gen_og_fhd.py from og_avcam_sites_up.h (upstream\n"
                  " * planner output, unchanged) + mode FHD (bit 6 = 0x40, XAVC S HD 24p / 30p / 60p 3:2 on Sony's HD\n"
                  " * drives 0x07 / 0x05; test a13t \"Full P800\", owner-verified 2026-12-23) + mode FHD120 (bit 10 =\n"
                  " * 0x400, XAVC S HD 120p 3:2 on Sony's live-view sensor readout, 420 x 1430, +180 rows; test a14y\n"
                  " * \"LV +180\", camera-verified 2026-12-23). 59.94 Hz only, EXPERIMENTAL: "
                  + "; ".join(f"bit {v.bit:#x} {v.label} {v.n} units ({v.notes[0]})" for v in variants_plans)
                  + ".\n * Do not edit by hand: change the generator and run it. */\n")
    elif len(variants_plans) == 1:
        banner = ("/* og_avcam_sites.h: generated by tools/opengate/gen_og_fhd.py from og_avcam_sites_up.h (upstream\n"
                  " * planner output, unchanged) + mode FHD (bit 6 = 0x40, XAVC S HD 24p / 30p / 60p 3:2 on Sony's HD\n"
                  " * drives 0x07 / 0x05, 59.94 Hz only, EXPERIMENTAL; this table = test a13t \"Full P800\", camera-tested\n"
                  f" * at HD 60p 2026-12-23): {len(new_units)} units. {p.notes[0]}.\n"
                  " * Do not edit by hand: change the generator and run it. */\n")
    else:
        banner = (f"/* {out_name}: generated by tools/opengate/gen_og_fhd.py --variants from og_avcam_sites_up.h\n"
                  + (" * (upstream planner output, unchanged) + HD 120p TEST variants (XAVC S HD 120p, 59.94 Hz only,\n"
                     if any(getattr(v, "hd120", False) for v in variants_plans) else
                     " * (upstream planner output, unchanged) + HD 60p TEST variants (XAVC S HD 60p, 59.94 Hz only,\n"
                     if any(getattr(v, "hd60", False) for v in variants_plans) else
                     " * (upstream planner output, unchanged) + HD 24p row-size TEST variants (XAVC S HD 24p, 59.94 Hz only,\n")
                  + " * EXPERIMENTAL, row-test build only): "
                  + "; ".join(f"bit {v.bit:#x} {v.label} {v.n} units ({v.notes[0]})" for v in variants_plans)
                  + ".\n * Do not edit by hand: change the generator and run it. */\n")
    head = head.replace("#ifndef OG_AVCAM_SITES_H", banner + "#ifndef OG_AVCAM_SITES_H", 1)
    v40 = [v for v in variants_plans if v.bit == 0x40][0]
    extra = (f"#define OG_FHD_BIT 0x40u\n#define OG_FHD_ROWS {v40.x}u\n#define OG_FHD_D14_ORIGIN {D14_ORIGIN}u\n"
             f"#define OG_T14_ROW19_PA {T14_19 - PA_DELTA:#010x}u\n#define OG_FHD_N_UNITS {v40.n}u\n")
    for v, k in ((v, k) for k, b in (("2", 0x400), ("3", 0x1000)) for v in variants_plans if v.bit == b):
        extra += f"#define OG_FHD{k}_BIT {v.bit:#x}u\n#define OG_FHD{k}_ROWS {v.x}u\n#define OG_FHD{k}_N_UNITS {v.n}u\n"
    if any(getattr(v, "hd60", False) for v in variants_plans):
        assert PUBLIC or all(v.hd60 for v in variants_plans), "a 60p test build holds 60p variants only"
        extra += (f"#define OG_HD60_TABLES 1\n#define OG_T14_ROW18_PA {T14_18 - PA_DELTA:#010x}u\n"
                  f"#define OG_DERIVED18_PA {DERIVED[18] - PA_DELTA:#010x}u\n")
        assert DERIVED[19] - DERIVED[18] == 0x30 and DERIVED[18] >> 12 == DERIVED[19] >> 12   # one page (mod log)
    if any(getattr(v, "hd120", False) for v in variants_plans):   # a14t: row-20 addresses for the read-only log
        extra += (f"#define OG_HD120_TABLES 1\n#define OG_T14_ROW20_PA {T14_20 - PA_DELTA:#010x}u\n"
                  f"#define OG_RT10_ROW20_PA {RT10_20 - PA_DELTA:#010x}u\n#define OG_RT18_ROW20_PA {RT18_20 - PA_DELTA:#010x}u\n"
                  f"#define OG_RT40_ROW20_PA {RT40_20 - PA_DELTA:#010x}u\n")
        assert RT18_20 >> 12 == RT40_20 >> 12 and (T14_20 + 0x6C) >> 12 == T14_20 >> 12 and (RT10_20 + 0x24) >> 12 == RT10_20 >> 12
    if len(variants_plans) > 1:                  # test builds + a14z public: log names (lb_mode), at most 6 characters
        for v, k in ((v, {0x40: "", 0x400: "2", 0x1000: "3"}[v.bit]) for v in variants_plans):
            assert v.label and len(v.label) <= 6 and v.label.isascii(), v.label
            extra += f'#define OG_FHD{k}_LBL "{v.label}"\n'
    head = head.replace("#define OG_AV_N_UNITS", extra + "#define OG_AV_N_UNITS", 1)
    out = [head, "static const og_unit_t OG_AV_UNITS[OG_AV_N_UNITS] = {\n"]
    for u in units:
        out.append(f"    {{{u['pa']:#010x}u, {u['stock']:#010x}u, {u['target']:#010x}u, {u['width']}, {u['sys']}, "
                   f"{u['modes']:#x}, {u['cls']}}}, /* {u['name']} */\n")
    out.append("};\nstatic const og_seg_t OG_AV_SEGS[OG_AV_N_SEGS] = {\n")
    for s in segs:
        out.append(f"    {{{s['pa']:#010x}u, {s['fnv']:#010x}u, {s['len']}u, {s['sys']}, {s['modes']:#x}, "
                   f"{s['u_first']}u, {s['u_count']}u}}, /* {s['name']} */\n")
    out.append("};\n")
    out.append(code)
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--avcam", default=str(AVCAM_DEFAULT))
    ap.add_argument("--rows", type=int, default=208)
    ap.add_argument("--spec", default="fp800", help="public table: FE / pace suffix after the row count (a13u: fp800 ="
                    " FE before-scaler fields, transfer pace 800 on timing rows 18 + 19)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--list", action="store_true", help="print every FHD24 unit")
    ap.add_argument("--variants", help="test builds: BIT:SPEC:LABEL,... (bits 0x40, 0x400, 0x1000; 0x40 required;"
                    " SPEC N rows, Nd rows with D14 kept, NdvM also M spare core lines, Nf / Ns FE before-scaler fields only /"
                    " FE stock, tbb = CalcRC byte only, ...pP = HD 60p test with transfer pace P, 910 = stock pace)")
    ap.add_argument("--spec120", default="180qslh420v1430", help="public HD 120p table (bit 0x400; a14z: a14y's"
                    " camera-verified LV +180 = live-view sensor readout at 420 x 1430, CalcRC 3:2 byte)")
    ap.add_argument("--out", help="output header (default og_avcam_sites.h)")
    a = ap.parse_args()
    global PUBLIC
    PUBLIC = not a.variants
    variants = [(BIT, f"{a.rows}{a.spec}", "FHD"), (0x400, a.spec120, "FHD120")]
    if a.variants:
        variants = [(int(b, 0), sp, lb) for b, sp, lb in (v.split(":") for v in a.variants.split(","))]
        assert any(b == BIT for b, _, _ in variants), "the 0x40 variant is required (OG_FHD_BIT)"
    out = SRC / a.out if a.out else OUT
    fw = Fw(a.avcam)
    base_text = BASE.read_text()
    units, segs = parse_base(base_text)
    units2, segs2, new_units, p = build(fw, units, segs, variants)
    text = render(base_text, units2, segs2, new_units, p, a.rows, out.name)
    if a.list:
        for u in new_units:
            print(f"{u['pa'] + PA_DELTA:#x} {u['stock']:#010x} -> {u['target']:#010x} cls {u['cls']} sys {u['sys']} "
                  f"{u['name']}")
    for v in variants_plans:
        print(f"FHD bit {v.bit:#x} {v.label or ''} +{v.x} rows: {v.n} units; {v.notes[0]}")
    print(f"{len(new_units)} new units, {len(units2)} units / {len(segs2)} segments in all")
    if a.check:
        if not out.exists() or out.read_text() != text:
            raise SystemExit(f"FAIL: {out.name} differs from the generator output (run gen_og_fhd.py)")
        print(f"{out.name}: up to date")
        return
    out.write_text(text)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
