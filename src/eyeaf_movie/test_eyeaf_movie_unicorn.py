#!/usr/bin/env python3
"""Unicorn tests for EyeAFMovie.mod against the real FW 4.04 libObj.so bytes (sha256 1117453a...)."""
import hashlib
import pathlib
import struct
import unittest
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R7, UC_ARM_REG_SP, \
    UC_ARM_REG_LR, UC_ARM_REG_PC

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "EyeAFMovie.mod"
LIBOBJ = pathlib.Path("/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/emulator/a7m3_extracted_404/usr/lib/libObj.so")
OBJ_SHA = "1117453a969c9ded"

MOD_BASE, STACK_TOP, LR_SENT = 0x50000000, 0x50200000, 0x501ff000
OBJ_BASE, STUB_IS_REC = 0x10000000, 0x30010011
PG = 0xa83000                     # libObj page holding the site (+0xa83f18)
SITE = 0xa83f18
STOCK = bytes.fromhex("40f2e140d9f12eff05465046")
PATCH = bytes.fromhex("40f2e14000200 0bf05465046".replace(" ", ""))
DATA_PG, GUARD, STAT = 0x1329000, 0x13294c0, 0x13294c4   # libObj .bss pages holding the status object


class TestEyeAFMovie(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obj = LIBOBJ.read_bytes()
        assert hashlib.sha256(cls.obj).hexdigest().startswith(OBJ_SHA), "not the 4.04 libObj"

    def test_00_site_is_sonys_eye_af_decision(self):
        """The site really is movw r0,#0x4e1 ; bl GetInhInfo-wrapper, followed by the eye-AF param 0xc17d."""
        self.assertEqual(self.obj[SITE:SITE + 12], STOCK)
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        ins = [(i.mnemonic, i.op_str) for i in md.disasm(self.obj[SITE:SITE + 0x64], SITE)]
        self.assertEqual(ins[0], ("movw", "r0, #0x4e1"))
        self.assertEqual(ins[1], ("bl", "#0xc5dd7c"))
        self.assertIn(("movw", "r1, #0xc17d"), ins)
        self.assertIn(("movw", "r1, #0x2c17"), ins)
        patched = [(i.mnemonic, i.op_str) for i in md.disasm(PATCH, SITE)]
        self.assertEqual(patched[:4], [("movw", "r0, #0x4e1"), ("movs", "r0, #0"), ("nop", ""), ("mov", "r5, r0")])

    def test_00b_status_object_addresses(self):
        """The getter +0x9fc92c returns the static at GOT +0x1272838 (guard at GOT +0x126e524); both lie in libObj's
        .bss (second PT_LOAD: va 0x11fd054, memsz 0x131a88, file offset = va - 0x8000)."""
        def got(va):
            return struct.unpack_from("<I", self.obj, va - 0x8000)[0]
        self.assertEqual(got(0x126e524), GUARD)
        self.assertEqual(got(0x1272838), STAT)
        for a in (GUARD, STAT + 0x1530, STAT + 0x18a4 + 3):
            self.assertTrue(0x11fd054 <= a < 0x11fd054 + 0x131a88)
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        get = [(i.mnemonic, i.op_str) for i in md.disasm(self.obj[0xb10b70:0xb10b8e], 0xb10b70)]
        put = [(i.mnemonic, i.op_str) for i in md.disasm(self.obj[0xb10b8e:0xb10ba8], 0xb10b8e)]
        self.assertIn(("add.w", "r5, r0, #0x1880"), get)
        self.assertIn(("ldr", "r5, [r5, #0x24]"), get)
        self.assertIn(("str", "r6, [r5, #0x24]"), put)

    def test_01_relocation_table(self):
        raw = MOD.read_bytes()
        self.assertTrue(struct.unpack_from("<I", raw, 8)[0] & 4)
        off = 68 + struct.unpack_from("<I", raw, 44)[0]
        self.assertEqual(struct.unpack_from("<4sHH", raw, off), (b"RLC1", 1, 1))   # 1 library, 1 entry
        lo, hi, lib = struct.unpack_from("<II24s", raw, off + 8)
        self.assertEqual(struct.unpack_from("<I", raw, off + 8 + 32)[0], 0)      # entry: library 0, word 0
        self.assertEqual(lib.rstrip(b"\0"), b"viewUnified2.so")
        self.assertEqual(struct.unpack_from("<I", raw, 68)[0], lo + 0x2eddb3)
        self.assertLess(lo + 0x2eddb3, hi)

    def _make(self, site_bytes=None, recording=0, map_lib=True, corrupt_on_first_flush=False, stat=(1, 1, 0x2bb9)):
        raw = MOD.read_bytes()
        magic, ver, flags, name, csz, fnv, bss, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
        self.assertEqual((magic, ver, nh), (0x444f4d53, 2, 0))
        self.assertEqual(name.split(b"\0")[0], b"Eye AF Movie test")
        self.assertEqual(on_off, off_off)
        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x10000, 0x10000)
        uc.mem_map(STUB_IS_REC & ~0xfff, 0x1000)
        uc.mem_write(MOD_BASE, raw[68:68 + csz])
        uc.mem_write(MOD_BASE, struct.pack("<I", STUB_IS_REC))
        uc.mem_map(OBJ_BASE + PG, 0x2000)
        page = bytearray(self.obj[PG:PG + 0x2000])
        if site_bytes is not None:
            page[SITE - PG:SITE - PG + 12] = site_bytes
        uc.mem_write(OBJ_BASE + PG, bytes(page))
        # libObj .bss: status object guard (+0x13294c0), last eye value (+0x13294c4 +0x18a4), last 0xc13f (+0x1530)
        uc.mem_map(OBJ_BASE + DATA_PG, 0x2000)
        uc.mem_write(OBJ_BASE + GUARD, struct.pack("<I", stat[0]))
        uc.mem_write(OBJ_BASE + STAT + 0x18a4, struct.pack("<I", stat[1]))
        uc.mem_write(OBJ_BASE + STAT + 0x1530, struct.pack("<I", stat[2]))
        data0 = bytes(uc.mem_read(OBJ_BASE + DATA_PG, 0x2000))
        maps = (f"{OBJ_BASE:08x}-{OBJ_BASE + 0x1200000:08x} r-xp 00000000 1f:00 1 /usr/lib/libObj.so\n"
                if map_lib else "00008000-00010000 r-xp 00000000 1f:00 1 /usr/bin/im.elf\n").encode()
        ctx = dict(files={}, log=[], mprots=[], flushes=[], nfd=[10])

        def on_code(u, addr, size, ud):
            if (addr | 1) == STUB_IS_REC:
                u.reg_write(UC_ARM_REG_R0, recording)
                u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

        def svc(u, intno, ud):
            r0, r1, r2 = (u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
            n = u.reg_read(UC_ARM_REG_R7)
            ret = 0
            if n == 5:
                path = bytes(u.mem_read(r0, 64)).split(b"\0")[0].decode()
                fd = ctx["nfd"][0]; ctx["nfd"][0] += 1
                ctx["files"][fd] = [path, maps if path == "/proc/self/maps" else b"", 0]
                ret = fd
            elif n == 3:
                f = ctx["files"][r0]
                ch = f[1][f[2]:f[2] + r2]; f[2] += len(ch)
                u.mem_write(r1, ch); ret = len(ch)
            elif n == 4:
                d = bytes(u.mem_read(r1, r2))
                if ctx["files"][r0][0].endswith("eyeaf_movie.log"):
                    ctx["log"].append(d.decode().strip())
                ret = len(d)
            elif n == 6:
                ctx["files"].pop(r0, None)
            elif n == 125:
                ctx["mprots"].append((r0, r1, r2))
            elif n == 0x0f0002:
                ctx["flushes"].append((r0, r1))
                if corrupt_on_first_flush and len(ctx["flushes"]) == 1:
                    u.mem_write(OBJ_BASE + SITE + 5, b"\x77")
            else:
                raise AssertionError("unexpected syscall %d" % n)
            u.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

        uc.hook_add(UC_HOOK_CODE, on_code, begin=STUB_IS_REC & ~1, end=STUB_IS_REC)
        uc.hook_add(UC_HOOK_INTR, svc)

        def call(arg):
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_R0, arg)
            uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
            uc.emu_start((MOD_BASE + on_off) | 1, LR_SENT, count=500000)

        def site():
            return bytes(uc.mem_read(OBJ_BASE + SITE, 12))

        def page_now():
            return bytes(uc.mem_read(OBJ_BASE + PG, 0x2000))
        ctx["data_same"] = lambda: bytes(uc.mem_read(OBJ_BASE + DATA_PG, 0x2000)) == data0
        ctx["acts"] = lambda: [x for x in ctx["log"] if x.split()[0] not in ("ea_guard", "ea_last", "ea_c13f")]
        return call, site, page_now, bytes(page), ctx

    def test_02_on_off_roundtrip(self):
        call, site, page_now, orig, ctx = self._make()
        call(1)
        self.assertEqual(site(), PATCH)
        diff = [i for i in range(0x2000) if page_now()[i] != orig[i]]
        self.assertEqual(diff, [SITE - PG + 4 + k for k in range(4)], "only the 4 call bytes change")
        call(0)
        self.assertEqual(page_now(), orig, "Off restores the page byte for byte")
        self.assertEqual(ctx["acts"](), ["ea_on 00000002", "ea_off 00000001"])
        pg = OBJ_BASE + PG
        self.assertEqual(ctx["mprots"], [(pg, 0x1000, 7), (pg, 0x1000, 5), (pg, 0x1000, 7), (pg, 0x1000, 5)])
        self.assertEqual(ctx["flushes"], [(OBJ_BASE + SITE + 4, OBJ_BASE + SITE + 8)] * 2)

    def test_03_on_twice_writes_once(self):
        call, site, page_now, orig, ctx = self._make()
        call(1); call(1)
        self.assertEqual(site(), PATCH)
        self.assertEqual(len(ctx["mprots"]), 2)
        self.assertEqual(ctx["acts"](), ["ea_on 00000002", "ea_on 00000002"])

    def test_04_unexpected_bytes_fail_closed(self):
        bad = bytearray(STOCK); bad[6] ^= 0xff
        call, site, page_now, orig, ctx = self._make(site_bytes=bytes(bad))
        call(1); call(0)
        self.assertEqual(page_now(), orig)
        self.assertEqual(ctx["mprots"], [])
        self.assertTrue(ctx["acts"]()[0].startswith("ea_bad "), ctx["log"])

    def test_05_patched_by_someone_else_left_alone(self):
        call, site, page_now, orig, ctx = self._make(site_bytes=PATCH)
        call(1); call(0)
        self.assertEqual(site(), PATCH, "Off never restores a patch this mod did not write")
        self.assertEqual(ctx["mprots"], [])
        self.assertEqual(ctx["acts"](), ["ea_other 00000002", "ea_on 00000002", "ea_other 00000002", "ea_off 00000002"])

    def test_06_recording_skips(self):
        call, site, page_now, orig, ctx = self._make(recording=1)
        call(1)
        self.assertEqual(page_now(), orig)
        self.assertEqual(ctx["acts"](), ["ea_rec_skip 00000001"])

    def test_07_no_lib_does_nothing(self):
        call, site, page_now, orig, ctx = self._make(map_lib=False)
        call(1)
        self.assertEqual(page_now(), orig)
        self.assertEqual(ctx["acts"](), ["ea_nolib 00000000"])

    def test_08_readback_mismatch_rolls_back(self):
        call, site, page_now, orig, ctx = self._make(corrupt_on_first_flush=True)
        call(1)
        self.assertEqual(page_now(), orig, "rollback puts the stock bytes back")
        self.assertEqual(ctx["acts"](), ["ea_rollback 00000001", "ea_on 00000001"])
        self.assertEqual([p for _, _, p in ctx["mprots"]], [7, 5])

    def test_09_logs_what_sony_last_sent_read_only(self):
        call, site, page_now, orig, ctx = self._make(stat=(1, 1, 0x2bb9))
        call(1)
        self.assertEqual(ctx["log"][:3], ["ea_guard 00000001", "ea_last 00000001", "ea_c13f 00002bb9"])
        self.assertTrue(ctx["data_same"](), "the status object is only read")
        call(0)
        self.assertEqual(ctx["log"][4:7], ["ea_guard 00000001", "ea_last 00000001", "ea_c13f 00002bb9"])
        self.assertTrue(ctx["data_same"]())

    def test_10_object_not_built_logs_guard_only(self):
        call, site, page_now, orig, ctx = self._make(stat=(0, 0x55, 0x66))
        call(1)
        self.assertEqual(ctx["log"], ["ea_guard 00000000", "ea_on 00000002"])
        self.assertTrue(ctx["data_same"]())


if __name__ == "__main__":
    unittest.main(verbosity=2)
