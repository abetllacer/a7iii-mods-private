#!/usr/bin/env python3
"""Unicorn tests for FnTiles.mod (ILCE-7M3 FW 4.04, experimental). Run with: python -I test_fn_tiles_unicorn.py -v

Maps Sony's real libObj.so, viewUnified2.so, CautionConfig.so and viewUnified4.so (extracted FW 4.04) at their
reference addresses (viewUnified4 at a free base, as Sony's view manager would load it), so every fingerprint and
hook byte is the firmware's own. Emulated: syscalls, dlopen/dlsym, GraphicsEngine::sys_getInstance, isMovieMode,
setTextDirect, the image index/table helpers, the settings manager's original methods, Sony's initSettingNode
(including the copy it makes of a child that already has another parent) and the tile owners (False Color, HUD).
A write hook records every store the mod or its stubs make into Sony's memory.
"""
import os
import json
import pathlib
import struct
import sys
import unittest

from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_PROT_ALL
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
                               UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC,
                               UC_ARM_REG_CPSR)

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_fn_tiles_data as gen  # noqa: E402

MOD = HERE / "build" / "FnTiles.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
FW_LIB = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib"))

OBJ, VU2, CC, VU4 = 0x062C0000, 0x1436C000, 0x14DFA000, 0x30000000
MOD_BASE, STACK_TOP, ANON = 0x50000000, 0x50400000, 0x52000000
GE, FAKE, STOP = 0x54000000, 0x5C000000, 0x5F000000

CC_VT, CC_INIT = 0x15712EC0, 0x1547C869
VT_DRIVE, VT_FLASH = 0x1574C538, 0x1572AD28        # CmnViewSettingNodeDriveMode / ...FlashMode class tables
PROPS_DRIVE, PROPS_FLASH = 0x157E6CA8, 0x15863D98
ITEM_DRIVE, ITEM_FLASH = 0x1586C440, 0x1586DCF4
PROPS_WFL, ITEM_WFL = 0x157D2F50, 0x1586CFA8          # a15 Grid tile: Wireless Flash (plain CmnViewSettingNode)
POS_WFL = 65
MGR, MGR_VT = 0x14DCDC18, 0x14BEB718
ISMOVIE, SETTEXT, SETTEXT_RESUME = 0x1465AC14, 0x063CDCC4, 0x063CDCD0
TEXTDIRECT, IDX, TBASE, ICONFN = 0x063CD26A, 0x06AD59FE, 0x06AD59E8, 0x06AD5A7C
GETINST, DLOPEN, DLSYM = 0x068A1078, 0x063C5A04, 0x063C4AE4
ROOT, LIST = VU4 + 0x2A73C0, VU4 + 0x2A05EC
BASE_VPTR = CC_VT + 8
SLOT_SIZE = 20                                      # struct fnt_slot (fnt_page.h)
DATA_OFF = 0x600                                    # FNT_DATA_OFF (fnt_page.h)
VIEW_VPTR, PRESS_RET, REDRAW = VU4 + 0x292190, VU4 + 0x19AFCF, VU4 + 0x199E34   # ViewFnMenu (press stub, a3)
GOT_VIEW = VU4 + 0x29E370
MGR4, GUARD4 = VU4 + 0x2A4E58, VU4 + 0x2A4E54        # viewUnified4's own settings manager (the Fn view uses it, a4)
GOT_MGR4, GOT_GUARD4 = VU4 + 0x29D074, VU4 + 0x29E778

# fake addresses (hooked)
F_GET_FC, F_SET_FC, F_GET_G, F_SET_G = FAKE + 0x00, FAKE + 0x10, FAKE + 0x20, FAKE + 0x30
F_GET_GR, F_SET_GR = FAKE + 0x40, FAKE + 0x50
F_GET, F_SET = (F_GET_FC, F_GET_G, F_GET_GR), (F_SET_FC, F_SET_G, F_SET_GR)
F_MGR = [FAKE + 0x100 + 0x10 * i for i in range(5)]       # Sony getValue, isGrayedOut, isValueGrayedOut, setValue, +0x58
OTHER_NODES = FAKE + 0x1000                                 # Sony's other 80 Fn children
CLONES = FAKE + 0x4000                                      # copies made by the emulated initSettingNode
DB = FAKE + 0x8000                                          # an image database header
HANDLE = 0x7777
LIB_RANGES = [(OBJ, 0x075EF000), (VU2, 0x15871000), (VU4, VU4 + 0x2B0000)]


def load_mod():
    raw = MOD.read_bytes()
    magic, ver, flags, name, csz, fnv, bss, on_off, off_off, nh = struct.unpack_from("<III32s6I", raw, 0)
    hooks = []
    for i in range(nh):
        t, size, fix = struct.unpack_from("<IBB", raw, 68 + 40 * i)
        hooks.append((t, raw[68 + 40 * i + 8:68 + 40 * i + 8 + size], raw[68 + 40 * i + 24:68 + 40 * i + 24 + size], fix))
    code = raw[68 + 40 * nh:68 + 40 * nh + csz]
    pos = 68 + 40 * nh + csz
    m, nlib, nrel = struct.unpack_from("<IHH", raw, pos)
    assert m == 0x31434C52
    pos += 8
    libs = []
    for _ in range(nlib):
        libs.append(raw[pos + 8:pos + 32].split(b"\0")[0].decode())
        pos += 32
    relocs = []
    for _ in range(nrel):
        e = struct.unpack_from("<I", raw, pos)[0]
        relocs.append((e & 0xFFFFFF, libs[e >> 24], struct.unpack_from("<I", code, e & 0xFFFFFF)[0]))
        pos += 4
    pos += 4
    return dict(name=name.split(b"\0")[0].decode(), flags=flags, bss=bss, on=on_off, off=off_off, hooks=hooks, code=code,
                relocs=relocs, tail=raw[pos:])


def lib_segments(name):
    e = ELFFile(open(FW_LIB / name, "rb"))
    raw = (FW_LIB / name).read_bytes()
    return [(s["p_vaddr"], s["p_filesz"], s["p_memsz"], raw[s["p_offset"]:s["p_offset"] + s["p_filesz"]])
            for s in e.iter_segments() if s["p_type"] == "PT_LOAD"]


SEGS = {n: lib_segments(n) for n in ("libObj.so", "viewUnified2.so", "CautionConfig.so", "viewUnified4.so")}
BASES = {"libObj.so": OBJ, "viewUnified2.so": VU2, "CautionConfig.so": CC, "viewUnified4.so": VU4}


def _merge_ranges():
    rs = sorted(((BASES[lib] + va) & ~0xFFF, (BASES[lib] + va + msz + 0xFFF) & ~0xFFF)
                for lib, segs in SEGS.items() for va, _, msz, _ in segs)
    out = []
    for lo, hi in rs:
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return out


MAP_RANGES = _merge_ranges()


class Cam:
    def __init__(self, movie=True, install_hooks=True):
        self.m = load_mod()
        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        for lo, hi in MAP_RANGES:
            uc.mem_map(lo, hi - lo, UC_PROT_ALL)
        for lib, segs in SEGS.items():
            for va, fsz, msz, data in segs:
                uc.mem_write(BASES[lib] + va, data)
        for base, size in ((MOD_BASE, 0x100000), (STACK_TOP - 0x40000, 0x40000), (ANON, 0x100000), (GE, 0x1000),
                           (FAKE, 0x10000), (STOP, 0x1000)):
            uc.mem_map(base, size, UC_PROT_ALL)
        uc.mem_write(MOD_BASE, self.m["code"])
        self.bss = MOD_BASE + SYMS["symbols"]["__smod_bss"]
        self.anon_next = ANON
        self.movie = movie
        self.log, self.files, self.next_fd = [], {}, 10
        self.lib_writes = []
        self.texts, self.mgr_calls, self.owner_calls, self.redraws = [], [], [], []
        self.init_calls, self.clone_next = 0, CLONES
        self.dlopen_ret, self.dlsym_off = HANDLE, 0x197AD5
        self.owner = {0: [True, 0], 1: [True, 0], 2: [True, 0]}   # tile -> [published, value]
        self.idx_ret, self.tbase_ret = 0x40, 0x06F00000
        self.resume_regs = None
        self.ge_null = False
        self._fake_sony_state()
        if install_hooks:   # what the loader core writes at ON (template, base fixed up)
            for t, orig, tmpl, fix in self.m["hooks"]:
                p = bytearray(tmpl)
                if fix != 0xFF:
                    struct.pack_into("<I", p, fix, struct.unpack_from("<I", p, fix)[0] + MOD_BASE)
                self.hook_orig = getattr(self, "hook_orig", {}) | {t: bytes(uc.mem_read(t, len(orig)))}
                uc.mem_write(t, bytes(p))
        uc.hook_add(UC_HOOK_INTR, self._svc)
        self.fw_hooks = (GETINST, DLOPEN, DLSYM, ISMOVIE, TEXTDIRECT, IDX, TBASE, CC_INIT & ~1, SETTEXT_RESUME,
                         *F_GET, *F_SET, *F_MGR, REDRAW)
        for a in self.fw_hooks:
            uc.hook_add(UC_HOOK_CODE, self._fw, begin=a, end=a + 1)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._wr)

    # ---- Sony's runtime state the mod reads (normally built by constructors and dynamic relocations) ----
    def w32(self, a, v):
        self.uc.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def r32(self, a):
        return struct.unpack("<I", self.uc.mem_read(a, 4))[0]

    def _fake_sony_state(self):
        for i in range(0x10C // 4):
            self.w32(CC_VT + 4 * i, 0x7E000001 + 4 * i)
        self.w32(CC_VT + 0x10, CC_INIT)                     # vptr + 8 = initSettingNode
        # the two subclasses: own destructors (+0, +4 from vptr) and clone (+0xe4), everything else inherited
        for vt, tag in ((VT_DRIVE, 0x7C000001), (VT_FLASH, 0x7B000001)):
            for i in range(0x10C // 4):
                self.w32(vt + 4 * i, self.r32(CC_VT + 4 * i))
            for off in (8, 12, 8 + 0xE4):
                self.w32(vt + off, tag + off)
        for i in range(0x70 // 4):
            self.w32(MGR_VT + 4 * i, 0x7D000001 + 4 * i)
        for slot, f in zip((0x0C, 0x24, 0x2C, 0x44, 0x58), F_MGR):
            self.w32(MGR_VT + 8 + slot, f | 1)
        self.w32(MGR, MGR_VT + 8)
        for item, props, vt in ((ITEM_DRIVE, PROPS_DRIVE, VT_DRIVE), (ITEM_FLASH, PROPS_FLASH, VT_FLASH),
                                (ITEM_WFL, PROPS_WFL, CC_VT)):
            self.uc.mem_write(item, bytes(40))
            self.w32(item, vt + 8)
            self.w32(item + 0x0C, props)
        self.w32(ROOT, BASE_VPTR)
        self.w32(ROOT + 4, LIST)
        self.w32(ROOT + 8, 82)
        for i in range(82):
            node = OTHER_NODES + 40 * i
            self.uc.mem_write(node, bytes(40))
            self.w32(node, BASE_VPTR)
            self.w32(node + 0x0C, 0x15800000 + 16 * i)
            self.w32(LIST + 4 * i, node)
        self.w32(LIST + 0, ITEM_DRIVE)
        self.w32(LIST + 4 * 18, ITEM_FLASH)
        self.w32(LIST + 4 * POS_WFL, ITEM_WFL)
        self.w32(DB, 0x00660000)                            # u16 at +2 = image block 0x66
        self.w32(GOT_VIEW, VU4 + 0x292188)                  # R_ARM_RELATIVE: ViewFnMenu class table
        self.w32(GOT_MGR4, MGR4)                            # R_ARM_RELATIVE: vu4's manager instance and its guard
        self.w32(GOT_GUARD4, GUARD4)
        self.build_mgr4()                                   # a viewUnified4 screen already used it (default)

    # ---- hooks ----
    def _wr(self, uc, access, addr, size, value, ud):
        if any(lo <= addr < hi for lo, hi in LIB_RANGES):
            self.lib_writes.append((addr, value))

    def _ret(self, v=None):
        if v is not None:
            self.uc.reg_write(UC_ARM_REG_R0, v & 0xFFFFFFFF)
        self.uc.reg_write(UC_ARM_REG_PC, self.uc.reg_read(UC_ARM_REG_LR))

    def _fw(self, uc, addr, size, ud):
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        if addr == GETINST:
            self._ret(0 if self.ge_null else GE)
        elif addr == DLOPEN:
            self.dlopen_args = (bytes(uc.mem_read(r[0], 32)).split(b"\0")[0], r[1])
            self._ret(self.dlopen_ret)
        elif addr == DLSYM:
            self.dlsym_args = (r[0], bytes(uc.mem_read(r[1], 32)).split(b"\0")[0])
            self._ret(VU4 + self.dlsym_off if self.dlsym_off is not None else 0)
        elif addr == ISMOVIE:
            assert (r[0], r[1]) == (0, 0)
            self._ret(1 if self.movie else 0)
        elif addr == TEXTDIRECT:
            self.texts.append((r[0], bytes(uc.mem_read(r[1], 64)).split(b"\0")[0].decode()))
            self._ret(0)
        elif addr == IDX:
            self._ret(self.idx_ret)
        elif addr == TBASE:
            self._ret(self.tbase_ret)
        elif addr == CC_INIT & ~1:
            self._sony_init(r[0])
            self._ret(1)
        elif addr == SETTEXT_RESUME:      # Sony's setText continues here after the replayed prologue
            self.resume_regs = dict(r0=r[0], r1=r[1], r3=r[3], sp=uc.reg_read(UC_ARM_REG_SP),
                                    r7=uc.reg_read(UC_ARM_REG_R7), cpsr=uc.reg_read(UC_ARM_REG_CPSR))
            uc.reg_write(UC_ARM_REG_PC, STOP | 1)
        elif addr in F_GET:
            t = F_GET.index(addr)
            self.owner_calls.append(("get", t))
            self._ret(self.owner[t][1])
        elif addr in F_SET:
            t = F_SET.index(addr)
            self.owner_calls.append(("set", t, r[0]))
            self.owner[t][1] = r[0]
            self._ret(1)
        elif addr == REDRAW:              # Sony's tile redraw (not run: needs a live view)
            self.redraws.append(r[0])
            self._ret(0)
        elif addr in F_MGR:
            k = F_MGR.index(addr)
            self.mgr_calls.append((k, r[0], r[1], r[2]))
            if k == 0 and r[2]:
                self.w32(r[2], 0x55)
            self._ret(0x40 + k)

    def _sony_init(self, root):
        """CmnViewSettingNode::initSettingNode (CautionConfig +0x6830aa), first level: a child whose parent (+0x10) is
        set and is not this node is replaced in the list by its copy (+0xe4 clone); then parent, index, state."""
        self.init_calls += 1
        kids, n = self.r32(root + 4), self.r32(root + 8)
        for i in range(n):
            c = self.r32(kids + 4 * i)
            if not c:
                continue
            sup = self.r32(c + 0x10)
            if sup and sup != root:
                cl = self.clone_next
                self.clone_next += 40
                self.uc.mem_write(cl, bytes(self.uc.mem_read(c, 40)))
                self.w32(kids + 4 * i, cl)
                c = cl
            self.w32(c + 0x10, root)
            self.w32(c + 0x20, i)
            self.w32(c + 0x24, 1)

    def _svc(self, uc, intno, ud):
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
                                      UC_ARM_REG_R5)]
        n, ret = uc.reg_read(UC_ARM_REG_R7), 0
        if n == 5:
            fd = self.next_fd
            self.next_fd += 1
            self.files[fd] = bytes(uc.mem_read(r[0], 64)).split(b"\0")[0].decode()
            ret = fd
        elif n == 4:
            if self.files.get(r[0], "").endswith("fn_tiles.log"):
                self.log.append(bytes(uc.mem_read(r[1], r[2])).decode().strip())
            ret = r[2]
        elif n == 6:
            self.files.pop(r[0], None)
        elif n == 192:
            assert r[3] & 0x20, "only anonymous mappings"
            ret = self.anon_next
            self.anon_next += (r[1] + 0xFFF) & ~0xFFF
            uc.mem_write(ret, bytes((r[1] + 0xFFF) & ~0xFFF))
        elif n in (0xF0002, 162, 263):
            ret = 0
        else:
            raise AssertionError(f"unexpected syscall {n}")
        uc.reg_write(UC_ARM_REG_R0, ret & 0xFFFFFFFF)

    # ---- driving ----
    def _clear_it(self):
        """A call stopped inside an IT block (at STOP or a stand-in) leaves CPSR IT bits set; a real call starts with
        them clear. Without this the next call skips or predicates its first instructions (a15 test artefact)."""
        cpsr = self.uc.reg_read(UC_ARM_REG_CPSR)
        self.uc.reg_write(UC_ARM_REG_CPSR, cpsr & ~0x0600FC00)

    def run(self, addr, *args):
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 256)
        for i, a in enumerate(args):
            uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], a & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_LR, STOP | 1)
        # Unicorn quirk: a cached block whose first instruction is a stand-in that rewrote pc is re-run without that
        # instruction's hook. Drop all cached blocks before each call.
        uc.ctl_flush_tb()
        self._clear_it()
        uc.emu_start(addr | 1, STOP, count=2_000_000)
        return uc.reg_read(UC_ARM_REG_R0)

    def run_from(self, addr, args, lr, r4):
        """Call addr as Sony's code would: given r4 and return address; stops when it returns there."""
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 256)
        for i, a in enumerate(args):
            uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], a & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_R4, r4)
        uc.reg_write(UC_ARM_REG_LR, lr | 1)
        uc.ctl_flush_tb()
        self._clear_it()
        uc.emu_start(addr | 1, lr & ~1, count=2_000_000)
        assert uc.reg_read(UC_ARM_REG_SP) == STACK_TOP - 256, "stack balanced"
        return uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R4)

    def press(self, proc, view, lr=PRESS_RET):
        """ViewFnMenu action 0x11 (+0x19af8c): mgr->vtable[+0x58](mgr, procId, 3) with the view in r4."""
        self.lib_writes.clear()
        return self.run_from(self.r32(self.r32(MGR4) + 0x58), (MGR4, proc, 3), lr, view)

    def call(self, sym, *args):
        return self.run(MOD_BASE + SYMS["symbols"][sym], *args)

    def build_mgr4(self):
        """viewUnified4 +0xa76a4 on its first call: CmnViewProcessDataMgr constructor, then the guard bit."""
        self.w32(MGR4, MGR_VT + 8)
        self.w32(GUARD4, 1)

    def on(self):
        self.lib_writes.clear()
        self.call("fnt_life", 1)
        return list(self.lib_writes)

    def off(self):
        self.lib_writes.clear()
        self.call("fnt_life", 0)
        return list(self.lib_writes)

    def open_fn(self):
        """ViewFnMenu (viewUnified4 +0x19d96c): root->vtable[+8](root, 0, 0)."""
        self.lib_writes.clear()
        self.run(self.r32(self.r32(ROOT) + 8), ROOT, 0, 0)
        return list(self.lib_writes)

    def mgr(self, slot, *args, obj=MGR):
        return self.run(self.r32(self.r32(obj) + slot), obj, *args)

    def page(self):
        return self.r32(self.bss)

    def hub(self):
        return self.r32(GE + 0x22C) & ~0xFFF

    def publish(self, tile, on=True):
        mb = self.hub() + 0x100
        assert self.r32(mb) == 0x31544E46
        g, s = F_GET[tile], F_SET[tile]
        self.w32(mb + 8 + 8 * tile + 4, s | 1 if on else 0)
        self.w32(mb + 8 + 8 * tile, g | 1 if on else 0)

    def data(self, field):
        page = self.page() or self.r32(self.hub() + 0x104)
        names = ["magic", "version", "state", "mbox", "is_movie", "base_init", "base_vptr", "proc_base", "ntile",
                 "mgr0", "mgr1", "mgr2", "mgr3", "mgr4", "root", "root_vptr_ours", "mgr", "mgr_vptr_orig",
                 "mgr_vptr_ours", "nslot"]
        if field in names:
            return self.r32(page + DATA_OFF + 4 * names.index(field))
        base = page + DATA_OFF + 4 * len(names) + SLOT_SIZE * 4
        cnt = ["n_init", "n_movie", "n_swap", "n_track", "n_skip", "n_get", "n_set", "n_pass", "last_movie", "icons",
               "icon_len", "n_press", "n_redraw", "n_press_skip", "vu4", "mgr4", "n_mgr4", "nopt"]
        return self.r32(base + 4 * cnt.index(field))

    def slot(self, i):
        page = self.page() or self.r32(self.hub() + 0x104)
        a = page + DATA_OFF + 4 * 20 + SLOT_SIZE * i
        return [self.r32(a + 4 * k) for k in range(SLOT_SIZE // 4)]   # word, ours, sony, props, vptr

    def props(self, node):
        obj = self.r32(node + 0x0C)
        arr, last = self.r32(obj), self.r32(obj + 4)
        return {self.r32(arr + 12 * i): self.r32(arr + 12 * i + 8) for i in range(last + 1)}, self.r32(arr + 12 * (last + 1))


def write_addrs(writes):
    return sorted({a & ~3 for a, _ in writes})


class TestFnTiles(unittest.TestCase):
    def test_01_mod_file(self):
        m = load_mod()
        self.assertEqual(m["name"], "Fn Tiles")
        self.assertTrue(m["flags"] & 8, "auto-on: the loader switches it ON when the pack loads")
        self.assertEqual(m["on"], SYMS["symbols"]["fnt_life"] | 1)
        self.assertEqual([h[0] for h in m["hooks"]], [SETTEXT, ICONFN])
        for t, orig, _, _ in m["hooks"]:   # original bytes in the mod = firmware bytes
            lib_off = t - OBJ
            fw = next(d[lib_off - va:lib_off - va + len(orig)] for va, fsz, _, d in SEGS["libObj.so"]
                      if va <= lib_off < va + fsz)
            self.assertEqual(orig, fw, hex(t))
        libs = [lib for _, lib, _ in m["relocs"]]
        self.assertEqual(len(libs), 23)
        self.assertEqual((libs.count("libObj.so"), libs.count("viewUnified2.so"), libs.count("CautionConfig.so")),
                         (9, 4, 10))
        self.assertEqual(m["tail"][:4], b"", "no submenu")

    def test_02_firmware_header_matches(self):
        r = __import__("subprocess").run([sys.executable, "-I", str(HERE / "gen_fn_tiles_data.py"), "--check"],
                                         capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_03_on_writes_three_words_only(self):
        c = Cam()
        w = c.on()
        self.assertTrue(any(x.startswith("fnt_on") for x in c.log), c.log)
        self.assertEqual(write_addrs(w), sorted([ROOT, MGR, MGR4]))
        self.assertEqual(c.r32(MGR4), c.data("mgr_vptr_ours"), "the Fn view's own manager uses our vtable too")
        self.assertIn("fnt_mgr4 00000008", c.log)
        self.assertEqual(c.dlopen_args, (b"viewUnified4.so", 0x101))
        self.assertEqual(c.dlsym_args, (HANDLE, b"ViewFnMenuToInstance"))
        page = c.page()
        self.assertEqual(page & 0xFFF, 0)
        self.assertEqual(c.data("magic"), 0x50544E46)
        self.assertEqual(c.data("state"), 1)
        self.assertEqual(c.r32(ROOT), c.data("root_vptr_ours"))
        self.assertEqual(c.r32(MGR), c.data("mgr_vptr_ours"))
        self.assertEqual(c.r32(LIST), ITEM_DRIVE, "list entries change only at the next Fn open")
        self.assertEqual(c.r32(c.hub() + 0x104), page, "mailbox knows the page")
        # vtable copies: everything Sony's except the patched slots
        rv, mv = c.data("root_vptr_ours"), c.data("mgr_vptr_ours")
        for off in range(-8, 0x10C - 8, 4):
            want = (page + SYMS["blob"]["fnt_e_root_init"] - 0) if off == 8 else c.r32(BASE_VPTR + off)
            if off == 8:
                self.assertEqual(c.r32(rv + off), (page + (SYMS["blob"]["fnt_e_root_init"] & ~1)) | 1)
            else:
                self.assertEqual(c.r32(rv + off), want, off)
        patched = {0x0C: "fnt_e_get", 0x24: "fnt_e_gray", 0x2C: "fnt_e_vgray", 0x44: "fnt_e_set", 0x58: "fnt_e_press"}
        for off in range(-8, 0x70 - 8, 4):
            if off in patched:
                self.assertEqual(c.r32(mv + off), (page + (SYMS["blob"][patched[off]] & ~1)) | 1)
            else:
                self.assertEqual(c.r32(mv + off), c.r32(MGR_VT + 8 + off), off)

    def test_04_movie_open_shows_our_tiles(self):
        c = Cam(movie=True)
        c.on()
        w = c.open_fn()
        WL = LIST + 4 * POS_WFL
        self.assertEqual(write_addrs(w), sorted([LIST, LIST + 72, WL]), "stubs write only the three list entries")
        self.assertEqual(c.init_calls, 1, "Sony's initSettingNode still runs")
        fc, gd, gr = c.r32(LIST), c.r32(LIST + 72), c.r32(WL)
        self.assertEqual((fc, gd, gr), (c.slot(0)[1], c.slot(1)[1], c.slot(2)[1]))
        page = c.page()
        self.assertTrue(all(page <= n < page + 0x2000 for n in (fc, gd, gr)))
        for node, proc, title, nopt in ((fc, 0x7F0, 0x02FE0000, 5), (gd, 0x7F1, 0x02FE0001, 14),
                                        (gr, 0x7F2, 0x02FE0000 + 22, 6)):
            self.assertEqual(c.r32(node), BASE_VPTR)
            self.assertEqual(c.r32(node + 0x10), ROOT, "Sony's init adopted our item without copying it")
            p, sentinel = c.props(node)
            self.assertEqual(sentinel, 0x7FFFFFFF)
            self.assertEqual(sorted(p), [0, 6, 11, 12, 14, 32])
            self.assertEqual((p[0], p[11], p[12], p[14]), (title, 2, 4, proc))
            self.assertEqual(c.r32(node + 8), nopt)
            kids = c.r32(node + 4)
            for i in range(nopt):
                op, s = c.props(c.r32(kids + 4 * i))
                self.assertEqual(sorted(op), [0, 1, 6, 11, 12, 15, 16])
                self.assertEqual((op[15], op[16]), (i, i))
                self.assertEqual(op[1] & 0xFFFFFF00, 0x020CC000)
        self.assertEqual(c.data("n_movie"), 1)
        self.assertEqual(c.data("n_swap"), 3)
        self.assertEqual((c.slot(0)[4], c.slot(1)[4], c.slot(2)[4]), (VT_DRIVE + 8, VT_FLASH + 8, BASE_VPTR))
        self.assertEqual(c.slot(2)[3], PROPS_WFL)
        # a15: option icons, in the order of fnt_icons.h (Guides 1..13 then Grid Off/Thirds)
        kids = c.r32(gd + 4)
        icon = [c.props(c.r32(kids + 4 * i))[0][1] & 0xFFF for i in range(14)]
        self.assertEqual(icon, [k for k, _, _ in gen.ICONS[5:19]])
        kids = c.r32(gr + 4)
        self.assertEqual([c.props(c.r32(kids + 4 * i))[0][1] & 0xFFF for i in range(2)], [0xE5, 0xE6])

    def test_05_photo_open_keeps_sony_tiles(self):
        c = Cam(movie=False)
        c.on()
        self.assertEqual(c.open_fn(), [])
        self.assertEqual((c.r32(LIST), c.r32(LIST + 72), c.r32(LIST + 4 * POS_WFL)), (ITEM_DRIVE, ITEM_FLASH, ITEM_WFL))
        c.movie = True
        c.open_fn()
        self.assertNotEqual(c.r32(LIST), ITEM_DRIVE)
        c.movie = False
        c.open_fn()
        self.assertEqual((c.r32(LIST), c.r32(LIST + 72), c.r32(LIST + 4 * POS_WFL)), (ITEM_DRIVE, ITEM_FLASH, ITEM_WFL),
                         "back to Sony in photo mode")
        self.assertEqual(c.init_calls, 3)

    def test_06_sony_copy_is_tracked_and_restored(self):
        c = Cam(movie=False)
        c.w32(ITEM_DRIVE + 0x10, 0x12345678)   # Drive Mode item already has another parent: Sony's init copies it
        c.on()
        c.open_fn()
        clone = c.r32(LIST)
        self.assertEqual(clone, CLONES)
        self.assertEqual(c.r32(clone), VT_DRIVE + 8, "Sony's copy keeps the subclass")
        self.assertEqual(c.slot(0)[2], clone, "the copy Sony uses is remembered")
        c.movie = True
        c.open_fn()
        self.assertEqual(c.r32(LIST), c.slot(0)[1])
        c.off()
        self.assertEqual(c.r32(LIST), clone, "OFF puts back the node Sony was using")
        self.assertEqual(c.r32(LIST + 72), ITEM_FLASH)

    def test_07_foreign_entry_is_left_alone(self):
        c = Cam(movie=True)
        c.on()
        c.w32(LIST + 72, OTHER_NODES + 40 * 5)   # someone else put another node there
        c.open_fn()
        self.assertEqual(c.r32(LIST + 72), OTHER_NODES + 40 * 5)
        self.assertEqual(c.data("n_skip"), 1)
        self.assertEqual(c.r32(LIST), c.slot(0)[1])

    def test_08_settings_manager(self):
        c = Cam()
        c.on()
        out = FAKE + 0x9000
        # tile owners OFF in MODS: our tiles grey, setValue refused, getValue 0
        c.w32(out, 0xFFFFFFFF)
        self.assertEqual(c.mgr(0x0C, 0x7F0, out), 1)
        self.assertEqual(c.r32(out), 0)
        self.assertEqual(c.mgr(0x24, 0x7F0, 0), 1)
        self.assertEqual(c.mgr(0x2C, 0x7F1, 2), 1)
        self.assertEqual(c.mgr(0x44, 0x7F0, 2), 0)
        self.assertEqual(c.owner_calls, [])
        c.publish(0)
        c.publish(1)
        c.owner[0][1], c.owner[1][1] = 3, 2
        c.w32(out, 0xFFFFFFFF)
        self.assertEqual(c.mgr(0x0C, 0x7F0, out), 1)
        self.assertEqual(c.r32(out), 3, "full int written")
        self.assertEqual(c.mgr(0x0C, 0x7F1, out), 1)
        self.assertEqual(c.r32(out), 2)
        self.assertEqual(c.mgr(0x24, 0x7F0, 0), 0)
        self.assertEqual(c.mgr(0x2C, 0x7F1, 3), 0)
        self.assertEqual(c.mgr(0x44, 0x7F0, 4), 1)
        self.assertEqual(c.owner[0][1], 4)
        self.assertIn(("set", 0, 4), c.owner_calls)
        self.assertEqual(c.mgr_calls, [], "our ProcIds never reach Sony's manager")
        # everything else goes to Sony, unchanged
        self.assertEqual(c.mgr(0x0C, 0x0A, out), 0x40)
        self.assertEqual(c.r32(out), 0x55)
        self.assertEqual(c.mgr(0x24, 0x09, 0), 0x41)
        self.assertEqual(c.mgr(0x2C, 0x7F3, 1), 0x42, "unused tile id 0x7f3 is Sony's")
        self.assertEqual(c.mgr(0x44, 0x10, 7), 0x43)
        self.assertEqual([k for k, *_ in c.mgr_calls], [0, 1, 2, 3])
        self.assertEqual(c.mgr_calls[3][1:], (MGR, 0x10, 7))
        c.publish(0, on=False)
        self.assertEqual(c.mgr(0x24, 0x7F0, 0), 1, "grey again when False Color goes OFF in MODS")
        # a15 Grid tile (0x7f2): grey until Cinema HUD publishes it, then its own get/set
        self.assertEqual(c.mgr(0x24, 0x7F2, 0), 1)
        c.publish(2)
        c.owner[2][1] = 1
        self.assertEqual(c.mgr(0x24, 0x7F2, 0), 0)
        self.assertEqual(c.mgr(0x0C, 0x7F2, out), 1)
        self.assertEqual(c.r32(out), 1)
        self.assertEqual(c.mgr(0x44, 0x7F2, 0), 1)
        self.assertEqual(c.owner[2][1], 0)
        self.assertIn(("set", 2, 0), c.owner_calls)

    def test_09_off_restores_everything(self):
        c = Cam(movie=True)
        c.on()
        c.open_fn()
        w = c.off()
        self.assertEqual(write_addrs(w), sorted([ROOT, MGR, MGR4, LIST, LIST + 72, LIST + 4 * POS_WFL]))
        self.assertEqual((c.r32(ROOT), c.r32(MGR), c.r32(MGR4)), (BASE_VPTR, MGR_VT + 8, MGR_VT + 8))
        self.assertEqual((c.r32(LIST), c.r32(LIST + 72), c.r32(LIST + 4 * POS_WFL)), (ITEM_DRIVE, ITEM_FLASH, ITEM_WFL))
        self.assertTrue(any(x.startswith("fnt_off 00") for x in c.log), c.log)
        self.assertEqual(c.page(), 0)
        page = c.r32(c.hub() + 0x104)
        self.assertEqual(c.r32(page + DATA_OFF + 8), 0, "state IDLE")
        self.assertEqual(c.off(), [], "second OFF does nothing")
        self.assertTrue(any(x.startswith("fnt_off_idle") for x in c.log))
        # ON again reuses the permanent page and the icon mapping
        icons = c.data("icons")
        anon = c.anon_next
        c.on()
        self.assertEqual(c.page(), page)
        self.assertEqual(c.anon_next, anon, "no new mappings")
        self.assertEqual(c.data("icons"), icons)
        c.open_fn()
        self.assertEqual(c.r32(LIST), c.slot(0)[1])
        c.off()
        self.assertEqual(c.r32(LIST), ITEM_DRIVE)
        # a15: an icon mapping from another build (other size, e.g. a12's 12 icons) is not reused
        page = c.r32(c.hub() + 0x104)
        c.w32(page + DATA_OFF + 4 * 20 + SLOT_SIZE * 4 + 4 * 10, 12 * 7712)   # icon_len of an older pack
        anon = c.anon_next
        c.on()
        self.assertEqual(c.page(), page, "same permanent page")
        self.assertNotEqual(c.data("icons"), icons, "new icon mapping")
        self.assertGreater(c.anon_next, anon)
        self.assertEqual(c.data("icon_len"), (25 * 7712 + 0xFFF) & ~0xFFF)
        c.off()

    def test_10_off_leaves_foreign_words(self):
        c = Cam(movie=True)
        c.on()
        c.open_fn()
        c.w32(ROOT, 0x15712F00)          # another mod replaced the root vptr meanwhile
        c.w32(LIST, OTHER_NODES)         # and the Drive Mode entry
        c.w32(MGR4, 0x15712F10)          # and vu4's manager vptr
        w = c.off()
        self.assertEqual(write_addrs(w), sorted([MGR, LIST + 72, LIST + 4 * POS_WFL]))
        self.assertEqual(c.r32(MGR4), 0x15712F10)
        self.assertEqual(c.r32(ROOT), 0x15712F00)
        self.assertEqual(c.r32(LIST), OTHER_NODES)

    def test_11_stubs_pass_through_when_idle(self):
        c = Cam(movie=True)
        c.on()
        rv, mv = c.r32(ROOT), c.r32(MGR)
        c.off()
        # a caller that still holds our vtable (cannot happen on the UI thread, but must be harmless)
        page = c.r32(c.hub() + 0x104)
        c.lib_writes.clear()
        c.run(c.r32(rv + 8), ROOT, 0, 0)
        self.assertEqual(c.lib_writes, [])
        self.assertEqual(c.init_calls, 1)
        self.assertEqual(c.run(c.r32(mv + 0x44), MGR, 0x7F0, 1), 0x43, "IDLE: even our ProcId goes to Sony")
        self.assertEqual(c.r32(page + DATA_OFF + 8), 0)

    def test_12_fail_closed(self):
        cases = {
            "fingerprint": lambda c: c.uc.mem_write(ISMOVIE + 6, b"\x00"),
            "cc_init_slot": lambda c: c.w32(CC_VT + 0x10, 0x1547C871),
            "mgr_vptr": lambda c: c.w32(MGR, MGR_VT + 12),
            "item_props": lambda c: c.w32(ITEM_FLASH + 0x0C, PROPS_DRIVE),
            "item_base_class": lambda c: c.w32(ITEM_DRIVE, BASE_VPTR),
            "item_other_subclass": lambda c: c.w32(ITEM_FLASH, VT_DRIVE + 8),
            "subclass_init_slot": lambda c: c.w32(VT_FLASH + 0x10, 0x1547C871),
            "subclass_slot_0c": lambda c: c.w32(VT_DRIVE + 0x14, 0x12345679),
            "dlopen_null": lambda c: setattr(c, "dlopen_ret", 0),
            "dlsym_unaligned": lambda c: setattr(c, "dlsym_off", 0x197AD5 + 0x10),
            "vu4_bytes": lambda c: c.uc.mem_write(VU4 + 0x19D96C, b"\x00\x00"),
            "vu4_press_site": lambda c: c.uc.mem_write(VU4 + 0x19AFCA, b"\x9b\x6c"),   # +0x48 instead of +0x58
            "vu4_redraw": lambda c: c.uc.mem_write(REDRAW + 4, b"\x00\x00"),
            "vu4_view_class": lambda c: c.w32(GOT_VIEW, VU4 + 0x292200),
            "vu4_mgr_getter": lambda c: c.uc.mem_write(VU4 + 0xA76F4, b"\xf0"),     # literal: other GOT word
            "vu4_mgr_use": lambda c: c.uc.mem_write(VU4 + 0x19D94E, b"\xc5"),       # not stored in the view
            "vu4_mgr_got": lambda c: c.w32(GOT_MGR4, MGR4 + 4),
            "mgr4_foreign": lambda c: c.w32(MGR4, MGR_VT + 12),
            "mgr4_half_built": lambda c: c.w32(MGR4, 0),                               # guard set, vptr zero
            "root_count": lambda c: c.w32(ROOT + 8, 81),
            "list_entry": lambda c: c.w32(LIST + 72, OTHER_NODES),
            "wfl_item_props": lambda c: c.w32(ITEM_WFL + 0x0C, PROPS_FLASH),
            "wfl_item_subclass": lambda c: c.w32(ITEM_WFL, VT_FLASH + 8),
            "wfl_list_entry": lambda c: c.w32(LIST + 4 * POS_WFL, OTHER_NODES + 40),
            "ge_null": lambda c: setattr(c, "ge_null", True),
        }
        for name, spoil in cases.items():
            with self.subTest(name):
                c = Cam()
                spoil(c)
                w = c.on()
                self.assertEqual(w, [], f"{name}: no write to Sony's memory")
                self.assertEqual(c.page(), 0)
                self.assertTrue(any(x.startswith("fnt_fail") for x in c.log), (name, c.log))
                if name == "item_base_class":   # the camera a1 refusal, now with the value it saw
                    self.assertIn("fnt_item_vt 00000008", c.log)
                    self.assertIn("fnt_fail 04000000", c.log)
                self.assertEqual(c.off(), [])

    def test_13_leftover_patched_page_refuses(self):
        # (a) the loader re-read the mod and zeroed its BSS without our OFF: Sony still has our vtables -> refuse
        c = Cam()
        c.on()
        page = c.page()
        c.w32(c.bss, 0)
        self.assertEqual(c.on(), [])
        self.assertTrue(any(x.startswith("fnt_fail 03") for x in c.log), c.log)
        self.assertEqual(c.r32(page + DATA_OFF + 8), 1, "page left PATCHED, still working for Sony")
        c.off()                          # OFF finds the page through the mailbox
        self.assertEqual((c.r32(ROOT), c.r32(MGR)), (BASE_VPTR, MGR_VT + 8))
        self.assertEqual(c.r32(page + DATA_OFF + 8), 0)
        # (b) Sony's words are back but the page still says PATCHED (an OFF that did not finish): refuse, no rebuild
        c = Cam()
        c.on()
        page = c.page()
        c.w32(c.bss, 0)
        c.w32(ROOT, BASE_VPTR)
        c.w32(MGR, MGR_VT + 8)
        c.w32(MGR4, MGR_VT + 8)
        self.assertEqual(c.on(), [])
        self.assertTrue(any(x.startswith("fnt_fail 20") for x in c.log), c.log)

    def test_14_settext_hook(self):
        c = Cam()
        c.on()
        label = FAKE + 0xA000
        c.w32(label + 0x2DC, 0x02FE0003)
        # our ids: setTextDirect with our string, Sony's setText never runs
        for i, s in enumerate(["False Color", "Guides", "False Color display (MODS)", "Frame guides (MODS)", "Off",
                               "Rec709", "S-Log3", "Atomos", "Skin", "1:1", "4:5", "9:16",
                               "16:9+9:16", "16:9+4:5", "16:9+1:1",
                               "4:3", "13:9", "14:9", "15:9", "1.66:1", "1.85:1", "2.35:1",
                               "Desqueeze", "Anamorphic / 3:2 desqueeze (MODS)",
                               "1.0x", "1.33x", "1.5x", "1.8x", "2.0x"]):
            c.texts.clear()
            c.resume_regs = None
            c.run(SETTEXT, label, 0x02FE0000 | i)
            self.assertEqual(c.texts, [(label, s)])
            self.assertIsNone(c.resume_regs)
        # unused id in our block and Sony ids: Sony's code continues with the replayed prologue
        for resid, cur in ((0x02FE001F, 0x02FE001F), (0x02010203, 0x99), (0x02FE0003, 0x02FE0003)):
            if resid == 0x02FE0003:
                c.off()
            c.w32(label + 0x2DC, cur)
            c.texts.clear()
            sp0 = STACK_TOP - 256
            c.run(SETTEXT, label, resid)
            self.assertEqual(c.texts, [], hex(resid))
            rr = c.resume_regs
            self.assertIsNotNone(rr, hex(resid))
            self.assertEqual((rr["r0"], rr["r1"], rr["r3"]), (label, resid, cur))
            self.assertEqual(rr["sp"], sp0 - 24)
            self.assertEqual(rr["r7"], rr["sp"])
            self.assertEqual(bool(rr["cpsr"] & (1 << 30)), cur == resid, "flags of cmp r3, r1 survive")

    def test_15_icon_hook(self):
        c = Cam()
        c.on()
        icons = c.data("icons")
        self.assertTrue(icons)
        for n, (k, kind, label) in enumerate(gen.ICONS):
            rec = c.run(ICONFN, DB, k)
            self.assertEqual(rec, icons + n * (32 + 64 * 60 * 2))
            hdr = struct.unpack("<IIIII", c.uc.mem_read(rec, 20))
            # a10: at most 70x60 (Sony's tile button refuses larger pictures), width a multiple of 16
            self.assertTrue(gen.W <= 70 and gen.H <= 60 and gen.W % 16 == 0)
            self.assertEqual(hdr, (0x1A000000 | (0x66 << 13) | k, 0x80000000, 64 | (60 << 16), 7680, 28))
            px = struct.unpack("<3840H", c.uc.mem_read(rec + 4 + 28, 7680))
            self.assertEqual(list(px), gen.icon_pixels(kind, label), label)
        # a8: one "fnt_icon" line per icon (first use only), even when Sony asks again
        for k, kind, label in gen.ICONS:
            c.run(ICONFN, DB, k)
        lines = [x for x in c.log if x.startswith("fnt_icon ")]
        self.assertEqual(lines, ["fnt_icon %08x" % ((k << 16) | (n + 1)) for n, (k, _, _) in enumerate(gen.ICONS)])
        # Sony's images: other block, other index -> Sony's two helpers, same answer as Sony's function
        self.assertEqual(c.run(ICONFN, DB, 0x21), 0x06F00000 + 0x40)
        c.w32(DB, 0x00650000)
        self.assertEqual(c.run(ICONFN, DB, 0x22), 0x06F00040)
        c.idx_ret = 0xFFFFFFFF
        self.assertEqual(c.run(ICONFN, DB, 0x22), 0)
        c.w32(DB, 0x00660000)
        c.off()
        c.idx_ret = 0x80
        self.assertEqual(c.run(ICONFN, DB, 0x22), 0x06F00080, "after OFF our slots are Sony's again")

    def test_16_page_layout(self):
        c = Cam()
        c.on()
        heap = int(next(x for x in c.log if x.startswith("fnt_heap")).split()[1], 16) >> 16
        self.assertLess(heap, 0x2000, "heap fits the 8 KiB page")
        self.assertLessEqual(SYMS["blob_len"] + 0x40, DATA_OFF)
        self.assertLessEqual(DATA_OFF + 0x200, 0x1000, "stubs and data in the first 4 KiB")
        print(f"\n  page heap used: {heap:#x} of 0x2000, blob {SYMS['blob_len']} B, mod {MOD.stat().st_size} B")

    def test_17_press_steps_and_redraws(self):
        c = Cam(movie=True)
        c.on()
        c.open_fn()
        view = FAKE + 0xB000
        c.w32(view, VIEW_VPTR)
        self.assertEqual(c.data("vu4"), VU4)
        # owning mod OFF in MODS: like Sony for an unknown setting (0, so +0x54 is asked next and does nothing)
        self.assertEqual(c.press(0x7F0, view), (0, view))
        self.assertEqual((c.owner_calls, c.redraws), ([], []))
        c.publish(0)
        c.publish(1)
        # False Color: Off -> Rec709 -> ... -> Skin -> Off; each press redraws the tiles once
        for start, want in ((0, 1), (1, 2), (3, 4), (4, 0)):
            c.owner[0][1] = start
            c.owner_calls.clear()
            self.assertEqual(c.press(0x7F0, view), (1, view), "handled, caller's r4 restored")
            self.assertEqual(c.owner_calls, [("get", 0), ("set", 0, want)])
            self.assertEqual(c.lib_writes, [], "a press writes nothing in Sony's memory")
        self.assertEqual(c.redraws, [view] * 4)
        # Guides: 14 options (a12: 16:9 + 9:16 / 4:5 / 1:1 after 9:16; a15: 4:3 .. 2.35:1 after those)
        c.owner[1][1] = 3
        self.assertEqual(c.press(0x7F1, view)[0], 1)
        self.assertEqual(c.owner[1][1], 4)
        c.owner[1][1] = 6
        self.assertEqual(c.press(0x7F1, view)[0], 1)
        self.assertEqual(c.owner[1][1], 7)
        c.owner[1][1] = 13
        self.assertEqual(c.press(0x7F1, view)[0], 1)
        self.assertEqual(c.owner[1][1], 0)
        # Desqueeze: Off -> 1.0x -> 1.33x -> 1.5x -> 1.8x -> 2.0x -> Off
        c.publish(2)
        c.owner[2][1] = 0
        for want in (1, 2, 3, 4, 5, 0):
            c.press(0x7F2, view)
            self.assertEqual(c.owner[2][1], want)
        c.owner[1][1] = 1
        c.press(0x7F1, view)
        self.assertEqual(c.owner[1][1], 2)
        # a value outside the options (owner changed elsewhere) restarts at Off
        c.owner[0][1] = 9
        c.press(0x7F0, view)
        self.assertEqual(c.owner[0][1], 0)
        # not the Fn menu's press call: nothing changes, nothing redrawn
        c.owner_calls.clear()
        n = len(c.redraws)
        self.assertEqual(c.press(0x7F0, view, lr=VU4 + 0x19AFDF)[0], 0)
        self.assertEqual(c.press(0x7F0, view, lr=STOP | 1)[0], 0)
        self.assertEqual((c.owner_calls, len(c.redraws)), ([], n))
        # r4 is not the Fn menu view: the step still happens, Sony's redraw is not called
        for bad in (FAKE + 0xC000, view + 2, 0):
            c.w32(FAKE + 0xC000, 0x15712EC8)
            c.owner[0][1] = 1
            self.assertEqual(c.press(0x7F0, bad)[0], 1)
            self.assertEqual(c.owner[0][1], 2)
        self.assertEqual(len(c.redraws), n)
        # every other setting goes to Sony's +0x58 unchanged
        c.mgr_calls.clear()
        self.assertEqual(c.press(0x29, view)[0], 0x44)
        self.assertEqual(c.mgr_calls, [(4, MGR4, 0x29, 3)])
        self.assertEqual(c.press(0x7F3, view)[0], 0x44, "unused tile id 0x7f3 is Sony's")
        stats = (c.data("n_press"), c.data("n_redraw"), c.data("n_press_skip"))
        self.assertEqual(stats, (18, 15, 2))   # 6 Desqueeze presses (Off -> 1.0x .. 2.0x -> Off)
        c.off()
        line = next(x for x in c.log if x.startswith("fnt_press"))
        self.assertEqual(int(line.split()[1], 16) >> 8, (18 << 16) | (15 << 8) | 2, line)
        self.assertEqual((c.r32(ROOT), c.r32(MGR)), (BASE_VPTR, MGR_VT + 8))
        # after OFF a stale caller with our vtable reaches Sony's +0x58 even for our ProcId
        self.assertEqual(c.r32(MGR4), MGR_VT + 8, "OFF restored vu4's manager")
        self.assertEqual(c.run_from(c.r32(c.data("mgr_vptr_ours") + 0x58), (MGR4, 0x7F0, 3), PRESS_RET, view)[0], 0x44)

    def test_18_fn_view_manager_built_after_on(self):
        c = Cam(movie=True)
        c.w32(MGR4, 0)                   # no viewUnified4 screen has used its manager yet
        c.w32(GUARD4, 0)
        w = c.on()
        self.assertEqual(write_addrs(w), sorted([ROOT, MGR]), "nothing to patch yet")
        self.assertIn("fnt_mgr4 00000000", c.log)
        c.publish(0)
        c.build_mgr4()                   # the Fn menu opens: Sony builds it (0x19d94a), then calls the root init
        w = c.open_fn()
        self.assertIn(MGR4, write_addrs(w))
        self.assertEqual(c.r32(MGR4), c.data("mgr_vptr_ours"))
        self.assertEqual(c.data("n_mgr4"), 1)
        self.assertNotIn(MGR4, write_addrs(c.open_fn()), "second open: already ours")
        # the Fn view's calls now reach our stubs: value, grey, set and press
        out = FAKE + 0x9000
        c.owner[0][1] = 3
        self.assertEqual(c.mgr(0x0C, 0x7F0, out, obj=MGR4), 1)
        self.assertEqual(c.r32(out), 3)
        self.assertEqual(c.mgr(0x24, 0x7F0, 0, obj=MGR4), 0)
        self.assertEqual(c.mgr(0x24, 0x7F1, 0, obj=MGR4), 1, "Guides grey: Cinema HUD not published")
        self.assertEqual(c.mgr(0x44, 0x7F0, 1, obj=MGR4), 1)
        self.assertEqual(c.owner[0][1], 1)
        view = FAKE + 0xB000
        c.w32(view, VIEW_VPTR)
        self.assertEqual(c.press(0x7F0, view)[0], 1)
        self.assertEqual(c.owner[0][1], 2)
        self.assertEqual(c.mgr(0x0C, 0x0A, out, obj=MGR4), 0x40, "Sony's settings pass through")
        # a foreign vptr appearing later is never replaced
        c.w32(MGR4, MGR_VT + 12)
        c.open_fn()
        self.assertEqual(c.r32(MGR4), MGR_VT + 12)
        c.w32(MGR4, c.data("mgr_vptr_ours"))
        w = c.off()
        self.assertIn(MGR4, write_addrs(w))
        self.assertEqual(c.r32(MGR4), MGR_VT + 8)
        self.assertIn("fnt_mgr4n 00000001", c.log)


if __name__ == "__main__":
    unittest.main()
