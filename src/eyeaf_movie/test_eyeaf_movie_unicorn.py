#!/usr/bin/env python3
"""Unicorn tests for EyeAFMovie.mod against the real FW 4.04 libObj.so bytes (sha256 1117453a...)."""
import hashlib
import pathlib
import struct
import unittest
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, \
    UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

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
AVCAM = pathlib.Path("/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/emulator/a7m3_inputs/av-cam.bin")
AV_PA, AV_LO, AV_HI, MAP_VA = 0x035c6000, 0x02e68000, 0x048c6000, 0x60000000
CORE_WORDS = {0x045fffec: 1, 0x045fffe4: 0, 0x043b6e68: 0x63b33a9f, 0x043b6e6c: 0x63dad781, 0x043b6e74: 0x10}
CORE_TAGS = ("ea_guard", "ea_last", "ea_c13f", "ea_ceye", "ea_ctgt", "ea_cown20", "ea_cown10", "ea_cmask",
             "ea_core_bad", "ea_core_open", "ea_gotblk", "ea_bA", "ea_bB", "ea_s544", "ea_set", "ea_dbg", "ea_rd_err")
TEST_C_TAGS = ("ea_ceye", "ea_ctgt", "ea_cown20", "ea_cown10", "ea_cmask", "ea_core_bad", "ea_core_open")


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

    def _make(self, site_bytes=None, recording=0, map_lib=True, corrupt_on_first_flush=False, stat=(1, 1, 0x2bb9),
              core_words=None, core_patch=None, mem_open_err=0):
        av = bytearray(AVCAM.read_bytes())
        for pa, v in (core_patch or {}).items():
            av[pa - AV_PA] = v
        words = dict(CORE_WORDS if core_words is None else core_words)

        def core_page(page):
            out = bytearray(0x1000)
            if AV_PA <= page < AV_PA + len(av):
                out[:] = av[page - AV_PA:page - AV_PA + 0x1000].ljust(0x1000, b"\0")
            for pa, v in words.items():
                if pa & ~0xfff == page:
                    out[pa & 0xfff:(pa & 0xfff) + 4] = struct.pack("<I", v)
            return bytes(out)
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
        ctx = dict(files={}, log=[], mprots=[], flushes=[], nfd=[10], maps=[], unmaps=[], opens=[], live={})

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
                ctx["opens"].append((path, r1))
                if path == "/dev/mem" and mem_open_err:
                    u.reg_write(UC_ARM_REG_R0, (-mem_open_err) & 0xffffffff)
                    return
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
            elif n == 192:
                r3, r4, r5 = (u.reg_read(x) for x in (UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5))
                self.assertEqual(ctx["files"][r4][0], "/dev/mem")
                page = r5 << 12
                ctx["maps"].append((r0, r1, r2, r3, page))
                va = MAP_VA + 0x1000 * len(ctx["maps"])
                u.mem_map(va, 0x1000)
                u.mem_write(va, core_page(page))
                ctx["live"][va] = page
                ret = va
            elif n == 91:
                ctx["unmaps"].append((r0, r1))
                ctx["live"].pop(r0)
                u.mem_unmap(r0, 0x1000)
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
        ctx["acts"] = lambda: [x for x in ctx["log"] if x.split()[0] not in CORE_TAGS]
        ctx["only"] = lambda *t: [x for x in ctx["log"] if x.split()[0] in t]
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
        sent = ["ea_guard 00000001", "ea_last 00000001", "ea_c13f 00002bb9"]
        self.assertEqual(ctx["log"][:3], sent)
        self.assertTrue(ctx["data_same"](), "the status object is only read")
        call(0)
        self.assertEqual(ctx["only"]("ea_guard", "ea_last", "ea_c13f"), sent * 2)
        self.assertTrue(ctx["data_same"]())

    def test_10_object_not_built_logs_guard_only(self):
        call, site, page_now, orig, ctx = self._make(stat=(0, 0x55, 0x66))
        call(1)
        self.assertEqual(ctx["only"]("ea_guard", "ea_last", "ea_c13f", "ea_on"), ["ea_guard 00000000", "ea_on 00000002"])
        self.assertTrue(ctx["data_same"]())

    def test_11_core_reads_are_read_only(self):
        call, site, page_now, orig, ctx = self._make()
        call(1); call(0)
        core = ["ea_ceye 00000001", "ea_ctgt 00000000", "ea_cown20 63dad781", "ea_cown10 63b33a9f", "ea_cmask 00000010"]
        self.assertEqual(ctx["only"](*TEST_C_TAGS), core * 2)
        self.assertEqual(ctx["acts"](), ["ea_on 00000002", "ea_off 00000001"])
        self.assertIn(("/dev/mem", 0x80000), ctx["opens"], "O_RDONLY|O_CLOEXEC, no O_SYNC")
        self.assertNotIn("/dev/mem", [p for p, fl in ctx["opens"] if fl != 0x80000])
        for addr, length, prot, flags, page in ctx["maps"]:
            self.assertEqual((addr, length, prot, flags), (0, 4096, 1, 1), "one PROT_READ MAP_SHARED page")
            self.assertTrue(AV_LO <= page < AV_HI)
        self.assertEqual(len(ctx["maps"]), len(ctx["unmaps"]))
        self.assertEqual(ctx["live"], {}, "every page unmapped")
        self.assertNotIn("/dev/mem", [f[0] for f in ctx["files"].values()], "fd closed")

    def test_12_core_fingerprint_mismatch_reads_nothing_else(self):
        for pa, code in ((0x035c6004, 1), (0x03be05da, 3), (0x03b2df14, 4), (0x03dad77c, 5), (0x03b2c124, 6)):
            if code == 6:
                call, site, page_now, orig, ctx = self._make(core_patch={pa: 0x77})
                call(1)
                self.assertEqual(ctx["only"](*CORE_TAGS[3:])[-1], "ea_core_bad 00000006")
                self.assertEqual(ctx["only"]("ea_gotblk", "ea_bA", "ea_bB", "ea_s544", "ea_set", "ea_dbg"), [])
                self.assertNotIn(0x045cc000, [m[4] for m in ctx["maps"]])
                self.assertNotIn(0x04623000, [m[4] for m in ctx["maps"]])
                self.assertEqual(site(), PATCH)
                self.assertEqual(ctx["live"], {})
                continue
            call, site, page_now, orig, ctx = self._make(core_patch={pa: 0x77})
            call(1)
            self.assertEqual(ctx["only"](*CORE_TAGS[3:]), ["ea_core_bad %08x" % code])
            self.assertNotIn(0x045ff000, [m[4] for m in ctx["maps"]])
            self.assertNotIn(0x043b6000, [m[4] for m in ctx["maps"]])
            self.assertEqual(site(), PATCH, "the libObj switch still works")
            self.assertEqual(ctx["live"], {})

    def test_13_core_open_error_is_logged_and_switch_still_works(self):
        call, site, page_now, orig, ctx = self._make(mem_open_err=13)
        call(1)
        self.assertEqual(ctx["only"](*CORE_TAGS[3:]), ["ea_core_open 0000000d"])
        self.assertEqual(site(), PATCH)
        self.assertEqual(ctx["maps"], [])

    def test_14_core_addresses_match_the_firmware(self):
        """The setter stores into 0x645ff774+0x878; the lock keeps its mask at 0x643b6e74 and the bit-0x20 taker's
        lr at 0x643b6e6c; the eye-detector start takes bit 0x20 (VA = PA + 0x60000000)."""
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        av = AVCAM.read_bytes(); B = 0x635C6000
        lit = lambda a: struct.unpack_from("<I", av, a - B)[0]
        self.assertEqual(lit(0x63be05f8) + 0x63be05d8 + 0x878, 0x645fffec)
        self.assertEqual(lit(0x63b2e028) + 0x63b2df24, 0x643b6e74)
        self.assertEqual(lit(0x63b2e030) + 0x63b2df48 + 4, 0x643b6e6c)
        ins = [(i.mnemonic, i.op_str) for i in md.disasm(av[0x63dad77a - B:0x63dad798 - B], 0x63dad77a)]
        self.assertEqual(ins[0], ("movs", "r0, #0x20"))
        self.assertEqual(ins[1], ("bl", "#0x63b2df10"))
        self.assertEqual(ins[-1], ("bl", "#0x63b26c60"))

        # test d: copier 0x63b2c122 (in 0x63b2beb4) reads the block that GOT slot 0x6475c4a4 points to
        r5 = lit(0x63b2c1b0) + 0x63b2bec0 + 4
        self.assertEqual(r5 + lit(0x63b2c1b8), 0x6475c4a4)
        self.assertEqual(lit(0x6475c4a4), 0x645cc630)
        self.assertEqual((lit(0x64727278), lit(0x6472727c)), (0x645cc530, 0x645cc630))
        ins = [(i.mnemonic, i.op_str) for i in md.disasm(av[0x63b2bece - B:0x63b2bed0 - B], 0x63b2bece)]
        self.assertEqual(ins[0], ("ldr", "r7, [r5, r3]"))
        ins = [(i.mnemonic, i.op_str) for i in md.disasm(av[0x63b2c122 - B:0x63b2c12a - B], 0x63b2c122)]
        self.assertEqual(ins, [("ldrh.w", "r3, [r7, #0xa0]"), ("strh.w", "r3, [r4, #0x200]")])
        ins = [(i.mnemonic, i.op_str) for i in md.disasm(av[0x63dad75c - B:0x63dad760 - B], 0x63dad75c)]
        self.assertEqual(ins[0], ("ldrb.w", "r3, [r4, #0x201]"))

    def test_15_test_d_dumps_match_memory(self):
        call, site, page_now, orig, ctx = self._make()
        call(1)
        av = AVCAM.read_bytes()
        def rows(tag, pa, n, rel):
            b = av[pa - AV_PA:pa - AV_PA + n]
            return ["%s %03x %s" % (tag, pa - rel + o, b[o:o + 32].hex()) for o in range(0, n, 32)]
        want = (["ea_gotblk 645cc630"] + rows("ea_bA", 0x045cc530, 256, 0x045cc530)
                + rows("ea_bB", 0x045cc630, 256, 0x045cc630)
                + ["ea_s544 %08x" % struct.unpack_from("<I", av, 0x045ff774 + 0x544 - AV_PA)[0]]
                + rows("ea_set", 0x045ff774 + 0x830, 0x50, 0x045ff774)[:-1])
        got = ctx["only"]("ea_gotblk", "ea_bA", "ea_bB", "ea_s544", "ea_set", "ea_dbg", "ea_rd_err")
        # the settings rows carry the CORE_WORDS overrides (+0x870 = 0, +0x878 = 1): check them separately
        self.assertEqual(got[:1 + 8 + 8 + 1 + 2], want[:1 + 8 + 8 + 1 + 2])
        last = got[1 + 8 + 8 + 1 + 2]
        self.assertTrue(last.startswith("ea_set 870 00000000") and last[len("ea_set 870 ") + 16:len("ea_set 870 ") + 24] == "01000000", last)
        self.assertEqual(got[-1:], rows("ea_dbg", 0x04623ca6, 0x20, 0x04623ca6))
        self.assertEqual(len(got), 1 + 8 + 8 + 1 + 3 + 1)
        for addr, length, prot, flags, page in ctx["maps"]:
            self.assertEqual((addr, length, prot, flags), (0, 4096, 1, 1))
            self.assertTrue(AV_LO <= page < AV_HI)
        self.assertEqual(ctx["live"], {})
        self.assertEqual(site(), PATCH)


if __name__ == "__main__":
    unittest.main(verbosity=2)
