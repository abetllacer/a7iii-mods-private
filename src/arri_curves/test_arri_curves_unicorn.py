#!/usr/bin/env python3
"""Unicorn checks for ArriCurves.mod v2 (ARRI Classic | S-Cinetone): runs the real .mod code against an emulated
/dev/mem page built from the real 4.04 av-cam.bin (PA 0x03E7D000, record 31 at +0x90C).

Usage: re_venv/bin/python test_arri_curves_unicorn.py
"""
import hashlib
import json
import pathlib
import struct
import sys
import unittest

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, \
    UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MOD = HERE / "build" / "ArriCurves.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())["symbols"]
AVCAM = __import__("pathlib").Path(__import__("os").path.expanduser(__import__("os").environ.get("A7M3_WORK", "~/A7M3_WORK"))) / "emulator" / "a7m3_inputs" / "av-cam.bin"
AVCAM_LOAD_PA = 0x035C6000
PAGE_PA, REC_OFF, N = 0x03E7D000, 0x90C, 96
OLD_MOD = ROOT / "components" / "ArriCurves.mod"
OLD_OFF = {"legacy": 0x234, "arri": 0x2F4, "stock": 0x3B4}
CODE_BASE, STACK_BASE, RET, PAGE_VA = 0x10000000, 0x20000000, 0x30000000, 0x40000000
SMNU_MAGIC = 0x554E4D53

AV = AVCAM.read_bytes()
STOCK_PAGE = AV[PAGE_PA - AVCAM_LOAD_PA:PAGE_PA - AVCAM_LOAD_PA + 0x1000]
OLD = OLD_MOD.read_bytes()


def tab(blob, off):
    return bytes(blob[off:off + 2 * N])


T = {1: tab(STOCK_PAGE, REC_OFF), 2: tab(OLD, OLD_OFF["arri"]), 3: tab(OLD, OLD_OFF["legacy"])}


def parse_mod():
    raw = MOD.read_bytes()
    magic, ver, flags, name_b, code_sz, _fnv, bss, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
    code = raw[68 + 40 * nh:68 + 40 * nh + code_sz]
    return raw, flags, name_b.split(b"\0", 1)[0].decode(), code, bss, on_off, off_off, nh


RAW, FLAGS, NAME, CODE, BSS, ON_OFF, OFF_OFF, NHOOKS = parse_mod()
# S-Cinetone: the 4th 96-word code<<6 table embedded in the mod (the other three are proved below)
SC = None
for o in range(0, len(CODE) - 2 * N, 2):
    blk = CODE[o:o + 2 * N]
    w = struct.unpack("<96H", blk)
    if blk not in T.values() and all(x & 0x3F == 0 for x in w) and all(w[i] <= w[i + 1] for i in range(95)) \
            and w[0] and w[95] > 0xC000:
        SC = blk
        break
T[4] = SC


def run(page, entry, arg, curve=0, open_fail=False, mmap_fail=False, stuck=None):
    """Run one lifecycle call. page: bytearray(0x1000) modified in place. Returns (logs, calls)."""
    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    mu.mem_map(CODE_BASE, 0x10000); mu.mem_map(STACK_BASE, 0x10000); mu.mem_map(RET, 0x1000)
    mu.mem_map(PAGE_VA, 0x1000)
    mu.mem_write(CODE_BASE, CODE)
    mu.mem_write(CODE_BASE + SYMS["__smod_bss"], bytes([curve]) + bytes(BSS - 1))
    mu.mem_write(PAGE_VA, bytes(page))
    mu.reg_write(UC_ARM_REG_SP, STACK_BASE + 0xF000)
    mu.reg_write(UC_ARM_REG_R0, arg); mu.reg_write(UC_ARM_REG_LR, RET | 1)
    st = {"fd": 3, "fds": {}, "calls": [], "mapped": False}
    logs = []

    def cstr(a):
        out = bytearray()
        while (b := mu.mem_read(a, 1)[0]):
            out.append(b); a += 1
        return out.decode()

    def intr(uc, _intno, _):
        nr = uc.reg_read(UC_ARM_REG_R7)
        r0, r1, r2, r3, r4, r5 = (uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
                                                             UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5))
        ret = 0
        if nr == 5:
            p = cstr(r0)
            st["calls"].append(("open", p, r1))
            if p == "/dev/mem" and open_fail:
                ret = -13
            else:
                fd = st["fd"]; st["fd"] += 1
                st["fds"][fd] = "mem" if p == "/dev/mem" else "log:" + p
                ret = fd
        elif nr == 192:
            st["calls"].append(("mmap2", r1, r2, r3, r5))
            assert st["fds"].get(r4) == "mem", "mmap2 on a non-/dev/mem fd"
            if mmap_fail:
                ret = -12
            else:
                assert (r1, r2, r3, r5) == (0x1000, 3, 1, PAGE_PA >> 12), "maps something other than the page"
                st["mapped"] = True
                ret = PAGE_VA
        elif nr == 91:
            st["calls"].append(("munmap", r0, r1))
            assert (r0, r1) == (PAGE_VA, 0x1000)
            st["mapped"] = False
        elif nr == 4:
            assert st["fds"][r0].startswith("log:")
            logs.append(bytes(uc.mem_read(r1, r2)).decode().strip())
            ret = r2
        elif nr == 6:
            st["calls"].append(("close", r0))
            st["fds"].pop(r0)
        else:
            raise AssertionError(f"unexpected syscall {nr}")
        uc.reg_write(UC_ARM_REG_R0, ret & 0xFFFFFFFF)

    mu.hook_add(UC_HOOK_INTR, intr)
    if stuck is not None:
        idx, val, after = stuck if len(stuck) == 3 else (*stuck, 0)
        a = PAGE_VA + REC_OFF + 2 * idx
        seen = [0]

        def rd(uc, _acc, addr, _size, _v, _ud):
            if addr == a:
                seen[0] += 1
                if seen[0] > after:
                    uc.mem_write(a, struct.pack("<H", val))
        mu.hook_add(UC_HOOK_MEM_READ, rd, begin=a, end=a + 1)
    mu.emu_start((CODE_BASE + entry) | 1, RET)
    page[:] = mu.mem_read(PAGE_VA, 0x1000)
    assert not st["fds"], f"fds left open: {st['fds']}"
    assert not st["mapped"], "page left mapped"
    return logs, st["calls"]


def page_with(tid):
    p = bytearray(STOCK_PAGE)
    p[REC_OFF:REC_OFF + 2 * N] = T[tid]
    return p


def rec(p):
    return bytes(p[REC_OFF:REC_OFF + 2 * N])


def outside(p):
    return bytes(p[:REC_OFF]) + bytes(p[REC_OFF + 2 * N:])


ON = lambda p, **k: run(p, SYMS["ac_life"] - 1, 1, **k)
OFF = lambda p, **k: run(p, SYMS["ac_life"] - 1, 0, **k)
CFG = lambda p, **k: run(p, SYMS["ac_cfg"] - 1, 2, **k)


class TestArriCurves(unittest.TestCase):
    def test_01_header_and_menu(self):
        self.assertEqual(NAME, "Arri Curves")
        self.assertEqual(NHOOKS, 0)
        self.assertEqual(ON_OFF, SYMS["ac_life"]); self.assertEqual(OFF_OFF, SYMS["ac_life"])
        tail = RAW[68 + len(CODE):]
        magic, nitems, bss_off, _pad, cfg_off = struct.unpack_from("<IBBHI", tail, 0)
        self.assertEqual((magic, nitems, bss_off, cfg_off), (SMNU_MAGIC, 1, 0, SYMS["ac_cfg"]))
        nopt, dflt, label = struct.unpack_from("<BB2x24s", tail, 12)
        opts = [tail[40 + 18 * i:58 + 18 * i].split(b"\0", 1)[0].decode() for i in range(nopt)]
        self.assertEqual((label.split(b"\0", 1)[0].decode(), dflt, opts), ("Curve", 0, ["ARRI Classic", "S-Cinetone"]))
        self.assertNotIn(b"RLC1", RAW, "no relocation trailer expected")

    def test_02_tables_proved(self):
        self.assertEqual(hashlib.sha256(OLD).hexdigest()[:16], "24e9c3d38b42989a")
        self.assertEqual(AV.count(T[1]), 1, "stock record 31 unique in av-cam.bin")
        for tid in (1, 2, 3):
            self.assertEqual(CODE.count(T[tid]), 1, f"table {tid} embedded once")
        self.assertEqual(tab(OLD, OLD_OFF["stock"]), T[1])
        self.assertIsNotNone(SC)
        self.assertEqual(len({T[1], T[2], T[3], T[4]}), 4)

    def test_03_scinetone_shape(self):
        c = [w >> 6 for w in struct.unpack("<96H", T[4])]
        lvl = lambda k: (c[k] - 64) / 876 * 100
        self.assertTrue(all(c[i] <= c[i + 1] for i in range(95)))
        self.assertAlmostEqual(lvl(0), 1.5, delta=0.3)          # Sony: black 1.5 %
        self.assertAlmostEqual(lvl(32), 40.5, delta=0.5)        # knot 32 = 17.7 %: Sony graph 40.5 %
        self.assertAlmostEqual(lvl(56), 80.7, delta=0.5)        # knot 56 = 77 %: Sony graph ~80.7 %
        self.assertEqual(c[95], 1019)                           # top 109 % (Sony graph end), 10-bit max
        self.assertTrue(all(x == 1019 for x in c[81:]))         # flat from ~460 % (Sony's 460 % range)

    def test_04_on_writes_arri_only_192_bytes(self):
        p = page_with(1)
        logs, calls = ON(p)
        self.assertEqual(rec(p), T[2]); self.assertEqual(outside(p), outside(STOCK_PAGE))
        self.assertEqual(logs, ["ac_on 00020177"])
        self.assertEqual([c[0] for c in calls], ["open", "mmap2", "munmap", "close", "open", "close"])

    def test_05_on_again_is_idempotent(self):
        p = page_with(2)
        logs, _ = ON(p)
        self.assertEqual(rec(p), T[2]); self.assertEqual(logs, ["ac_on 00020261"])

    def test_06_cfg_switches_to_scinetone_and_back(self):
        p = page_with(2)
        logs, _ = CFG(p, curve=1)
        self.assertEqual(rec(p), T[4]); self.assertEqual(logs, ["ac_cfg 00040277"])
        logs, _ = CFG(p, curve=0)
        self.assertEqual(rec(p), T[2]); self.assertEqual(logs, ["ac_cfg 00020477"])
        self.assertEqual(outside(p), outside(STOCK_PAGE))

    def test_07_on_scinetone_from_stock_then_off(self):
        p = page_with(1)
        logs, _ = ON(p, curve=1)
        self.assertEqual(rec(p), T[4]); self.assertEqual(logs, ["ac_on 00040177"])
        logs, _ = OFF(p, curve=1)
        self.assertEqual(bytes(p), STOCK_PAGE); self.assertEqual(logs, ["ac_off 00010477"])

    def test_08_off_restores_stock_from_each_of_ours(self):
        for tid in (2, 3, 4):
            p = page_with(tid)
            logs, _ = OFF(p)
            self.assertEqual(bytes(p), STOCK_PAGE, tid)
            self.assertEqual(logs, [f"ac_off 00010{tid}77"])

    def test_09_off_on_stock_is_idempotent(self):
        p = page_with(1)
        logs, _ = OFF(p)
        self.assertEqual(bytes(p), STOCK_PAGE); self.assertEqual(logs, ["ac_off 00010161"])

    def test_10_unknown_content_is_never_written(self):
        p = page_with(1)
        p[REC_OFF + 40] ^= 0x40
        before = bytes(p)
        for fn, tag in ((ON, "ac_on 00020078"), (OFF, "ac_off 00010078"), (CFG, "ac_cfg 00020078")):
            logs, _ = fn(p)
            self.assertEqual(bytes(p), before); self.assertEqual(logs, [tag])

    def test_11_verify_failure_rolls_back(self):
        p = page_with(1)
        stock_w = struct.unpack_from("<H", T[1], 2 * 50)[0]
        logs, _ = ON(p, stuck=(50, stock_w))          # word 50 keeps reading back stock
        self.assertEqual(bytes(p), STOCK_PAGE); self.assertEqual(logs, ["ac_on 00020172"])   # 'r'

    def test_12_rollback_failure_is_reported(self):
        p = page_with(1)
        logs, _ = ON(p, stuck=(50, 0x1234, 1))        # word 50 reads right once (classify), then garbage
        self.assertEqual(logs, ["ac_on 00020152"])    # 'R'

    def test_13_open_and_map_failures(self):
        p = page_with(1)
        logs, calls = ON(p, open_fail=True)
        self.assertEqual(bytes(p), STOCK_PAGE); self.assertEqual(logs, ["ac_on 0002006f"])
        logs, calls = ON(p, mmap_fail=True)
        self.assertEqual(bytes(p), STOCK_PAGE); self.assertEqual(logs, ["ac_on 0002006d"])
        self.assertIn(("close", 3), calls)

    def test_14_opens_dev_mem_rw_sync_and_logs_to_arrivederci(self):
        p = page_with(1)
        _, calls = ON(p)
        opens = [c for c in calls if c[0] == "open"]
        self.assertEqual(opens[0][1:], ("/dev/mem", 0x101002))
        self.assertEqual(opens[1][1:], ("/tmp_bt/mods/arrivederci.log", 0x441))


if __name__ == "__main__":
    unittest.main(verbosity=2)
