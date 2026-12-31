#!/usr/bin/env python3
"""Unicorn ARMv7 tests for PhotoColorFix.mod (ILCE-7M3 FW 4.04).

Runs the real .mod code on a copy of the stock av-cam image: it may change only the Cine Clean NR
byte 0x64340d14 (saved setting 0x0003002d +0x1434), only from 0x10/0x20 to 0, and the saved byte in an
old Cine Clean NR header. Needs the stock FW 4.04 av-cam.bin: set A7M3_AVCAM (see BUILDING.md).
"""
import json
import os
import pathlib
import struct
import unittest

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "PhotoColorFix.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
PHYS_DELTA, AVCAM_PHYS = 0x60000000, 0x035c6000
DFENR_PA = 0x64340d14 - PHYS_DELTA
SHM_PA, SHM_SIZE = 0x04833000, 0x1000
HDR_PA = SHM_PA + 0xF00
LOG = "/tmp_bt/mods/photo_color_fix.log"
MOD_BASE, STACK_TOP, LR_SENT = 0x50000000, 0x50400000, 0x500ff000
STOCK_IMG = AVCAM.read_bytes()


def ccnr_hdr(saved, magic=0x524e4343, ver=2):
    return struct.pack("<IIIIB3x", magic, ver, 1, 0, saved)


class Cam:
    def __init__(self, dfenr=0x20, liro_ok=True, hdr=None, stuck=False, fail_write=False, fail_open=False):
        raw = MOD.read_bytes()
        (self.magic, _ver, self.flags, name, csz, _fnv, self.bss, self.on_off, self.off_off,
         self.nh) = struct.unpack_from("<III32sIIIIII", raw, 0)
        self.name = name.split(b"\0", 1)[0].decode()
        self.tail = raw[68 + csz:]
        code = raw[68:68 + csz]
        self.mem = bytearray(STOCK_IMG)
        self.mem[DFENR_PA - AVCAM_PHYS] = dfenr
        if not liro_ok:
            self.mem[4] ^= 0xff
        self.shm = bytearray(b"\xaa" * SHM_SIZE)
        if hdr is not None:
            self.shm[0xF00:0xF00 + len(hdr)] = hdr
        self.mem0, self.shm0 = bytes(self.mem), bytes(self.shm)
        self.stuck, self.fail_write, self.fail_open = stuck, fail_write, fail_open
        self.fds, self.next_fd, self.logs, self.writes, self.opens = {}, 10, "", [], []

        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.mem_map(MOD_BASE, 0x100000)
        mu.mem_map(STACK_TOP - 0x20000, 0x20000)
        mu.mem_write(MOD_BASE, bytes(code))

        def backing(pa, n):
            if AVCAM_PHYS <= pa and pa + n <= AVCAM_PHYS + len(self.mem):
                return self.mem, AVCAM_PHYS
            if SHM_PA <= pa and pa + n <= SHM_PA + SHM_SIZE:
                return self.shm, SHM_PA
            return None, 0

        def intr(uc, _intno, _):
            nr = uc.reg_read(UC_ARM_REG_R7)
            a = [uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                                          UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5)]
            if nr == 5:
                s, p = bytearray(), a[0]
                while (c := uc.mem_read(p, 1)[0]):
                    s.append(c); p += 1
                path = s.decode()
                self.opens.append(path)
                if path == "/dev/mem" and self.fail_open:
                    uc.reg_write(UC_ARM_REG_R0, -13 & 0xffffffff); return
                if path not in ("/dev/mem", LOG):
                    uc.reg_write(UC_ARM_REG_R0, -2 & 0xffffffff); return
                fd = self.next_fd; self.next_fd += 1
                self.fds[fd] = path
                uc.reg_write(UC_ARM_REG_R0, fd)
            elif nr == 6:
                self.fds.pop(a[0], None); uc.reg_write(UC_ARM_REG_R0, 0)
            elif nr == 4:
                assert self.fds[a[0]] == LOG
                self.logs += uc.mem_read(a[1], a[2]).decode()
                uc.reg_write(UC_ARM_REG_R0, a[2])
            elif nr in (180, 181):
                assert self.fds.get(a[0]) == "/dev/mem"
                buf, n, pa = a[1], a[2], a[4]
                b, base = backing(pa, n)
                if b is None:
                    raise AssertionError(f"access outside known memory: pa={pa:#x} n={n}")
                off = pa - base
                if nr == 180:
                    uc.mem_write(buf, bytes(b[off:off + n]))
                else:
                    data = bytes(uc.mem_read(buf, n))
                    self.writes.append((pa, data))
                    if self.fail_write:
                        uc.reg_write(UC_ARM_REG_R0, -5 & 0xffffffff); return
                    if not (self.stuck and pa == DFENR_PA):
                        b[off:off + n] = data
                uc.reg_write(UC_ARM_REG_R0, n)
            else:
                raise AssertionError(f"unexpected syscall {nr}")

        mu.hook_add(UC_HOOK_INTR, intr)
        self.mu = mu

    def call(self, on):
        mu = self.mu
        mu.reg_write(UC_ARM_REG_SP, STACK_TOP - 0x100)
        mu.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        mu.reg_write(UC_ARM_REG_R0, on)
        entry = MOD_BASE + (self.on_off if on else self.off_off)
        mu.emu_start(entry | 1, LR_SENT, count=200000)
        r = mu.reg_read(UC_ARM_REG_R0)
        return r - (1 << 32) if r & 0x80000000 else r

    def changed(self):
        dm = [AVCAM_PHYS + i for i in range(len(self.mem)) if self.mem[i] != self.mem0[i]]
        ds = [SHM_PA + i for i in range(SHM_SIZE) if self.shm[i] != self.shm0[i]]
        return dm, ds


class T(unittest.TestCase):
    def test_01_header(self):
        c = Cam()
        self.assertEqual(c.magic, 0x444F4D53)
        self.assertEqual(c.name, "Photo Color Fix")
        self.assertTrue(c.flags & 8, "auto-on")
        self.assertFalse(c.flags & 4, "no relocation table")
        self.assertFalse(c.flags & 16, "not an action")
        self.assertEqual(c.nh, 0, "no hooks")
        self.assertEqual(c.on_off, c.off_off)
        self.assertEqual(STOCK_IMG[DFENR_PA - AVCAM_PHYS], 0, "firmware default of the byte is 0")
        self.assertEqual(STOCK_IMG[:16].hex(), "0a0000ea4f52494c0400000044605c63")

    def test_02_fixes_smooth(self):
        c = Cam(dfenr=0x20)
        self.assertEqual(c.call(1), 0)
        self.assertEqual(c.changed(), ([DFENR_PA], []))
        self.assertEqual(c.mem[DFENR_PA - AVCAM_PHYS], 0)
        self.assertEqual(c.logs, "pcf_fixed 00000020\n")

    def test_03_fixes_sharp(self):
        c = Cam(dfenr=0x10)
        self.assertEqual(c.call(1), 0)
        self.assertEqual(c.changed(), ([DFENR_PA], []))
        self.assertEqual(c.logs, "pcf_fixed 00000010\n")

    def test_04_stock_zero_writes_nothing(self):
        c = Cam(dfenr=0)
        self.assertEqual(c.call(1), 0)
        self.assertEqual(c.writes, [])
        self.assertEqual(c.logs, "pcf_ok 00000000\n")

    def test_05_unknown_value_left_alone(self):
        for v in (0x01, 0x30, 0x33, 0xff, 0x11, 0x21):
            c = Cam(dfenr=v)
            self.assertEqual(c.call(1), 0)
            self.assertEqual(c.writes, [], hex(v))
            self.assertEqual(c.logs, "pcf_other %08x\n" % v)

    def test_06_wrong_firmware_writes_nothing(self):
        c = Cam(dfenr=0x20, liro_ok=False)
        self.assertEqual(c.call(1), -2)
        self.assertEqual(c.writes, [])
        self.assertEqual(c.logs, "pcf_liro_bad 00000000\n")

    def test_07_old_ccnr_header_cleared(self):
        c = Cam(dfenr=0x20, hdr=ccnr_hdr(0x20))
        self.assertEqual(c.call(1), 0)
        self.assertEqual(c.changed(), ([DFENR_PA], [HDR_PA + 16]))
        self.assertEqual(c.shm[0xF10], 0)
        self.assertEqual(bytes(c.shm[0xF00:0xF10]), ccnr_hdr(0x20)[:16], "rest of the header untouched")
        self.assertEqual(c.logs, "pcf_fixed 00000020\npcf_ccnr_fixed 00000020\n")

    def test_08_old_ccnr_header_with_stock_saved(self):
        c = Cam(dfenr=0x20, hdr=ccnr_hdr(0x00))
        self.assertEqual(c.call(1), 0)
        self.assertEqual(c.changed(), ([DFENR_PA], []))
        self.assertEqual(c.logs, "pcf_fixed 00000020\npcf_ccnr_seen 00000000\n")

    def test_09_foreign_header_ignored(self):
        for h in (ccnr_hdr(0x20, magic=0x12345678), ccnr_hdr(0x20, ver=1)):
            c = Cam(dfenr=0, hdr=h)
            self.assertEqual(c.call(1), 0)
            self.assertEqual(c.writes, [])

    def test_10_write_does_not_stick(self):
        c = Cam(dfenr=0x20, stuck=True)
        self.assertEqual(c.call(1), -3)
        self.assertEqual(c.mem[DFENR_PA - AVCAM_PHYS], 0x20)
        self.assertEqual([w[0] for w in c.writes], [DFENR_PA, DFENR_PA], "wrote 0, then put back")
        self.assertEqual(c.writes[1][1], b"\x20")
        self.assertEqual(c.logs, "pcf_err 00000003\n")

    def test_11_write_error(self):
        c = Cam(dfenr=0x20, fail_write=True)
        self.assertEqual(c.call(1), -2)
        self.assertEqual(c.changed(), ([], []))
        self.assertEqual(c.logs, "pcf_err 00000002\n")

    def test_12_open_error(self):
        c = Cam(dfenr=0x20, fail_open=True)
        self.assertEqual(c.call(1), -1)
        self.assertEqual(c.writes, [])
        self.assertEqual(c.logs, "pcf_open_err 0000000d\n")

    def test_13_off_does_nothing(self):
        c = Cam(dfenr=0x20, hdr=ccnr_hdr(0x20))
        self.assertEqual(c.call(0), 0)
        self.assertEqual(c.opens, [])
        self.assertEqual(c.writes, [])

    def test_14_second_on_is_harmless(self):
        c = Cam(dfenr=0x20)
        c.call(1)
        c.call(1)
        self.assertEqual(c.changed(), ([DFENR_PA], []))
        self.assertEqual(c.logs, "pcf_fixed 00000020\npcf_ok 00000000\n")

    def test_15_fd_closed(self):
        c = Cam(dfenr=0x20, hdr=ccnr_hdr(0x10))
        c.call(1)
        self.assertEqual(c.fds, {}, "every fd closed")


if __name__ == "__main__":
    unittest.main()
