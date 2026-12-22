#!/usr/bin/env python3
"""Unicorn tests of the HD 24p TEST build (build_rowtest/OpenGate7M3.mod, build_opengate_7m3.py --rowtest), a12t.

The test build adds a third menu item, "HD Test" (+4 | +12 | +16 spare). With XAVC S HD 24p at ON (6K OFF) Open Gate
applies one variant (tables og_avcam_sites_rowtest.h from gen_og_fhd.py --variants): +4 rows, +12 rows, or +16 rows
with 48 spare core lines (timing row 19 V2 and the DFE transfer pair 0xFC0A1520 / 0xFC0A1564); the defect-mask origin
stays stock in all three. With XAVC S 4K 24p it applies R726 as in the public build. Never packaged in the final pack.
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
VARIANTS = {0: (0x400, 4, "HD4", 105), 1: (0x40, 12, "HD12", 105), 2: (0x1000, 16, "HD16v", 105)}
SPARE = {0: 0, 1: 0, 2: 48}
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
                            "0x400:4d:HD4,0x40:12d:HD12,0x1000:16dv48:HD16v",
                            "--out", "og_avcam_sites_rowtest.h"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_menu_and_build_tag(self):
        blob = t.MOD.read_bytes()
        self.assertIn(b"HD Test", blob)
        for opt in (b"+4", b"+12", b"+16 spare"):
            self.assertIn(opt, blob)
        self.assertIn(b"a7mods-a12t", blob)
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
        for idx in VARIANTS:
            self.assertNotIn(D14_PA, own[idx])                            # origin kept at stock everywhere
            self.assertEqual(set(own[idx]), set(own[2]))                  # same sites, different values
        rows = {idx: VARIANTS[idx][1] for idx in VARIANTS}
        for idx in VARIANTS:                                              # core frame / transfer pair follow
            v2 = 1154 + rows[idx] + SPARE[idx]
            self.assertEqual(own[idx][0x03E21130]["target"], v2)           # ROM timing row 19 V2
            self.assertEqual(own[idx][0x04200954]["target"], v2)           # boot-built copy
            self.assertEqual(own[idx][0x03E1C24C]["target"], 909 << 16 | (v2 - 1))   # 0xFC0A1520
            self.assertEqual(own[idx][0x03E1C2C4]["target"], (v2 - 1) << 16)         # 0xFC0A1564
            self.assertEqual(own[idx][0x03E0E218]["target"] >> 16, 0x47A + rows[idx])   # FE height: rows only
        # everything else in the table is the public one
        pub = [u for u in t.SITES if not u["modes"] & 0x40]
        mine = [dict(u, modes=u["modes"] & ~FHD_ALL) for u in SITES if u["modes"] & ~FHD_ALL]
        self.assertEqual(sorted((u["pa"], u["target"], u["modes"] & ~0x40) for u in t.SITES if u["modes"] & ~0x40),
                         sorted((u["pa"], u["target"], u["modes"]) for u in mine))
        self.assertTrue(pub)

    def test_each_variant_apply_restore_exact(self):
        for idx, (bit, rows, name, n) in VARIANTS.items():
            with self.subTest(rows=rows):
                img = up.stock_image()
                vm = Cam(img, fmt=1, fps=3, stills=False, pb=1)
                log = on(vm, idx)
                self.assertIn(f"OG_ON rsn=1 mode={name} ", log)
                self.assertIn(" build=a7mods-a12t", log)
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
        self.assertIn(" mode=HD12 ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x40))
        log = on(vm, 1)
        self.assertIn(" st=ok_unchanged", log)
        log = on(vm, 2)
        self.assertIn(" mode=HD16v ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x1000))

    def test_leftovers_of_another_variant_refuse(self):
        img = expected(0x40)                                             # +16 D14 bytes left, fresh mod state
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=3, stills=False, pb=1)
        log = on(vm, 0)
        self.assertIn(" mode=HD4 ", log)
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
        self.assertIn(" mode=HD4 ", log)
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
