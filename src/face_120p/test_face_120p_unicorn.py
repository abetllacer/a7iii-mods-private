#!/usr/bin/env python3
"""Unicorn tests for Face120p.mod against real FW 4.04 libObj.so + libSysDef.so bytes."""
import os
import pathlib
import struct
import unittest
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R4, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "Face120p.mod"
LIBOBJ = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib") + "/libObj.so")
LIBSYS = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib") + "/libSysDef.so")
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))

MOD_BASE, STACK_TOP, LR_SENT = 0x50000000, 0x50200000, 0x501ff000
OBJ_BASE, SYS_BASE = 0x10000000, 0x20000000
GFXENG_ADDR, PRH_MMAP_BASE, STUB_GET_INST, STUB_IS_REC = 0x30000000, 0x31000000, 0x30010001, 0x30010011
AVCAM_PA = 0x035c6000


class TestFace120p(unittest.TestCase):
    def test_api_relocations(self):
        raw = MOD.read_bytes()
        self.assertTrue(struct.unpack_from("<I", raw, 8)[0] & 4)
        off = 68 + struct.unpack_from("<I", raw, 44)[0]
        self.assertEqual(struct.unpack_from("<4sHH", raw, off), (b"RLC1", 2, 2))
        for i, (name, delta) in enumerate(((b"libObj.so", 0x5e1079), (b"viewUnified2.so", 0x2eddb3))):
            lo, hi, lib = struct.unpack_from("<II24s", raw, off + 8 + 32*i)
            self.assertEqual(lib.rstrip(b"\0"), name)
            self.assertEqual(struct.unpack_from("<I", raw, off + 72 + 4*i)[0], (i << 24) | (4*i))
            self.assertEqual(struct.unpack_from("<I", raw, 68 + 4*i)[0], lo + delta)
            self.assertLess(lo + delta, hi)

    def _run_case(self, corrupt_obj=False, corrupt_sys=False):
        raw = MOD.read_bytes()
        magic, ver, flags, name, csz, fnv, bss, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
        self.assertEqual((magic, ver, nh), (0x444f4d53, 2, 0))
        self.assertEqual(name.split(b"\0")[0], b"Face Track 120p")
        code = raw[68 : 68 + csz]

        obj_bytes = LIBOBJ.read_bytes()
        sys_bytes = LIBSYS.read_bytes()
        av_orig = bytearray(AVCAM.read_bytes())
        av_mem = bytearray(av_orig)
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x10000, 0x10000)
        uc.mem_map(GFXENG_ADDR, 0x20000)
        uc.mem_map(PRH_MMAP_BASE, 0x4000)
        uc.mem_write(MOD_BASE, code)
        # Stub f120_api[0] (GraphicsEngine::sys_getInstance) & f120_api[1] (isMovieRecording -> 0)
        uc.mem_write(MOD_BASE, struct.pack("<II", STUB_GET_INST, STUB_IS_REC))
        uc.mem_write(LR_SENT & ~0xfff, b"\0")

        # Map exact real FW 4.04 libObj.so pages (0xb4f000..0xb51000)
        uc.mem_map(OBJ_BASE + 0xb4f000, 0x2000)
        orig_obj = bytearray(obj_bytes[0xb4f000 : 0xb51000])
        if corrupt_obj:
            orig_obj[0x744] ^= 0xff
        uc.mem_write(OBJ_BASE + 0xb4f000, bytes(orig_obj))

        # Map real FW 4.04 libSysDef.so .data segment (VA 0x20000..0x289000, file offset 0x18000..)
        sys_len = 0x270000
        uc.mem_map(SYS_BASE + 0x20000, sys_len)
        orig_sys = bytearray(sys_bytes[0x18000 : 0x18000 + sys_len]).ljust(sys_len, b"\0")
        if corrupt_sys:
            orig_sys[0x06e634 - 0x20000] ^= 0xff
        uc.mem_write(SYS_BASE + 0x20000, bytes(orig_sys))

        maps = (
            f"{OBJ_BASE:08x}-{OBJ_BASE+0x1200000:08x} r-xp 00000000 1f:00 1 /usr/lib/libObj.so\n"
            f"{SYS_BASE:08x}-{SYS_BASE+0x0019000:08x} r-xp 00000000 1f:00 2 /usr/lib/libSysDef.so\n"
        ).encode()
        files, log, mprots, flushes = {}, [], [], []
        nfd = [10]
        mmap_used = [0]
        now_ms = [1000]

        def on_code(u, addr, size, ud):
            if (addr | 1) == STUB_GET_INST:
                u.reg_write(UC_ARM_REG_R0, GFXENG_ADDR)
                u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            elif (addr | 1) == STUB_IS_REC:
                u.reg_write(UC_ARM_REG_R0, 0)
                u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

        def svc(u, intno, ud):
            r0, r1, r2 = (u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            n = u.reg_read(UC_ARM_REG_R7)
            ret = 0
            if n == 5:
                path = bytes(u.mem_read(r0, 64)).split(b"\0")[0].decode()
                fd = nfd[0]; nfd[0] += 1
                files[fd] = [path, maps if path == "/proc/self/maps" else b"", 0]
                ret = fd
            elif n == 3:
                f = files[r0]
                ch = f[1][f[2]:f[2]+r2]; f[2] += len(ch)
                u.mem_write(r1, ch); ret = len(ch)
            elif n == 4:
                d = bytes(u.mem_read(r1, r2))
                if files[r0][0].endswith("face_120p.log"):
                    log.append(d.decode().strip())
                ret = len(d)
            elif n == 6:
                files.pop(r0, None)
            elif n == 125:
                mprots.append((r0, r1, r2))
            elif n == 192:  # mmap2
                ret = PRH_MMAP_BASE + mmap_used[0]
                mmap_used[0] += 0x1000
            elif n == 263:  # clock_gettime
                u.mem_write(r1, struct.pack("<II", now_ms[0] // 1000, (now_ms[0] % 1000) * 1000000))
                ret = 0
            elif n == 162:  # nanosleep
                ret = 0
            elif n == 180:  # pread64(fd, buf, count, pad, off_lo, off_hi)
                phys = u.reg_read(UC_ARM_REG_R4)
                if files[r0][0] == "/dev/mem":
                    fo = phys - AVCAM_PA
                    ch = bytes(av_mem[fo:fo+r2]) if 0 <= fo and fo + r2 <= len(av_mem) else b"\x00" * r2
                    u.mem_write(r1, ch); ret = len(ch)
            elif n == 181:  # pwrite64(fd, buf, count, pad, off_lo, off_hi)
                phys = u.reg_read(UC_ARM_REG_R4)
                if files[r0][0] == "/dev/mem":
                    fo = phys - AVCAM_PA
                    d = bytes(u.mem_read(r1, r2))
                    av_mem[fo:fo+r2] = d; ret = len(d)
            elif n == 0x0f0002:
                flushes.append((r0, r1))
            u.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

        uc.hook_add(UC_HOOK_CODE, on_code, begin=STUB_GET_INST & ~1, end=STUB_IS_REC)
        uc.hook_add(UC_HOOK_INTR, svc)

        def call(off, arg):
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_R0, arg)
            uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
            uc.emu_start((MOD_BASE + off) | 1, LR_SENT, count=500000)

        call(on_off, 1)
        after_on_obj = bytes(uc.mem_read(OBJ_BASE + 0xb4f000, 0x2000))
        after_on_sys = bytes(uc.mem_read(SYS_BASE + 0x20000, sys_len))
        after_on_av = (
            bytes(av_mem[0x56967e:0x569682]),
            bytes(av_mem[0x569690:0x569692]),
            bytes(av_mem[0x36eeec:0x36eeee]),
            bytes(av_mem[0x36ef0a:0x36ef0e]),
            bytes(av_mem[0x36ef38:0x36ef3a]),
        )
        if not corrupt_obj and not corrupt_sys:
            # Simulate camera power switch OFF -> ON reloading RTOS av-cam.bin from flash,
            # then verify PRH1 slot 3 auto-repairs all 5 RTOS sites after 1000 ms!
            av_mem[:] = av_orig
            now_ms[0] = 2500
            hub = struct.unpack("<I", uc.mem_read(GFXENG_ADDR + 0x22c, 4))[0]
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
            uc.emu_start(hub, LR_SENT, count=500000)
            self.assertIn("f120_repair 00000005", log)
            repaired_av = (
                bytes(av_mem[0x56967e:0x569682]),
                bytes(av_mem[0x569690:0x569692]),
                bytes(av_mem[0x36eeec:0x36eeee]),
                bytes(av_mem[0x36ef0a:0x36ef0e]),
                bytes(av_mem[0x36ef38:0x36ef3a]),
            )
            self.assertEqual(repaired_av, after_on_av)
            call(off_off, 0)
            self.assertEqual(struct.unpack("<I", uc.mem_read(PRH_MMAP_BASE + 8 + 3 * 4, 4))[0], 0)
        after_off_obj = bytes(uc.mem_read(OBJ_BASE + 0xb4f000, 0x2000))
        after_off_sys = bytes(uc.mem_read(SYS_BASE + 0x20000, sys_len))
        after_off_av = (
            bytes(av_mem[0x56967e:0x569682]),
            bytes(av_mem[0x569690:0x569692]),
            bytes(av_mem[0x36eeec:0x36eeee]),
            bytes(av_mem[0x36ef0a:0x36ef0e]),
            bytes(av_mem[0x36ef38:0x36ef3a]),
        )
        return orig_obj, orig_sys, after_on_obj, after_on_sys, after_off_obj, after_off_sys, log, mprots, flushes, after_on_av, after_off_av

    def test_01_on_and_off_exact_roundtrip(self):
        orig_o, orig_s, on_o, on_s, off_o, off_s, log, mprots, flushes, on_av, off_av = self._run_case()
        self.assertIn("f120_on 00160022", log)
        self.assertIn("f120_off 00160022", log)
        self.assertIn("f120_rtos_on 00000005", log)
        self.assertIn("f120_rtos_off 00000005", log)
        self.assertEqual(on_av, tuple(bytes.fromhex(h) for h in ("4ff00100", "0120", "0122", "4ff00102", "0123")))
        self.assertEqual(off_av, tuple(bytes.fromhex(h) for h in ("40eb0300", "0020", "0022", "42eb0c02", "0023")))
        self.assertNotEqual(on_o, bytes(orig_o))
        self.assertNotEqual(on_s, bytes(orig_s))
        self.assertEqual(off_o, bytes(orig_o), "OFF must restore libObj.so byte-for-byte")
        self.assertEqual(off_s, bytes(orig_s), "OFF must restore libSysDef.so byte-for-byte")
        self.assertEqual(len(flushes), 3)  # libObj ON + PRH1 init + libObj OFF
        self.assertEqual([p for _, _, p in mprots], [7, 5, 7, 5])

    def test_02_bad_obj_fingerprint_fails_closed(self):
        orig_o, orig_s, on_o, on_s, _, _, log, mprots, _, _, _ = self._run_case(corrupt_obj=True)
        self.assertTrue(any("f120_obj_fp" in x for x in log), log)
        self.assertEqual((on_o, on_s, mprots), (bytes(orig_o), bytes(orig_s), []))

    def test_03_bad_sysdef_fingerprint_fails_closed(self):
        orig_o, orig_s, on_o, on_s, _, _, log, mprots, _, _, _ = self._run_case(corrupt_sys=True)
        self.assertTrue(any("f120_sys_fp" in x for x in log), log)
        self.assertEqual((on_o, on_s, mprots), (bytes(orig_o), bytes(orig_s), []))


if __name__ == "__main__":
    unittest.main(verbosity=2)
