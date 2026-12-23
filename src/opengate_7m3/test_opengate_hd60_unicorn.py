#!/usr/bin/env python3
"""Unicorn tests of the HD 60p TEST build (build_hd60/OpenGate7M3.mod, build_opengate_7m3.py --hd60), a13t.

The test build adds a third menu item, "HD60 Test" (+128 rows | Full P860 | Full P800). With XAVC S HD 60p at ON (6K
OFF) Open Gate applies one variant (tables og_avcam_sites_hd60.h from gen_og_fhd.py --variants ...pP):
  +128 rows = the a12u "fix" recipe at +128 rows, D14 stock, transfer pace kept at 910 (97.1 % of the 60p frame);
  Full P860 = the a12u "Full fixed" recipe (+208 rows, 3:2) with transfer pace / H2 860 (97.5 %);
  Full P800 = the same at pace 800 (90.7 %).
HD 60p (timing row 18, drive 0x05) shares the transfer list with HD 24p (row 19): every variant writes both rows'
V2 (ROM + boot-built twin); the pace variants also both rows' H2 and the two derived bytes round(24 * H2 / 455).
The lead word 0xFC0A1524 stays at stock, as in R726 (camera-proven at pace 726 with the 4K lead kept).
With XAVC S 4K 24p it applies R726 as in the public build. Never packaged in the final pack.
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
t.MOD = HERE / "build_hd60" / "OpenGate7M3.mod"
t.SYMS = json.loads((HERE / "build_hd60" / "symbols.json").read_text())
up, PA0, NTSC = t.up, t.PA0, t.NTSC
Cam, HookCam = t.Cam, t.HookCam
VARIANTS_ARG = "0x400:128dfp910:60p128,0x40:208fp860:60F860,0x1000:208fp800:60F800"

# Boot-built values the 60p variants check as stock (the upstream image holds only the rows of its own modes):
# T14 row 18 twin = ROM row 18 (910, 1154); derived bytes rows 18 / 19 = round(24 * 910 / 455) = 48.
T14_ROW18_PA, DRV18_PA, DRV19_PA = 0x042008D8, 0x0420198C, 0x042019BC
_IMG = up.stock_image


def stock_image_hd60(sys_=up.NTSC):
    img = _IMG(sys_)
    if sys_ == up.NTSC:
        img[T14_ROW18_PA - PA0:T14_ROW18_PA - PA0 + 8] = struct.pack("<II", 910, 1154)
        img[DRV18_PA - PA0] = 48
        img[DRV19_PA - PA0] = 48
    return img


up.stock_image = stock_image_hd60

SITES = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), sys=int(s_), modes=int(m, 16),
              cls=int(k), name=n.strip())
         for a, b, c, w, s_, m, k, n in re.findall(t._UNIT_RE, (HERE / "og_avcam_sites_hd60.h").read_text())]
# menu index -> (mode bit, rows, pace, log name, own units)
VARIANTS = {0: (0x400, 128, 910, "60p128", 85), 1: (0x40, 208, 860, "60F860", 92), 2: (0x1000, 208, 800, "60F800", 92)}
FE_HD_PA = 0x03E0E218
FE_OUT_WORDS = (0x03C, 0x044, 0x04C, 0x080, 0x088, 0x090, 0x218, 0x220, 0x228, 0x22C, 0x230, 0x240, 0x250, 0x254,
                0x3B8, 0x3C0, 0x3C8, 0x3CC, 0x3E4, 0x3F4, 0x3FC, 0x404, 0x408, 0x40C, 0x424, 0x430)
D14_PA = 0x03E1A39C
TRS_PA, LEAD_PA, TRS_LINES_PA = 0x03E1C24C, 0x03E1C254, 0x03E1C2C4
ROM18, ROM19 = 0x03E21108, 0x03E21120          # {H, V, 0, H2, V2, 0}
T14_ROW19_PA = 0x04200950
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


def on(vm, idx, dsq=2):
    return vm.run(vm.m["on"], (dsq, 0, idx, 0))


class TestHd60Build(unittest.TestCase):
    def test_generated_table_is_current(self):
        r = subprocess.run([sys.executable, str(t.GEN), "--check", "--variants", VARIANTS_ARG,
                            "--out", "og_avcam_sites_hd60.h"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_menu_and_build_tag(self):
        blob = t.MOD.read_bytes()
        self.assertIn(b"HD60 Test", blob)
        for opt in (b"+128 rows", b"Full P860", b"Full P800"):
            self.assertIn(opt, blob)
        self.assertIn(b"a7mods-a13t", blob)
        self.assertNotIn(b"a7mods-a12u", blob)
        self.assertNotIn(b"og_test_build", blob)

    def test_table(self):
        avcam = up.inputs()[0]
        own = {}
        for idx, (bit, rows, pace, name, n) in VARIANTS.items():
            us = units_of(bit)
            with self.subTest(variant=name):
                self.assertEqual(len(us), n + 1)                         # own units + the shared CalcRC byte
                self.assertEqual(len([u for u in us if u["cls"] == 5]), 1)
                for u in us:
                    if u["cls"] not in (2, 3):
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
        for idx, (bit, rows, pace, name, n) in VARIANTS.items():
            o = own[idx]
            v2 = 1154 + rows
            with self.subTest(variant=name):
                self.assertLessEqual(pace * v2, 0.98 * 455 * 2640)                  # inside the 59.94 Hz frame
                for pa in (ROM18 + 0x10, ROM19 + 0x10, T14_ROW18_PA + 4, T14_ROW19_PA + 4):
                    self.assertEqual((o[pa]["stock"], o[pa]["target"]), (1154, v2), hex(pa))
                self.assertEqual(o[TRS_PA]["target"], (pace - 1) << 16 | (v2 - 1))    # 0xFC0A1520
                self.assertEqual(o[TRS_LINES_PA]["target"], (v2 - 1) << 16)           # 0xFC0A1564
                self.assertNotIn(LEAD_PA, o)                                          # lead kept (R726)
                h2 = [ROM18 + 0xC, ROM19 + 0xC, T14_ROW18_PA, T14_ROW19_PA]
                drv = [DRV18_PA, DRV19_PA]
                if pace == 910:
                    for pa in h2 + drv:
                        self.assertNotIn(pa, o)
                else:
                    for pa in h2:
                        self.assertEqual((o[pa]["stock"], o[pa]["target"]), (910, pace), hex(pa))
                    for pa in drv:
                        self.assertEqual((o[pa]["width"], o[pa]["cls"], o[pa]["stock"], o[pa]["target"]),
                                         (1, 3, 48, round(24 * pace / 455)))
                for pa in (T14_ROW18_PA, T14_ROW18_PA + 4, T14_ROW19_PA, T14_ROW19_PA + 4):
                    if pa in o:
                        self.assertEqual(o[pa]["cls"], 2)
                fe = {pa - FE_HD_PA: u for pa, u in o.items() if FE_HD_PA <= pa < FE_HD_PA + 0x540}
                for w in FE_OUT_WORDS:                                                # output keeps 1136 rows
                    self.assertNotIn(w, fe)
                self.assertEqual(fe[0x000]["target"] >> 16, 1146 + rows)
                self.assertEqual(fe[0x200]["target"], (1136 + rows) << 16 | 2016)
                self.assertEqual(fe[0x20C]["target"], round(4096 * (1136 + rows) / 1136) << 16 | 4096)
        self.assertNotIn(D14_PA, own[0])                                    # +128: defect-mask origin at stock
        self.assertEqual(own[1][D14_PA]["target"], 0x00000101)              # full: the a12u origin
        self.assertEqual(own[2][D14_PA]["target"], 0x00000101)
        self.assertEqual(round(24 * 860 / 455), 45)
        self.assertEqual(round(24 * 800 / 455), 42)
        # the full variants are the camera-tested a12u "Full fixed" units, plus only the 60p timing / pace words
        rt = [dict(pa=int(a, 16), target=int(c, 16), modes=int(m, 16), cls=int(k))
              for a, b, c, w, s_, m, k, nm in re.findall(t._UNIT_RE, (HERE / "og_avcam_sites_rowtest.h").read_text())]
        a12u = {u["pa"]: u["target"] for u in rt if u["modes"] & 0x40 and u["cls"] != 5}   # camera-tested Full fixed
        self.assertEqual(len(a12u), 84)
        extra = {ROM18 + 0xC, ROM18 + 0x10, ROM19 + 0xC, T14_ROW18_PA, T14_ROW18_PA + 4, T14_ROW19_PA,
                 DRV18_PA, DRV19_PA}
        for idx in (1, 2):
            mine = {pa: u["target"] for pa, u in own[idx].items()}
            self.assertEqual(set(mine) - set(a12u), extra)
            self.assertEqual(set(a12u) - set(mine), set())
            for pa, tg in a12u.items():
                if pa != TRS_PA:                                  # the transfer word also carries the pace
                    self.assertEqual(mine[pa], tg, hex(pa))
            self.assertEqual(mine[TRS_PA] & 0xFFFF, a12u[TRS_PA] & 0xFFFF)
        # everything else in the table is the public one
        mine = [dict(u, modes=u["modes"] & ~FHD_ALL) for u in SITES if u["modes"] & ~FHD_ALL]
        self.assertEqual(sorted((u["pa"], u["target"], u["modes"] & ~0x440) for u in t.SITES if u["modes"] & ~0x440),   # a14z: public FHD + FHD120
                         sorted((u["pa"], u["target"], u["modes"]) for u in mine))

    def test_each_variant_apply_restore_exact(self):
        for idx, (bit, rows, pace, name, n) in VARIANTS.items():
            with self.subTest(variant=name):
                img = up.stock_image()
                vm = Cam(img, fmt=1, fps=0, stills=False, pb=1)
                log = on(vm, idx)
                self.assertIn(f"OG_ON rsn=1 mode={name} ", log)
                self.assertIn(" build=a7mods-a13t", log)
                self.assertIn(" setting=hd60", log)
                self.assertNotIn("via=6k", log)
                self.assertIn(" fhd row19=910,1154 row18=910,1154 drv18,19=48,48", log)
                self.assertIn(" lockout sixk=stock f120=stock g3c=00", log)
                us = units_of(bit)
                self.assertIn(f"final_rb=ok units={len(us)} bytes={changed_bytes(us)}", log)
                self.assertIn(" st=ok", log)
                self.assertIn(" NEXT: movie mode in XAVC S HD 60p only.", log)
                want = expected(bit)
                self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
                log = vm.run(vm.m["off"], (2, 0, idx, 0), reason=0)
                self.assertIn(f"units restored={len(us)} stock=0 skipped=0 err=0", log)
                self.assertTrue(img == up.stock_image(), up.first_diff(bytes(img), bytes(up.stock_image())))

    def test_switch_variant_restores_first(self):
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=0, stills=False, pb=1)
        self.assertIn(" st=ok", on(vm, 0))
        log = on(vm, 2)
        self.assertIn(f"units restored={len(units_of(0x400))} stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=60F800 ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x1000))
        self.assertIn(" st=ok_unchanged", on(vm, 2))
        log = on(vm, 1)
        self.assertIn(" mode=60F860 ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected(0x40))

    def test_boot_built_mismatch_refuses(self):
        """A derived byte or a row-18 twin that is not the expected boot value refuses before any store."""
        for pa, val in ((DRV18_PA, 47), (DRV19_PA, 0), (T14_ROW18_PA + 4, 1155)):
            for idx in (0, 1, 2):
                with self.subTest(pa=hex(pa), variant=idx):
                    img = up.stock_image()
                    if pa in (DRV18_PA, DRV19_PA):
                        img[pa - PA0] = val
                    else:
                        img[pa - PA0:pa - PA0 + 4] = struct.pack("<I", val)
                    snap = bytes(img)
                    vm = Cam(img, fmt=1, fps=0, stills=False, pb=1)
                    log = on(vm, idx)
                    self.assertIn("st=refused_not_stock nothing_written", log)
                    self.assertEqual(bytes(img), snap)

    def test_leftovers_of_another_variant_refuse(self):
        img = expected(0x40)
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=0, stills=False, pb=1)
        log = on(vm, 2)
        self.assertIn(" mode=60F800 ", log)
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
        for pa in (T14_ROW18_PA, DRV18_PA, DRV19_PA):          # the 60p boot values of this image stay as they are
            o = pa - PA0
            want[o:o + (8 if pa == T14_ROW18_PA else 1)] = img[o:o + (8 if pa == T14_ROW18_PA else 1)]
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))

    def test_hd60_with_6k_on_refuses(self):
        img = t.six_on(up.stock_image())
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=0)
        log = on(vm, 0)
        self.assertIn(" mode=60p128 ", log)
        self.assertIn("st=refused_6k_on", log)
        self.assertEqual(bytes(img), snap)

    def test_other_record_settings_refuse(self):
        for fmt, fps in ((1, 3), (1, 2), (1, 4), (6, 2), (6, 0)):   # HD 24p / 30p / 120p, 4K 30p / 60p
            with self.subTest(fmt=fmt, fps=fps):
                img = up.stock_image()
                vm = Cam(img, fmt=fmt, fps=fps)
                log = on(vm, 0)
                # HD 24p takes the public route (R726 through 6K), which needs 6K ON: refused here too
                self.assertIn("refused_hd24_needs_6k" if (fmt, fps) == (1, 3) else "st=refused_record_setting", log)
                self.assertNotIn(" mode=60p128 ", log)
                self.assertTrue(img == up.stock_image())

    def test_tag_hd60(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=0)
        self.assertIn(" st=ok", on(vm, 2))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)


if __name__ == "__main__":
    unittest.main()
