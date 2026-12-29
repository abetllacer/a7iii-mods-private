#!/usr/bin/env python3
"""Unicorn tests for FalseColor.mod v2 (ILCE-7M3 4.04, LCD false colour through Sony's stored panel tables).

Emulates: syscalls (open/write/close/mmap2/munmap/nanosleep/clock_gettime/cacheflush), libObj's
GraphicsEngine::sys_getInstance + postRender fingerprint (RLC1 relocation applied as the loader does), the shared PRH1
hub (slot 5 is called directly as Sony's postRender would), and a physical-memory model of everything the mod maps
through /dev/mem, shared live between every map of a page: the av-cam.bin 4.04 code pages it fingerprints (real
bytes), the RTOS RAM window with Sony's five stored panel tables and matrix structs (real values from LV Probe camera
run 2, stock_fixture.json), the valid-flag page, the monitor-LUT mode page, the display-state page, Sony's pending
display-command block and commit-retry flag, and the panel registers. Every store into a /dev/mem map is checked
against the exact set of addresses and sizes the mod may change; read-only maps fault on any store.

Sony is simulated at the level the camera test showed: a display switch re-reads every table from the store and
programs the panel from it; a commit (when the retry flag is set) takes a waiting monitor-LUT change and reprograms the
panel from the RAM tables. What emulation cannot show: the picture on the LCD, or that Sony's real commit runs when the
retry flag is set. That needs the camera (README camera steps).
"""
import os
import ctypes
import json
import pathlib
import struct
import unittest

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE, UC_HOOK_MEM_WRITE,
    UC_HOOK_MEM_WRITE_PROT, UC_HOOK_MEM_READ_PROT, UC_HOOK_MEM_READ_UNMAPPED, UC_HOOK_MEM_WRITE_UNMAPPED,
    UC_HOOK_MEM_FETCH_UNMAPPED, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC, UC_PROT_ALL,
)
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
    UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "FalseColor.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
FIX = json.loads((HERE / "stock_fixture.json").read_text())
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
AV_BASE = 0x635C6000
PAGE = ctypes.c_ubyte * 0x1000

MOD_BASE, STACK_TOP = 0x50000000, 0x50400000
ANON_BASE = 0x52000000
GFXENG_VA = 0x54000000
POOL_VA = 0x60000000
LR_SENT = 0x500ff000
O_RDONLY_SYNC, O_RDWR_SYNC = 0x101000, 0x101002
LIVE_OBJ, REF_OBJ = 0x19000000, 0x062c0000
OBJ_GET_INST = LIVE_OBJ + 0x5e1078
OBJ_POSTRENDER = LIVE_OBJ + 0x5e1426
POSTRENDER_FP = bytes.fromhex("90f83132b0b5054600af9bb1d0f82c32")
SLOT_FC = 5
# on-screen legend: Sony's GPU calls (libObj 4.04 first 16 bytes) and the movie OSD plane
GPU_FN = {
    "canvas":  (LIVE_OBJ + 0x60dfb0, bytes.fromhex("024880b57844006800af80bddc53ce00")),
    "scissor": (LIVE_OBJ + 0x611fb4, bytes.fromhex("2de9f04786b004af994604460d469046")),
    "begin":   (LIVE_OBJ + 0x6120e8, bytes.fromhex("90b583b0044600affbf75eff5cb12278")),
    "end":     (LIVE_OBJ + 0x61211e, bytes.fromhex("80b500affbf745ff03685b69984780bd")),
    "rect":    (LIVE_OBJ + 0x812344, bytes.fromhex("2de9f04182b00d4602af044690f80414")),
}
CANVAS_VA = 0x55000000
PLANE_PA, OSD_BYTES = 0xfe33a000, 0x96000
LEG_BOX = (100, 398, 440, 42)
LEG_STEP_X = [0, 15, 44, 73, 102, 132, 161, 190, 219, 249, 278, 307, 336, 366, 395, 420]   # v2.9 grey steps
LEG_RECTS = 1 + 15 + 11 + 47   # box, grey steps 0..14, ticks, digit strokes

WIN_PA, WIN_LEN = 0x0462b000, 0x8000
FLAG_PG, MODE_PG, VST_PG = 0x0468b000, 0x0439c000, 0x0439a000
PEND_PG, DEF_PG, PANEL_PG, APP_PG = 0x04394000, 0x04653000, 0xF3445000, 0x04399000
MODE_WORD, VST_WORD = MODE_PG + 0x594, VST_PG + 0x500
PEND_FLAG, PEND_ID, DEF_FLAG = PEND_PG + 0xe68, PEND_PG + 0xe6c, DEF_PG + 0x192
YC_REG, M2_REG = PANEL_PG + 0x12c, PANEL_PG + 0x340
CODE_PAGES = [0x03728000, 0x03a53000, 0x03a54000, 0x03a55000, 0x03a5c000, 0x03a68000, 0x03a69000, 0x03a7e000,
              0x03d79000, 0x03d7d000]
RGB = [0x04632af4, 0x0462e046, 0x046329f4, 0x0462fa1a, 0x0462baca]
MAT = [0x046303b0, 0x04630d50, 0x046302ce, 0x04631890, 0x046309e6]
EVF_YC = [0x40344034, 0x3b47473b, 0xfaf1f1fa, 0x060d060d]      # LV Probe run 2, eye at the viewfinder
LCD_M2, EVF_M2 = 0x0096001d, 0x81000000
PANEL_RGB = PANEL_PG + 0x400                                    # 3 x 17 words, two 11-bit values per word
EVF_TABLES = [[min(2047, 64 * k + 7) for k in range(33)] for _ in range(3)]   # not any stored table
OBJ_REDRAW = LIVE_OBJ + 0x5e1320                                # GraphicsEngine full-redraw request (32-byte fp)
REDRAW_FP = bytes.fromhex("98b500af1ef72ce5044640b100f1740024f276fa48f209fc012384f8243298bd")

# The spec the C code must implement (false_color.c): chroma bytes zero, matrix 1 untouched, palette colours in
# table channel order (R, G, B) (v2.9, camera test 2026-12-20; v2.8 and older used (G, B, R)).
IDENT = [0x200, 0, 0, 0, 0x200, 0, 0, 0, 0x200]
COL = [(0, 0, 0), (560, 0, 820), (0, 300, 1023), (60, 820, 60), (1023, 470, 760), (1000, 960, 0), (1023, 560, 0),
       (1023, 0, 0), (80, 0, 700), (150, 750, 1023), (0, 700, 600), (361, 160, 522), (0, 321, 602), (0, 501, 762),
       (160, 682, 802), (257, 257, 257), (201, 722, 281), (417, 417, 417), (842, 441, 441), (562, 562, 562),
       (802, 802, 522), (862, 822, 201), (883, 481, 160), (862, 180, 180), (1000, 470, 640), (1023, 640, 360),
       (1023, 560, 60)]
PAL = [
    [1, 2, 0, 0, 0, 0, 3, 3, 0, 4, 0, 0, 0, 0, 0, 5, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7],   # Rec709
    [1, 2, 0, 0, 0, 0, 3, 3, 4, 0, 0, 0, 0, 5, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7],   # S-Log3
    [11, 11, 12, 13, 14, 15, 15, 16, 17, 18, 19, 19, 20, 21, 22, 23] + [23] * 17,                   # Atomos
    [11, 11, 12, 13, 14, 15, 15, 16, 24, 25, 26, 19, 20, 21, 21, 23] + [23] * 17,                   # Skin
]
ENTRY = {RGB[m] + 0x50 * c + 2 * k: ("t", m, c, k) for m in range(5) for c in range(3) for k in range(33)}
YC = {MAT[m] + 4 + j: ("y", m, j) for m in range(5) for j in range(16)}
ALLOWED = set(ENTRY) | set(YC)
ALLOWED_BYTES = {pa + i for pa in ENTRY for i in (0, 1)} | set(YC)
# one byte inside each fingerprinted range (same order as FC_FP)
FP_BYTES = [0x03a68388, 0x03a68f9e, 0x03a531c2, 0x03d7d1e8, 0x03a7ecb0, 0x03a7ef00, 0x03d7d090,
            0x03a53030, 0x03728c80, 0x03a54ea0, 0x03a554a5, 0x03a555a8, 0x03a5c67a, 0x03d79940,
            0x03a5415a, 0x03a543ed]
KNOWN_PAGES = set(CODE_PAGES) | {WIN_PA, FLAG_PG, MODE_PG, VST_PG, PEND_PG, DEF_PG, PANEL_PG, APP_PG}


def stock_rgb(m, c, k):
    return FIX["rgb"][str(m)]["u16"][40 * c + k]


def expected_rgb(p, m, c, k):
    ci = PAL[p][k]
    return COL[ci][c] if ci else stock_rgb(m, c, k)


def leg_rects(p=0, m=0):
    return LEG_RECTS          # v2.9: the same grey steps for every palette (the panel colours them)


def osd_shows(p, m, level, a=1.17):
    """What the LCD shows for an OSD grey of 4-bit level `level` (camera fit: knot ~1.17 x level): every table
    channel at that knot, channel 0, 1, 2 = red, green, blue."""
    k = a * level
    k0, f = int(k), k - int(k)

    def kn(c, kk):
        kk = min(kk, 32)
        ci = PAL[p][kk]
        return COL[ci][c] if ci else stock_rgb(m, c, kk)
    return tuple(int((kn(c, k0) * (1 - f) + kn(c, k0 + 1) * f) * 255 / 1023) for c in range(3))


def stock_yc_words(m):
    b = bytes.fromhex(FIX["mat"][str(m)]["hex"])[4:20]
    return [int.from_bytes(b[4 * i: 4 * i + 4], "big") for i in range(4)]


class Cam:
    def __init__(self):
        raw = MOD.read_bytes()
        magic, ver, flags, name, csz, fnv, bss, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
        self.name = name.split(b"\0")[0].decode()
        self.nhooks = nh
        code = bytearray(raw[68 + nh * 40: 68 + nh * 40 + csz])
        pos = 68 + nh * 40 + csz
        self.relocs = []
        m, nlib, nrel = struct.unpack_from("<IHH", raw, pos)
        if m == 0x31434c52:
            pos += 8
            libs = []
            for _ in range(nlib):
                lo, hi = struct.unpack_from("<II", raw, pos)
                libs.append((raw[pos + 8: pos + 32].split(b"\0")[0].decode(), lo))
                pos += 32
            for _ in range(nrel):
                e = struct.unpack_from("<I", raw, pos)[0]
                pos += 4
                off, li = e & 0xffffff, e >> 24
                lname, lo = libs[li]
                bias = LIVE_OBJ - lo if lname == "libObj.so" else 0
                old = struct.unpack_from("<I", code, off)[0]
                struct.pack_into("<I", code, off, (old + bias) & 0xffffffff)
                self.relocs.append((off, lname, old))

        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x20000, 0x20000)
        uc.mem_map(GFXENG_VA, 0x1000)
        uc.mem_map(LIVE_OBJ + 0x5e1000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        for pg in (0x60d000, 0x611000, 0x612000, 0x812000):
            uc.mem_map(LIVE_OBJ + pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        for va, fp in GPU_FN.values():
            uc.mem_write(va, fp)
        uc.mem_map(CANVAS_VA, 0x1000)
        uc.mem_write(MOD_BASE, bytes(code))
        uc.mem_write(LR_SENT & ~0xfff, b"\0")
        uc.mem_write(OBJ_POSTRENDER, POSTRENDER_FP)
        uc.mem_write(OBJ_REDRAW, REDRAW_FP)
        self.redraws = 0
        self.slept = 0
        self.bss = MOD_BASE + SYMS["symbols"]["__smod_bss"]
        self.bss_size = SYMS["bss"]
        self.ge = GFXENG_VA

        av = AVCAM.read_bytes()
        self.phys = {}
        for pg in CODE_PAGES:
            off = pg + 0x60000000 - AV_BASE
            self.phys[pg] = PAGE.from_buffer_copy(av[off: off + 0x1000])
        for pg in range(WIN_PA, WIN_PA + WIN_LEN, 0x1000):
            self.phys[pg] = PAGE.from_buffer_copy(b"\xa5" * 0x1000)
        for pg in (FLAG_PG, MODE_PG, VST_PG, PEND_PG, DEF_PG, PANEL_PG, APP_PG):
            self.phys[pg] = PAGE()
        for m in range(5):
            r = FIX["rgb"][str(m)]
            self.poke(r["pa"], struct.pack("<113H", *r["u16"]))
            x = FIX["mat"][str(m)]
            self.poke(x["pa"], bytes.fromhex(x["hex"]))
        self.phys[FLAG_PG][0xc88] = 1
        self.phys[FLAG_PG][0x586] = 1
        self.poke(VST_WORD, struct.pack("<I", 5))
        self.store = {pg: bytes(self.phys[pg]) for pg in range(WIN_PA, WIN_PA + WIN_LEN, 0x1000)}
        self.stock = {pg: bytes(self.phys[pg]) for pg in self.phys if pg not in (PEND_PG, DEF_PG, PANEL_PG, VST_PG, APP_PG)}
        self.evf = False
        self.panel_program(0)
        for pg in range(PLANE_PA, PLANE_PA + OSD_BYTES, 0x1000):   # the movie OSD plane: transparent, read-only to us
            self.phys[pg] = PAGE()
        self.maps_plane = PLANE_PA
        self.gfx = []
        self.canvas_null = False

        self.files, self.fdata, self.next_fd = {}, {}, 10
        self.maps, self.map_log, self.pool_next = {}, [], POOL_VA
        self.anon_next = ANON_BASE
        self.writes, self.bad = [], []
        self.sticky, self.pending = set(), []
        self.now_ms = 0
        self.get_inst_ret = GFXENG_VA
        self.sony_auto = False        # Sony commits whenever the mod sleeps (OFF's wait)
        self.commit_blocked = False   # Sony never takes a request
        self.noeffect = False         # Sony takes a request but the panel does not change
        self.noeffect_left = 0        # ... for this many more commits only
        self.apply_delay = 0          # display task applies a taken request this many ms later
        self.queued = []              # (due ms, mode) taken but not yet applied
        self.commits = 0
        uc.hook_add(UC_HOOK_INTR, self._svc)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._wr, begin=POOL_VA, end=POOL_VA + 0x01000000 - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE_PROT, lambda *a: self._fault("write-protected", a[2]))
        uc.hook_add(UC_HOOK_MEM_READ_PROT, lambda *a: self._fault("read-protected", a[2]))
        uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED, lambda *a: self._fault("read-unmapped", a[2]))
        uc.hook_add(UC_HOOK_MEM_WRITE_UNMAPPED, lambda *a: self._fault("write-unmapped", a[2]))
        uc.hook_add(UC_HOOK_MEM_FETCH_UNMAPPED, lambda *a: self._fault("fetch-unmapped", a[2]))
        uc.hook_add(UC_HOOK_CODE, self._revert)
        uc.hook_add(UC_HOOK_CODE, self._get_inst, begin=OBJ_GET_INST, end=OBJ_GET_INST + 1)
        uc.hook_add(UC_HOOK_CODE, self._redraw, begin=OBJ_REDRAW, end=OBJ_REDRAW + 1)
        for name, (va, _) in GPU_FN.items():
            uc.hook_add(UC_HOOK_CODE, self._gpu, begin=va, end=va + 1, user_data=name)

    # ---- physical memory model (one buffer per page, shared by every map of it) ----
    def poke(self, pa, data):
        for i, b in enumerate(data):
            self.phys[(pa + i) & ~0xfff][(pa + i) & 0xfff] = b

    def peek(self, pa, n):
        return bytes(self.phys[(pa + i) & ~0xfff][(pa + i) & 0xfff] for i in range(n))

    def u16(self, pa):
        return struct.unpack("<H", self.peek(pa, 2))[0]

    def u32(self, pa):
        return struct.unpack("<I", self.peek(pa, 4))[0]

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
        for pg, s in self.stock.items():
            b = bytes(self.phys[pg])
            out |= {pg + i for i in range(0x1000) if b[i] != s[i]}
        return out

    # ---- simulated Sony ----
    def mode(self):
        return self.u32(MODE_WORD)

    def set_mode(self, m):
        self.poke(MODE_WORD, struct.pack("<I", m))

    def panel_words(self):
        return [self.u32(YC_REG + 4 * i) for i in range(4)]

    def panel_set(self, words, m2):
        for i, w in enumerate(words):
            self.poke(YC_REG + 4 * i, struct.pack("<I", w))
        self.poke(M2_REG, struct.pack("<I", m2))

    def panel_program(self, m):
        """0x63a7f290 on the LCD: chroma registers from the RAM struct of mode m (bytes packed big-endian) and the
        3 x 33 table registers from the RAM tables of mode m (LV Probe run 2: always equal on the LCD)."""
        b = self.peek(MAT[m] + 4, 16)
        self.panel_set([int.from_bytes(b[4 * i: 4 * i + 4], "big") for i in range(4)], LCD_M2)
        self.panel_tables_set([self.table(m, c) for c in range(3)])

    def panel_tables_set(self, tabs):
        for c, t in enumerate(tabs):
            v = [x & 0x7ff for x in t] + [0]
            for i in range(17):
                self.poke(PANEL_RGB + 0x50 * c + 4 * i, struct.pack("<I", v[2 * i] | (v[2 * i + 1] << 16)))

    def panel_tables(self):
        out = []
        for c in range(3):
            w = [self.u32(PANEL_RGB + 0x50 * c + 4 * i) for i in range(17)]
            out.append([(w[k >> 1] >> (16 * (k & 1))) & 0x7ff for k in range(33)])
        return out

    def panel_shows(self, p):
        """The LCD shows palette p (None = Sony's picture) for the active mode."""
        m = self.mode()
        if p is None:
            return self.panel_class() == "stock" and self.panel_tables() == [[x & 0x7ff for x in self.stock_table(m, c)] for c in range(3)]
        return self.panel_class() == "ours" and self.panel_tables() == [[expected_rgb(p, m, c, k) & 0x7ff for k in range(33)] for c in range(3)]

    def stock_table(self, m, c):
        return [stock_rgb(m, c, k) for k in range(33)]

    def panel_class(self):
        w = self.panel_words()
        if w[2] == 0 and w[3] == 0:
            return "ours"
        if w == stock_yc_words(self.mode()):
            return "stock"
        return "other"

    def sony_reread(self, evf=False):
        """A display switch: every table re-read from the store, then the panel programmed from it."""
        for pg, b in self.store.items():
            ctypes.memmove(self.phys[pg], b, 0x1000)
        self.evf = evf
        if evf:
            self.panel_set(EVF_YC, EVF_M2)
            self.panel_tables_set(EVF_TABLES)
        else:
            self.panel_program(self.mode())

    def sony_commit(self):
        """0x63728ce4: if the retry flag is set, commit; the VPH task applies a waiting monitor-LUT change."""
        if self.peek(DEF_FLAG, 1)[0] != 1 or self.commit_blocked:
            return False
        if self.peek(PEND_FLAG, 1)[0] == 1:
            mid = self.u32(PEND_ID)
            self.poke(PEND_FLAG, b"\0")
            self.set_mode(mid)
            if self.noeffect_left:
                self.noeffect_left -= 1
            elif self.apply_delay:
                self.queued.append((self.now_ms + self.apply_delay, mid))
            elif not self.noeffect and not self.evf:
                self.panel_program(mid)
        self.poke(DEF_FLAG, b"\0")
        self.commits += 1
        return True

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
        elif not ((size == 2 and pa in ENTRY) or (size == 1 and pa in YC) or
                  (size == 1 and pa in (PEND_FLAG, DEF_FLAG)) or (size == 4 and pa == PEND_ID)):
            self.bad.append(("write-not-allowed", hex(pa), size))
        if pa in self.sticky:
            self.pending.append((addr, bytes(uc.mem_read(addr, size))))

    def _revert(self, uc, addr, size, ud):
        if self.pending:
            for va, old in self.pending:
                uc.mem_write(va, old)
            self.pending = []

    def _gpu(self, uc, addr, size, name):
        r0, r1, r2, r3 = (uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
        if name == "canvas":
            uc.reg_write(UC_ARM_REG_R0, 0 if self.canvas_null else CANVAS_VA)
        elif name == "scissor":
            sx = lambda v: struct.unpack("<h", struct.pack("<H", v & 0xffff))[0]
            self.gfx.append(("scissor", sx(r0), sx(r1), r2 & 0xffff, r3 & 0xffff))
        elif name == "begin":
            self.gfx.append(("begin", r0))
        elif name == "end":
            self.gfx.append(("end",))
        else:
            if r0 != CANVAS_VA:
                self.bad.append(("fillRect-canvas", hex(r0)))
            self.gfx.append(("rect", tuple(uc.mem_read(r1, 4)), struct.unpack("<hhhh", uc.mem_read(r2, 8))))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def proc_maps(self):
        lines = ["00008000-00100000 r-xp 00000000 1f:00 1 /usr/bin/im.elf",
                 "40000000-40096000 rw-s 22a80000 00:05 2 /dev/stream"]
        if self.maps_plane:
            lines.append("4a000000-4a096000 rw-s %08x 00:05 3 /dev/mem" % self.maps_plane)
        return ("\n".join(lines) + "\n").encode()

    def rects(self):
        return [e for e in self.gfx if e[0] == "rect"]

    def set_busy(self, on):
        """Sony paints a menu: opaque pixels at the legend's 48 sample points (or transparent again)."""
        for j in range(6):
            for i in range(8):
                self.poke(PLANE_PA + 2 * ((58 + 67 * j) * 640 + 47 + 79 * i), b"\xff\xff" if on else b"\0\0")

    def _redraw(self, uc, addr, size, ud):
        self.redraws += 1
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _get_inst(self, uc, addr, size, ud):
        uc.reg_write(UC_ARM_REG_R0, self.get_inst_ret)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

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
            if path == "/proc/self/maps":
                self.fdata[("r", fd)] = self.proc_maps()
            ret = fd
        elif n == 3:
            data = self.fdata.get(("r", r[0]))
            if data is None:
                self.bad.append(("read", self.files.get(r[0])))
            else:
                chunk = data[:r[2]]
                self.fdata[("r", r[0])] = data[len(chunk):]
                uc.mem_write(r[1], chunk)
                ret = len(chunk)
        elif n == 4:
            data = bytes(uc.mem_read(r[1], r[2]))
            path = self.files[r[0]][0]
            self.fdata[path] = self.fdata.get(path, b"") + data
            ret = len(data)
        elif n == 6:
            self.files.pop(r[0], None)
            self.fdata.pop(("r", r[0]), None)
        elif n == 192:
            length, prot, flags, fd, pgoff = r[1], r[2], r[3], r[4], r[5]
            ln = (length + 0xfff) & ~0xfff
            if fd == 0xffffffff:
                if flags == 0x22 and prot == 7 and length == 4096:
                    ret = self.anon_next
                    uc.mem_map(ret, ln, UC_PROT_ALL)
                    self.anon_next += ln + 0x1000
                else:
                    self.bad.append(("bad-anon-mmap", length, prot, flags))
                    ret = -1
            else:
                pa = pgoff << 12
                path, oflags = self.files.get(fd, ("", 0))
                self.map_log.append((pa, length, prot))
                ok = path == "/dev/mem" and flags == 1
                if prot & 2:
                    ok = ok and prot == 3 and oflags == O_RDWR_SYNC and (
                        (pa == WIN_PA and length == WIN_LEN) or (pa in (PEND_PG, DEF_PG) and length == 0x1000))
                else:
                    ok = ok and prot == 1 and oflags == O_RDONLY_SYNC
                pages = [pa + o for o in range(0, ln, 0x1000)]
                ok = ok and all(p in self.phys for p in pages)
                if not ok:
                    self.bad.append(("bad-mmap", hex(pa), length, prot, path, hex(oflags)))
                    ret = -1
                else:
                    va = self.pool_next
                    self.pool_next += ln + 0x1000
                    perms = (UC_PROT_READ | UC_PROT_WRITE) if prot & 2 else UC_PROT_READ
                    for i, p in enumerate(pages):
                        uc.mem_map_ptr(va + 0x1000 * i, 0x1000, perms, ctypes.addressof(self.phys[p]))
                    self.maps[va] = (pa, ln, bool(prot & 2))
                    ret = va
        elif n == 91:
            va, ln = r[0], r[1]
            if va in self.maps:
                pa, mln, rw = self.maps.pop(va)
                for o in range(0, mln, 0x1000):
                    uc.mem_unmap(va + o, 0x1000)
            else:
                self.bad.append(("munmap-unknown", hex(va)))
        elif n == 162:
            sec, nsec = struct.unpack("<II", bytes(uc.mem_read(r[0], 8)))
            self.now_ms += sec * 1000 + nsec // 1000000
            if self.sony_auto:
                self.sony_commit()
        elif n == 263:
            uc.mem_write(r[1], struct.pack("<II", self.now_ms // 1000, (self.now_ms % 1000) * 1000000))
        elif n == 0x0f0002:
            pass
        else:
            self.bad.append(("syscall", n))
        uc.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

    # ---- drivers ----
    def run(self, addr, *args):
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        for i, a in enumerate(args):
            uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], a & 0xffffffff)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start(addr | 1, LR_SENT, count=20_000_000)
        assert not self.bad, self.bad
        return uc.reg_read(UC_ARM_REG_R0)

    def call(self, sym, *args):
        return self.run(MOD_BASE + SYMS["symbols"][sym], *args)

    def _direct(self, fn, *args, sync=True):
        """v2.11: ON, a palette change and a tile pick never sleep on Sony's UI thread: one request, then Sony's commit
        retry (RTOS, on its own) takes it. sync=False: Sony takes that request without redrawing, so the watcher's
        follow-ups can be tested. Records how long the call slept (cam.slept)."""
        t0, auto = self.now_ms, self.sony_auto
        self.sony_auto = True
        self.call(fn, *args)
        self.sony_auto = auto
        self.slept = self.now_ms - t0
        self.now_ms = t0
        if self.peek(DEF_FLAG, 1)[0] == 1 and not self.commit_blocked:
            if not sync:
                self.noeffect_left += 1
            self.sony_commit()

    def on(self, pal=0, sync=False, legend=0):
        """Loader order: fresh zeroed bss, submenu bytes synced, then on(). pal = palette index 0..3 (submenu byte
        pal + 1), None = Off (the auto-on default)."""
        self.uc.mem_write(self.bss, bytes(self.bss_size))
        self.uc.mem_write(self.bss, bytes([0 if pal is None else pal + 1, legend]))
        self._direct("fc_life", 1, sync=sync)

    def off(self):
        self.call("fc_life", 0)

    def cfg(self, pal, sync=False, legend=None):
        """MODS submenu change: the loader rewrites every option byte from its copy, then calls fc_cfg(2)."""
        self.uc.mem_write(self.bss, bytes([0 if pal is None else pal + 1]))
        if legend is not None:
            self.uc.mem_write(self.bss + 1, bytes([legend]))
        self._direct("fc_cfg", 2, sync=sync)

    def tile(self, v, sync=True):
        """Fn tile pick (Sony's UI thread): returns fc_tile_set's answer."""
        before = self.logv("fc_tile")
        self._direct("fc_tile_set", v, sync=sync)
        return self.uc.reg_read(UC_ARM_REG_R0) if len(self.logv("fc_tile")) > len(before) else None

    def hub_slot(self, slot):
        cb = struct.unpack("<I", self.uc.mem_read(GFXENG_VA + 0x22c, 4))[0]
        if not cb:
            return None
        return struct.unpack("<I", self.uc.mem_read((cb & ~0xfff) + 8 + 4 * slot, 4))[0]

    def tick(self, t, sony=True):
        """Sony's postRender at time t (ms); then, optionally, Sony's periodic commit retry."""
        self.now_ms = t
        cb = self.hub_slot(SLOT_FC)
        if cb:
            self.run(cb)
        if sony:
            self.sony_commit()
            for due, mid in list(self.queued):
                if due <= t:
                    self.queued.remove((due, mid))
                    if not self.noeffect and not self.evf:
                        self.panel_program(mid)
        return cb

    def ticks(self, t0, t1, step=100, sony=True):
        for t in range(t0, t1 + 1, step):
            self.tick(t, sony)

    def log(self):
        return self.fdata.get("/tmp_bt/mods/false_color.log", b"").decode().splitlines()

    def requests(self):
        """Requests armed so far (each sets Sony's commit-again flag)."""
        return sum(1 for pa, size, val in self.writes if pa == DEF_FLAG and val == 1)

    def shown(self):
        """fc_shown lines as (ms since the pick, requests for that pick, pick)."""
        return [(v >> 16, (v >> 8) & 0xff, v & 0xff) for v in self.logv("fc_shown")]

    def logv(self, tag):
        return [int(l.split()[1], 16) for l in self.log() if l.split()[0] == tag]

    def assert_closed(self, tc):
        tc.assertEqual(self.maps, {}, "a /dev/mem map was left open")
        tc.assertEqual(self.hub_slot(SLOT_FC) or 0, 0, "hub slot 5 still set")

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
        self.assertEqual(sorted(l for _, l, _ in cam.relocs), ["libObj.so"] * 8)
        self.assertEqual(sorted(old for _, _, old in cam.relocs),
                         [0x068a1079, 0x068a1321, 0x068a1427, 0x068cdfb1, 0x068d1fb5, 0x068d20e9, 0x068d211f,
                          0x06ad2345])
        self.assertEqual(SYMS["meta"].get("submenu_items"), 2)
        self.assertTrue(struct.unpack_from("<I", MOD.read_bytes(), 8)[0] & 8, "auto-on")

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
        self.assertEqual(rw, [(WIN_PA, WIN_LEN, 3), (PEND_PG, 0x1000, 3), (DEF_PG, 0x1000, 3)])
        on = cam.logv("fc_on")
        self.assertEqual(len(on), 1)
        self.assertEqual(on[0] >> 24, 1, "submenu value 1 = Rec709")
        self.assertFalse(cam.logv("fc_err"))
        self.assertEqual(cam.slept, 0, "ON never sleeps")

    def test_04_on_writes_chroma_before_tables(self):
        cam = Cam()
        cam.on(0)
        order = [YC.get(pa, ENTRY.get(pa, ("?",)))[0] for pa, _, _ in cam.writes if pa in YC or pa in ENTRY]
        self.assertEqual(order[:80], ["y"] * 80)
        self.assertTrue(all(o == "t" for o in order[80:]))

    def test_05_off_restores_stock_exactly(self):
        cam = Cam()
        cam.on(0)
        cam.writes.clear()
        cam.off()
        self.assertTrue(cam.is_stock())
        order = [YC.get(pa, ENTRY.get(pa, ("?",)))[0] for pa, _, _ in cam.writes if pa in YC or pa in ENTRY]
        self.assertEqual(order[-80:], ["y"] * 80, "chroma is restored last")
        self.assertTrue(all(o == "t" for o in order[:-80]))
        v = cam.logv("fc_off")[-1]
        self.assertEqual(v & 0xffff, 0, "no foreign entries")
        self.assertGreater(v >> 16, 80)
        cam.assert_closed(self)

    def test_06_slog3_palette(self):
        cam = Cam()
        cam.on(1)
        cam.assert_palette(self, 1)
        self.assertEqual(cam.logv("fc_on")[0] >> 24, 2)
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
            self.assertIsNone(cam.hub_slot(SLOT_FC))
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
            ctypes.memmove(cam.phys[pg], b, 0x1000)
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
            ctypes.memmove(cam.phys[pg], b, 0x1000)
        cam.cfg(1)
        cam.assert_palette(self, 1)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_21_maps_only_known_pages(self):
        cam = Cam()
        cam.on(0)
        cam.off()
        pages = {pa for pa, ln, prot in cam.map_log}
        self.assertTrue(pages <= KNOWN_PAGES, pages)
        cam.assert_closed(self)


    # ---------------- v2: watcher, re-apply, Sony's own commit ----------------
    def test_22_hub_slot5_registered_and_cleared(self):
        cam = Cam()
        cam.on(0)
        self.assertEqual(cam.hub_slot(SLOT_FC), (MOD_BASE + SYMS["symbols"]["fc_tick_cb"]) | 1)
        for sl in range(8):
            if sl != SLOT_FC:
                self.assertEqual(cam.hub_slot(sl), 0)
        self.assertEqual(len(cam.maps), 7, "win, mode, state, pending, retry, panel, apply ctx held while ON")
        cam.off()
        cam.assert_closed(self)
        self.assertTrue(cam.is_stock())

    def test_23_passed_over_request_is_rearmed_in_the_same_tick(self):
        """v2.12: ON's request is taken without effect; the first render re-arms at once (no 250 ms wait)."""
        cam = Cam()
        cam.on(0)
        self.assertEqual(len(cam.logv("fc_req")), 1)
        self.assertEqual(cam.redraws, 1, "Sony asked to redraw after the pick")
        cam.writes.clear()
        cam.tick(20, sony=False)
        self.assertEqual(cam.writes, [(PEND_ID, 4, 0), (PEND_FLAG, 1, 1), (DEF_FLAG, 1, 1)],
                         "re-armed in the tick that saw Sony took the first: mode word, flag, Sony's retry flag")
        self.assertEqual(cam.logv("fc_hw"), [(1 << 28) | (0 << 24) | (5 << 16) | 1])
        self.assertTrue(cam.sony_commit())
        self.assertTrue(cam.panel_shows(0))
        cam.tick(40)
        self.assertEqual(cam.shown(), [(39, 2, 1)], "on the LCD ~40 ms after the pick (picked at t=0, stored as 1), 2 requests")
        cam.writes.clear()
        cam.ticks(100, 3000)
        self.assertEqual(cam.requests(), 0, "nothing more once the exact palette shows")
        self.assertFalse(cam.logv("fc_kick"), "per-pick requests are not logged one by one")
        cam.assert_palette(self, 0)
        cam.off()
        cam.assert_closed(self)

    def test_24_display_switch_reapplies_and_requests_again(self):
        cam = Cam()
        cam.on(0)
        cam.ticks(100, 1000)
        self.assertTrue(cam.panel_shows(0))
        cam.sony_reread()
        self.assertEqual(cam.panel_class(), "stock")
        cam.writes.clear()
        cam.tick(1100)
        self.assertTrue(cam.logv("fc_reapply"))
        cam.assert_palette(self, 0)
        self.assertFalse([w for w in cam.writes if w[0] in (PEND_FLAG, PEND_ID, DEF_FLAG)])
        n = len(cam.logv("fc_kick"))
        cam.tick(1200)
        self.assertEqual(len(cam.logv("fc_kick")), n, "150 ms settle after a re-apply")
        cam.tick(1300)
        self.assertEqual(len(cam.logv("fc_kick")), n + 1)
        self.assertTrue(cam.panel_shows(0))
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_25_never_requests_while_viewfinder_shows(self):
        cam = Cam()
        cam.on(1)
        cam.ticks(100, 500)
        self.assertTrue(cam.panel_shows(1))
        n = len(cam.logv("fc_kick"))
        cam.sony_reread(evf=True)
        cam.ticks(600, 6000)
        self.assertEqual(len(cam.logv("fc_kick")), n)
        self.assertEqual(cam.panel_words(), EVF_YC)
        self.assertEqual(cam.logv("fc_hw_y2")[-1], EVF_YC[2])
        self.assertEqual(cam.logv("fc_hw_m2")[-1], EVF_M2)
        cam.assert_palette(self, 1)
        cam.sony_reread(evf=False)
        cam.ticks(6100, 7000)
        self.assertEqual(len(cam.logv("fc_kick")), n + 1)
        self.assertTrue(cam.panel_shows(1))
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_26_sony_change_waiting_is_left_alone(self):
        cam = Cam()
        cam.on(0, sync=True)
        cam.tick(100)                                       # on the LCD: nothing pending
        cam.sony_reread()                                   # display switch: Sony's tables back
        cam.tick(200)                                       # re-apply, then 150 ms settle
        cam.poke(PEND_ID, struct.pack("<I", 2))             # Sony's own change waiting
        cam.poke(PEND_FLAG, b"\1")
        cam.writes.clear()
        cam.tick(400, sony=False)
        self.assertEqual(cam.writes, [(DEF_FLAG, 1, 1)], "only the retry flag")
        self.assertEqual(cam.u32(PEND_ID), 2)
        self.assertEqual(cam.logv("fc_kick")[-1] >> 12 & 1, 1)
        cam.sony_commit()
        self.assertEqual(cam.mode(), 2)
        self.assertTrue(cam.panel_shows(0))

    def test_27_request_never_taken_pauses(self):
        cam = Cam()
        cam.commit_blocked = True
        cam.on(0)
        cam.ticks(100, 20000)
        self.assertEqual(len(cam.logv("fc_kick_slow")), 3, "3 s each, then backoff")
        self.assertEqual(cam.requests(), 3)
        self.assertEqual(len(cam.logv("fc_kick_pause")), 1)
        cam.off()
        self.assertTrue(cam.is_stock())
        cam.assert_closed(self)

    def test_27b_requests_without_effect_capped_until_next_display_switch(self):
        """Taken without a redraw every time: re-armed at every render, 30 per pick (or 4 s), then wait for Sony's
        next display set-up."""
        cam = Cam()
        cam.on(0)
        cam.noeffect = True
        cam.ticks(20, 12000, step=20)
        self.assertEqual(cam.requests(), 30)
        self.assertEqual(len(cam.logv("fc_kick_pause")), 1)
        self.assertEqual(len(cam.logv("fc_app")), 1)
        cam.writes.clear()
        cam.ticks(12100, 30000)
        self.assertEqual(cam.requests(), 0, "paused: no requests without Sony activity")
        cam.noeffect = False
        cam.sony_reread()                                   # back from the EVF: Sony's display set-up ran
        cam.ticks(30100, 31000)
        self.assertGreaterEqual(cam.requests(), 1)
        self.assertTrue(cam.panel_shows(0))

    def test_27e_slow_renders_hit_the_time_cap(self):
        cam = Cam()
        cam.on(0)
        cam.noeffect = True
        cam.ticks(500, 12000, step=500)                     # a render every 0.5 s
        self.assertLessEqual(cam.requests(), 10, "4 s per pick at 2 renders/s")
        self.assertEqual(len(cam.logv("fc_kick_pause")), 1)

    def test_27c_late_apply_still_ends_on_the_palette(self):
        cam = Cam()
        cam.on(0)
        cam.apply_delay = 1000
        cam.ticks(100, 4000)
        self.assertTrue(cam.panel_shows(0))
        self.assertLessEqual(len(cam.logv("fc_kick")), 5, "a few repeats while Sony's apply is late")
        n = len(cam.logv("fc_kick"))
        cam.ticks(4100, 8000)
        self.assertEqual(len(cam.logv("fc_kick")), n)

    def test_27d_rearmed_at_every_render_while_pending(self):
        cam = Cam()
        cam.on(0)
        cam.noeffect = True
        times = []
        for t in range(50, 1001, 50):
            n = cam.requests()
            cam.tick(t)
            if cam.requests() > n:
                times.append(t)
        self.assertEqual(times, list(range(50, 1001, 50)), "one request per render, 50 ms apart here")

    def test_27f_watcher_tick_floor_while_pending(self):
        cam = Cam()
        cam.on(0)
        cam.noeffect = True
        n = cam.requests()
        for t in (10, 15, 25, 30, 45):                      # renders closer than 20 ms are skipped
            cam.tick(t)
        self.assertEqual(cam.requests() - n, 2, "watcher at 10 and 30 only (20 ms floor)")

    def test_28_off_puts_sonys_picture_back(self):
        cam = Cam()
        cam.on(0)
        cam.ticks(100, 800)
        self.assertTrue(cam.panel_shows(0))
        cam.sony_auto = True
        cam.off()
        self.assertTrue(cam.is_stock())
        self.assertEqual(cam.panel_words(), stock_yc_words(0))
        self.assertTrue(cam.panel_shows(None))
        v = cam.logv("fc_off_kick")
        self.assertEqual(len(v), 1)
        self.assertEqual(v[0] >> 28, 1, "first attempt")
        self.assertEqual((v[0] >> 24) & 1, 1, "taken")
        self.assertEqual((v[0] >> 16) & 0xff, 1, "panel stock again")
        self.assertFalse(cam.logv("fc_off_stuck"))
        cam.assert_closed(self)

    def test_28b_off_without_false_colour_on_screen_makes_no_request(self):
        cam = Cam()
        cam.on(0)
        cam.writes.clear()
        cam.off()
        self.assertFalse([w for w in cam.writes if w[0] in (PEND_FLAG, PEND_ID, DEF_FLAG)])
        self.assertFalse(cam.logv("fc_off_kick"))

    def test_29_palette_change_followed_until_the_exact_palette_shows(self):
        """Chroma alone cannot tell palettes apart: the watcher compares the panel's tables too."""
        cam = Cam()
        cam.on(0)
        cam.ticks(100, 800)
        self.assertTrue(cam.panel_shows(0))
        cam.cfg(1, sync=False)                # Sony takes the direct request without a redraw
        self.assertEqual(cam.slept, 0)
        cam.assert_palette(self, 1)
        self.assertEqual(cam.panel_class(), "ours", "chroma already ours ...")
        self.assertFalse(cam.panel_shows(1), "... but the old palette's tables")
        cam.ticks(900, 2000)
        self.assertTrue(cam.panel_shows(1))
        self.assertEqual(len(cam.logv("fc_shown")), 2)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_30_unknown_mode_word_never_requests(self):
        cam = Cam()
        cam.on(0)
        cam.set_mode(7)
        cam.ticks(100, 3000)
        self.assertFalse(cam.logv("fc_kick"))
        for pg, b in cam.store.items():
            ctypes.memmove(cam.phys[pg], b, 0x1000)
        cam.tick(3100)
        cam.assert_palette(self, 0)
        self.assertFalse(cam.logv("fc_kick"))

    def test_31_watcher_runs_at_most_every_100ms_when_nothing_is_pending(self):
        cam = Cam()
        cam.on(0, sync=True)                                # on the LCD at once
        for t in (100, 130, 160, 199, 200, 230, 299, 300):
            cam.tick(t, sony=False)
        cam.off()
        self.assertEqual(cam.logv("fc_stats2")[-1] & 0xffff, 3, "ticks at 100 (pick seen on the LCD), 200, 300")

    def test_32_postrender_fingerprint_mismatch_refused(self):
        cam = Cam()
        cam.uc.mem_write(OBJ_POSTRENDER + 3, b"\x00")
        cam.on(0)
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_err"), [1])
        self.assertEqual(len(cam.logv("fc_pr_fp")), 1)
        self.assertIsNone(cam.hub_slot(SLOT_FC))

    def test_33_no_graphics_engine_restores_everything(self):
        cam = Cam()
        cam.get_inst_ret = 0
        cam.on(0)
        self.assertTrue(cam.is_stock())
        self.assertEqual(cam.logv("fc_err"), [9])
        self.assertEqual(cam.maps, {})
        cam.writes.clear()
        cam.off()
        self.assertEqual(cam.writes, [])

    def test_34_kick_and_reapply_cycles(self):
        cam = Cam()
        cam.on(0)
        t = 100
        for i in range(10):
            cam.ticks(t, t + 600)
            t += 700
            self.assertTrue(cam.panel_shows(0), "cycle %d" % i)
            cam.sony_reread(evf=bool(i & 1))
            cam.ticks(t, t + 300)
            t += 400
            cam.sony_reread(evf=False)
        cam.ticks(t, t + 600)
        self.assertTrue(cam.panel_shows(0))
        self.assertEqual(len(cam.logv("fc_kick")), 15, "one per return to the LCD (ON's follow-up is per pick)")
        cam.sony_auto = True
        cam.off()
        self.assertTrue(cam.is_stock())
        self.assertEqual(cam.panel_class(), "stock")
        cam.assert_closed(self)

    def test_35_off_asks_again_when_sony_took_it_without_redrawing(self):
        """Camera test 2: after recording, Sony took the OFF request but the LCD stayed in false colour."""
        cam = Cam()
        cam.on(0)
        cam.ticks(100, 800)
        cam.sony_auto = True
        cam.noeffect_left = 1
        cam.off()
        v = cam.logv("fc_off_kick")
        self.assertEqual([x >> 28 for x in v], [1, 2])
        self.assertEqual((v[0] >> 16) & 0xff, 2, "attempt 1: still ours")
        self.assertEqual((v[1] >> 16) & 0xff, 1, "attempt 2: Sony's picture")
        self.assertEqual(cam.panel_class(), "stock")
        self.assertFalse(cam.logv("fc_off_stuck"))
        self.assertTrue(cam.is_stock())
        cam.assert_closed(self)

    def test_36_off_gives_up_after_three_and_says_so(self):
        cam = Cam()
        cam.on(0)
        cam.ticks(100, 800)
        cam.sony_auto = True
        cam.noeffect = True
        t0 = cam.now_ms
        cam.off()
        self.assertEqual([x >> 28 for x in cam.logv("fc_off_kick")], [1, 2, 3])
        self.assertEqual(len(cam.logv("fc_off_stuck")), 1)
        self.assertLessEqual(cam.now_ms - t0, 3 * 700 + 40, "OFF blocks at most ~2.1 s")
        self.assertTrue(cam.is_stock(), "RAM is Sony's again; the eye sensor restores the LCD")
        cam.assert_closed(self)
        cam.sony_reread()
        self.assertEqual(cam.panel_class(), "stock")

    def test_37_atomos_palette(self):
        """Flat Atomos bands: every knot is a palette colour, none keeps Sony's curve."""
        cam = Cam()
        cam.on(2)
        cam.assert_palette(self, 2)
        written = [val for pa, size, val in cam.writes if pa in ENTRY]
        self.assertLessEqual(max(written), 1023)
        self.assertNotIn(0, PAL[2], "no knot keeps Sony's curve")
        self.assertEqual(PAL[2][7], 16, "green at 43.75 % (18 % grey)")
        self.assertEqual(PAL[2][9], 18, "pink at 56.25 % (skin)")
        self.assertEqual(PAL[2][15:], [23] * 18, "red from 93.75 %")
        for p in (0, 2, 1, 2):
            cam.cfg(p)
            cam.assert_palette(self, p)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_42_skin_palette(self):
        """Skin: pink/peach/orange on knots 8-10 (51-66 IRE), orange nowhere else; ON, change to and from it."""
        self.assertEqual(PAL[3][8:11], [24, 25, 26], "pink 51, peach 58, orange 66 IRE")
        self.assertEqual(PAL[3][7], 16, "green at 44 IRE (18 % grey)")
        self.assertNotIn(22, PAL[3], "no Atomos orange in the highlights")
        self.assertEqual(PAL[3][15:], [23] * 18, "red from 102 IRE")
        cam = Cam()
        cam.on(3)
        cam.ticks(100, 600)
        cam.assert_palette(self, 3)
        self.assertTrue(cam.panel_shows(3))
        cam.cfg(2)
        cam.assert_palette(self, 2)
        cam.cfg(3)
        cam.assert_palette(self, 3)
        cam.off()
        cam.assert_closed(self)

    def test_38_on_shows_after_sonys_commit_without_sleeping(self):
        cam = Cam()
        cam.on(2, sync=True)
        self.assertEqual(cam.slept, 0, "ON never sleeps on Sony's UI thread")
        self.assertTrue(cam.panel_shows(2), "Sony's commit after the direct request")
        cam.ticks(100, 2000)
        self.assertFalse(cam.logv("fc_kick"), "the watcher has nothing to do")
        self.assertEqual(len(cam.logv("fc_shown")), 1)
        cam.sony_auto = True
        cam.off()
        self.assertTrue(cam.panel_shows(None))
        self.assertTrue(cam.is_stock())

    def test_39_direct_request_not_taken_falls_back_to_watcher(self):
        cam = Cam()
        cam.commit_blocked = True
        cam.on(0, sync=True)
        self.assertEqual(len(cam.logv("fc_req")), 1)
        cam.commit_blocked = False
        cam.ticks(100, 1500)
        self.assertTrue(cam.panel_shows(0))
        cam.sony_auto = True
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_40_on_with_viewfinder_makes_no_direct_request(self):
        cam = Cam()
        cam.sony_reread(evf=True)
        cam.on(0, sync=True)
        self.assertFalse(cam.logv("fc_req"))
        cam.sony_reread(evf=False)
        cam.ticks(100, 1500)
        self.assertTrue(cam.panel_shows(0))

    def test_41_palette_change_one_request_no_sleep(self):
        cam = Cam()
        cam.on(0, sync=True)
        cam.cfg(2, sync=True)
        self.assertEqual(cam.slept, 0)
        cam.assert_palette(self, 2)
        self.assertTrue(cam.panel_shows(2))
        self.assertEqual(len(cam.logv("fc_req")), 2)
        cam.ticks(100, 2000)
        self.assertFalse(cam.logv("fc_kick"), "shown: no watcher request")

    def test_46_fn_tile_mailbox(self):
        """FnTiles' Drive Mode tile (movie mode) drives False Color through the PRH1 hub mailbox."""
        cam = Cam()
        cam.on(None)                                  # v2.11: switched ON at pack load with palette Off
        cb = struct.unpack("<I", cam.uc.mem_read(GFXENG_VA + 0x22c, 4))[0]
        mb = (cb & ~0xfff) + 0x100
        rd = lambda a: struct.unpack("<I", cam.uc.mem_read(a, 4))[0]
        self.assertEqual(rd(mb), 0x31544e46)
        self.assertEqual(rd(mb + 8), (MOD_BASE + SYMS["symbols"]["fc_tile_get"]) | 1)
        self.assertEqual(rd(mb + 12), (MOD_BASE + SYMS["symbols"]["fc_tile_set"]) | 1)
        self.assertEqual([rd(mb + 16 + 4 * i) for i in range(6)], [0] * 6, "other tiles untouched")
        self.assertEqual(cam.call("fc_tile_get"), 0)
        self.assertEqual(cam.tile(3), 1)              # Atomos
        self.assertEqual(cam.slept, 0, "a tile pick never sleeps")
        cam.assert_palette(self, 2)
        self.assertTrue(cam.panel_shows(2))
        self.assertEqual(cam.uc.mem_read(cam.bss, 1)[0], 0, "the loader's submenu byte is left alone")
        self.assertEqual(cam.call("fc_tile_get"), 3)
        cam.tick(100)                                 # the watcher sees it on the LCD
        r = cam.redraws
        self.assertEqual(cam.tile(3), 1, "same value: nothing to do")
        self.assertEqual(cam.redraws, r)
        self.assertEqual(cam.tile(0), 1)              # Off: Sony's tables back, mod still ON
        self.assertEqual(cam.slept, 0)
        self.assertTrue(cam.is_stock())
        self.assertTrue(cam.panel_shows(None))
        self.assertEqual(cam.call("fc_tile_get"), 0)
        self.assertEqual(rd(mb + 8), (MOD_BASE + SYMS["symbols"]["fc_tile_get"]) | 1, "tile stays usable")
        self.assertEqual(len(cam.maps), 7, "backup and maps kept: the next pick is instant")
        self.assertEqual(cam.tile(2), 1)              # S-Log3 straight from Off
        cam.assert_palette(self, 1)
        self.assertTrue(cam.panel_shows(1))
        self.assertEqual(cam.call("fc_tile_get"), 2)
        self.assertEqual(cam.call("fc_tile_set", 9), 0)
        self.assertEqual(cam.call("fc_tile_set", 0xffffffff), 0)
        cam.assert_palette(self, 1)
        cam.sony_auto = True
        cam.off()                                     # MODS OFF: tile greys out, Sony's tables back
        self.assertEqual((rd(mb + 8), rd(mb + 12)), (0, 0))
        self.assertTrue(cam.is_stock())
        self.assertTrue(cam.panel_shows(None))
        cam.assert_closed(self)
        cam.on(1)                                     # ON again publishes again
        self.assertEqual(rd(mb + 8), (MOD_BASE + SYMS["symbols"]["fc_tile_get"]) | 1)
        self.assertEqual(cam.call("fc_tile_get"), 2)
        cam.off()
        self.assertTrue(cam.is_stock())

    def test_49_auto_on_with_off_writes_nothing(self):
        cam = Cam()
        cam.on(None)
        self.assertEqual(cam.writes, [], "no table, no request")
        self.assertFalse(cam.logv("fc_req"))
        self.assertEqual(cam.redraws, 0)
        self.assertEqual(cam.hub_slot(SLOT_FC), (MOD_BASE + SYMS["symbols"]["fc_tick_cb"]) | 1)
        cam.ticks(100, 3000)
        self.assertEqual(cam.writes, [], "the watcher stays idle while Off")
        self.assertTrue(cam.is_stock())
        cam.off()
        self.assertEqual(cam.writes, [])
        cam.assert_closed(self)

    def test_50_tile_off_followed_until_sonys_picture_shows(self):
        cam = Cam()
        cam.on(None)
        cam.tile(4)                                   # Skin
        self.assertTrue(cam.panel_shows(3))
        cam.ticks(100, 500)
        n = cam.requests()
        cam.tile(0, sync=False)                       # Sony takes the Off request without a redraw
        self.assertTrue(cam.is_stock())
        self.assertEqual(cam.panel_class(), "ours")
        cam.ticks(520, 1500, step=20)
        self.assertTrue(cam.panel_shows(None))
        self.assertEqual(cam.shown()[-1], (40, 2, 0), "Sony's picture 40 ms after the pick, 2 requests")
        k = cam.requests()
        self.assertEqual(k - n, 2)
        cam.ticks(1600, 4000)
        self.assertEqual(cam.requests(), k, "idle once Sony's picture is back")
        self.assertTrue(cam.is_stock())

    def test_51_legend_change_in_mods_keeps_the_tile_palette(self):
        cam = Cam()
        cam.on(None, legend=1)
        cam.tile(3)
        cam.cfg(None, legend=0)                       # the loader rewrites byte 0 (still Off in its copy)
        cam.assert_palette(self, 2)
        self.assertEqual(cam.call("fc_tile_get"), 3)
        cam.cfg(1)                                    # a palette picked in MODS wins
        cam.assert_palette(self, 1)
        self.assertEqual(cam.call("fc_tile_get"), 2)
        cam.cfg(None)                                 # MODS Off: Sony's tables, mod still ON
        self.assertTrue(cam.is_stock())
        self.assertEqual(cam.call("fc_tile_get"), 0)

    def test_52_redraw_fingerprint_mismatch_still_works(self):
        cam = Cam()
        cam.uc.mem_write(OBJ_REDRAW + 5, b"\x00")
        cam.on(None)
        self.assertEqual(len(cam.logv("fc_redraw_fp")), 1)
        cam.tile(1)
        self.assertEqual(cam.redraws, 0, "never calls a function that does not match")
        self.assertTrue(cam.panel_shows(0))
        cam.tile(0)
        self.assertTrue(cam.panel_shows(None))

    def test_54_camera_slow_case_three_passed_over(self):
        """Camera Fn test a5, pick 0x11: Sony passed over 2-3 requests; v2.11 showed it after 3.9 s. With a render every
        100 ms, v2.12 has it on the LCD at the 4th render."""
        cam = Cam()
        cam.on(None)
        cam.tile(3)                                   # Atomos, shown
        cam.ticks(100, 400)
        cam.noeffect_left = 3
        cam.now_ms = 1000
        cam.tile(4)                                   # Skin: direct request passed over
        cam.ticks(1100, 2000)
        self.assertEqual(cam.shown()[-1], (400, 4, 4), "4 requests, on the LCD 400 ms after the pick")
        self.assertTrue(cam.panel_shows(3))

    def test_53_tile_without_on_is_refused(self):
        cam = Cam()
        cam.uc.mem_write(cam.bss, bytes(cam.bss_size))
        self.assertEqual(cam.call("fc_tile_set", 2), 0)
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.map_log, [])


class LegendTest(unittest.TestCase):
    def frame(self, cam, t):
        cam.gfx.clear()
        cam.tick(t)
        return cam.rects()

    def test_43_legend_drawn_in_sonys_scene(self):
        cam = Cam()
        cam.on(3, sync=True, legend=1)
        self.assertEqual(cam.panel_class(), "ours")
        r = self.frame(cam, 100)
        self.assertEqual(len(r), LEG_RECTS)
        self.assertEqual(cam.gfx[0], ("scissor", 0, 0, 640, 480))
        self.assertEqual(cam.gfx[1], ("begin", 0))
        self.assertEqual(cam.gfx[-1], ("end",))
        bx, by, bw, bh = LEG_BOX
        self.assertEqual(r[0], ("rect", (0, 0, 0, 255), LEG_BOX), "black box first")
        for _, col, (x, y, w, h) in r:
            self.assertTrue(bx <= x and x + w <= bx + bw and by <= y and y + h <= by + bh, (x, y, w, h))
            self.assertEqual(col[3], 255)
        bar = r[1:16]
        # grey steps 0..14, edge to edge from 0 IRE (x 120) to the box edge (x 540), 15 px tall
        self.assertEqual([b[2] for b in bar], [(120 + LEG_STEP_X[v], 401, LEG_STEP_X[v + 1] - LEG_STEP_X[v], 15)
                                               for v in range(15)])
        self.assertEqual([b[1] for b in bar], [(17 * v, 17 * v, 17 * v, 255) for v in range(15)])
        # the panel colours them like the picture (channel 0 = red): Skin's knots 8-10 pink / peach / orange land
        # on steps 7-9, which sit at 47-66 IRE on the scale
        warm = [osd_shows(3, 0, v) for v in (7, 8, 9)]
        self.assertTrue(all(c[0] > 180 and c[0] > c[2] for c in warm), warm)
        mid = lambda v: (LEG_STEP_X[v] + LEG_STEP_X[v + 1]) / 2 / 4
        self.assertTrue(45 < mid(7) < 52 and 60 < mid(9) < 68, (mid(7), mid(9)))
        # Rec709 18 % grey (knots 6-7, 37.5-43.75 %) is green, clipping (knot 16+) red, black (knot 0) purple
        self.assertGreater(osd_shows(0, 0, 6)[1], 180)
        self.assertEqual(osd_shows(0, 0, 14), (255, 0, 0))
        self.assertGreater(osd_shows(0, 0, 0)[2], osd_shows(0, 0, 0)[1])
        # a second frame draws the same picture; the plane stays read-only and is closed at OFF
        self.assertEqual(self.frame(cam, 150), r)
        self.assertTrue(any(pa == PLANE_PA and prot == 1 for pa, _, prot in cam.map_log))
        cam.off()
        cam.assert_closed(self)
        self.assertEqual(cam.logv("fc_leg")[0] >> 16, 2, "two legend frames")

    def test_44_legend_same_greys_for_every_palette(self):
        cam = Cam()
        cam.on(0, sync=True, legend=1)          # the panel does the colouring, so the drawing never changes
        r0 = self.frame(cam, 100)
        cam.cfg(2, sync=True)
        self.assertEqual(self.frame(cam, 1000), r0)
        self.assertEqual(cam.logv("fc_leg_runs"), [])
        cam.off()
        cam.assert_closed(self)

    def test_45_legend_hidden_when_it_would_mislead(self):
        cam = Cam()
        cam.on(3, sync=True, legend=1)
        self.assertEqual(len(self.frame(cam, 100)), leg_rects(3))
        cam.sony_reread(evf=True)                 # viewfinder: false colour is LCD-only
        self.assertEqual(self.frame(cam, 200), [])
        cam.sony_reread(evf=False)
        cam.ticks(300, 2000)
        self.assertEqual(cam.panel_class(), "ours")
        self.assertEqual(len(self.frame(cam, 2100)), leg_rects(3))
        cam.set_busy(True)                        # Sony menu / playback over the picture
        self.assertEqual(self.frame(cam, 2200), [])
        cam.set_busy(False)
        self.assertEqual(len(self.frame(cam, 2300)), leg_rects(3))
        cam.maps_plane = 0                        # photo mode: no movie plane
        self.assertEqual(self.frame(cam, 2900), [])
        self.assertFalse(any(pa == PLANE_PA for pa, _, _ in cam.maps.values()), "plane unmapped")
        cam.maps_plane = PLANE_PA
        self.assertEqual(len(self.frame(cam, 3500)), leg_rects(3))
        cam.off()
        cam.assert_closed(self)
        self.assertIn(1, cam.logv("fc_leg_busy"))

    def test_idle_legend_skips_scans_and_reacquires(self):
        from unittest.mock import patch
        cam = Cam()
        cam.on(None, legend=1)
        with patch.object(cam, "proc_maps", wraps=cam.proc_maps) as scans:
            cam.ticks(100, 10000, 100)
            self.assertEqual(scans.call_count, 0)
            cam.cfg(3, sync=True)
            cam.ticks(10100, 11000, 100)
            self.assertGreater(scans.call_count, 0)
            self.assertEqual(len(self.frame(cam, 11100)), leg_rects(3))
            cam.cfg(None, sync=True)
            cam.ticks(11200, 12000, 100)
            self.assertFalse(any(pa == PLANE_PA for pa, _, _ in cam.maps.values()))
            scans.reset_mock()
            cam.ticks(12100, 14000, 100)
            self.assertEqual(scans.call_count, 0)
        cam.off()
        cam.assert_closed(self)

    def test_46_legend_option(self):
        cam = Cam()
        cam.on(3, sync=True, legend=0)
        self.assertEqual(self.frame(cam, 100), [])
        self.assertFalse(any(pa == PLANE_PA for pa, _, _ in cam.map_log), "no plane map with the legend off")
        cam.writes.clear()
        cam.cfg(3, legend=1)                      # same palette: nothing re-applied, no request to Sony
        self.assertEqual(cam.writes, [])
        self.assertEqual(cam.logv("fc_cfg_kick"), [])
        self.assertEqual(len(self.frame(cam, 200)), leg_rects(3))
        cam.cfg(3, legend=0)
        self.assertEqual(self.frame(cam, 300), [])
        self.assertEqual(cam.maps and [v for v in cam.maps.values() if v[0] == PLANE_PA], [])
        cam.off()
        cam.assert_closed(self)

    def test_46b_stale_test_option_draws_the_legend(self):
        """v2.10: the Test option is gone; a config byte of 2 left from v2.8/v2.9 draws the normal grey-step legend."""
        cam = Cam()
        cam.on(0, sync=True, legend=2)
        r = self.frame(cam, 100)
        self.assertEqual(len(r), LEG_RECTS)
        cam.cfg(0, legend=1)
        self.assertEqual(self.frame(cam, 1100), r)
        cam.off()
        cam.assert_closed(self)

    def test_47_legend_in_scene_and_no_canvas(self):
        cam = Cam()
        cam.uc.mem_write(CANVAS_VA + 0x404, b"\x01")    # Sony already inside a scene: no begin/end of ours
        cam.on(3, sync=True, legend=1)
        self.frame(cam, 100)
        self.assertEqual([e[0] for e in cam.gfx if e[0] != "rect"], ["scissor"])
        cam.canvas_null = True
        self.assertEqual(self.frame(cam, 200), [])
        cam.off()
        cam.assert_closed(self)

    def test_48_legend_fingerprint_mismatch_keeps_false_colour(self):
        cam = Cam()
        cam.uc.mem_write(GPU_FN["rect"][0] + 5, b"\x00")
        cam.on(3, sync=True, legend=1)
        self.assertEqual(cam.logv("fc_leg_fp"), [0x10])
        self.assertEqual(cam.panel_class(), "ours", "False Color itself still on")
        self.assertEqual(self.frame(cam, 100), [])
        cam.off()
        cam.assert_closed(self)

if __name__ == "__main__":
    unittest.main()
