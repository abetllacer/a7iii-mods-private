#!/usr/bin/env python3
"""Unicorn tests for LcdCheck.mod (ILCE-7M3 4.04, read-only VPH register snapshot for the movie LCD bars).

Emulates: syscalls (open/read/write/close/mmap2/munmap/clock_gettime), /proc/self/maps with or without the movie
OSD plane, the five VPH register pages (mapped UC_PROT_READ, so any store faults), isMovieRecording and
GraphicsEngine::sys_getInstance/postRender. Frames are driven through the PRH1 hub slot 7 every 16 ms.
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
MOD = HERE / "build" / "LcdCheck.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
REGLIST = json.loads((HERE / "lcd_regs.json").read_text())
REGS = [int(r, 16) for r in REGLIST["regs"]]
NREG = len(REGS)

MOD_BASE, STACK_TOP = 0x50000000, 0x50400000
ANON_BASE = 0x52000000
GFXENG_VA = 0x54000000
POOL_VA, POOL_SIZE = 0x60000000, 0x01000000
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
SLOT_LCD = 7


def ram_word(pa, gen=0):
    return (pa * 2654435761 + gen) & 0xffffffff


def default_reg(pa):
    return 0x5a000000 | (pa & 0xffff)


class Cam:
    def __init__(self, isrec_fp=True, postrender_fp=True, regs=None, fail_map=None):
        self.fail_map = fail_map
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
                struct.pack_into("<I", data, off, self.regs.get(pa + off, default_reg(pa + off)))
        elif pa == self.maps_plane:
            data = (struct.pack("<H", 0x222f if self.osd_opaque else 0) * (length // 2))
        else:
            n = length // 4
            data = b"".join(struct.pack("<I", ram_word(pa + 4 * i, self.ram_gen)) for i in range(n)) \
                if length <= 0x2000 else bytes(length)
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
            if "/lcd_check" in fname and fname.endswith(".log"):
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
                if pa == self.fail_map:
                    uc.reg_write(UC_ARM_REG_R0, (-12) & 0xffffffff)
                    return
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
        cb = self.hub_slot(SLOT_LCD)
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

    def frames(self, t0, t1, step=16):
        for t in range(t0, t1, step):
            self.post_render(t)

    def snaps(self):
        return [l for l in self.log if l[:2] in ("F ", "S ")]




def parse(log):
    """Rebuild every snapshot from the log: list of (header dict, {reg index: value} full state, diff dict)."""
    out, state, cur = [], {}, None
    for l in log:
        if l[:2] in ("F ", "S "):
            f = l.split()
            cur = {"kind": f[0], "n": int(f[1], 16), "t": int(f[3], 16), "rec": int(f[5], 16),
                   "plane": int(f[7], 16), "nreg": int(f[9], 16), "vol": int(f[11], 16), "diff": int(f[13], 16),
                   "volidx": [], "d": {}}
            out.append(cur)
        elif cur is None:
            continue
        elif l.startswith("V"):
            cur["volidx"] += [int(x, 16) for x in l.split()[1:]]
        elif l.startswith("D "):
            for kv in l.split()[1:]:
                k, v = kv.split("=")
                cur["d"][int(k, 16)] = int(v, 16)
                state[int(k, 16)] = int(v, 16)
        elif re.match(r"^[0-9a-f]{3} ", l):
            f = l.split()
            base = int(f[0], 16)
            for j, v in enumerate(f[1:]):
                state[base + j] = int(v, 16)
                cur["d"][base + j] = int(v, 16)
    return out, state


class TestLcdCheck(unittest.TestCase):
    def test_01_header(self):
        c = Cam()
        self.assertEqual(c.name, "LCD Check")
        self.assertEqual(c.nh, 0)
        self.assertTrue(c.flags & 8, "auto-on")
        self.assertEqual(c.bss_size, 4096)
        self.assertEqual(sorted(l for _, l, _ in c.relocs), ["libObj.so", "libObj.so", "viewUnified2.so"])
        self.assertNotIn(b"SMNU", c.tail)
        self.assertEqual(NREG, 388)
        self.assertTrue(all(any(p <= r < p + 0x1000 for p in REG_PAGES) for r in REGS))
        self.assertFalse(any(0xF3446000 <= r < 0xF3447000 for r in REGS), "viewfinder page is never read")

    def test_02_bad_postrender_fp_fails_closed(self):
        c = Cam(postrender_fp=False)
        c.call("lcd_life", 1)
        self.assertEqual(struct.unpack("<I", c.uc.mem_read(GFXENG_VA + 0x22c, 4))[0], 0)
        self.assertIn("lcd_on 01840001", c.log)
        self.assertEqual(c.map_log, [])

    def test_03_slot7_maps_read_only_and_reads_only_the_list(self):
        c = Cam()
        c.call("lcd_life", 1)
        self.assertIn("lcd_on 01840011", c.log)
        cb = (MOD_BASE + SYMS["symbols"]["lcd_post_render_cb"]) | 1
        self.assertEqual(c.hub_slot(SLOT_LCD), cb)
        for s in range(8):
            if s != SLOT_LCD:
                self.assertEqual(c.hub_slot(s), 0)
        c.frames(0, 3000)
        self.assertEqual(sorted(pa for pa, _, _ in c.map_log if pa != PLANE_PA), REG_PAGES)
        for pa, ln, prot in c.map_log:
            self.assertEqual(prot, 1, f"map of {pa:#x} must be PROT_READ")
            self.assertEqual(ln, 0x1000)
        self.assertIn("lcd_pages 0001001f", c.log)
        self.assertEqual(c.reg_reads, set(REGS), sorted(hex(x) for x in c.reg_reads ^ set(REGS)))

    def test_04_first_snapshot_is_full_and_correct(self):
        regs = {pa: (0x1000 + i) * 0x10001 for i, pa in enumerate(REGS)}
        c = Cam(regs=regs)
        c.rec = 0
        c.call("lcd_life", 1)
        c.frames(0, 400)
        self.assertEqual(c.snaps(), [], "needs two checks with the same values first")
        c.frames(400, 1200)
        snaps, state = parse(c.log)
        self.assertEqual(len(snaps), 1)
        s = snaps[0]
        self.assertEqual((s["kind"], s["n"], s["nreg"], s["vol"], s["diff"]), ("F", 0, NREG, 0, NREG))
        self.assertEqual(s["plane"], PLANE_PA)
        self.assertEqual(s["rec"], 0)
        self.assertEqual(state, {i: regs[pa] for i, pa in enumerate(REGS)})
        c.frames(1200, 6000)
        self.assertEqual(len(c.snaps()), 1, "nothing changed: no more snapshots")
        self.assertTrue(all(len(l) < 200 for l in c.log))

    def test_05_volatile_registers_do_not_trigger(self):
        c = Cam()
        cnt_pa, addr_pa = REGS[5], REGS[200]
        c.call("lcd_life", 1)
        t = 0
        for k in range(600):          # 9.6 s of frames, a counter and a 3-buffer address that move every frame
            c.set_reg(cnt_pa, k)
            c.set_reg(addr_pa, 0x30000000 + 0x100000 * (k % 3))
            c.post_render(t)
            t += 16
        snaps, _ = parse(c.log)
        self.assertLessEqual(len(snaps), 2, [ (s["kind"], s["diff"]) for s in snaps])
        allvol = [i for s in snaps for i in s["volidx"]]
        self.assertEqual(sorted(allvol), [5, 200])
        self.assertEqual(snaps[-1]["vol"], 2)
        for s in snaps[1:]:
            self.assertNotIn(5, s["d"])
            self.assertNotIn(200, s["d"])

    def test_06_state_change_logged_as_diff_with_mode(self):
        c = Cam()
        c.call("lcd_life", 1)
        c.frames(0, 2000)
        self.assertEqual(len(c.snaps()), 1)
        # photo -> movie: three window registers change, the movie OSD plane appears, recording starts
        c.maps_plane = 0
        c.frames(2000, 4000)
        self.assertEqual(len(c.snaps()), 1, "the plane alone is not a register change")
        self.assertIn("lcd_plane 00000000", c.log)
        changed = {REGS[100]: 0x0168003c, REGS[101]: 0x02800168, REGS[300]: 0x1}
        for pa, v in changed.items():
            c.set_reg(pa, v)
        c.maps_plane = PLANE_PA
        c.rec = 1
        c.frames(4000, 6000)
        snaps, state = parse(c.log)
        self.assertEqual(len(snaps), 2)
        s = snaps[1]
        self.assertEqual((s["kind"], s["n"], s["diff"]), ("S", 1, 3))
        self.assertEqual(s["d"], {100: 0x0168003c, 101: 0x02800168, 300: 1})
        self.assertEqual((s["rec"], s["plane"]), (1, PLANE_PA))
        self.assertGreaterEqual(s["t"], 4000)
        self.assertLess(s["t"], 5600)

    def test_07_brief_change_not_logged(self):
        c = Cam()
        c.call("lcd_life", 1)
        c.frames(0, 2000)
        pa = REGS[50]
        old = default_reg(pa)
        c.set_reg(pa, 0x1234)
        c.frames(2000, 2300)          # one check sees it
        c.set_reg(pa, old)
        c.frames(2300, 6000)
        self.assertEqual(len(c.snaps()), 1)

    def test_08_limits_files_and_stop(self):
        c = Cam()
        c.call("lcd_life", 1)
        t = 0
        for k in range(60):           # 60 different settled states, 13 registers each
            for j in range(0, NREG, 30):
                c.set_reg(REGS[j], (k << 24) | j)
            c.frames(t, t + 1600)
            t += 1600
        snaps, _ = parse(c.log)
        self.assertEqual(len(snaps), 40)
        self.assertIn("lcd_done 00000028", c.log)
        files = sorted(f for f in c.fdata if re.search(r"/lcd_check[0-9]\.log$", f))
        self.assertLessEqual(len(files), 6)
        for f in files:
            self.assertLess(len(c.fdata[f]), 16384, f)
        n_reads = len(c.reg_reads)
        c.reg_reads.clear()
        c.frames(t, t + 3000)
        self.assertEqual(c.reg_reads, set(), "no register reads after the cap")
        self.assertEqual(n_reads, NREG)

    def test_09_file_cap(self):
        c = Cam()
        c.call("lcd_life", 1)
        t = 0
        for k in range(40):           # every register changes: about 5 KiB per snapshot
            for j in range(NREG):
                c.set_reg(REGS[j], (k << 24) | (j << 4) | 1)
            c.frames(t, t + 1600)
            t += 1600
        files = sorted(f for f in c.fdata if re.search(r"/lcd_check[0-9]\.log$", f))
        self.assertEqual(len(files), 6)
        self.assertTrue(files[-1].endswith("lcd_check6.log"))
        for f in files:
            self.assertLess(len(c.fdata[f]), 16384, f)
        self.assertTrue(any(l.startswith("lcd_done ") for l in c.log))
        snaps, state = parse(c.log)
        last = max(k for k in range(40) if any(s["d"].get(0) == ((k << 24) | 1) for s in snaps))
        self.assertEqual(state[NREG - 1], (last << 24) | ((NREG - 1) << 4) | 1)

    def test_10_off_unregisters_unmaps_and_reon(self):
        c = Cam()
        c.call("lcd_life", 1)
        c.frames(0, 2000)
        c.call("lcd_life", 0)
        self.assertEqual(c.hub_slot(SLOT_LCD), 0)
        self.assertEqual(c.maps, {}, "every /dev/mem map must be unmapped on OFF")
        self.assertIn("lcd_off 00010000", c.log)
        hub = struct.unpack("<I", c.uc.mem_read(GFXENG_VA + 0x22c, 4))[0]
        self.assertNotEqual(hub, 0, "the hub stays installed (never put postRender back to NULL)")
        # Re-ON after mlv2_core zeroed the BSS
        c.uc.mem_write(c.bss, b"\0" * 4096)
        c.log.clear()
        c.call("lcd_life", 1)
        c.frames(10000, 12000)
        snaps, _ = parse(c.log)
        self.assertEqual([s["kind"] for s in snaps], ["F"])
        c.call("lcd_life", 0)
        self.assertEqual(c.maps, {})

    def test_11_bad_isrec_fp_still_runs_without_calling_it(self):
        c = Cam(isrec_fp=False)
        c.call("lcd_life", 1)
        c.frames(0, 2000)
        snaps, _ = parse(c.log)
        self.assertEqual(len(snaps), 1)
        self.assertEqual(snaps[0]["rec"], 0xf)
        self.assertEqual(c.isrec_calls, 0)

    def test_12_page_map_failure_reads_nothing(self):
        c = Cam(fail_map=0xF3445000)
        c.call("lcd_life", 1)
        c.frames(0, 3000)
        self.assertIn("lcd_pages 0000000f", c.log)
        self.assertEqual(c.reg_reads, set())
        self.assertEqual(c.snaps(), [])
        c.call("lcd_life", 0)
        self.assertEqual(c.maps, {})


if __name__ == "__main__":
    unittest.main()
