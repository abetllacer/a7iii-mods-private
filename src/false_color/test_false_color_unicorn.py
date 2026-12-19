#!/usr/bin/env python3
"""Unicorn tests for FalseColor.mod (ILCE-7M3 4.04, LCD false colour through Sony's stored panel tables).

Emulates: syscalls (open/write/close/mmap2/munmap) and a physical-memory model of everything the mod maps through
/dev/mem: the av-cam.bin 4.04 code pages it fingerprints (real bytes), the RTOS RAM window with Sony's five stored
panel tables and matrix structs (real values from LV Probe camera run 2, stock_fixture.json), the valid-flag page and
the monitor-LUT mode page. Every store into a /dev/mem map is checked against the exact set of u16 table entries and
chroma-corrector bytes the mod may change; read-only maps are mapped read-only, so any other store faults.

What emulation cannot show: the picture on the LCD. That needs the camera (README camera steps).
"""
import json
import pathlib
import struct
import unittest

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE, UC_HOOK_MEM_WRITE,
    UC_HOOK_MEM_WRITE_PROT, UC_HOOK_MEM_READ_PROT, UC_HOOK_MEM_READ_UNMAPPED, UC_HOOK_MEM_WRITE_UNMAPPED,
    UC_PROT_NONE, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_ALL,
)
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
    UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "FalseColor.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
FIX = json.loads((HERE / "stock_fixture.json").read_text())
AVCAM = pathlib.Path("/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/emulator/a7m3_inputs/av-cam.bin")
AV_BASE = 0x635C6000

MOD_BASE, STACK_TOP = 0x50000000, 0x50400000
POOL_VA, POOL_SIZE = 0x60000000, 0x01000000
LR_SENT = 0x500ff000
O_RDONLY_SYNC, O_RDWR_SYNC = 0x101000, 0x101002

WIN_PA, WIN_LEN = 0x0462b000, 0x8000
FLAG_PG, MODE_PG = 0x0468b000, 0x0439c000
CODE_PAGES = [0x03a53000, 0x03a68000, 0x03a69000, 0x03a7e000, 0x03d7d000]
RGB = [0x04632af4, 0x0462e046, 0x046329f4, 0x0462fa1a, 0x0462baca]
MAT = [0x046303b0, 0x04630d50, 0x046302ce, 0x04631890, 0x046309e6]

# The spec the C code must implement (false_color.c): chroma bytes zero, matrix 1 untouched, palette colours (G, B, R).
IDENT = [0x200, 0, 0, 0, 0x200, 0, 0, 0, 0x200]
COL = [(0, 0, 0), (0, 820, 560), (300, 1023, 0), (820, 60, 60), (470, 760, 1023), (960, 0, 1000),
       (560, 0, 1023), (0, 0, 1023)]
PAL = [
    [1, 2, 0, 0, 0, 0, 3, 3, 0, 4, 0, 0, 0, 0, 0, 5, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7],   # Rec709
    [1, 2, 0, 0, 0, 0, 3, 3, 4, 0, 0, 0, 0, 5, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7],   # S-Log3
]
ENTRY = {RGB[m] + 0x50 * c + 2 * k: ("t", m, c, k) for m in range(5) for c in range(3) for k in range(33)}
YC = {MAT[m] + 4 + j: ("y", m, j) for m in range(5) for j in range(16)}
ALLOWED = set(ENTRY) | set(YC)
ALLOWED_BYTES = {pa + i for pa in ENTRY for i in (0, 1)} | set(YC)
FP_BYTES = [0x03a68388, 0x03a68f9e, 0x03a531c2, 0x03d7d1e8, 0x03a7ecb0, 0x03a7ef00, 0x03d7d090]   # one per range


def stock_rgb(m, c, k):
    return FIX["rgb"][str(m)]["u16"][40 * c + k]


def expected_rgb(p, m, c, k):
    ci = PAL[p][k]
    return COL[ci][c] if ci else stock_rgb(m, c, k)


class Cam:
    def __init__(self):
        raw = MOD.read_bytes()
        magic, ver, flags, name, csz, fnv, bss, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
        self.name = name.split(b"\0")[0].decode()
        self.nhooks = nh
        code = raw[68 + nh * 40: 68 + nh * 40 + csz]
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x20000, 0x20000)
        uc.mem_map(POOL_VA, POOL_SIZE, UC_PROT_NONE)
        uc.mem_write(MOD_BASE, bytes(code))
        uc.mem_write(LR_SENT & ~0xfff, b"\0")
        self.bss = MOD_BASE + SYMS["symbols"]["__smod_bss"]
        self.bss_size = SYMS["bss"]

        av = AVCAM.read_bytes()
        self.phys = {}
        for pg in CODE_PAGES:
            off = pg + 0x60000000 - AV_BASE
            self.phys[pg] = bytearray(av[off: off + 0x1000])
        for pg in range(WIN_PA, WIN_PA + WIN_LEN, 0x1000):
            self.phys[pg] = bytearray(b"\xa5" * 0x1000)
        for m in range(5):
            r = FIX["rgb"][str(m)]
            self.poke(r["pa"], struct.pack("<113H", *r["u16"]))
            x = FIX["mat"][str(m)]
            self.poke(x["pa"], bytes.fromhex(x["hex"]))
        self.phys[FLAG_PG] = bytearray(0x1000)
        self.phys[FLAG_PG][0xc88] = 1
        self.phys[FLAG_PG][0x586] = 1
        self.phys[MODE_PG] = bytearray(0x1000)
        self.stock = {pg: bytes(b) for pg, b in self.phys.items()}

        self.files, self.fdata, self.next_fd = {}, {}, 10
        self.maps, self.map_log, self.pool_next = {}, [], POOL_VA
        self.writes, self.bad = [], []
        self.sticky, self.pending = set(), []
        uc.hook_add(UC_HOOK_INTR, self._svc)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._wr, begin=POOL_VA, end=POOL_VA + POOL_SIZE - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE_PROT, lambda *a: self._fault("write-protected", a[2]))
        uc.hook_add(UC_HOOK_MEM_READ_PROT, lambda *a: self._fault("read-unmapped", a[2]))
        uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED, lambda *a: self._fault("read-unmapped", a[2]))
        uc.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, lambda *a: self._fault("write-unmapped", a[2]))
        uc.hook_add(UC_HOOK_CODE, self._revert)

    # ---- physical memory model ----
    def poke(self, pa, data):
        for i, b in enumerate(data):
            self.phys[(pa + i) & ~0xfff][(pa + i) & 0xfff] = b

    def peek(self, pa, n):
        return bytes(self.phys[(pa + i) & ~0xfff][(pa + i) & 0xfff] for i in range(n))

    def u16(self, pa):
        return struct.unpack("<H", self.peek(pa, 2))[0]

    def table(self, m, c):
        return [self.u16(RGB[m] + 0x50 * c + 2 * k) for k in range(33)]

    def mat1(self, m):
        return [self.u16(MAT[m] + 0x2a + 2 * j) for j in range(9)]

    def yc(self, m):
        return list(self.peek(MAT[m] + 4, 16))

    def is_stock(self):
        return all(bytes(self.phys[pg]) == self.stock[pg] for pg in self.stock)

    def changed(self):
        out = set()
        for pg, b in self.phys.items():
            s = self.stock[pg]
            out |= {pg + i for i in range(0x1000) if b[i] != s[i]}
        return out

    # ---- hooks ----
    def _fault(self, what, addr):
        self.bad.append((what, hex(addr)))
        return False

    def _va2pa(self, addr):
        for va, (pa, ln, rw) in self.maps.items():
            if va <= addr < va + ln:
                return pa + (addr - va), rw
        return None, False

    def _wr(self, uc, access, addr, size, value, ud):
        pa, rw = self._va2pa(addr)
        self.writes.append((pa, size, value))
        if pa is None or not rw:
            self.bad.append(("write-outside-rw-map", hex(addr)))
        elif not ((size == 2 and pa in ENTRY) or (size == 1 and pa in YC)):
            self.bad.append(("write-not-allowed", hex(pa), size))
        if pa in self.sticky:
            self.pending.append((addr, bytes(uc.mem_read(addr, size))))

    def _revert(self, uc, addr, size, ud):
        if self.pending:
            for va, old in self.pending:
                uc.mem_write(va, old)
            self.pending = []

    def _svc(self, uc, intno, ud):
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                                      UC_ARM_REG_R4, UC_ARM_REG_R5)]
        n = uc.reg_read(UC_ARM_REG_R7)
        ret = 0
        if n == 5:
            path = bytes(uc.mem_read(r[0], 64)).split(b"\0")[0].decode()
            fd = self.next_fd
            self.next_fd += 1
            self.files[fd] = (path, r[1])
            ret = fd
        elif n == 4:
            data = bytes(uc.mem_read(r[1], r[2]))
            path = self.files[r[0]][0]
            self.fdata[path] = self.fdata.get(path, b"") + data
            ret = len(data)
        elif n == 6:
            self.files.pop(r[0], None)
        elif n == 192:
            length, prot, flags, fd, pgoff = r[1], r[2], r[3], r[4], r[5]
            pa = pgoff << 12
            path, oflags = self.files.get(fd, ("", 0))
            self.map_log.append((pa, length, prot))
            ok = path == "/dev/mem" and flags == 1
            if prot & 2:
                ok = ok and pa == WIN_PA and length == WIN_LEN and oflags == O_RDWR_SYNC and prot == 3
            else:
                ok = ok and prot == 1 and oflags == O_RDONLY_SYNC
            ln = (length + 0xfff) & ~0xfff
            ok = ok and all((pa + o) in self.phys for o in range(0, ln, 0x1000))
            if not ok:
                self.bad.append(("bad-mmap", hex(pa), length, prot, path, hex(oflags)))
                ret = -1
            else:
                va = self.pool_next
                self.pool_next += ln + 0x1000
                uc.mem_protect(va, ln, UC_PROT_ALL)
                uc.mem_write(va, b"".join(bytes(self.phys[pa + o]) for o in range(0, ln, 0x1000)))
                uc.mem_protect(va, ln, (UC_PROT_READ | UC_PROT_WRITE) if prot & 2 else UC_PROT_READ)
                self.maps[va] = (pa, ln, bool(prot & 2))
                ret = va
        elif n == 91:
            va, ln = r[0], r[1]
            if va in self.maps:
                pa, mln, rw = self.maps.pop(va)
                if rw:
                    data = bytes(uc.mem_read(va, mln))
                    for o in range(0, mln, 0x1000):
                        self.phys[pa + o] = bytearray(data[o: o + 0x1000])
                uc.mem_protect(va, mln, UC_PROT_NONE)
            else:
                self.bad.append(("munmap-unknown", hex(va)))
        else:
            self.bad.append(("syscall", n))
        uc.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

    # ---- drivers ----
    def call(self, sym, *args):
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        for i, a in enumerate(args):
            uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], a & 0xffffffff)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start((MOD_BASE + SYMS["symbols"][sym]) | 1, LR_SENT, count=20_000_000)
        assert not self.bad, self.bad
        assert not self.maps, "a /dev/mem map was left open: %r" % self.maps
        return uc.reg_read(UC_ARM_REG_R0)

    def on(self, pal=0):
        """Loader order: fresh zeroed bss, submenu byte synced, then on()."""
        self.uc.mem_write(self.bss, bytes(self.bss_size))
        self.uc.mem_write(self.bss, bytes([pal]))
        self.call("fc_life", 1)

    def off(self):
        self.call("fc_life", 0)

    def cfg(self, pal):
        self.uc.mem_write(self.bss, bytes([pal]))
        self.call("fc_cfg", 2)

    def log(self):
        return self.fdata.get("/tmp_bt/mods/false_color.log", b"").decode().splitlines()

    def logv(self, tag):
        return [int(l.split()[1], 16) for l in self.log() if l.split()[0] == tag]

    def assert_palette(self, tc, p):
        for m in range(5):
            tc.assertEqual(self.yc(m), [0] * 16, "chroma mode %d" % m)
            tc.assertEqual(self.mat1(m), IDENT, "matrix 1 untouched, mode %d" % m)
            for c in range(3):
                tc.assertEqual(self.table(m, c), [expected_rgb(p, m, c, k) for k in range(33)],
                               "table mode %d ch %d" % (m, c))


class FalseColorTest(unittest.TestCase):
    def test_01_mod_shape(self):
        cam = Cam()
        self.assertEqual(cam.name, "False Color")
        self.assertEqual(cam.nhooks, 0)
        self.assertFalse(SYMS["meta"].get("reloc_words"))
        self.assertEqual(SYMS["meta"].get("submenu_items"), 1)

    def test_02_fixture_is_stock(self):
        cam = Cam()
        for m in range(5):
            self.assertEqual(cam.mat1(m), IDENT)
            for c in range(3):
                t = cam.table(m, c)
                self.assertTrue(all(a <= b for a, b in zip(t, t[1:])) and t[0] <= 0x100 and t[32] >= 0x700)

    def test_03_on_rec709_writes_only_tables_and_mat1(self):
        cam = Cam()
        cam.on(0)
        cam.assert_palette(self, 0)
        self.assertTrue(cam.changed() <= ALLOWED_BYTES)
        rw = [m for m in cam.map_log if m[2] & 2]
        self.assertEqual(rw, [(WIN_PA, WIN_LEN, 3)])
        on = cam.logv("fc_on")
        self.assertEqual(len(on), 1)
        self.assertEqual(on[0] >> 24, 0)
        self.assertFalse(cam.logv("fc_err"))

    def test_04_on_writes_chroma_before_tables(self):
        cam = Cam()
        cam.on(0)
        order = [YC.get(pa, ENTRY.get(pa, ("?",)))[0] for pa, _, _ in cam.writes]
        self.assertEqual(order[:80], ["y"] * 80)
        self.assertTrue(all(o == "t" for o in order[80:]))

    def test_05_off_restores_stock_exactly(self):
        cam = Cam()
        cam.on(0)
        cam.writes.clear()
        cam.off()
        self.assertTrue(cam.is_stock())
        order = [YC.get(pa, ENTRY.get(pa, ("?",)))[0] for pa, _, _ in cam.writes]
        self.assertEqual(order[-80:], ["y"] * 80, "chroma is restored last")
        self.assertTrue(all(o == "t" for o in order[:-80]))
        v = cam.logv("fc_off")[-1]
        self.assertEqual(v & 0xffff, 0, "no foreign entries")
        self.assertGreater(v >> 16, 80)

    def test_06_slog3_palette(self):
        cam = Cam()
        cam.on(1)
        cam.assert_palette(self, 1)
        self.assertEqual(cam.logv("fc_on")[0] >> 24, 1)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_07_palette_change_while_on(self):
        cam = Cam()
        cam.on(0)
        cam.cfg(1)
        cam.assert_palette(self, 1)
        cam.cfg(0)
        cam.assert_palette(self, 0)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_08_values_fit_panel(self):
        """Every value the mod itself puts in a table is <= 1023 (OFF writes back Sony's own originals, which may be
        0x400 or 0x800)."""
        cam = Cam()
        for p in (0, 1):
            cam.writes.clear()
            cam.on(p)
            written = [val for pa, size, val in cam.writes if pa in ENTRY]
            self.assertTrue(written)
            self.assertLessEqual(max(written), 1023)
            cam.off()

    def test_09_fingerprint_mismatch_writes_nothing(self):
        for pa in FP_BYTES:
            cam = Cam()
            cam.poke(pa, bytes([cam.peek(pa, 1)[0] ^ 0x01]))
            cam.stock = {pg: bytes(b) for pg, b in cam.phys.items()}
            cam.on(0)
            self.assertEqual(cam.writes, [])
            self.assertFalse([m for m in cam.map_log if m[2] & 2])
            self.assertEqual(cam.logv("fc_err"), [1])
            cam.off()
            self.assertEqual(cam.writes, [])
            self.assertTrue(cam.logv("fc_off_idle"))

    def test_10_flags_clear_writes_nothing(self):
        for off in (0xc88, 0x586):
            cam = Cam()
            cam.phys[FLAG_PG][off] = 0
            cam.on(0)
            self.assertEqual(cam.writes, [])
            self.assertEqual(cam.logv("fc_err"), [3])

    def test_11_dirty_chroma_refused(self):
        cam = Cam()
        cam.poke(MAT[2] + 4, bytes(16))
        cam.on(0)
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_err"), [5])
        self.assertEqual(cam.logv("fc_dirty"), [2])

    def test_11b_partly_zero_gains_refused(self):
        cam = Cam()
        cam.poke(MAT[3] + 4 + 5, b"\0")
        cam.on(0)
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_err"), [8])
        self.assertEqual(cam.logv("fc_yc"), [(3 << 8) | 1])

    def test_11c_zero_cross_terms_alone_are_fine(self):
        cam = Cam()
        cam.poke(MAT[1] + 4 + 8, bytes(8))               # stock gains, zero cross terms: still valid data
        cam.stock = {pg: bytes(b) for pg, b in cam.phys.items()}
        cam.on(0)
        cam.assert_palette(self, 0)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_12_unknown_mat1_refused(self):
        cam = Cam()
        cam.poke(MAT[4] + 0x2a + 2, struct.pack("<H", 7))
        cam.on(0)
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_err"), [4])

    def test_13_insane_table_refused(self):
        for m, c, k, v in ((0, 0, 10, 0x0010), (3, 2, 32, 0x0100), (1, 1, 0, 0x0300), (4, 0, 20, 0x0900)):
            cam = Cam()
            cam.poke(RGB[m] + 0x50 * c + 2 * k, struct.pack("<H", v))
            cam.on(0)
            self.assertEqual(cam.writes, [], (m, c, k))
            self.assertEqual(cam.logv("fc_err"), [6])

    def test_14_readback_failure_rolls_back(self):
        for sticky in (RGB[3] + 0x50 * 1 + 2 * 7, MAT[4] + 4 + 9):   # a write there never sticks
            cam = Cam()
            cam.sticky = {sticky}
            cam.on(0)
            self.assertTrue(cam.is_stock(), "everything restored after the failed readback")
            self.assertEqual(cam.logv("fc_err"), [7])
            self.assertTrue(cam.logv("fc_rb_bad"))
            cam.writes.clear()
            cam.off()
            self.assertEqual(cam.writes, [], "OFF after a failed ON touches nothing")

    def test_15_off_after_sony_reload(self):
        cam = Cam()
        cam.on(1)
        for pg, b in cam.stock.items():                 # Sony re-reads its tables (e.g. after a standby wake)
            cam.phys[pg] = bytearray(b)
        cam.writes.clear()
        cam.off()
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_off")[-1], 0)
        self.assertTrue(cam.is_stock())

    def test_16_off_leaves_foreign_values(self):
        cam = Cam()
        cam.on(0)
        foreign_pa = RGB[0] + 2 * 3
        foreign_yc = MAT[1] + 4 + 2
        cam.poke(foreign_pa, struct.pack("<H", 0x0123))
        cam.poke(foreign_yc, b"\x33")
        cam.off()
        self.assertEqual(cam.u16(foreign_pa), 0x0123)
        self.assertEqual(cam.peek(foreign_yc, 1), b"\x33")
        self.assertEqual(cam.changed(), {foreign_pa, foreign_pa + 1, foreign_yc})
        self.assertEqual(cam.logv("fc_off")[-1] & 0xffff, 2)

    def test_17_repeated_cycles(self):
        cam = Cam()
        for i in range(6):
            cam.on(i & 1)
            cam.assert_palette(self, i & 1)
            if i % 3 == 2:
                cam.cfg((i + 1) & 1)
                cam.assert_palette(self, (i + 1) & 1)
            cam.off()
            self.assertTrue(cam.is_stock(), "cycle %d" % i)
        self.assertEqual(len(cam.logv("fc_on")), 6)

    def test_18_off_and_cfg_without_on_touch_nothing(self):
        cam = Cam()
        cam.uc.mem_write(cam.bss, bytes(cam.bss_size))
        cam.off()
        cam.cfg(1)
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.map_log, [])

    def test_19_second_on_without_off_is_refused(self):
        cam = Cam()
        cam.on(0)
        after_first = {pg: bytes(b) for pg, b in cam.phys.items()}
        cam.writes.clear()
        cam.on(1)                                          # loader crash case: fresh bss, tables still ours
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_err"), [5])
        self.assertTrue(all(bytes(cam.phys[pg]) == after_first[pg] for pg in after_first))

    def test_20_cfg_reapplies_after_sony_reload(self):
        cam = Cam()
        cam.on(0)
        for pg, b in cam.stock.items():
            cam.phys[pg] = bytearray(b)
        cam.cfg(1)
        cam.assert_palette(self, 1)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_21_maps_only_known_pages(self):
        cam = Cam()
        cam.on(0)
        cam.off()
        pages = {pa for pa, ln, prot in cam.map_log}
        self.assertTrue(pages <= set(CODE_PAGES) | {WIN_PA, FLAG_PG, MODE_PG}, pages)


if __name__ == "__main__":
    unittest.main()
