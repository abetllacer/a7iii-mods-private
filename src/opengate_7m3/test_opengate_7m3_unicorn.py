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
    """a4: hook records (40 B each) sit between the header and the code; SMNU trailer with the two a4 items."""
    magic, ver, flags, _name, code_sz, _fnv, bss, on_off, off_off, nhooks = struct.unpack_from("<III32s6I", blob, 0)
    assert magic == 0x444F4D53 and ver == 2
    hooks = []
    for i in range(nhooks):
        target, size, fix, orig, tmpl = struct.unpack_from("<IBB2x16s16s", blob, 68 + 40 * i)
        hooks.append({"target": target, "size": size, "orig": orig[:size], "tmpl": tmpl[:size],
                      "entry": struct.unpack_from("<I", tmpl, fix)[0], "fix": fix})
    c0 = 68 + 40 * nhooks
    m = {"code": blob[c0:c0 + code_sz], "bss": bss, "on": on_off, "off": off_off, "cfg": 0, "bss_off": None,
         "items": [], "has_reloc": blob.find(b"RLC1", c0 + code_sz) > 0, "hooks": hooks, "flags": flags}
    sm = blob.find(b"SMNU", c0 + code_sz)
    if sm > 0:
        _m, n_items, bss_off, cfg_off = struct.unpack_from("<IBB2xI", blob, sm)
        for i in range(n_items):
            base = sm + 12 + i * (28 + 6 * 18)
            nopts, dflt, lbl = struct.unpack_from("<BB2x24s", blob, base)
            opts = [blob[base + 28 + 18 * k: base + 28 + 18 * (k + 1)].split(b"\0", 1)[0].decode()
                    for k in range(nopts)]
            m["items"].append((lbl.split(b"\0", 1)[0].decode(), dflt, opts))
        m["cfg"], m["bss_off"] = cfg_off, bss_off
    return m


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
        # a4: R726 only (no Mode item); two options, both On by default; cfg[0] / cfg[1] at bss + 4
        self.assertEqual(m["items"], [("LV Desqueeze", 0, ["1.185x 3:2", "Off"]), ("3/2 File Tag", 0, ["On", "Off"])])
        self.assertEqual(m["bss_off"], 4)
        self.assertEqual(m["cfg"], SYMS["symbols"]["og_cfg"])
        self.assertTrue(struct.unpack_from("<I", blob, 8)[0] & 32)       # FLAG_SUBMENU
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



# ---------------------------------------------------------------- a4: LV desqueeze + 3:2 file tag hooks
FW_LIB = Path("/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/emulator/a7m3_extracted_404/usr/lib")
REF = {"libBizFw.so": 0x05596000, "libObj.so": 0x062C0000, "libmpr.so": 0x075EF000}
HOOK_LIBS = ["libBizFw.so", "libObj.so", "libObj.so", "libmpr.so"]
OSAL, GETPRINT = 0x063C1F3C, 0x055C2A50
OBJ_RESUME, COL_RESUME, BIZ_RESUME, TKHD_RESUME = 0x06514108, 0x06562DB2, 0x055CF472, 0x07E06920
FRAME, PRM, OBJ_THIS, BIZ_THIS, DESC = 0x21000000, 0x21100000, 0x21200000, 0x21300000, 0x21500000
TK_STACK = 0x20800000
STACK, STOP = up.STACK, up.STOP


def lv_msg(sel, layout, out=(0, 60, 640, 360)):
    m = bytearray(0x28)
    struct.pack_into("<HHHH", m, 0, 0x2001, 0x0305, 0x28, 1)
    m[8], m[9], m[0xA] = sel, layout, 0x5A
    struct.pack_into("<4H", m, 0x0C, 0, 0, 640, 480)
    struct.pack_into("<4H", m, 0x14, *out)
    m[0x1C], m[0x1D] = 3, 7
    struct.pack_into("<I", m, 0x24, 0x11223344)
    return bytes(m)


class HookCam(Cam):
    """Cam plus stand-ins for the Sony code the hooks call or return to (reference-layout addresses)."""

    def __init__(self, img, **kw):
        super().__init__(img, **kw)
        mu = self.mu
        for page in {a & ~0xFFF for a in (OSAL, GETPRINT, OBJ_RESUME, COL_RESUME, BIZ_RESUME, TKHD_RESUME)}:
            mu.mem_map(page, 0x1000)
        for page in (FRAME, PRM, OBJ_THIS, BIZ_THIS, DESC):
            mu.mem_map(page, 0x1000)
        mu.mem_map(TK_STACK - 0x8000, 0x10000)
        mu.hook_add(UC_HOOK_CODE, self._osal, begin=OSAL, end=OSAL)
        mu.hook_add(UC_HOOK_CODE, self._getprint, begin=GETPRINT, end=GETPRINT)
        mu.hook_add(UC_HOOK_CODE, self._biz_body, begin=BIZ_RESUME, end=BIZ_RESUME)
        mu.hook_add(UC_HOOK_CODE, self._tkhd_body, begin=TKHD_RESUME, end=TKHD_RESUME)
        self.sent, self.getprint, self.tk_seen = [], 0, []
        self.hk = {h["target"]: h for h in self.m["hooks"]}

    @property
    def bss(self):
        return up.MOD_BASE + len(self.m["code"])

    def _osal(self, mu, addr, size, ud):
        r = [mu.reg_read(getattr(A, f"UC_ARM_REG_R{i}")) for i in range(4)]
        self.sent.append(("obj", r[0], r[1], r[2], bytes(mu.mem_read(r[2], r[3]))))
        self._ret(mu, 0)

    def _getprint(self, mu, addr, size, ud):
        self.getprint += 1
        self._ret(mu, 0)

    def _biz_body(self, mu, addr, size, ud):
        """setYUVLayout after its prologue: record (this=r5, prm=r4), then its epilogue."""
        r4, r5, r7 = (mu.reg_read(x) for x in (A.UC_ARM_REG_R4, A.UC_ARM_REG_R5, A.UC_ARM_REG_R7))
        self.sent.append(("biz", r5, 0, r4, bytes(mu.mem_read(r4, 0x28))))
        sp = r7 - 0x10 + 0x48
        regs = struct.unpack("<4I", mu.mem_read(sp, 16))
        mu.reg_write(A.UC_ARM_REG_R4, regs[0])
        mu.reg_write(A.UC_ARM_REG_R5, regs[1])
        mu.reg_write(A.UC_ARM_REG_R7, regs[2])
        mu.reg_write(A.UC_ARM_REG_SP, sp + 16)
        mu.reg_write(A.UC_ARM_REG_R0, 0)
        mu.reg_write(A.UC_ARM_REG_PC, regs[3])

    def _tkhd_body(self, mu, addr, size, ud):
        """The tkhd serializer after its 12-byte prologue: read desc = [r7+0xf0] (first stack argument), w/h at
        desc+0x5C/+0x60 as the 4.04 code does, then its epilogue (add sp,#0xdc; pop {r4-r11,pc}), r0 = 0."""
        r7 = mu.reg_read(A.UC_ARM_REG_R7)
        desc = struct.unpack("<I", mu.mem_read(r7 + 0xF0, 4))[0]
        w, h = struct.unpack("<II", mu.mem_read(desc + 0x5C, 8))
        self.tk_seen.append((desc, w, h, mu.reg_read(A.UC_ARM_REG_R8)))
        sp = r7 - 0x10 + 0xDC
        regs = struct.unpack("<9I", mu.mem_read(sp, 36))
        for i, reg in enumerate((A.UC_ARM_REG_R4, A.UC_ARM_REG_R5, A.UC_ARM_REG_R6, A.UC_ARM_REG_R7, A.UC_ARM_REG_R8,
                                 A.UC_ARM_REG_R9, A.UC_ARM_REG_R10, A.UC_ARM_REG_R11)):
            mu.reg_write(reg, regs[i])
        mu.reg_write(A.UC_ARM_REG_SP, sp + 36)
        mu.reg_write(A.UC_ARM_REG_R0, 0)
        mu.reg_write(A.UC_ARM_REG_PC, regs[8])

    def _go(self, entry, stop, sp, regs):
        mu = self.mu
        for k, v in regs.items():
            mu.reg_write(k, v)
        mu.reg_write(A.UC_ARM_REG_SP, sp)
        mu.emu_start((up.MOD_BASE + (entry & ~1)) | 1, stop, count=2_000_000)

    def set_opts(self, dsq, tag):
        self.mu.mem_write(self.bss + 4, bytes([dsq, tag]))

    def col(self, target):
        entry_sp = STACK - 8
        self.mu.mem_write(entry_sp, struct.pack("<II", 0xCAFE5A5A, 0))
        self._go(self.hk[0x06562DA4]["entry"], COL_RESUME, entry_sp,
                 {A.UC_ARM_REG_R0: 0x21400000, A.UC_ARM_REG_R1: 0x1234, A.UC_ARM_REG_R2: 0, A.UC_ARM_REG_R3: target,
                  A.UC_ARM_REG_R4: 0x44, A.UC_ARM_REG_R5: 0x55, A.UC_ARM_REG_R7: 0x77, A.UC_ARM_REG_R8: 0x88,
                  A.UC_ARM_REG_LR: 0x06563361})
        names = ("R0", "R1", "R2", "R3", "R4", "R5", "R7", "R8", "SP")
        return {n: self.mu.reg_read(getattr(A, f"UC_ARM_REG_{n}")) for n in names}

    def obj_send(self, m):
        self.sent = []
        self.mu.mem_write(FRAME + 0x14, m)
        callee = {A.UC_ARM_REG_R4: 0x55, A.UC_ARM_REG_R5: 0x66, A.UC_ARM_REG_R8: 0x77, A.UC_ARM_REG_R10: 0x88,
                  A.UC_ARM_REG_R6: OBJ_THIS, A.UC_ARM_REG_R7: FRAME}
        self._go(self.hk[0x065140FA]["entry"], OBJ_RESUME, STACK, callee)
        got = {k: self.mu.reg_read(k) for k in callee}
        assert got == callee, f"callee-saved registers changed: {got}"
        assert self.mu.reg_read(A.UC_ARM_REG_SP) == STACK, "stack not balanced at the resume address"
        return self.mu.reg_read(A.UC_ARM_REG_R0)

    def biz_send(self, m):
        self.sent = []
        self.mu.mem_write(PRM, m)
        self._go(self.hk[0x055CF464]["entry"], STOP, STACK,
                 {A.UC_ARM_REG_R0: BIZ_THIS, A.UC_ARM_REG_R1: PRM, A.UC_ARM_REG_LR: STOP | 1})
        assert self.mu.reg_read(A.UC_ARM_REG_SP) == STACK
        return self.mu.reg_read(A.UC_ARM_REG_R0)

    def tkhd(self, w, h, ver=0):
        d = bytearray(0x68)
        d[0] = ver
        struct.pack_into("<II", d, 0x5C, w << 16 if w < 0x10000 else w, h << 16 if h < 0x10000 else h)
        self.mu.mem_write(DESC, bytes(d))
        self.tk_seen = []
        entry_sp = TK_STACK - 16
        self.mu.mem_write(entry_sp, struct.pack("<III", DESC, 0xA5A5, 0x5A5A))
        callee = {A.UC_ARM_REG_R4: 0x44, A.UC_ARM_REG_R5: 0x55, A.UC_ARM_REG_R6: 0x66, A.UC_ARM_REG_R7: 0x77,
                  A.UC_ARM_REG_R8: 0x88, A.UC_ARM_REG_R9: 0x99, A.UC_ARM_REG_R10: 0xAA, A.UC_ARM_REG_R11: 0xBB}
        regs = dict(callee)
        regs.update({A.UC_ARM_REG_R0: 0x21600000, A.UC_ARM_REG_R1: 1, A.UC_ARM_REG_R2: 2, A.UC_ARM_REG_R3: 3,
                     A.UC_ARM_REG_LR: STOP | 1})
        self._go(self.hk[0x07E06914]["entry"], STOP, entry_sp, regs)
        assert {k: self.mu.reg_read(k) for k in callee} == callee, "tkhd: callee-saved registers changed"
        assert self.mu.reg_read(A.UC_ARM_REG_SP) == entry_sp, "tkhd: stack not balanced"
        after = struct.unpack("<II", self.mu.mem_read(DESC + 0x5C, 8))
        assert len(self.tk_seen) == 1, "serializer body not reached exactly once"
        assert self.tk_seen[0][0] == DESC and self.tk_seen[0][3] == 0, "replayed prologue: desc slot / r8 = 0"
        return self.tk_seen[0][1], self.tk_seen[0][2], after

    def state(self):
        raw = bytes(self.mu.mem_read(self.bss, 256))
        o = 180                                         # after saved[18][8] (struct og_state)
        lb, s4k24, col, dnlog, tnlog = struct.unpack_from("<IBBBB", raw, o)
        cnt = struct.unpack_from("<8I", raw, o + 8)
        return {"applied": raw[16], "lb": lb, "s4k24": s4k24, "col": col, "ds": cnt[:6], "tg": cnt[6:]}


class TestOpenGateHooks(unittest.TestCase):
    def on(self, dsq=0, tag=0, **kw):
        img = up.stock_image()
        vm = HookCam(img, **kw)
        log = vm.run(vm.m["on"], (dsq, tag, 0, 0))
        return vm, img, log

    def test_hook_records_and_firmware_sites(self):
        blob = MOD.read_bytes()
        m = up.parse_mod(blob)
        want = {0x055CF464: ("og_ds_biz_hook", "b0b592b004af05460c46f3f7f0ea"),
                0x065140FA: ("og_ds_obj_hook", "3046664907f114022823adf61aef"),
                0x06562DA4: ("og_ds_col_hook", "2de9f04784b004af054688463c6a"),
                0x07E06914: ("og_tkhd_c", "2de9f04fb7b004af4ff00008")}
        self.assertEqual([h["target"] for h in m["hooks"]], list(want))
        for h, lib in zip(m["hooks"], HOOK_LIBS):
            sym, orig = want[h["target"]]
            self.assertEqual(h["orig"].hex(), orig)
            self.assertEqual(h["entry"], SYMS["symbols"][sym] | 1)
            data = (FW_LIB / lib).read_bytes()
            off = h["target"] - REF[lib]
            self.assertEqual(data[off:off + h["size"]], h["orig"], f"{sym} {lib}+{off:#x}")
            self.assertEqual(data.count(h["orig"]), 1)
            # the jump fits inside the replaced bytes and the replay resumes right after them
            self.assertLessEqual(12 if h["target"] % 4 == 0 else 10, h["size"])
        # no load-time relocation of the TEXTREL libraries lands in a hook window
        from elftools.elf.elffile import ELFFile
        for h, lib in zip(m["hooks"], HOOK_LIBS):
            off = h["target"] - REF[lib]
            with (FW_LIB / lib).open("rb") as f:
                for sec in ELFFile(f).iter_sections():
                    if sec["sh_type"] == "SHT_REL":
                        for r in sec.iter_relocations():
                            self.assertFalse(off - 4 < r["r_offset"] < off + h["size"], f"{lib} reloc {r['r_offset']:#x}")

    def test_before_on_everything_passes_through(self):
        vm = HookCam(up.stock_image())
        vm.col(2)
        self.assertEqual(vm.obj_send(lv_msg(1, 1)), 0)
        self.assertEqual(vm.sent[0][3], FRAME + 0x14)            # the caller's own message, unmodified
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)

    def test_column_hook_replays_prologue(self):
        vm, img, log = self.on()
        r = vm.col(2)
        self.assertEqual((r["R2"], r["R3"]), (0, 2))
        self.assertEqual((r["R5"], r["R8"]), (0x21400000, 0x1234))
        self.assertEqual(r["R4"], 0xCAFE5A5A)                    # 5th argument through the replayed frame
        self.assertEqual(r["R7"], r["SP"] + 0x10)
        self.assertEqual(vm.state()["col"], 2)
        vm.col(0x0D)                                             # override cell: ignored
        self.assertEqual(vm.state()["col"], 2)

    def test_desqueeze_rewrites_auto_16_9_when_r726_held(self):
        vm, img, log = self.on()
        self.assertIn(" apply mode=R726 ", log)
        self.assertIn(" hooks(on) dsq=1.185x tag=3:2 live=0 s4k24=1", log)   # live becomes 1 after the apply
        st = vm.state()
        self.assertEqual((st["applied"], st["s4k24"], st["col"]), (13, 1, 0xFF))
        before = bytes(img)
        vm.col(2)
        for send in (vm.obj_send, vm.biz_send):
            with self.subTest(path=send.__name__):
                src = lv_msg(1, 1)
                self.assertEqual(send(src), 0)
                self.assertEqual(len(vm.sent), 1)
                kind, _ctx, _ep, ptr, out = vm.sent[0]
                self.assertNotIn(ptr, (FRAME + 0x14, PRM))       # a copy; the caller's struct is untouched
                self.assertEqual(out[8], 3)                       # panel + EVF
                self.assertEqual(out[9], 0)                       # MAN
                self.assertEqual(struct.unpack_from("<4H", out, 0x0C), (0, 0, 640, 480))
                self.assertEqual(struct.unpack_from("<4H", out, 0x14), (0, 27, 640, 426))
                self.assertEqual(out[0x1C], 0)
                self.assertEqual(out[:8] + out[0xA:0xC] + out[0x1D:], src[:8] + src[0xA:0xC] + src[0x1D:])
        self.assertEqual(vm.getprint, 1)
        self.assertEqual(bytes(img), before)                     # hooks never write av-cam memory
        self.assertIn("DSQ obj col=02 s4k24=1 sel/lay/asp=010103 in=0,0,640,480 out=0,60,640,360 -> MAN", vm.log.decode())

    def test_desqueeze_passes_through_otherwise(self):
        cases = {"option off": dict(dsq=1), "man": dict(msg=lv_msg(1, 0)), "line only": dict(msg=lv_msg(4, 1)),
                 "column 0": dict(col=0), "column 1 (upstream's guess)": dict(col=1), "30p now": dict(fps=2), "not held (refused)": dict(stills=False)}
        for name, c in cases.items():
            with self.subTest(case=name):
                vm, img, log = self.on(dsq=c.get("dsq", 0), stills=c.get("stills", True))
                vm.col(c.get("col", 2))
                if "fps" in c:
                    vm.fps = c["fps"]
                vm.obj_send(c.get("msg", lv_msg(1, 1)))
                self.assertEqual(len(vm.sent), 1)
                self.assertEqual(vm.sent[0][3], FRAME + 0x14, "the caller's own message must go out")
                if "fps" in c:
                    self.assertEqual(vm.state()["s4k24"], 0)     # refreshed: the tag hook now stays off

    def test_desqueeze_hdmi_bit_goes_out_unchanged_first(self):
        vm, img, log = self.on()
        vm.col(2)
        src = lv_msg(5, 1)
        vm.obj_send(src)
        self.assertEqual(len(vm.sent), 2)
        self.assertEqual(vm.sent[0][4], src[:8] + bytes([4]) + src[9:])
        self.assertEqual(vm.sent[1][4][8:10], bytes([3, 0]))
        self.assertEqual(vm.state()["ds"][3], 1)                 # split counted

    def test_desqueeze_log_first_12_then_changes(self):
        vm, img, log = self.on()
        vm.col(2)
        for _ in range(14):
            vm.obj_send(lv_msg(1, 1))
        vm.col(0)                                                # photo column: stock, logged as a change
        vm.obj_send(lv_msg(1, 1))
        vm.obj_send(lv_msg(1, 1))
        vm.col(2)
        vm.obj_send(lv_msg(1, 1))
        lines = [x for x in vm.log.decode().splitlines() if x.startswith("DSQ ")]
        self.assertEqual(len(lines), 14)
        self.assertTrue(lines[12].startswith("DSQ obj col=00") and lines[12].endswith("-> stock"))
        self.assertTrue(lines[13].startswith("DSQ obj col=02") and "-> MAN" in lines[13])
        self.assertEqual(vm.state()["ds"][:3], (17, 15, 2))   # 15 rewritten, 2 photo-column skips

    def test_tag_main_and_proxy_when_r726_held(self):
        vm, img, log = self.on()
        self.assertEqual(vm.tkhd(3840, 2160), (3840 << 16, 2560 << 16, (3840 << 16, 2160 << 16)))
        self.assertEqual(vm.tkhd(1280, 720), (1280 << 16, 0x03555555, (1280 << 16, 720 << 16)))
        self.assertEqual(vm.tkhd(3840, 2160, ver=1)[1], 2560 << 16)      # w/h offsets are the same in v1
        for w, h, ver in ((1920, 1080, 0), (0, 0, 0), (3840, 2160, 2), (3840, 2560, 0)):
            self.assertEqual(vm.tkhd(w, h, ver)[1], h << 16, f"{w}x{h} v{ver}")
        self.assertEqual(vm.state()["tg"], (7, 3))
        self.assertIn("TKHD live=1 tag=3:2 s4k24=1 v=00 w=0f000000 h=08700000 -> h=0a000000 r=00000000",
                      vm.log.decode())

    def test_tag_off_cases(self):
        for name, kw in {"tag off": dict(tag=1), "not held": dict(stills=False), "30p at ON": dict(fps=2)}.items():
            with self.subTest(case=name):
                vm, img, log = self.on(**kw)
                self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)
        vm, img, log = self.on()                                 # 30p seen by a later layout message
        vm.col(2)
        vm.fps = 2
        vm.obj_send(lv_msg(1, 1))
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)

    def test_off_restores_and_hooks_go_quiet(self):
        vm, img, log = self.on()
        vm.col(2)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" hooks(off) dsq=1.185x tag=3:2 live=1", log)   # logged before the restore
        self.assertEqual(vm.state()["applied"], 0)
        self.assertEqual(bytes(img), bytes(up.stock_image()))
        vm.obj_send(lv_msg(1, 1))
        self.assertEqual(vm.sent[0][3], FRAME + 0x14)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)

    def test_cfg_logs_options_and_writes_nothing(self):
        vm, img, log = self.on()
        before = bytes(img)
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 1, 0, 0), reason=2)
        self.assertIn(" hooks(cfg) dsq=off tag=off live=1", log)
        self.assertEqual(bytes(img), before)
        vm.col(2)
        vm.obj_send(lv_msg(1, 1))
        self.assertEqual(vm.sent[0][3], FRAME + 0x14)            # desqueeze Off now
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)     # tag Off now


if __name__ == "__main__":
    unittest.main()
