#!/usr/bin/env python3
"""Unicorn tests of the HD 120p TEST build (build_hd120/OpenGate7M3.mod, build_opengate_7m3.py --hd120), a14y.

The test build adds a third menu item, "HD120 Test" (LV +180 rows | LV +72 rows | 462 +32 rows). With XAVC S HD
120p at ON (6K OFF, Face Track 120p OFF) Open Gate applies one variant (tables og_avcam_sites_hd120.h, gen_og_fhd.py
--variants ...qs[w]): drive 0x46 = FE stripes 6 + 1 with R726's full stripe set (full height +x, +0x1E4/+0x1EC +x/2,
+0x250/+0x254 +x/4, V step scaled), the 120p DFE lists (no transfer list, no ports), the HD driver record and the
sensor readout, each with timing row 20 and its side tables (a14u / a14v / a14x writes):
  LV180 +180 and LV72 +72 at 420 x 1430 on the LIVE-VIEW readout: sensor column 19 (used by no mode, all zero) :=
  column 5 (3:2 full-height live view, mode 16) with the window count 0x0024/25 cut (658 / 604: the sensor sends the
  receiver's lines + 1), and mode 20's column word 17 -> 19; column 17 (HD 24p / 30p / 60p) untouched. LV180 uses
  the CalcRC 3:2 byte (FE output ~1.54:1), LV72 the 15:9 byte (as W72);
  H462 +32 at 462 x 1300 on the HD readout (a line longer than Sony's: tests the timing writes), CalcRC 15:9.
Every boot-built row-20 word is still checked against the values read on the camera (a14t log). No 3:2 file tag.
With XAVC S 4K 24p it applies R726. Never packaged in the final pack.
"""
import json
import re
import struct
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # run with python -I like the main suite
import test_opengate_7m3_unicorn as t  # noqa: E402

HERE = t.HERE
t.MOD = HERE / "build_hd120" / "OpenGate7M3.mod"
t.SYMS = json.loads((HERE / "build_hd120" / "symbols.json").read_text())
up, PA0, NTSC = t.up, t.PA0, t.NTSC
Cam, HookCam = t.Cam, t.HookCam
VARIANTS_ARG = "0x400:180qslh420v1430:LV180,0x40:72qswlh420v1430:LV72,0x1000:32qswh462v1300:H462"

T14_ROW20, RT10_ROW20, RT18_ROW20, RT40_ROW20 = 0x04200960, 0x042019C8, 0x041FF0F8, 0x041FFA84
ROM20 = 0x03E21138
_IMG = up.stock_image


def stock_image_hd120(sys_=up.NTSC):
    """Boot-built row 20 values exactly as the camera showed them (a14t ON log 2026-12-23: row20 t14=46,0,455,1320,455,1320
    rt10=923,1,24 rt18=3236,00000293,02940294,2135467 rt40=3236,00000293,02940294,2135467)."""
    img = _IMG(sys_)
    if sys_ == up.NTSC:
        o = T14_ROW20 - PA0
        img[o:o + 16] = struct.pack("<IIII", 0x46, 0, 455, 1320)
        img[o + 0x68:o + 0x70] = struct.pack("<II", 455, 1320)
        o = RT10_ROW20 - PA0
        img[o + 0x12:o + 0x14] = struct.pack("<H", 923)
        img[o + 0x18:o + 0x1A] = struct.pack("<H", 1)
        img[o + 0x24] = 24
        for base in (RT18_ROW20, RT40_ROW20):
            o = base - PA0
            img[o + 4:o + 8] = struct.pack("<I", 3236)
            img[o + 0x10:o + 0x14] = struct.pack("<I", 0x00000293)
            img[o + 0x18:o + 0x1C] = struct.pack("<I", 0x02940294)
            img[o + 0x24:o + 0x28] = struct.pack("<I", 2135467)
    return img


up.stock_image = stock_image_hd120

SITES = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), sys=int(s_), modes=int(m, 16),
              cls=int(k), name=n.strip())
         for a, b, c, w, s_, m, k, n in re.findall(t._UNIT_RE, (HERE / "og_avcam_sites_hd120.h").read_text())]
# menu index -> (mode bit, rows, timing, log name, own units)
VARIANTS = {0: (0x400, 180, (420, 1430), "LV180", 290), 1: (0x40, 72, (420, 1430), "LV72", 290),
            2: (0x1000, 32, (462, 1300), "H462", 182)}
LV_BITS = (0x400, 0x40)
REGLIST, COLTAB20 = 0x046F0320, 0x03E20220 + 8 * 20
RC_BYTE = {0x400: 0x0E, 0x40: 0x33, 0x1000: 0x33}       # CalcRC tbb[0]: 3:2 for LV180 (~1.54:1), 15:9 for the others
TBB0 = 0x035D6432
SIDE = [(RT10_ROW20 + 0x12, 2), (RT18_ROW20 + 4, 4), (RT18_ROW20 + 0x10, 2), (RT18_ROW20 + 0x18, 4),
        (RT40_ROW20 + 4, 4), (RT40_ROW20 + 0x10, 2), (RT40_ROW20 + 0x18, 4)]
FE6, FE1, FE12 = 0x03E0C298, 0x03E0A858, 0x03E0E218
HALF_FIELDS = (0x1E4, 0x1EC)
QUARTER_FIELDS = (0x250, 0x254)
# after the scaler in every stripe record (R726 keeps them): output height and the 2388-family stages in 4K
AFTER_SCALER = (0x20A, 0x52, 0x5A, 0x6E, 0x76, 0x96, 0x9E, 0x26C, 0x274, 0x288, 0x2F8, 0x300, 0x448, 0x450)
DRV_HD = 0x03E1579C
RCV_LINES = 0x03E1E890                      # rcv0 0xFC0A1224 value word
D14_PA = 0x03E1A39C
TRS, PORT5, PORT9 = 0x03E1C230, 0x03E1D188, 0x03E1E7FC
ROM18, ROM19 = 0x03E21108, 0x03E21120
FHD_ALL = 0x400 | 0x1000 | 0x40
ALLOWED = [(FE6, 0x540), (FE1, 0x540), (DRV_HD, 0xC0), (0x03E1E87C, 0x400), (0x03E1DE60, 0x400),
           (0x03E1A2E8, 0x400), (0x03E1DD20, 0x100), (0x03E1D688, 0x100), (0x03E1D9B0, 0x200), (0x03E1B114, 0x200),
           (ROM20, 0x14), (T14_ROW20 + 8, 8), (T14_ROW20 + 0x68, 8), (0x046F0320, 229 * 24), (COLTAB20, 4)] + SIDE


def side_want(h, v):
    """rt_t10 +0x12, rt_t18 / rt_t40 +0x04, +0x10, +0x18 for timing (h, v); Sony's 455 x 1320 gives the camera values."""
    return [round(h * 146 / 72), round(h * 64 / 9), v // 2 - 1, (v // 2) | (v // 2) << 16] + \
        [round(h * 64 / 9), v // 2 - 1, (v // 2) | (v // 2) << 16]


def units_of(bit):
    return [u for u in SITES if u["modes"] & bit and u["sys"] in (0, NTSC)]


def changed_bytes(units):
    return sum(1 for u in units for i in range(u["width"])
               if (u["stock"] >> 8 * i) & 0xFF != (u["target"] >> 8 * i) & 0xFF)


def expected(bit):
    img = up.stock_image()
    for u in units_of(bit):
        o = u["pa"] - PA0
        assert img[o:o + u["width"]] == u["stock"].to_bytes(u["width"], "little"), hex(u["pa"])
        img[o:o + u["width"]] = u["target"].to_bytes(u["width"], "little")
    return img


def on(vm, idx, dsq=2):
    return vm.run(vm.m["on"], (dsq, 0, idx, 0))


class TestHd120Build(unittest.TestCase):
    def test_generated_table_is_current(self):
        r = subprocess.run([sys.executable, str(t.GEN), "--check", "--variants", VARIANTS_ARG,
                            "--out", "og_avcam_sites_hd120.h"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_menu_and_build_tag(self):
        blob = t.MOD.read_bytes()
        self.assertIn(b"HD120 Test", blob)
        for opt in (b"LV +180 rows", b"LV +72 rows", b"462 +32 rows"):
            self.assertIn(opt, blob)
        self.assertIn(b"a7mods-a14y", blob)
        for other in (b"a7mods-a14x", b"a7mods-a14w", b"a7mods-a14v", b"a7mods-a14u", b"a7mods-a14t", b"a7mods-a13t", b"a7mods-a12u", b"a7mods-a13u", b"og_test_build", b"A +64 rows", b"429 +72 rows"):
            self.assertNotIn(other, blob)

    def test_table(self):
        avcam = up.inputs()[0]
        for idx, (bit, rows, timing, name, n) in VARIANTS.items():
            us = units_of(bit)
            with self.subTest(variant=name):
                self.assertEqual(len(us), n + 1)                          # own units + the shared CalcRC byte
                rc = [u for u in us if u["cls"] == 5]
                self.assertEqual([(u["pa"], u["stock"], u["target"]) for u in rc], [(TBB0, 0x14, RC_BYTE[bit])])
                own = {u["pa"]: u for u in us if u["cls"] != 5}
                for u in own.values():
                    if u["cls"] not in (2, 3):
                        o = u["pa"] - PA0
                        self.assertEqual(avcam[o:o + u["width"]], u["stock"].to_bytes(u["width"], "little"))
                    self.assertTrue(any(a <= u["pa"] and u["pa"] + u["width"] <= a + ln for a, ln in ALLOWED),
                                    f"{u['name']} {u['pa']:#x} outside the 120p sites")
                    for f in t.FORBIDDEN:
                        self.assertFalse(u["pa"] < f - 0x60000000 + 4 and f - 0x60000000 < u["pa"] + u["width"])
                    for v in SITES:
                        if not v["modes"] & FHD_ALL:
                            self.assertFalse(v["pa"] < u["pa"] + u["width"] and u["pa"] < v["pa"] + v["width"],
                                             f"{u['name']} overlaps {v['name']}")
                # never the 60p-only or 24p-only sites
                for pa in (D14_PA, ROM18 + 0xC, ROM18 + 0x10, ROM19 + 0xC, ROM19 + 0x10):
                    self.assertNotIn(pa, own)
                for blk, ln in ((FE12, 0x540), (TRS, 0x200), (PORT5, 12), (PORT9, 12)):
                    self.assertFalse([p for p in own if blk <= p < blk + ln], hex(blk))
                # receiver lines and the stripes
                self.assertEqual((own[RCV_LINES]["stock"] & 0xFFFF, own[RCV_LINES]["target"] & 0xFFFF),
                                 (1229, 1229 + rows))
                v_total = timing[1] if timing else 1320
                self.assertGreaterEqual(v_total - (1229 + rows), 17)    # Sony's smallest blank is 16
                self.assertEqual(rows % 4, 0)
                for rec in (FE6, FE1):
                    fe = {p - rec: u for p, u in own.items() if rec <= p < rec + 0x540}
                    self.assertEqual(fe[0x000]["target"] >> 16, 1146 + rows)
                    self.assertEqual(fe[0x20C]["target"], round(4096 * (1136 + rows) / 1136) << 16 | 4096)
                    halves = 0
                    for off, u in fe.items():
                        for sh in (0, 16):
                            s, g = (u["stock"] >> sh) & 0xFFFF, (u["target"] >> sh) & 0xFFFF
                            o = off + sh // 8
                            if s == g:
                                continue
                            halves += 1
                            if o == 0x20E:
                                continue
                            want = rows // 2 if o in HALF_FIELDS else rows // 4 if o in QUARTER_FIELDS else rows
                            self.assertEqual(g - s, want, hex(o))
                    self.assertEqual(halves, 65)                         # R726's 64 stripe fields + the V step
                    for o in (0x3E, 0x218, 0x242, 0x3E6, 0x432):         # the 26 a14t / a14u kept: raised now
                        u = fe[o & ~3]
                        sh = 8 * (o & 3)
                        self.assertEqual(((u["target"] >> sh) & 0xFFFF) - ((u["stock"] >> sh) & 0xFFFF), rows, hex(o))
                    for o in QUARTER_FIELDS:
                        self.assertEqual((fe[o]["stock"] & 0xFFFF, fe[o]["target"] & 0xFFFF), (284, 284 + rows // 4))
                    for o in AFTER_SCALER:
                        u = fe.get(o & ~3)
                        sh = 8 * (o & 3)
                        self.assertTrue(u is None or (u["stock"] >> sh) & 0xFFFF == (u["target"] >> sh) & 0xFFFF,
                                        hex(o))
                    self.assertEqual(fe[0x1E4]["target"] & 0xFFFF, 583 + rows // 2)
                    self.assertEqual(fe[0x1EC]["target"] & 0xFFFF, 567 + rows // 2)
                # timing
                tw = [ROM20, ROM20 + 4, ROM20 + 0xC, ROM20 + 0x10, T14_ROW20 + 8, T14_ROW20 + 0xC,
                      T14_ROW20 + 0x68, T14_ROW20 + 0x6C]
                if timing is None:
                    for pa in tw:
                        self.assertNotIn(pa, own)
                else:
                    h, v = timing
                    self.assertEqual(h * v, 455 * 1320)                 # exact 119.88 Hz frame
                    for pa, st, tg in zip(tw, [455, 1320] * 4, [h, v] * 4):
                        self.assertEqual((own[pa]["stock"], own[pa]["target"], own[pa]["width"]), (st, tg, 4), hex(pa))
                        self.assertEqual(own[pa]["cls"], 2 if pa >= T14_ROW20 else 0)
                        self.assertEqual(own[pa]["sys"], NTSC)
                    for (pa, w), st, tg in zip(SIDE, side_want(455, 1320), side_want(h, v)):
                        self.assertEqual((own[pa]["stock"], own[pa]["target"], own[pa]["width"], own[pa]["cls"],
                                          own[pa]["sys"]), (st, tg, w, 2, NTSC), hex(pa))
        # everything else in the table is the public one
        mine = [dict(u, modes=u["modes"] & ~FHD_ALL) for u in SITES if u["modes"] & ~FHD_ALL]
        self.assertEqual(sorted((u["pa"], u["target"], u["modes"] & ~0x440) for u in t.SITES if u["modes"] & ~0x440),   # a14z: public FHD + FHD120
                         sorted((u["pa"], u["target"], u["modes"]) for u in mine))

    def test_live_view_readout(self):
        """LV180 / LV72: column 19 := column 5 with count 658 / 604, mode 20's column word 17 -> 19, column 17 never
        written; H462: the column-17 window rule, column 19 and the column word untouched. Same row layout as Sony's
        copy routine 0x637B280C: pointer + 20 column bytes, stride 24, ends at the zero pointer."""
        avcam = up.inputs()[0]
        u8 = lambda pa: avcam[pa - PA0]
        u32 = lambda pa: struct.unpack_from("<I", avcam, pa - PA0)[0]
        rows = []
        pa = REGLIST
        while u32(pa):
            rows.append(pa)
            pa += 24
        self.assertEqual(len(rows), 229)
        self.assertEqual(u32(COLTAB20), 17)
        self.assertNotIn(19, [u32(0x03E20220 + 8 * n) for n in range(47)])
        col5 = [u8(r + 4 + 5) for r in rows]
        for bit, rows_x, timing, name, n in VARIANTS.values():
            with self.subTest(variant=name):
                img = expected(bit)
                g8 = lambda pa: img[pa - PA0]
                g32 = lambda pa: struct.unpack_from("<I", img, pa - PA0)[0]
                c17 = [g8(r + 4 + 17) for r in rows]
                c19 = [g8(r + 4 + 19) for r in rows]
                others = [bytes(img[r - PA0:r - PA0 + 21]) == bytes(avcam[r - PA0:r - PA0 + 21]) for r in rows]
                self.assertTrue(all(others))                    # pointer and columns 0..16 untouched
                if bit in LV_BITS:
                    count = (1229 + rows_x - 94 + 1) // 2
                    want = list(col5)
                    i24 = [i for i, r in enumerate(rows) if struct.unpack_from("<H", avcam, u32(r) - 0x60000000 - 2 - PA0)[0] == 0x0024][0]
                    want[i24], want[i24 + 1] = count & 0xFF, count >> 8
                    self.assertEqual(c19, want)
                    self.assertEqual(2 * count + 94, 1229 + rows_x + 1)
                    self.assertEqual(c17, [u8(r + 4 + 17) for r in rows])
                    self.assertEqual(g32(COLTAB20), 19)
                else:
                    self.assertEqual(c19, [0] * 229)
                    self.assertEqual(g32(COLTAB20), 17)
                    self.assertNotEqual(c17, [u8(r + 4 + 17) for r in rows])

    def test_each_variant_apply_restore_exact(self):
        for idx, (bit, rows, timing, name, n) in VARIANTS.items():
            with self.subTest(variant=name):
                img = up.stock_image()
                vm = Cam(img, fmt=1, fps=4, stills=False, pb=1)
                log = on(vm, idx)
                self.assertIn(f"OG_ON rsn=1 mode={name} ", log)
                self.assertIn(" build=a7mods-a14y", log)
                self.assertIn(" setting=hd120", log)
                self.assertIn(" row20 t14=46,0,455,1320,455,1320 rt10=923,1,24 rt18=3236,00000293,02940294,2135"
                              "467 rt40=3236,00000293,02940294,2135467", log)
                self.assertIn(" lockout sixk=stock f120=stock g3c=00", log)
                us = units_of(bit)
                self.assertIn(f"final_rb=ok units={len(us)} bytes={changed_bytes(us)}", log)
                self.assertIn(" st=ok", log)
                self.assertIn(" NEXT: movie mode in XAVC S HD 120p only", log)
                want = expected(bit)
                self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
                self.assertEqual(img[TBB0 - PA0], RC_BYTE[bit])
                if timing:
                    o = T14_ROW20 - PA0
                    self.assertEqual(struct.unpack_from("<II", img, o + 8), timing)
                    self.assertEqual(struct.unpack_from("<II", img, o + 0x68), timing)
                    self.assertEqual(struct.unpack_from("<IIIII", img, ROM20 - PA0), (*timing, 0, *timing))
                    got = [int.from_bytes(img[pa - PA0:pa - PA0 + w], "little") for pa, w in SIDE]
                    self.assertEqual(got, side_want(*timing))
                    self.assertEqual(struct.unpack_from("<I", img, RT18_ROW20 - PA0 + 0x24)[0], 2135467)  # period kept
                log = vm.run(vm.m["off"], (2, 0, idx, 0), reason=0)
                self.assertIn(f"units restored={len(us)} stock=0 skipped=0 err=0", log)
                self.assertTrue(img == up.stock_image(), up.first_diff(bytes(img), bytes(up.stock_image())))

    def test_switch_variant_restores_first(self):
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=4, stills=False, pb=1)
        self.assertIn(" st=ok", on(vm, 0))
        log = on(vm, 2)
        self.assertIn(f"units restored={len(units_of(0x400))} stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=H462 ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x1000))
        self.assertIn(" st=ok_unchanged", on(vm, 2))
        log = on(vm, 1)
        self.assertIn(f"units restored={len(units_of(0x1000))} stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=LV72 ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x40))

    def test_boot_built_row20_mismatch_refuses(self):
        """Any boot-built row-20 word (T14 pairs, rt_t10 +0x12, rt_t18 / rt_t40 +0x04 / +0x10 / +0x18) not at the value
        the camera showed: every variant refuses, nothing written; the read-only row-20 log shows the values found."""
        cases = [(T14_ROW20 + off, struct.pack("<I", val), str(val))
                 for off, val in ((0x08, 454), (0x0C, 1321), (0x68, 910), (0x6C, 1154))]
        cases += [(RT10_ROW20 + 0x12, struct.pack("<H", 922), "rt10=922,"),
                  (RT18_ROW20 + 4, struct.pack("<I", 3235), "rt18=3235,"),
                  (RT40_ROW20 + 0x10, struct.pack("<H", 660), "rt40=3236,00000294,"),
                  (RT18_ROW20 + 0x18, struct.pack("<I", 0x02940295), ",02940295,")]
        for pa, raw, shown in cases:
            for idx in (0, 1, 2):
                with self.subTest(pa=hex(pa), variant=idx):
                    img = up.stock_image()
                    img[pa - PA0:pa - PA0 + len(raw)] = raw
                    snap = bytes(img)
                    vm = Cam(img, fmt=1, fps=4, stills=False, pb=1)
                    log = on(vm, idx)
                    self.assertIn(" row20 t14=46,0,", log)
                    self.assertIn(shown, log)
                    self.assertIn("st=refused_not_stock nothing_written", log)
                    self.assertEqual(bytes(img), snap)

    def test_leftovers_of_another_variant_refuse(self):
        img = expected(0x40)
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=4, stills=False, pb=1)
        log = on(vm, 2)
        self.assertIn(" mode=H462 ", log)
        self.assertNotIn(" st=ok", log)
        self.assertEqual(bytes(img), snap)

    def test_4k24_is_r726(self):
        img = up.stock_image()
        vm = Cam(img, fmt=6, fps=3)
        log = on(vm, 1)
        self.assertIn(" mode=R726 ", log)
        self.assertIn(" setting=4k24", log)
        self.assertIn(" st=ok", log)
        want = t.expected("R726", dsq=False)
        for pa, ln in ((T14_ROW20, 0x70), (RT10_ROW20, 0x28), (RT18_ROW20, 0x28), (RT40_ROW20, 0x28)):
            o = pa - PA0                                   # the 120p boot values of this image stay as they are
            want[o:o + ln] = img[o:o + ln]
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))

    def test_hd120_with_6k_on_refuses(self):
        img = t.six_on(up.stock_image())
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=4)
        log = on(vm, 0)
        self.assertIn(" mode=LV180 ", log)
        self.assertIn("st=refused_6k_on", log)
        self.assertEqual(bytes(img), snap)

    def test_hd120_with_face_track_120p_on_refuses(self):
        img = up.stock_image()
        for pa, b in t.F120:
            img[pa - PA0:pa - PA0 + len(b)] = b
        snap = bytes(img)
        for idx in (0, 1, 2):
            with self.subTest(variant=idx):
                vm = Cam(img, fmt=1, fps=4)
                log = on(vm, idx)
                self.assertIn("st=refused_face120p_on", log)
                self.assertEqual(bytes(img), snap)

    def test_other_record_settings_refuse(self):
        for fmt, fps in ((1, 3), (1, 2), (1, 0), (6, 2), (6, 0)):   # HD 24p / 30p / 60p, 4K 30p / 60p
            with self.subTest(fmt=fmt, fps=fps):
                img = up.stock_image()
                vm = Cam(img, fmt=fmt, fps=fps)
                log = on(vm, 2)
                # HD 24p takes the public route (R726 through 6K), which needs 6K ON: refused here too
                self.assertIn("refused_hd24_needs_6k" if (fmt, fps) == (1, 3) else "st=refused_record_setting", log)
                self.assertNotIn(" mode=H462 ", log)
                self.assertTrue(img == up.stock_image())

    def test_no_tag_at_120p(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=4)
        self.assertIn(" st=ok", on(vm, 2))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1080 << 16)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)


if __name__ == "__main__":
    unittest.main()
