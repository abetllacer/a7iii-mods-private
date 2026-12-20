#!/usr/bin/env python3
"""Unicorn tests of the ARM build/OpenGate7M3.mod (public menu) -- the a7mods changes on top of upstream v27.

Reuses the upstream test helpers (stock 4.04 image with the boot-built rows, unit tables, ArmMachine syscall
emulation) from bionz-x-research d4d4581 tests/test_opengate_7m3_mod.py. Set:
  OG_UPSTREAM_BIONZ  checkout of AlexAzarcoya97/bionz-x-research at d4d4581 (tests/, tools/research/)
  OG_KIT_HEADER, A7M3_FW_DEV, PRISM_MODS_DIR   as the upstream tests need them
Covers: R726/R731/R739/A3rL17 apply byte-exact and restore to stock; guard byte never written; lifecycle gate
(movie mode, recording, unknown isMovieRecording, Record Setting, libbackup missing) refuses with nothing written;
6K / Face Track 120p / G+0x3c lockouts; Pro 422 Advanced 4K rows held -> apply + restore without touching them;
a foreign byte next to them still refuses; OFF in movie keeps the mode held, ON+OFF in stills restores; Probe
stores nothing; cfg writes nothing; forbidden addresses never written.
"""
import json
import os
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UP = Path(os.environ.get("OG_UPSTREAM_BIONZ", ""))
sys.path.insert(0, str(UP))
import tests.test_opengate_7m3_mod as up  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
import unicorn.arm_const as A  # noqa: E402

_UP_PARSE = up.parse_mod


def parse_mod_any(blob):
    """a3: the public build has no SMNU trailer; upstream's parser assumes one."""
    magic, ver, _flags, _name, code_sz, _fnv, bss, on_off, off_off, nhooks = struct.unpack_from("<III32s6I", blob, 0)
    if blob.find(b"SMNU", 68 + code_sz) > 0:
        return _UP_PARSE(blob)
    assert magic == 0x444F4D53 and ver == 2 and nhooks == 0
    return {"code": blob[68:68 + code_sz], "bss": bss, "on": on_off, "off": off_off, "cfg": 0, "bss_off": None,
            "items": [], "has_reloc": blob.find(b"RLC1", 68 + code_sz) > 0}


up.parse_mod = parse_mod_any       # ArmMachine looks parse_mod up in its module at call time

MOD = HERE / "build" / "OpenGate7M3.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
PA0, NTSC = up.PA0, up.NTSC
ISREC = 0x14659DB2                      # viewUnified2 at its reference base: the RLC1 word needs no bias
ISREC_FP = bytes.fromhex("80b5162200af0323bde8804071f60dbb")
ISPB = 0x1465B584                       # WrapperSettingUtil::isPlaybackOpen at the same reference base
ISPB_FP = bytes.fromhex("80b500af6df694ed40280bd003dc1028")
LB_BASE = 0x05000000                    # libbackup.so text (test layout)
LB_DSIZE, LB_READ = 0x1174, 0x1204
FP_DSIZE = bytes.fromhex("80b584b002af07f108034ff0ff32074943f8042d01320090")
FP_READ = bytes.fromhex("80b584b002af07f108034ff0ff3243f8042d04328de80300")
STILLS = ("40000000-40096000 rw-s 22a80000 00:05 2 /dev/stream\n"
          "40100000-40196000 rw-s 22b16000 00:05 2 /dev/stream\n")
GUARD_PA = 0x0433CD5E
SIXK_PA, G3C_PA = 0x03957624, 0x0433CCAC
F120 = [(0x03B2F67E, bytes([0x4F, 0xF0, 0x01, 0x00]))]
FORBIDDEN = [0x6433CCAC, 0x635D6106, 0x63957D66, 0x63957FE2, 0x63957624, 0x63689922]
MODES = {"R726": 0, "R731": 1, "R739": 2, "A3rL17": 3, "P": 4}
# Pro 422 Advanced 4K 24p 200M row (avc 6 B) -- a non-stock value inside the coordinated bytes
P4A_4K24_AVC = (0x03E34209, bytes.fromhex("7a3302010406"))


class Cam(up.ArmMachine):
    def __init__(self, img, stills=True, rec=0, isrec_fp=True, fmt=6, fps=3, backup=True, pb=0, ispb_fp=True):
        super().__init__(MOD.read_bytes(), img, None)
        assert SYMS["symbols"]["__smod_bss"] == len(self.m["code"]), "bss must follow code"
        self.stills, self.rec, self.fmt, self.fps, self.backup, self.pb = stills, rec, fmt, fps, backup, pb
        mu = self.mu
        mu.mem_map(ISREC & ~0xFFF, 0x2000)
        mu.mem_write(ISREC, ISREC_FP if isrec_fp else b"\x70\x47" * 8)
        mu.mem_map(ISPB & ~0xFFF, 0x1000)
        mu.mem_write(ISPB, ISPB_FP if ispb_fp else b"\x70\x47" * 8)
        mu.mem_map(LB_BASE, 0x2000)
        mu.mem_write(LB_BASE + LB_DSIZE, FP_DSIZE)
        mu.mem_write(LB_BASE + LB_READ, FP_READ)
        mu.hook_add(UC_HOOK_CODE, self._isrec, begin=ISREC, end=ISREC + 1)
        mu.hook_add(UC_HOOK_CODE, self._ispb, begin=ISPB, end=ISPB + 1)
        mu.hook_add(UC_HOOK_CODE, self._bread, begin=LB_BASE + LB_READ, end=LB_BASE + LB_READ + 1)
        self.isrec_calls = 0
        self.ispb_calls = 0
        self.bread = []

    def _ret(self, mu, r0):
        mu.reg_write(A.UC_ARM_REG_R0, r0)
        mu.reg_write(A.UC_ARM_REG_PC, mu.reg_read(A.UC_ARM_REG_LR))

    def _isrec(self, mu, addr, size, ud):
        self.isrec_calls += 1
        self._ret(mu, self.rec)

    def _ispb(self, mu, addr, size, ud):
        self.ispb_calls += 1
        self._ret(mu, self.pb)

    def _bread(self, mu, addr, size, ud):
        bid, buf = mu.reg_read(A.UC_ARM_REG_R0), mu.reg_read(A.UC_ARM_REG_R1)
        self.bread.append(bid)
        val = {0x01070C9C: self.fmt, 0x01070C9A: self.fps}.get(bid)
        if val is None:
            self._ret(mu, 0)
            return
        mu.mem_write(buf, bytes([val]))
        self._ret(mu, 1)

    def _svc(self, mu, i, ud):
        nr = mu.reg_read(A.UC_ARM_REG_R7)
        if nr == 5:
            path = bytes(mu.mem_read(mu.reg_read(A.UC_ARM_REG_R0), 64)).split(b"\0", 1)[0].decode()
            if path == "/proc/self/maps":
                txt = "00008000-00100000 r-xp 00000000 1f:00 1 /usr/bin/im.elf\n"
                if self.backup:
                    txt += f"{LB_BASE:08x}-{LB_BASE + 0x2000:08x} r-xp 00000000 1f:00 7 /usr/lib/libbackup.so\n"
                if self.stills:
                    txt += STILLS
                txt += "4a000000-4a096000 rw-s fe33a000 00:05 3 /dev/mem\n"
                fd = 3 + len(self.fds)
                while fd in self.fds:
                    fd += 1
                self.fds[fd] = [path, txt.encode(), 0]
                mu.reg_write(A.UC_ARM_REG_R0, fd)
                return
        super()._svc(mu, i, ud)


def cfg(mode):
    return (MODES[mode], 0, 0, 0)


def writes_outside(img_before, img_after, allowed):
    return [PA0 + i for i in range(len(img_before)) if img_before[i] != img_after[i] and PA0 + i not in allowed]


def unit_bytes(mode):
    s = set()
    for u in up.units_of(mode, NTSC):
        s.update(range(u["pa"], u["pa"] + u["width"]))
    return s


def expected(mode):
    img = up.stock_image()
    for u in up.units_of(mode, NTSC):
        o = u["pa"] - PA0
        img[o:o + u["width"]] = u["target"].to_bytes(u["width"], "little")
    return img


class TestOpenGateA7Mods(unittest.TestCase):
    def test_header_and_menu(self):
        blob = MOD.read_bytes()
        m = up.parse_mod(blob)
        self.assertEqual(m["items"], [])                       # a3: plain ON/OFF switch, R726 only
        self.assertEqual(blob.find(b"SMNU"), -1)
        self.assertEqual(struct.unpack_from("<I", blob, 8)[0] & 32, 0)   # no FLAG_SUBMENU
        self.assertTrue(m["has_reloc"])
        self.assertNotIn(b"og_test_build", MOD.read_bytes())

    def test_tables_never_touch_forbidden(self):
        units = up.inputs()[2]["units"]
        for f in FORBIDDEN:
            pa = f - 0x60000000
            for u in units:
                self.assertFalse(u["pa"] < pa + 4 and pa < u["pa"] + u["width"], f"{f:#x}")

    def test_modes_apply_restore_exact_guard_untouched(self):
        # a3: whatever is in the old menu byte (R726, R731, R739, A3rL17, Probe, out of range), R726 is applied.
        for sel in (0, 1, 2, 3, 4, 0xff):
            mode, nbytes = "R726", 409
            with self.subTest(sel=sel):
                img = up.stock_image()
                vm = Cam(img)
                log = vm.run(vm.m["on"], (sel, 0, 0, 0))
                self.assertIn(" apply mode=R726 ", log)
                self.assertIn(" gate stills_views=3 playback=closed rec=no gate=ok (photo)", log)
                self.assertIn(" setting=4k24", log)
                self.assertIn(" lockout sixk=stock f120=stock g3c=00 guard_ro=00", log)
                self.assertIn(f"final_rb=ok units={len(up.units_of(mode, NTSC))} bytes={nbytes}", log)
                self.assertIn(" st=ok", log)
                self.assertNotIn(" guard=", log.split("final_rb")[0].split("apply mode")[1])
                self.assertTrue(img == expected(mode), up.first_diff(bytes(img), bytes(expected(mode))))
                self.assertEqual(img[GUARD_PA - PA0], up.stock_image()[GUARD_PA - PA0])
                self.assertEqual(vm.max_live, 1)
                log = vm.run(vm.m["off"], cfg(mode), reason=0)
                self.assertIn(f"units restored={len(up.units_of(mode, NTSC))} stock=0 skipped=0 err=0", log)
                self.assertIn(" st=off", log)
                self.assertTrue(img == up.stock_image())

    def _refused(self, want, **kw):
        img = up.stock_image()
        for pa, b in kw.pop("poke", []):
            img[pa - PA0:pa - PA0 + len(b)] = b
        snap = bytes(img)
        vm = Cam(img, **kw)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(want, log)
        self.assertIn("nothing_written", log)
        self.assertEqual(bytes(img), snap)
        return log, vm

    def test_gate_movie_mode(self):
        log, vm = self._refused("st=refused_not_stills", stills=False)
        self.assertIn("stills_views=0", log)

    def test_gate_recording(self):
        self._refused("st=refused_recording", rec=1)

    def test_gate_unknown_isrec(self):
        log, vm = self._refused("st=refused_recording", isrec_fp=False)
        self.assertIn("rec=unknown_fp", log)
        self.assertEqual(vm.isrec_calls, 0)

    def test_gate_record_setting(self):
        for fmt, fps in ((1, 3), (6, 2), (1, 4), (6, 0)):
            with self.subTest(fmt=fmt, fps=fps):
                self._refused("st=refused_record_setting", fmt=fmt, fps=fps)

    def test_gate_libbackup_missing(self):
        self._refused("st=refused_setting_unreadable", backup=False)

    def test_lockout_6k(self):
        self._refused("st=refused_6k_on", poke=[(SIXK_PA, b"\x00\xbf\x00\xbf")])

    def test_lockout_face120p(self):
        self._refused("st=refused_face120p_on", poke=F120)

    def test_lockout_g3c(self):
        self._refused("st=refused_g3c", poke=[(G3C_PA, b"\x01")])

    def test_pro422_4k_rows_coordinated(self):
        img = up.stock_image()
        pa, b = P4A_4K24_AVC
        img[pa - PA0:pa - PA0 + len(b)] = b
        before = bytes(img)
        vm = Cam(img)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(" coord p4a_bytes=36 nonstock=", log)
        self.assertNotIn("nonstock=0", log)
        self.assertIn("xdirty=0", log)
        self.assertIn(" st=ok", log)
        self.assertEqual(writes_outside(before, img, unit_bytes("R726")), [])
        self.assertEqual(bytes(img[pa - PA0:pa - PA0 + len(b)]), b)
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn(" st=off", log)
        self.assertEqual(bytes(img), before)

    def test_foreign_byte_next_to_pro422_rows_refuses(self):
        pa, b = P4A_4K24_AVC
        self._refused("xdirty=1 st=refused_not_stock", poke=[(pa, b), (pa + 6, b"\xee")])

    def test_off_in_movie_keeps_held_then_stills_restores(self):
        img = up.stock_image()
        vm = Cam(img)
        self.assertIn(" st=ok", vm.run(vm.m["on"], cfg("R726")))
        applied = bytes(img)
        vm.stills = False
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn("st=refused_not_stills", log)
        self.assertEqual(bytes(img), applied)
        vm.stills = True
        self.assertIn("ok_unchanged", vm.run(vm.m["on"], cfg("R726")))
        self.assertIn(" st=off", vm.run(vm.m["off"], cfg("R726"), reason=0))
        self.assertTrue(img == up.stock_image())

    def test_no_probe_in_public_and_cfg_stores_nothing(self):
        """a3: the old Probe index no longer reaches the read-only Probe: it is an R726 ON, so it passes the gate
        (here: movie shooting while recording: refused, nothing written). og_cfg (unreachable without a submenu) still writes nothing."""
        img = up.stock_image()
        snap = bytes(img)
        vm = Cam(img, stills=False, rec=1)
        log = vm.run(vm.m["on"], cfg("P"))
        self.assertIn(" mode=R726 ", log)
        self.assertNotIn("probe", log)
        self.assertIn("st=refused_not_stills", log)
        self.assertIn("nothing_written", log)
        self.assertEqual(vm.write_faults, [])
        self.assertEqual(bytes(img), snap)
        log = vm.run(SYMS["symbols"]["og_cfg"], cfg("R731"), reason=2)
        self.assertIn("nothing_written", log)
        self.assertEqual(bytes(img), snap)

    def test_playback_apply_and_restore(self):
        """Dial on Movie, Playback open (no photo views): R726 applies byte-exact and OFF in Playback restores."""
        img = up.stock_image()
        vm = Cam(img, stills=False, pb=1)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(" gate stills_views=0 playback=open rec=no gate=ok (playback)", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected("R726"))
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn("gate=ok (playback)", log)
        self.assertIn(" st=off", log)
        self.assertTrue(img == up.stock_image())

    def test_playback_while_recording_refuses(self):
        self._refused("st=refused_recording", stills=False, pb=1, rec=1)

    def test_playback_unknown_fp_refuses(self):
        log, vm = self._refused("st=refused_not_stills", stills=False, pb=1, ispb_fp=False)
        self.assertIn("playback=unknown_fp", log)
        self.assertEqual(vm.ispb_calls, 0)

    def test_movie_shooting_refuses(self):
        log, vm = self._refused("st=refused_not_stills", stills=False, pb=0)
        self.assertIn("stills_views=0 playback=closed", log)

    def test_off_with_nothing_held_needs_no_gate(self):
        img = up.stock_image()
        vm = Cam(img, stills=False, rec=1)
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn(" st=off", log)
        self.assertNotIn("gate", log)
        self.assertEqual(vm.isrec_calls, 0)


if __name__ == "__main__":
    unittest.main()
