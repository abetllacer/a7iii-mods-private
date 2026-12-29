#!/usr/bin/env python3
"""Unicorn tests of the HD 24p TEST build (build_rowtest/OpenGate7M3.mod, build_opengate_7m3.py --rowtest), a12u.

The test build adds a third menu item, "HD Test" (+16 fixed | Full fixed | FE stock). With XAVC S HD 24p at ON (6K OFF)
Open Gate applies one variant (tables og_avcam_sites_rowtest.h from gen_og_fhd.py --variants):
  +16 fixed  = +16 rows, only the FE record 12 fields before the vertical scaler raised (gen_og_fhd.fe_class), D14 stock;
  Full fixed = +208 rows (full 3:2 height) the same way, with the a11 defect-mask origin;
  FE stock   = +16 rows on the sensor / DFE / timing with FE record 12 untouched, D14 stock.
With XAVC S 4K 24p it applies R726 as in the public build. Never packaged in the final pack.
"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # run with python -I like the main suite
import test_opengate_7m3_unicorn as t  # noqa: E402

HERE = t.HERE
t.MOD = HERE / "build_rowtest" / "OpenGate7M3.mod"
t.SYMS = json.loads((HERE / "build_rowtest" / "symbols.json").read_text())
up, PA0, NTSC = t.up, t.PA0, t.NTSC
Cam, HookCam = t.Cam, t.HookCam

SITES = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), sys=int(s_), modes=int(m, 16),
              cls=int(k), name=n.strip())
         for a, b, c, w, s_, m, k, n in re.findall(t._UNIT_RE, (HERE / "og_avcam_sites_rowtest.h").read_text())]
# menu index -> (mode bit, rows, log name, own units)
VARIANTS = {0: (0x400, 16, "HD16f", 79), 1: (0x40, 208, "HD208f", 84), 2: (0x1000, 16, "FEstk", 40)}
FE_HD_PA = 0x03E0E218                   # FE record 12 (VA 0x63E0E218)
FE_OUT_WORDS = (0x03C, 0x044, 0x04C, 0x080, 0x088, 0x090, 0x218, 0x220, 0x228, 0x22C, 0x230, 0x240, 0x250, 0x254,
                0x3B8, 0x3C0, 0x3C8, 0x3CC, 0x3E4, 0x3F4, 0x3FC, 0x404, 0x408, 0x40C, 0x424, 0x430)
# ^ words holding the 26 after-scaler fields R726's positions raised in a11-a12t (record 28 rule): never written now
D14_PA = 0x03E1A39C                     # DFE img0 list word of 0xFC0A1D14 (stock 0x006A0101)
FHD_ALL = 0x400 | 0x1000 | 0x40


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


def on(vm, rows, dsq=2):
    return vm.run(vm.m["on"], (dsq, 0, rows, 0))


class TestRowTestBuild(unittest.TestCase):
    def test_generated_table_is_current(self):
        r = subprocess.run([sys.executable, str(t.GEN), "--check", "--variants",
                            "0x400:16df:HD16f,0x40:208f:HD208f,0x1000:16ds:FEstk",
                            "--out", "og_avcam_sites_rowtest.h"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_menu_and_build_tag(self):
        blob = t.MOD.read_bytes()
        self.assertIn(b"HD Test", blob)
        for opt in (b"+16 fixed", b"Full fixed", b"FE stock"):
            self.assertIn(opt, blob)
        self.assertIn(b"a7mods-a12u", blob)
        self.assertNotIn(b"og_test_build", blob)

    def test_table(self):
        avcam = up.inputs()[0]
        own = {}
        for idx, (bit, rows, name, n) in VARIANTS.items():
            us = units_of(bit)
            with self.subTest(rows=rows):
                self.assertEqual(len(us), n + 1)                         # own units + the shared CalcRC byte
                tbb = [u for u in us if u["cls"] == 5]
                self.assertEqual(len(tbb), 1)
                self.assertTrue(tbb[0]["modes"] & 0x8000)
                for u in us:
                    if u["cls"] != 2:
                        o = u["pa"] - PA0
                        self.assertEqual(avcam[o:o + u["width"]], u["stock"].to_bytes(u["width"], "little"))
                    self.assertTrue(0x02E68000 <= u["pa"] < 0x048C6000)
                    for f in t.FORBIDDEN:
                        self.assertFalse(u["pa"] < f - 0x60000000 + 4 and f - 0x60000000 < u["pa"] + u["width"])
                    if u["cls"] != 5:
                        for v in SITES:
                            if not v["modes"] & FHD_ALL:
                                self.assertFalse(v["pa"] < u["pa"] + u["width"] and u["pa"] < v["pa"] + v["width"],
                                                 f"{u['name']} overlaps {v['name']}")
                own[idx] = {u["pa"]: u for u in us if u["cls"] != 5}
        self.assertNotIn(D14_PA, own[0])                                  # +16 fixed / FE stock: origin at stock
        self.assertNotIn(D14_PA, own[2])
        self.assertEqual(own[1][D14_PA]["target"], 0x00000101)            # full: the a11 origin
        rows = {idx: VARIANTS[idx][1] for idx in VARIANTS}
        for idx in VARIANTS:                                              # core frame / transfer pair follow
            v2 = 1154 + rows[idx]
            self.assertEqual(own[idx][0x03E21130]["target"], v2)           # ROM timing row 19 V2
            self.assertEqual(own[idx][0x04200954]["target"], v2)           # boot-built copy
            self.assertEqual(own[idx][0x03E1C24C]["target"], 909 << 16 | (v2 - 1))   # 0xFC0A1520
            self.assertEqual(own[idx][0x03E1C2C4]["target"], (v2 - 1) << 16)         # 0xFC0A1564
            fe = {pa - FE_HD_PA: u for pa, u in own[idx].items() if FE_HD_PA <= pa < FE_HD_PA + 0x540}
            for o in FE_OUT_WORDS:                                         # after the scaler: output keeps 1136
                self.assertNotIn(o, fe, f"variant {idx} writes FE +{o:#x}")
            if idx == 2:
                self.assertEqual(fe, {})                                   # FE stock
                continue
            self.assertEqual(fe[0x000]["target"] >> 16, 1146 + rows[idx])  # raw input height
            self.assertEqual(fe[0x200]["target"], (1136 + rows[idx]) << 16 | 2016)   # used input height
            self.assertEqual(fe[0x20C]["target"], round(4096 * (1136 + rows[idx]) / 1136) << 16 | 4096)  # V step
        self.assertEqual(own[1][0x03E0E218 + 0x20C]["target"] >> 16, 4846)
        # everything else in the table is the public one
        pub = [u for u in t.SITES if not u["modes"] & 0x40]
        mine = [dict(u, modes=u["modes"] & ~FHD_ALL) for u in SITES if u["modes"] & ~FHD_ALL]
        self.assertEqual(sorted((u["pa"], u["target"], u["modes"] & ~0x440) for u in t.SITES if u["modes"] & ~0x440),   # a14z: public FHD + FHD120
                         sorted((u["pa"], u["target"], u["modes"]) for u in mine))
        self.assertTrue(pub)

    def test_each_variant_apply_restore_exact(self):
        for idx, (bit, rows, name, n) in VARIANTS.items():
            with self.subTest(rows=rows):
                img = up.stock_image()
                vm = Cam(img, fmt=1, fps=3, stills=False, pb=1)
                log = on(vm, idx)
                self.assertIn(f"OG_ON rsn=1 mode={name} ", log)
                self.assertIn(" build=a7mods-a12u", log)
                self.assertIn(" setting=hd24", log)
                self.assertNotIn("via=6k", log)
                self.assertIn(" fhd row19=910,1154", log)
                self.assertIn(" lockout sixk=stock f120=stock g3c=00", log)
                us = units_of(bit)
                self.assertIn(f"final_rb=ok units={len(us)} bytes={changed_bytes(us)}", log)
                self.assertIn(" st=ok", log)
                self.assertIn(" NEXT: movie mode in XAVC S HD 24p only.", log)
                want = expected(bit)
                self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
                log = vm.run(vm.m["off"], (2, 0, idx, 0), reason=0)
                self.assertIn(f"units restored={len(us)} stock=0 skipped=0 err=0", log)
                self.assertTrue(img == up.stock_image(), up.first_diff(bytes(img), bytes(up.stock_image())))

    def test_switch_variant_restores_first(self):
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=3, stills=False, pb=1)
        self.assertIn(" st=ok", on(vm, 0))
        log = on(vm, 1)                                                  # HD Test changed, Open Gate ON again
        self.assertIn(f"units restored={len(units_of(0x400))} stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=HD208f ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x40))
        log = on(vm, 1)
        self.assertIn(" st=ok_unchanged", log)
        log = on(vm, 2)
        self.assertIn(" mode=FEstk ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x1000))

    def test_leftovers_of_another_variant_refuse(self):
        img = expected(0x40)                                             # +16 D14 bytes left, fresh mod state
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=3, stills=False, pb=1)
        log = on(vm, 0)
        self.assertIn(" mode=HD16f ", log)
        self.assertNotIn(" st=ok", log)
        self.assertEqual(bytes(img), snap)

    def test_4k24_is_r726(self):
        img = up.stock_image()
        vm = Cam(img, fmt=6, fps=3)
        log = on(vm, 1)
        self.assertIn(" mode=R726 ", log)
        self.assertIn(" setting=4k24", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == t.expected("R726", dsq=False))

    def test_hd24_with_6k_on_refuses(self):
        img = t.six_on(up.stock_image())
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=3)
        log = on(vm, 0)
        self.assertIn(" mode=HD16f ", log)
        self.assertIn(" lockout sixk=on f120=stock g3c=00 guard_ro=00 st=refused_6k_on", log)
        self.assertEqual(bytes(img), snap)

    def test_other_record_settings_refuse(self):
        for fmt, fps in ((1, 2), (1, 0), (6, 2)):
            with self.subTest(fmt=fmt, fps=fps):
                img = up.stock_image()
                vm = Cam(img, fmt=fmt, fps=fps)
                log = on(vm, 0)
                self.assertIn("st=refused_record_setting", log)
                self.assertTrue(img == up.stock_image())

    def test_tag_hd(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=3)
        self.assertIn(" st=ok", on(vm, 1))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)


if __name__ == "__main__":
    unittest.main()
