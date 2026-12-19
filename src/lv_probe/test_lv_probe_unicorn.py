#!/usr/bin/env python3
"""Unicorn tests for LvProbe.mod (ILCE-7M3 4.04, read-only live-view / VPH register probe).

Emulates: syscalls (open/read/write/close/mmap2/munmap/nanosleep/clock_gettime), /proc/self/maps, the movie OSD
plane, the five VPH register pages and every RAM window the probe maps (all mapped UC_PROT_READ, so any store would
fault), WrapperSettingUtil::isMovieRecording and GraphicsEngine::sys_getInstance/postRender.
"""
import json
import pathlib
import re
import struct
import unittest

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE, UC_HOOK_MEM_READ,
    UC_HOOK_MEM_WRITE_PROT, UC_HOOK_MEM_READ_PROT, UC_PROT_NONE, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_ALL,
)
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
    UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "LvProbe.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())

MOD_BASE, STACK_TOP = 0x50000000, 0x50400000
ANON_BASE = 0x52000000
GFXENG_VA = 0x54000000
POOL_VA, POOL_SIZE = 0x60000000, 0x04000000     # every /dev/mem map the probe makes lands here
LR_SENT = 0x500ff000

LIVE_VU, REF_VU = 0x18000000, 0x1436c000
LIVE_OBJ, REF_OBJ = 0x19000000, 0x062c0000
ISREC = LIVE_VU + 0x2eddb2
ISREC_FP = bytes.fromhex("80b5162200af0323bde8804071f60dbb")
OBJ_GET_INST = LIVE_OBJ + 0x5e1078
OBJ_POSTRENDER = LIVE_OBJ + 0x5e1426
POSTRENDER_FP = bytes.fromhex("90f83132b0b5054600af9bb1d0f82c32")

PLANE_PA = 0xfe33a000
OSD_BYTES = 640 * 480 * 2
REG_PAGES = [0xF3440000, 0xF3441000, 0xF3442000, 0xF3443000, 0xF3445000]
ALLOWED_REGS = {0xF3441004, 0xF3440048, 0xF3440050, 0xF3440068, 0xF3440070, 0xF3440460, 0xF3440464,
                0xF3442004, 0xF3443004, 0xF3445358}
CH_BASES = [0xF3441200, 0xF3441280, 0xF3441300, 0xF3441380, 0xF3441400, 0xF3441480, 0xF3441500, 0xF3441580]
for _b in CH_BASES:
    ALLOWED_REGS |= {_b + 0x20, _b + 0x24, _b + 0x28, _b + 0x2c}
# v2b panel colour stages (page 0xF3445000): only the documented words, never the gaps between blocks
PANEL_REGS = [0xF344512C, 0xF3445130, 0xF3445134, 0xF3445138, 0xF3445200, 0xF3445204, 0xF3445208, 0xF344520C,
              0xF3445300, 0xF3445304, 0xF3445308, 0xF344530C, 0xF3445310,
              0xF3445340, 0xF3445344, 0xF3445348, 0xF344534C, 0xF3445350, 0xF3445354]
LUT_REGS = [_lb + 4 * _j for _lb in (0xF3445400, 0xF3445450, 0xF34454A0) for _j in range(17)]
ALLOWED_REGS |= set(PANEL_REGS) | set(LUT_REGS)
ST_BASE, ST_LEN, MD_PAGE, MD_PA = 0x0462b000, 0x61000, 0x0439c000, 0x0439c594
ST_RGB = [0x04632af4, 0x0462e046, 0x046329f4, 0x0462fa1a, 0x0462baca]
ST_MAT = [0x046303b0, 0x04630d50, 0x046302ce, 0x04631890, 0x046309e6]
FIXED = [0x1d200000, 0x27200000]
WIN = 0x80000
SLOT_LVP = 4


def ram_word(pa, gen=0):
    """Deterministic RAM content: UYVY-like (U/V lanes 0 and 2 near 0x80, Y lanes 1 and 3 varying)."""
    k = (pa >> 2) & 0xffff
    y0 = (k * 7 + gen) & 0xff
    y1 = (k * 13 + 3 + gen) & 0xff
    u = 0x7e + (k & 3)
    v = 0x81 - (k & 1)
    return u | (y0 << 8) | (v << 16) | (y1 << 24)


def expected_stats(pa, gen=0):
    mn, mx, sm = [255] * 4, [0] * 4, [0] * 4
    for i in range(256):
        w = ram_word(pa + i * 2048, gen)
        for b in range(4):
            by = (w >> (8 * b)) & 0xff
            mn[b], mx[b], sm[b] = min(mn[b], by), max(mx[b], by), sm[b] + by
    pack = lambda l: sum((x & 0xff) << (8 * i) for i, x in enumerate(l))
    h = 0x811c9dc5
    for i in range(64):
        h ^= ram_word(pa + 4 * i, gen)
        h = (h * 0x01000193) & 0xffffffff
    return pack(mn), pack(mx), pack([s >> 8 for s in sm]), ram_word(pa, gen), h


class Cam:
    def __init__(self, isrec_fp=True, postrender_fp=True, regs=None):
        raw = MOD.read_bytes()
        (self.magic, ver, self.flags, name, csz, fnv, self.bss_size, self.on_off, self.off_off,
         self.nh) = struct.unpack_from("<III32sIIIIII", raw, 0)
        self.name = name.split(b"\0")[0].decode()
        self.raw = raw
        code = bytearray(raw[68 + self.nh * 40: 68 + self.nh * 40 + csz])
        pos = 68 + self.nh * 40 + csz
        m, nlib, nrel = struct.unpack_from("<IHH", raw, pos)
        assert m == 0x31434c52
        pos += 8
        self.libs, bias = [], []
        for _ in range(nlib):
            lo, hi = struct.unpack_from("<II", raw, pos)
            lname = raw[pos + 8: pos + 32].split(b"\0")[0].decode()
            self.libs.append(lname)
            bias.append(LIVE_VU - lo if lname == "viewUnified2.so" else LIVE_OBJ - lo if lname == "libObj.so" else 0)
            pos += 32
        self.relocs = []
        for _ in range(nrel):
            e = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            off, li = e & 0xffffff, e >> 24
            old = struct.unpack_from("<I", code, off)[0]
            struct.pack_into("<I", code, off, (old + bias[li]) & 0xffffffff)
            self.relocs.append((off, self.libs[li], old))
        pos += 4
        self.tail = raw[pos:]
        self.code_size = csz

        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x20000, 0x20000)
        uc.mem_map(ANON_BASE, 0x2000)
        uc.mem_map(GFXENG_VA, 0x1000)
        uc.mem_map(POOL_VA, POOL_SIZE, UC_PROT_NONE)
        uc.mem_map(LIVE_VU + 0x2ed000, 0x2000, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_map(LIVE_OBJ + 0x5e1000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_write(MOD_BASE, bytes(code))
        uc.mem_write(ISREC, ISREC_FP if isrec_fp else b"\x70\x47" * 8)
        uc.mem_write(OBJ_POSTRENDER, POSTRENDER_FP if postrender_fp else b"\x70\x47" * 8)
        uc.mem_write(LR_SENT & ~0xfff, b"\0")

        self.bss = MOD_BASE + SYMS["symbols"]["__smod_bss"]
        self.regs = dict(regs or {})          # PA -> value for register reads
        self.maps_plane = PLANE_PA
        self.osd_opaque = False
        self.ram_gen = 0
        self.rec = 0
        self.isrec_calls = 0
        self.log = []
        self.logsize = {}
        self.fdata = {}
        self.files = {}
        self.next_fd = 10
        self.now_ms = 0
        self.pool_next = POOL_VA
        self.maps = {}                        # va -> (pa, length)
        self.map_log = []                     # (pa, length, prot)
        self.unmaps = []
        self.free = []
        self.reg_reads = set()
        self.bad = []
        uc.hook_add(UC_HOOK_INTR, self._svc)
        uc.hook_add(UC_HOOK_CODE, self._isrec, begin=ISREC, end=ISREC + 1)
        uc.hook_add(UC_HOOK_CODE, self._get_inst, begin=OBJ_GET_INST, end=OBJ_GET_INST + 1)
        uc.hook_add(UC_HOOK_MEM_READ, self._rd, begin=POOL_VA, end=POOL_VA + POOL_SIZE - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE_PROT, self._wprot)
        uc.hook_add(UC_HOOK_MEM_READ_PROT, self._rprot)

    # ---- hooks ----
    def _wprot(self, uc, access, addr, size, value, ud):
        self.bad.append(("write", addr))
        return False

    def _rprot(self, uc, access, addr, size, value, ud):
        self.bad.append(("read-unmapped", addr))
        return False

    def _rd(self, uc, access, addr, size, value, ud):
        for va, (pa, ln) in self.maps.items():
            if va <= addr < va + ln:
                p = pa + (addr - va)
                if any(pg <= p < pg + 0x1000 for pg in REG_PAGES):
                    self.reg_reads.add(p)
                return

    def _isrec(self, uc, addr, size, ud):
        self.isrec_calls += 1
        uc.reg_write(UC_ARM_REG_R0, self.rec)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _get_inst(self, uc, addr, size, ud):
        uc.reg_write(UC_ARM_REG_R0, GFXENG_VA)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _maps_text(self):
        lines = ["00008000-00100000 r-xp 00000000 1f:00 1 /usr/bin/im.elf",
                 "40000000-40096000 rw-s 22a80000 00:05 2 /dev/stream"]
        if self.maps_plane:
            lines.append("4a000000-4a096000 rw-s %08x 00:05 3 /dev/mem" % self.maps_plane)
        return ("\n".join(lines) + "\n").encode()

    def _fill(self, va, pa, length):
        uc = self.uc
        if any(pg == pa for pg in REG_PAGES):
            data = bytearray(length)
            for off in range(0, length, 4):
                struct.pack_into("<I", data, off, self.regs.get(pa + off, 0x5a000000 | (pa + off) & 0xffff))
        elif pa == self.maps_plane:
            data = (struct.pack("<H", 0x222f if self.osd_opaque else 0) * (length // 2))
        else:
            n = length // 4
            data = b"".join(struct.pack("<I", ram_word(pa + 4 * i, self.ram_gen)) for i in range(n)) \
                if length <= max(WIN + 0x1000, ST_LEN) else bytes(length)
        uc.mem_write(va, bytes(data))

    def _svc(self, uc, intno, ud):
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                                      UC_ARM_REG_R4, UC_ARM_REG_R5)]
        n = uc.reg_read(UC_ARM_REG_R7)
        ret = 0
        if n == 5:
            path = bytes(uc.mem_read(r[0], 64)).split(b"\0")[0].decode()
            fd = self.next_fd
            self.next_fd += 1
            self.files[fd] = [path, self._maps_text() if path == "/proc/self/maps" else b"", 0, r[1]]
            ret = fd
        elif n == 3:
            f = self.files[r[0]]
            chunk = f[1][f[2]:f[2] + r[2]]
            f[2] += len(chunk)
            uc.mem_write(r[1], chunk)
            ret = len(chunk)
        elif n == 4:
            data = bytes(uc.mem_read(r[1], r[2]))
            fname = self.files[r[0]][0]
            if self.files[r[0]][3] & 0x200:          # O_TRUNC: file starts empty
                self.fdata[fname] = b""
                self.files[r[0]][3] &= ~0x200
            self.fdata[fname] = self.fdata.get(fname, b"") + data
            if "/lv_probe" in fname and fname.endswith(".log"):
                self.log.extend(data.decode().splitlines())
                self.logsize[fname] = self.logsize.get(fname, 0) + len(data)
            ret = len(data)
        elif n == 6:
            self.files.pop(r[0], None)
        elif n == 192:
            length, prot, flags, fd, pgoff = r[1], r[2], r[3], r[4], r[5]
            if flags & 0x20:
                ret = ANON_BASE
            else:
                pa = pgoff << 12
                if self.files.get(fd, [""])[0] != "/dev/mem":
                    self.bad.append(("mmap-not-devmem", pa))
                if self.files[fd][3] & 3:
                    self.bad.append(("devmem-not-rdonly", pa))
                self.map_log.append((pa, length, prot))
                ln = (length + 0xfff) & ~0xfff
                hit = next((f for f in self.free if f[1] >= ln), None)
                if hit:
                    self.free.remove(hit)
                    va = hit[0]
                else:
                    va = self.pool_next
                    self.pool_next += ln + 0x1000
                    assert self.pool_next <= POOL_VA + POOL_SIZE, "pool exhausted"
                uc.mem_protect(va, ln, UC_PROT_ALL)
                self._fill(va, pa, ln)
                uc.mem_protect(va, ln, UC_PROT_READ)
                self.maps[va] = (pa, ln)
                ret = va
        elif n == 91:
            va, ln = r[0], r[1]
            self.unmaps.append((va, ln))
            if va in self.maps:
                pa, mln = self.maps.pop(va)
                uc.mem_protect(va, mln, UC_PROT_NONE)
                self.free.append((va, mln))
        elif n == 162:
            ret = 0
        elif n == 263:
            uc.mem_write(r[1], struct.pack("<II", self.now_ms // 1000, (self.now_ms % 1000) * 1000000))
        elif n == 120:
            self.bad.append(("clone", 0))
        uc.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

    # ---- drivers ----
    def call(self, sym, *args):
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        for i, a in enumerate(args):
            uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], a & 0xffffffff)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start((MOD_BASE + SYMS["symbols"][sym]) | 1, LR_SENT, count=5_000_000)
        assert not self.bad, self.bad
        return uc.reg_read(UC_ARM_REG_R0)

    def hub_slot(self, slot):
        cb = struct.unpack("<I", self.uc.mem_read(GFXENG_VA + 0x22c, 4))[0]
        if not cb:
            return None
        return struct.unpack("<I", self.uc.mem_read((cb & ~0xfff) + 8 + 4 * slot, 4))[0]

    def post_render(self, t):
        self.now_ms = t
        cb = self.hub_slot(SLOT_LVP)
        if not cb:
            return False
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start(cb | 1, LR_SENT, count=5_000_000)
        assert not self.bad, self.bad
        return True

    def set_reg(self, pa, val):
        self.regs[pa] = val
        for va, (mpa, ln) in self.maps.items():
            if mpa == pa & ~0xfff and mpa in REG_PAGES:
                self.uc.mem_protect(va, ln, UC_PROT_ALL)
                self.uc.mem_write(va + (pa & 0xfff), struct.pack("<I", val))
                self.uc.mem_protect(va, ln, UC_PROT_READ)

    def set_mem(self, pa, val):
        """Change a RAM word inside any current map (the probe keeps the stored-table maps open)."""
        for va, (mpa, ln) in self.maps.items():
            if mpa <= pa < mpa + ln and mpa not in REG_PAGES:
                self.uc.mem_protect(va, ln, UC_PROT_ALL)
                self.uc.mem_write(va + (pa - mpa), struct.pack("<I", val))
                self.uc.mem_protect(va, ln, UC_PROT_READ)

    def flines(self, name):
        return self.fdata.get("/tmp_bt/mods/" + name, b"").decode(errors="replace").splitlines()

    def set_osd(self, opaque):
        for va, (pa, ln) in self.maps.items():
            if pa == self.maps_plane:
                self.uc.mem_protect(va, ln, UC_PROT_ALL)
                self.uc.mem_write(va, struct.pack("<H", 0x222f if opaque else 0) * (OSD_BYTES // 2))
                self.uc.mem_protect(va, ln, UC_PROT_READ)

    def run(self, t0, t1, step=100):
        for t in range(t0, t1, step):
            self.post_render(t)

    def passes(self):
        return [l for l in self.log if l.startswith("p ")]

    def devmem_maps(self):
        return [m for m in self.map_log]


class TestLvProbe(unittest.TestCase):
    def test_01_header(self):
        c = Cam()
        self.assertEqual(c.name, "LV Probe")
        self.assertEqual(c.nh, 0)
        self.assertEqual(sorted(l for _, l, _ in c.relocs), ["libObj.so", "libObj.so", "viewUnified2.so"])
        self.assertNotIn(b"SMNU", c.tail)

    def test_02_bad_postrender_fp_fails_closed(self):
        c = Cam(postrender_fp=False)
        c.call("lvp_life", 1)
        self.assertEqual(struct.unpack("<I", c.uc.mem_read(GFXENG_VA + 0x22c, 4))[0], 0)
        self.assertIn("lvp_on 00000001", c.log)
        self.assertEqual(c.map_log, [])

    def test_03_register_slot4_and_clean_off(self):
        c = Cam(regs={0xF3441320: 0x10000000})
        c.call("lvp_life", 1)
        cb = (MOD_BASE + SYMS["symbols"]["lvp_post_render_cb"]) | 1
        self.assertEqual(c.hub_slot(SLOT_LVP), cb)
        for s in range(8):
            if s != SLOT_LVP:
                self.assertEqual(c.hub_slot(s), 0)
        c.run(0, 6000)
        self.assertTrue(c.passes())
        c.call("lvp_life", 0)
        self.assertEqual(c.hub_slot(SLOT_LVP), 0)
        self.assertEqual(c.maps, {}, "every /dev/mem map must be unmapped on OFF")
        self.assertTrue(any(l.startswith("lvp_off ") for l in c.log))
        # Re-ON after mlv2_core zeroed the BSS: registers again, maps again, cleans again.
        c.uc.mem_write(c.bss, b"\0" * 448)
        c.call("lvp_life", 1)
        self.assertEqual(c.hub_slot(SLOT_LVP), cb)
        c.run(10000, 14000)
        c.call("lvp_life", 0)
        self.assertEqual(c.maps, {})

    def test_04_schedule_settle_interval_busy_cap(self):
        c = Cam()
        c.call("lvp_life", 1)
        c.run(0, 2900)
        self.assertEqual(c.passes(), [], "no pass in the first 3 s of live view")
        c.run(2900, 3200)
        self.assertEqual(len(c.passes()), 1)
        c.run(3200, 5000)
        self.assertEqual(len(c.passes()), 1, "2 s between passes")
        c.run(5000, 5300)
        self.assertEqual(len(c.passes()), 2)
        c.set_osd(True)                       # Sony menu over live view
        c.run(5300, 15000)
        self.assertEqual(len(c.passes()), 2, "no pass while a menu is up")
        self.assertIn("lvp_busy 00000001", c.log)
        c.set_osd(False)
        c.run(15000, 15300)
        self.assertEqual(len(c.passes()), 3)
        c.maps_plane = 0                       # live view gone (photo / playback)
        c.run(15300, 30000)
        self.assertEqual(len(c.passes()), 3, "no pass without the movie live view")

    def test_05_cap_60_passes(self):
        c = Cam()
        c.call("lvp_life", 1)
        c.run(0, 3000 + 2000 * 70, step=500)
        self.assertEqual(len(c.passes()), 60)
        self.assertIn("lvp_done 0000003c", c.log)

    def test_06_reads_only_allowed_registers_read_only(self):
        c = Cam(regs={0xF3441220: 0x12345670, 0xF3441520: 0x0abcdef0})
        c.call("lvp_life", 1)
        c.run(0, 8000)
        self.assertTrue(c.reg_reads)
        self.assertTrue(c.reg_reads <= ALLOWED_REGS, sorted(hex(x) for x in c.reg_reads - ALLOWED_REGS))
        self.assertEqual(c.reg_reads, ALLOWED_REGS)
        for pa, ln, prot in c.map_log:
            self.assertEqual(prot, 1, f"map of {pa:#x} must be PROT_READ")
        self.assertEqual(c.isrec_calls, len(c.passes()))

    def test_07_sampling_only_inside_allowed_windows(self):
        regs = {
            0xF3441220: 0x10000000,   # ch0: RAM, allowed
            0xF34412a0: 0x80000000,   # ch1: outside RAM window
            0xF3441320: 0x00000000,   # ch2: zero
            0xF34413a0: 0x10000004,   # ch3: not 16-byte aligned
            0xF3441420: 0xfe300000,   # ch4: display window, allowed
            0xF34414a0: 0x2ff80010,   # ch5: window would cross 0x30000000
            0xF3441520: 0x22a80000,   # ch6: RAM, allowed
            0xF34415a0: 0xfe460000,   # ch7: crosses the display window end
        }
        c = Cam(regs=regs)
        c.call("lvp_life", 1)
        c.run(0, 3200)
        sampled = sorted({pa for pa, ln, prot in c.map_log if ln >= WIN and pa != PLANE_PA})
        self.assertEqual(sampled, sorted([0x10000000, 0xfe300000, 0x22a80000] + FIXED))
        skips = [l for l in c.log if l.endswith(" skip")]
        self.assertEqual(len(skips), 5)
        # Every sample map is unmapped in the same pass.
        self.assertEqual([m for m in c.maps.values() if m[1] >= WIN and m[0] != PLANE_PA], [])

    def test_08_stats_and_rotation_visible(self):
        c = Cam(regs={0xF3441520: 0x22a80000})
        c.call("lvp_life", 1)
        c.run(0, 3200)
        line = next(l for l in c.log if l.startswith("s6 22a80000"))
        mn, mx, av, w0, h = expected_stats(0x22a80000)
        self.assertEqual(line, "s6 22a80000 mn %08x mx %08x av %08x w0 %08x h %08x" % (mn, mx, av, w0, h))
        # New picture content -> different hash on the next pass, same registers -> "same" pass header.
        c.ram_gen = 5
        c.run(3200, 5300)
        p = c.passes()
        self.assertTrue(p[0].endswith(" full") and p[1].endswith(" same"), p)
        lines = [l for l in c.log if l.startswith("s6 22a80000")]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[1], "s6 22a80000 h %08x" % expected_stats(0x22a80000, 5)[4])
        self.assertNotEqual(lines[0].split(" h ")[1], lines[1].split(" h ")[1])

    def test_09_full_dump_on_change_and_every_10(self):
        c = Cam(regs={0xF3441520: 0x22a80000})
        c.call("lvp_life", 1)
        c.run(0, 3000 + 2000 * 11 + 100, step=100)
        heads = c.passes()
        kinds = [h.split()[-1] for h in heads]
        self.assertEqual(kinds[0], "full")
        self.assertEqual(kinds[10], "full")
        self.assertTrue(all(k == "same" for i, k in enumerate(kinds) if i not in (0, 10)), kinds)
        full_r = [l for l in c.log if l.startswith("r ")]
        self.assertEqual(len(full_r[0].split()), 1 + 10)
        chans = [l for l in c.log if re.match(r"c[0-7] ", l)]
        self.assertEqual(len(chans), 16)   # 8 channel lines per full dump
        self.assertIn("c6 22a80000 5a001524 5a001528 5a00152c", chans)
        # Register change -> full dump on the next pass.
        c.regs[0xF3441524] = 0x00000f00
        # (register pages are re-read live; poke the mapped page directly)
        for va, (pa, ln) in c.maps.items():
            if pa == 0xF3441000:
                c.uc.mem_protect(va, ln, UC_PROT_ALL)
                c.uc.mem_write(va + 0x524, struct.pack("<I", 0xf00))
                c.uc.mem_protect(va, ln, UC_PROT_READ)
        c.run(3000 + 2000 * 11 + 100, 3000 + 2000 * 12 + 100)
        self.assertEqual(c.passes()[-1].split()[-1], "full")

    def test_10_bad_isrec_fp_never_called(self):
        c = Cam(isrec_fp=False)
        c.call("lvp_life", 1)
        c.run(0, 3200)
        self.assertEqual(c.isrec_calls, 0)
        self.assertIn(" rec f ", c.passes()[0])
        self.assertIn("lvp_on 00000010", c.log)

    def test_11_no_live_view_no_pass_no_register_map(self):
        c = Cam()
        c.maps_plane = 0
        c.call("lvp_life", 1)
        c.run(0, 20000)
        self.assertEqual(c.passes(), [])
        self.assertFalse(any(pa in REG_PAGES for pa, _, _ in c.map_log))

    def test_13_rotation_worst_case_log_split_and_size(self):
        bufs = [0x10000000, 0x10800000, 0x11000000]
        c = Cam(regs={0xF3441520: bufs[0], 0xF3441220: 0x22a80000})
        c.call("lvp_life", 1)
        t = 0
        for k in range(70):
            c.set_reg(0xF3441520, bufs[k % 3])          # live buffer rotates on every pass
            c.ram_gen = k
            c.run(t, t + 2000, step=500)
            t += 2000
        heads = c.passes()
        self.assertEqual(len(heads), 60)
        kinds = [h.split()[-1] for h in heads]
        self.assertTrue(all(k in ("full", "addr") for k in kinds), kinds)
        self.assertGreater(kinds.count("addr"), 40)
        names = sorted(c.logsize)
        self.assertEqual(names, ["/tmp_bt/mods/lv_probe.log", "/tmp_bt/mods/lv_probe2.log",
                                 "/tmp_bt/mods/lv_probe3.log"])
        for n, sz in c.logsize.items():
            self.assertLess(sz, 14000, f"{n} is {sz} B")
        self.assertTrue(any(l.startswith("a ") and "10800000" in l for l in c.log))

    def test_14_panel_dump_on_change_only_capped(self):
        regs = {pa: 0x01000000 + i for i, pa in enumerate(PANEL_REGS)}
        regs.update({pa: 0x00400000 | (64 * (2 * (i % 17))) | ((64 * (2 * (i % 17) + 1)) << 16) for i, pa in enumerate(LUT_REGS)})
        c = Cam(regs=regs)
        c.call("lvp_life", 1)
        c.run(0, 12000)                                   # several passes, panel unchanged
        P = c.flines("lvpanel.log")
        self.assertEqual(sum(l.startswith("P ") for l in P), 1, P[:3])
        y = next(l for l in P if l.startswith("y ")).split()[1:]
        m = next(l for l in P if l.startswith("m ")).split()[1:]
        self.assertEqual([int(x, 16) for x in y + m], [regs[pa] for pa in PANEL_REGS])
        for k, tag in enumerate("rgb"):
            row = next(l for l in P if l.startswith(tag + " ")).split()[1:]
            self.assertEqual([int(x, 16) for x in row], [regs[pa] for pa in LUT_REGS[17 * k:17 * k + 17]])
        t = 12000
        for k in range(14):                               # LCD<->EVF style changes: one dump each, capped at 10
            c.set_reg(0xF3445340, 0x100 + k)
            c.run(t, t + 2000, step=500)
            t += 2000
        P = c.flines("lvpanel.log")
        self.assertEqual(sum(l.startswith("P ") for l in P), 10)
        self.assertLess(len("\n".join(P)), 9000)

    def test_15_store_dump_read_only_and_mode_change(self):
        c = Cam()
        c.call("lvp_life", 1)
        c.run(0, 6000)
        S = c.flines("lvstore.log")
        self.assertEqual(sum(l.startswith("S ") for l in S), 1)
        self.assertIn("map 11", S[0])
        self.assertIn("mode %08x" % ram_word(MD_PA), S[0])
        self.assertIn("f1 %08x" % ram_word(0x0468bc88), S[0])
        self.assertIn("f2 %08x" % ram_word(0x0468b584), S[0])
        for i in range(5):
            t = next(l for l in S if l.startswith("t%d " % i)).split()
            self.assertEqual(int(t[1], 16), ST_RGB[i])
            a = ST_RGB[i] & ~3
            self.assertEqual([int(x, 16) for x in t[2:]], [ram_word(q) for q in range(a, ST_RGB[i] + 0xc6, 4)])
            x = next(l for l in S if l.startswith("x%d " % i)).split()
            self.assertEqual(len(x) - 2, len(range(ST_MAT[i] & ~3, ST_MAT[i] + 0x70, 4)))
        st = [(pa, ln, prot) for pa, ln, prot in c.map_log if pa in (ST_BASE, MD_PAGE)]
        self.assertEqual(sorted((pa, ln) for pa, ln, _ in st), [(MD_PAGE, 0x1000), (ST_BASE, ST_LEN)])
        self.assertTrue(all(prot == 1 for _, _, prot in st))
        t = 6000
        for mode in (2, 0, 1, 3):                        # Gamma Display Assist changes: dump on change, capped at 3
            c.set_mem(MD_PA, mode)
            c.run(t, t + 2000, step=500)
            t += 2000
        self.assertEqual(sum(l.startswith("S ") for l in c.flines("lvstore.log")), 3)
        for f, d in c.fdata.items():
            if f.endswith("lvstore.log"):
                self.assertLess(len(d), 14000)
        c.call("lvp_life", 0)
        live = [pa for pa, _ in c.maps.values()]
        self.assertNotIn(ST_BASE, live)
        self.assertNotIn(MD_PAGE, live)

    def test_16_snapshots_written_with_header(self):
        c = Cam(regs={0xF3441220: 0x1d000000, 0xF3441224: 0x780, 0xF3441228: 0, 0xF344122c: 1079,
                      0xF3440464: 0x00f00280})
        c.call("lvp_life", 1)
        c.run(0, 6000)
        self.assertIn("lvp_snap 00000000", c.log)
        for part in range(4):
            d = c.fdata.get("/tmp_bt/mods/lvt0%d.bin" % part)
            self.assertIsNotNone(d, part)
            self.assertEqual(d[:4], b"LVT2")
            w = struct.unpack_from("<16I", d, 0)
            self.assertEqual((w[1], w[2], w[3], w[4], w[6], w[11]), (0, part, 0x1d000000, 0x780, 1080, 0x780))
            exp = 64 + (18 * 96 * 8 if part < 3 else 3 * 0x780)
            self.assertEqual(len(d), exp)
            self.assertLess(len(d), 14000)
        c.rec = 1
        c.run(6000, 9000)
        self.assertIn("lvp_snap 00000100", c.log)
        c.set_reg(0xF3440464, 0x021c07c0)                 # geometry change (e.g. 4K -> HD)
        c.run(9000, 12000)
        self.assertIn("lvp_snap 00000200", c.log)
        snaps = [l for l in c.log if l.startswith("lvp_snap")]
        c.run(12000, 20000)
        self.assertEqual([l for l in c.log if l.startswith("lvp_snap")], snaps)   # never more than 3

    def test_12_addr_ok_bounds(self):
        c = Cam()
        ok = lambda pa: c.call("lvp_addr_ok", pa)
        self.assertEqual(ok(0x01000000), 1)
        self.assertEqual(ok(0x00fffff0), 0)
        self.assertEqual(ok(0x30000000 - WIN), 1)
        self.assertEqual(ok(0x30000000 - WIN + 0x10), 0)
        self.assertEqual(ok(0xfe2a4000), 1)
        self.assertEqual(ok(0xfe466000 - WIN), 1)
        self.assertEqual(ok(0xfe466000 - WIN + 0x10), 0)
        self.assertEqual(ok(0xf3441000), 0)
        self.assertEqual(ok(0x10000008), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
