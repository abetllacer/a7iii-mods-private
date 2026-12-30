#!/usr/bin/env python3
"""Unicorn ARMv7 tests for XavcSI.mod against ILCE-7M3 FW 4.04 av-cam.bin."""
import os
import json
import pathlib
import re
import struct
import sys
import unittest

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP,
    UC_ARM_REG_LR, UC_ARM_REG_PC,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "XavcSI.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
P4A_TABLE = HERE.parent / "pro_422_advanced" / "p422a_table.h"
PHYS_DELTA, AVCAM_PHYS = 0x60000000, 0x035c6000
G3C_PA = 0x6433ccac - PHYS_DELTA
FORBIDDEN_PA = {va - PHYS_DELTA for va in (0x6433ccac, 0x635d6106, 0x63957d66, 0x63957fe2, 0x63957624, 0x63689922)}
MOD_BASE, STACK_TOP, LR_SENT = 0x50000000, 0x50400000, 0x500ff000
LIVE_VU = 0x18000000
ISREC = LIVE_VU + 0x2eddb2
ISREC_FP = bytes.fromhex("80b5162200af0323bde8804071f60dbb")


def parse_table():
    t = (HERE / "xavc_si_table.h").read_text()
    pool = bytes(int(x, 16) for x in re.findall(
        r"0x([0-9a-f]{2})", re.search(r"XSI_POOLB\[XSI_POOL\] = \{(.*?)\};", t, re.S).group(1)))
    blks = [(int(m.group(1), 16), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)), m.group(6))
            for m in re.finditer(r"\{ 0x([0-9a-f]+)u,\s*(\d+)u,\s*(\d+)u,\s*(\d+)u,\s*(\d+)u \}, /\* (\w+) \*/", t)]
    return pool, blks


POOL, BLKS = parse_table()
SUBMENU = json.loads((HERE / "xavc_si_submenu.json").read_text())
STOCK_AV = AVCAM.read_bytes()


def variant(b, v):
    _va, off, ln, _nv, _r, _name = BLKS[b]
    return POOL[off + v * ln : off + (v + 1) * ln]


class Cam:
    def __init__(self, opts=None, rec=0, fingerprint=True, img=None):
        raw = MOD.read_bytes()
        (self.magic, ver, self.flags, name, csz, fnv, self.bss_size, self.on_off, self.off_off,
         self.nh) = struct.unpack_from("<III32sIIIIII", raw, 0)
        code = bytearray(raw[68 : 68 + csz])
        pos = 68 + csz
        m, nlib, nrel = struct.unpack_from("<IHH", raw, pos)
        assert m == 0x31434c52
        pos += 8
        bias = []
        for _ in range(nlib):
            lo, _hi = struct.unpack_from("<II", raw, pos)
            bias.append(LIVE_VU - lo)
            pos += 32
        for _ in range(nrel):
            e = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            off = e & 0xffffff
            li = (e >> 24) & 0xff
            v = struct.unpack_from("<I", code, off)[0] + bias[li]
            struct.pack_into("<I", code, off, v & 0xffffffff)

        pos += 4  # rlc_fnv
        m, cnt, cfg_bss, _r, cfg_off = struct.unpack_from("<IBBHI", raw, pos)
        assert m == 0x554e4d53
        self.cfg_bss = cfg_bss
        self.cfg_off = cfg_off
        self.smnu = []
        for i in range(cnt):
            q = pos + 12 + i * 136
            oc, dv = raw[q], raw[q + 1]
            lbl = raw[q + 4 : q + 28].split(b"\0", 1)[0].decode()
            opts_s = [raw[q + 28 + k * 18 : q + 46 + k * 18].split(b"\0", 1)[0].decode() for k in range(oc)]
            self.smnu.append(f"{lbl}:{dv}:" + "|".join(opts_s))

        self.mem = bytearray(img if img is not None else STOCK_AV)
        self.rec, self.fds, self.next_fd, self.logs, self.fail_pa = rec, {}, 10, {}, None

        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.mem_map(MOD_BASE, 0x100000)
        mu.mem_map(STACK_TOP - 0x20000, 0x20000)
        mu.mem_map(LIVE_VU, 0x400000)
        mu.mem_write(MOD_BASE, bytes(code))
        if opts is not None:
            mu.mem_write(MOD_BASE + SYMS["symbols"]["__smod_bss"], bytes(opts))
        if fingerprint:
            mu.mem_write(ISREC & ~1, ISREC_FP)

        def intr(uc, intno, _):
            nr = uc.reg_read(UC_ARM_REG_R7)
            a = [uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5)]
            if nr == 5:
                s = bytearray()
                p = a[0]
                while True:
                    c = uc.mem_read(p, 1)[0]
                    if not c: break
                    s.append(c); p += 1
                path = s.decode()
                fd = self.next_fd; self.next_fd += 1
                self.fds[fd] = path
                uc.reg_write(UC_ARM_REG_R0, fd if path in ("/dev/mem", "/tmp_bt/mods/xavc_si.log") else (-2 & 0xffffffff))
            elif nr == 6:
                self.fds.pop(a[0], None); uc.reg_write(UC_ARM_REG_R0, 0)
            elif nr == 4:
                self.logs[self.fds[a[0]]] = self.logs.get(self.fds[a[0]], "") + uc.mem_read(a[1], a[2]).decode()
                uc.reg_write(UC_ARM_REG_R0, a[2])
            elif nr in (180, 181):
                buf, n, pa = a[1], a[2], a[4]
                if not (AVCAM_PHYS <= pa < AVCAM_PHYS + len(self.mem) and AVCAM_PHYS <= pa + n <= AVCAM_PHYS + len(self.mem)):
                    uc.reg_write(UC_ARM_REG_R0, -14 & 0xffffffff); return
                off = pa - AVCAM_PHYS
                if nr == 180:
                    uc.mem_write(buf, bytes(self.mem[off : off + n]))
                else:
                    assert pa not in FORBIDDEN_PA
                    if self.fail_pa == pa:
                        uc.reg_write(UC_ARM_REG_R0, -5 & 0xffffffff); return
                    self.mem[off : off + n] = uc.mem_read(buf, n)
                uc.reg_write(UC_ARM_REG_R0, n)

        def on_isrec(uc, addr, size, _):
            uc.reg_write(UC_ARM_REG_R0, self.rec)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        mu.hook_add(UC_HOOK_CODE, on_isrec, begin=ISREC & ~1, end=(ISREC & ~1) + 1)
        mu.hook_add(UC_HOOK_INTR, intr)
        self.mu = mu

    def call(self, off, r0=0):
        self.mu.reg_write(UC_ARM_REG_R0, r0)
        self.mu.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        self.mu.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.mu.emu_start(MOD_BASE + (off | 1), LR_SENT)
        return struct.unpack("<i", struct.pack("<I", self.mu.reg_read(UC_ARM_REG_R0)))[0]

    def set_opts(self, opts):
        self.mu.mem_write(MOD_BASE + SYMS["symbols"]["__smod_bss"], bytes(opts[:2]))

    def on(self):  return self.call(self.on_off, 1)
    def off(self): return self.call(self.off_off, 0)
    def cfg(self, reason=2): return self.call(self.cfg_off, reason)

    def mem_at(self, va, n):
        o = (va - PHYS_DELTA) - AVCAM_PHYS
        return bytes(self.mem[o : o + n])

    def diffs(self):
        return [i for i, (a, b) in enumerate(zip(STOCK_AV, self.mem)) if a != b]


class XavcSITests(unittest.TestCase):
    def test_header_and_submenu(self):
        c = Cam()
        self.assertEqual(c.magic, 0x444F4D53)
        self.assertEqual(c.nh, 0)
        self.assertEqual(len(BLKS), 36)
        self.assertEqual(c.smnu, SUBMENU)

    def test_stock_bytes_match_avcam(self):
        for va, off, ln, nv, _r, name in BLKS:
            o = (va - PHYS_DELTA) - AVCAM_PHYS
            self.assertEqual(STOCK_AV[o : o + ln], POOL[off : off + ln], name)

    def test_disjoint_from_pro422advanced_by_default(self):
        t = P4A_TABLE.read_text()
        p4a_spans = set()
        for m in re.finditer(r"\{ 0x([0-9a-f]+)u,\s*(\d+)u,\s*(\d+)u, (\d+)u \}", t):
            va, ln = int(m.group(1), 16), int(m.group(3))
            for x in range(va, va + ln):
                p4a_spans.add(x)
        # All GOP blocks (first 6) MUST be 100% disjoint from ALL Pro422Advanced blocks
        for va, _off, ln, _nv, is_r, name in BLKS:
            if not is_r:
                for x in range(va, va + ln):
                    self.assertNotIn(x, p4a_spans, f"{name} overlaps Pro422Advanced at 0x{x:08x}")

    def test_default_all_i_auto_422_and_rates(self):
        c = Cam(opts=[0, 0, 0, 0])  # All-I (N=2 on HD60, N=4 on HD120) + 200M/194M (Safe)
        self.assertEqual(c.on(), 0)
        # All 6 GOP blocks = All-I variant (1)
        for b in range(6):
            va, _off, ln, _nv, _r, _name = BLKS[b]
            self.assertEqual(c.mem_at(va, ln), variant(b, 1))
        self.assertEqual(c.mem_at(BLKS[1][0], 6).hex(), "010001000100")  # 4K24 N=1
        self.assertEqual(c.mem_at(BLKS[2][0], 6).hex(), "010004000400")  # HD120 N=4
        self.assertEqual(c.mem_at(BLKS[3][0], 6).hex(), "010002000200")  # HD60 N=2
        self.assertEqual(c.mem_at(BLKS[5][0], 6).hex(), "010001000100")  # HD24 N=1
        # High 4:2:2 active on both 4K24 and HD24 (+ ch descriptors)
        self.assertEqual(c.mem_at(0x63e34209, 6).hex(), "7a3302010406")
        self.assertEqual(c.mem_at(0x63e38a94, 6).hex(), "010201030406")
        self.assertEqual(c.mem_at(0x63e345f1, 6).hex(), "7a2902010406")
        self.assertEqual(c.mem_at(0x63e38c24, 6).hex(), "010201030406")
        # Default bitrates: 4K30/4K24/HD120 = 200M, HD60/30/24 = 194M
        for va in (0x63e3408c, 0x63e3421c, 0x63e342e4):
            self.assertEqual(c.mem_at(va, 4).hex(), "08af2f00")
        for va in (0x63e34474, 0x63e3453c, 0x63e34604):
            self.assertEqual(c.mem_at(va, 4).hex(), "d1402e00")

        # Live switch to 4K300M / HD200M
        c.set_opts([0, 1, 0, 0])
        c.cfg(2)
        for va in (0x63e3408c, 0x63e3421c):
            self.assertEqual(c.mem_at(va, 4).hex(), "8b864700")
        for va in (0x63e342e4, 0x63e34474, 0x63e3453c, 0x63e34604):
            self.assertEqual(c.mem_at(va, 4).hex(), "08af2f00")

        # Live switch to Short GOP (N=4) + 300M (All V90)
        c.set_opts([1, 2, 0, 0])
        c.cfg(2)
        self.assertEqual(c.mem_at(0x63e34200, 6), variant(1, 2))
        for va in (0x63e3408c, 0x63e3421c, 0x63e342e4, 0x63e34474, 0x63e3453c, 0x63e34604):
            self.assertEqual(c.mem_at(va, 4).hex(), "8b864700")

        self.assertEqual(c.off(), 0)
        self.assertEqual(c.diffs(), [])

    def test_refuses_when_pro422_already_active(self):
        cases = [
            [(0x63e34209, "7a3302010406"), (0x63e3421c, "08af2f00"), (0x63e34220, "08"), (0x63e34228, "06")],
            [(0x63e34209, "7a3302010406"), (0x63e3421c, "46c32300"), (0x63e34220, "08"), (0x63e34228, "06")],
            [(0x63e345f1, "7a2902010406"), (0x63e34604, "68201700")],
        ]
        for patches in cases:
            img = bytearray(STOCK_AV)
            for va, hx in patches:
                o = (va - PHYS_DELTA) - AVCAM_PHYS
                img[o : o + len(hx) // 2] = bytes.fromhex(hx)
            c = Cam(opts=[0, 0, 0, 0], img=img)
            self.assertEqual(c.on(), -8)
            self.assertEqual(bytes(c.mem), bytes(img))
            self.assertIn("xsi_p422_on", c.logs.get("/tmp_bt/mods/xavc_si.log", ""))

    def test_four_order_coexistence_with_sixk2430(self):
        sys.path.insert(0, str(HERE.parent / "sixk_2430"))
        import test_sixk_2430_unicorn as tsixk
        sixk_code, sixk_on, sixk_off = tsixk.load_mod(HERE.parent / "sixk_2430" / "build" / "Sixk2430.mod")
        orig = bytearray(STOCK_AV)
        for va, b in tsixk.KIT_YC_STOCK.items():
            orig[(va - PHYS_DELTA) - AVCAM_PHYS : (va - PHYS_DELTA) - AVCAM_PHYS + len(b)] = b

        # Order 1: 6K ON -> XavcSI ON -> XavcSI OFF -> 6K OFF
        c1 = Cam(opts=[0, 1, 0, 0], img=orig)  # 4K300M / HD200M
        self.assertEqual(tsixk.run_life(sixk_code, sixk_on, 1, c1.mem)[0], 0)
        self.assertEqual(c1.on(), 0)
        self.assertEqual(c1.mem_at(0x63e3421c, 4).hex(), "8b864700")  # 4K24 = 300M
        self.assertEqual(c1.mem_at(0x63e34604, 4).hex(), "d1402e00")  # HD24 kept 6K 194M
        self.assertEqual(c1.off(), 0)
        self.assertEqual(tsixk.run_life(sixk_code, sixk_off, 0, c1.mem)[0], 0)
        self.assertEqual(bytes(c1.mem), bytes(orig))

        # Order 2: XavcSI ON -> 6K ON -> 6K OFF -> XavcSI OFF
        c2 = Cam(opts=[0, 1, 0, 0], img=orig)  # 4K300M / HD200M
        self.assertEqual(c2.on(), 0)
        self.assertEqual(tsixk.run_life(sixk_code, sixk_on, 1, c2.mem)[0], 0)
        self.assertEqual(c2.mem_at(0x63e34604, 4).hex(), "08af2f00")  # 6K preserved XavcSI HD24 200M
        self.assertEqual(tsixk.run_life(sixk_code, sixk_off, 0, c2.mem)[0], 0)
        self.assertEqual(c2.mem_at(0x63e34604, 4).hex(), "08af2f00")
        self.assertEqual(c2.off(), 0)
        self.assertEqual(bytes(c2.mem), bytes(orig))

        # Order 3: 6K ON -> XavcSI ON -> 6K OFF -> XavcSI OFF
        c3 = Cam(opts=[0, 0, 0, 0], img=orig)
        self.assertEqual(tsixk.run_life(sixk_code, sixk_on, 1, c3.mem)[0], 0)
        self.assertEqual(c3.on(), 0)
        self.assertEqual(tsixk.run_life(sixk_code, sixk_off, 0, c3.mem)[0], 0)
        self.assertEqual(c3.off(), 0)
        self.assertEqual(bytes(c3.mem), bytes(orig))

        # Order 4: XavcSI ON (300M All V90) -> 6K ON -> XavcSI OFF -> 6K OFF
        c4 = Cam(opts=[0, 2, 0, 0], img=orig)
        self.assertEqual(c4.on(), 0)
        self.assertEqual(c4.mem_at(0x63e34604, 4).hex(), "8b864700")  # HD24 = 300M
        self.assertEqual(tsixk.run_life(sixk_code, sixk_on, 1, c4.mem)[0], 0)
        self.assertEqual(c4.off(), 0)
        self.assertEqual(c4.mem_at(0x63e34604, 4).hex(), "d1402e00")  # XavcSI OFF handed HD24 back as 6K 194M
        self.assertEqual(tsixk.run_life(sixk_code, sixk_off, 0, c4.mem)[0], 0)
        self.assertEqual(bytes(c4.mem), bytes(orig))

    def test_sony_imola_firmware_exec_all_options(self):
        c = Cam(opts=[0, 0, 0, 0])  # All-I (N=1 on 4K24/HD24) + 200M/194M (Safe)
        self.assertEqual(c.on(), 0)
        # Run Sony's real GOP param setup (0x639f28c8) + row copier (0x639f15d8..0x639f182c) on patched memory!
        STK, RET, OBJ, OUT = 0x70000000, 0x71000000, 0x72000000, 0x73000000
        for row_va, exp_bps in ((0x63e341e4, 200_000_064), (0x63e345cc, 194_000_000)):
            mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
            mu.mem_map(AVCAM_PHYS + PHYS_DELTA, (len(c.mem) + 0xfffff) & ~0xfffff)
            mu.mem_write(AVCAM_PHYS + PHYS_DELTA, bytes(c.mem))
            for b, sz in [(STK, 0x10000), (RET, 0x10000), (OBJ, 0x20000), (OUT, 0x10000)]:
                mu.mem_map(b, sz)
            obj = bytearray(0x10000)
            struct.pack_into("<I", obj, 0x6f8, 4)
            struct.pack_into("<I", obj, 0x7e0, row_va)
            struct.pack_into("<I", obj, 0x78c, 1)
            struct.pack_into("<I", obj, 0x7d0, 0xc)
            struct.pack_into("<I", obj, 0x7d4, 0xb)
            mu.mem_write(OBJ, bytes(obj))

            mu.reg_write(UC_ARM_REG_SP, STK + 0x8000)
            mu.reg_write(UC_ARM_REG_R0, OBJ)
            mu.reg_write(UC_ARM_REG_R1, OUT)
            mu.reg_write(UC_ARM_REG_LR, RET | 1)
            mu.emu_start(0x639f28c8 | 1, RET, count=50000)
            rm, rn, ridr, rioff = struct.unpack_from("<IIII", mu.mem_read(OBJ, 0x820), 0x7ec)
            self.assertEqual((rm, rn, ridr, rioff), (1, 1, 1, 0))

            mu.reg_write(UC_ARM_REG_SP, STK + 0x8000)
            mu.reg_write(UC_ARM_REG_R4, OUT)
            mu.reg_write(UC_ARM_REG_R5, OBJ)
            mu.emu_start(0x639f15d8 | 1, 0x639f182c, count=50000)
            p = mu.mem_read(OUT, 0x100)
            self.assertEqual(p[0x94], 1)
            self.assertEqual(struct.unpack_from("<HH", p, 0x98), (1, 1))
            bps = ((struct.unpack_from("<I", p, 0xac)[0] >> 8) + 1) * (1 << (6 + p[0xac]))
            self.assertEqual(bps, exp_bps)

    def test_recording_gate_refusals_and_rollback(self):
        c = Cam(opts=[0, 0, 0, 0], rec=1)
        self.assertEqual(c.on(), -10)
        self.assertEqual(c.diffs(), [])
        c.rec = 0
        self.assertEqual(c.on(), 0)
        c.rec = 1
        c.set_opts([1, 0, 0, 0])
        c.cfg(2)
        self.assertEqual(c.mem_at(0x63e34200, 6), variant(1, 1))  # deferred while rec=1

        # Rollback on write failure
        c2 = Cam(opts=[0, 0, 0, 0])
        c2.fail_pa = BLKS[3][0] - PHYS_DELTA
        self.assertEqual(c2.on(), -7)
        self.assertEqual(c2.diffs(), [])

        # G+0x3c nonzero refuses ON
        c3 = Cam(opts=[0, 0, 0, 0])
        c3.mem[G3C_PA - AVCAM_PHYS] = 0x40
        self.assertEqual(c3.on(), -4)
        self.assertEqual(c3.mem[G3C_PA - AVCAM_PHYS], 0x40)


if __name__ == "__main__":
    unittest.main(verbosity=2)
