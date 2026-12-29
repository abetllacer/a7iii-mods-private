#!/usr/bin/env python3
"""Unicorn ARMv7 tests for Data-RAM GOT + Tail-RAM CineCleanNR.mod on ILCE-7M3 FW 4.04."""
import os
import json
import pathlib
import re
import struct
import unittest

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
    UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP,
    UC_ARM_REG_LR, UC_ARM_REG_PC,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "CineCleanNR.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
PHYS_DELTA, AVCAM_PHYS = 0x60000000, 0x035c6000
G3C_PA = 0x6433ccac - PHYS_DELTA
DFENR_PA = 0x64340d14 - PHYS_DELTA
GOT_A_PA = 0x6475a59c - PHYS_DELTA
GOT_B_PA = 0x647581cc - PHYS_DELTA
SHM_PA, SHM_VA, SHM_SIZE = 0x04833000, 0x64833000, 0x1000
LIVE_DUMP = pathlib.Path(
    os.environ.get("A7M3_DUMP_DIR", "experiments/camcore_dump")
    "a7iii-sensor-timing-tested/windows/camera_private/MOV_NR_LIVE_20261210T083204Z_dump/m3og_result.txt"
)
MOD_BASE, STACK_TOP, LR_SENT = 0x50000000, 0x50400000, 0x500ff000
LIVE_VU = 0x18000000
ISREC = LIVE_VU + 0x2eddb2
ISREC_FP = bytes.fromhex("80b5162200af0323bde8804071f60dbb")
STOCK_IMG = AVCAM.read_bytes()


def parse_got():
    t = (HERE / "ccnr_table.h").read_text()
    pat = re.compile(r"\{\s*0x([0-9a-fA-F]+)u,\s*0x([0-9a-fA-F]+)u,\s*0x([0-9a-fA-F]+)u\s*\},\s*/\*\s*(\w+)\s*\*/")
    return [(int(m.group(1), 16), int(m.group(2), 16), int(m.group(3), 16), m.group(4)) for m in pat.finditer(t)]


GOTS = parse_got()
SUBMENU = json.loads((HERE / "ccnr_submenu.json").read_text())


class Cam:
    def __init__(self, opts=None, rec=0, fill_word=0xAAAAAAAA):
        raw = MOD.read_bytes()
        (self.magic, _ver, self.flags, _name, csz, _fnv, self.bss_size, self.on_off, self.off_off,
         self.nh) = struct.unpack_from("<III32sIIIIII", raw, 0)
        code = bytearray(raw[68 : 68 + csz])
        pos = 68 + csz
        m, nlib, nrel = struct.unpack_from("<IHH", raw, pos)
        assert m == 0x31434c52
        pos += 8
        bias = []
        for _ in range(nlib):
            lo, _hi = struct.unpack_from("<II", raw, pos)
            bias.append(LIVE_VU - lo)
            pos += 32
        for _ in range(nrel):
            e = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            off = e & 0xffffff
            li = (e >> 24) & 0xff
            v = struct.unpack_from("<I", code, off)[0] + bias[li]
            struct.pack_into("<I", code, off, v & 0xffffffff)

        pos += 4
        m, cnt, cfg_bss, _r, cfg_off = struct.unpack_from("<IBBHI", raw, pos)
        assert m == 0x554e4d53
        self.cfg_bss, self.cfg_off = cfg_bss, cfg_off
        self.smnu = []
        for i in range(cnt):
            q = pos + 12 + i * 136
            oc, dv = raw[q], raw[q + 1]
            lbl = raw[q + 4 : q + 28].split(b"\0", 1)[0].decode()
            opts_s = [raw[q + 28 + k * 18 : q + 46 + k * 18].split(b"\0", 1)[0].decode() for k in range(oc)]
            self.smnu.append(f"{lbl}:{dv}:" + "|".join(opts_s))

        self.mem = bytearray(STOCK_IMG)
        self.shm = bytearray(struct.pack("<I", fill_word) * (SHM_SIZE // 4))
        self.rec, self.fds, self.next_fd, self.logs, self.fail_pa = rec, {}, 10, {}, None

        mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        mu.mem_map(MOD_BASE, 0x100000)
        mu.mem_map(STACK_TOP - 0x20000, 0x20000)
        mu.mem_map(LIVE_VU, 0x400000)
        mu.mem_write(MOD_BASE, bytes(code))
        if opts is not None:
            mu.mem_write(MOD_BASE + SYMS["symbols"]["__smod_bss"], bytes(opts))
        mu.mem_write(ISREC & ~1, ISREC_FP)

        def intr(uc, _intno, _):
            nr = uc.reg_read(UC_ARM_REG_R7)
            a = [uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5)]
            if nr == 5:
                s = bytearray()
                p = a[0]
                while True:
                    c = uc.mem_read(p, 1)[0]
                    if not c: break
                    s.append(c); p += 1
                path = s.decode()
                fd = self.next_fd; self.next_fd += 1
                self.fds[fd] = path
                uc.reg_write(UC_ARM_REG_R0, fd if path in ("/dev/mem", "/tmp_bt/mods/cine_clean_nr.log") else (-2 & 0xffffffff))
            elif nr == 6:
                self.fds.pop(a[0], None); uc.reg_write(UC_ARM_REG_R0, 0)
            elif nr == 4:
                self.logs[self.fds[a[0]]] = self.logs.get(self.fds[a[0]], "") + uc.mem_read(a[1], a[2]).decode()
                uc.reg_write(UC_ARM_REG_R0, a[2])
            elif nr in (180, 181):
                buf, n, pa = a[1], a[2], a[4]
                if AVCAM_PHYS <= pa and pa + n <= AVCAM_PHYS + len(self.mem):
                    backing, base_pa = self.mem, AVCAM_PHYS
                elif SHM_PA <= pa and pa + n <= SHM_PA + SHM_SIZE:
                    backing, base_pa = self.shm, SHM_PA
                else:
                    uc.reg_write(UC_ARM_REG_R0, -14 & 0xffffffff); return
                off = pa - base_pa
                if nr == 180:
                    uc.mem_write(buf, bytes(backing[off : off + n]))
                else:
                    assert pa != G3C_PA
                    if self.fail_pa == pa:
                        uc.reg_write(UC_ARM_REG_R0, -5 & 0xffffffff); return
                    backing[off : off + n] = uc.mem_read(buf, n)
                uc.reg_write(UC_ARM_REG_R0, n)

        def on_isrec(uc, addr, size, _):
            uc.reg_write(UC_ARM_REG_R0, self.rec)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

        mu.hook_add(UC_HOOK_CODE, on_isrec, begin=ISREC & ~1, end=(ISREC & ~1) + 1)
        mu.hook_add(UC_HOOK_INTR, intr)
        self.mu = mu

    def call(self, off, r0=0):
        self.mu.reg_write(UC_ARM_REG_R0, r0)
        self.mu.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        self.mu.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.mu.emu_start(MOD_BASE + (off | 1), LR_SENT)
        return struct.unpack("<i", struct.pack("<I", self.mu.reg_read(UC_ARM_REG_R0)))[0]

    def set_opts(self, opts):
        self.mu.mem_write(MOD_BASE + SYMS["symbols"]["__smod_bss"], bytes(opts[:len(SUBMENU)]))

    def on(self):  return self.call(self.on_off, 1)
    def off(self): return self.call(self.off_off, 0)
    def cfg(self, reason=2): return self.call(self.cfg_off, reason)
    def av_diffs(self): return [i for i, (a, b) in enumerate(zip(STOCK_IMG, self.mem)) if a != b]


def load_live_b():
    b_live = bytearray(0x3100)
    for line in LIVE_DUMP.read_text().splitlines():
        m = re.match(r"tbl 0x([0-9a-f]+) ([0-9a-f]+)", line)
        if m:
            va = int(m.group(1), 16)
            data = bytes.fromhex(m.group(2))
            off = va - 0x64341bf8
            b_live[off : off + len(data)] = data
    return bytes(b_live)


B_LIVE_BYTES = load_live_b()


def eval_sony_nr(av_bytes, shm_bytes, api_idx=7, gain_x=0, nr_idx=0, cnr_idx=None, c0_flag=0):
    """Execute STOCK FW 4.04 NR .text with live Sony B .bss (0x64341bf8) populated!

    Proves Data-RAM GOT + live Sony A/B preserves CnrTap, gnr_knot/cnr_knot, and drives
    both 1080p (mov_size=5) and 4K (mov_size=12) Movie modes across all gain knots.
    """
    raw = bytearray(av_bytes)
    b_off = (0x64341bf8 - PHYS_DELTA) - AVCAM_PHYS
    raw[b_off : b_off + len(B_LIVE_BYTES)] = B_LIVE_BYTES

    mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
    mu.mem_map(AVCAM_PHYS + PHYS_DELTA, (len(raw) + 0xfffff) & ~0xfffff)
    mu.mem_write(AVCAM_PHYS + PHYS_DELTA, bytes(raw))
    mu.mem_map(SHM_VA - 0x3000, 0x10000)
    mu.mem_write(SHM_VA, shm_bytes)
    STK, RET, OUT, IN = 0x70000000, 0x71000000, 0x72000000, 0x73000000
    for b in (STK, RET, OUT, IN):
        mu.mem_map(b, 0x10000)

    if cnr_idx is None:
        cnr_idx = nr_idx if (nr_idx < 7 or api_idx in (2, 4, 7)) else 6
    in_s = bytearray(0x200)
    struct.pack_into("<H", in_s, 0x12, gain_x)  # case 4/2? wait case 7 uses +0x14 (Gnr) & +0x12 (Cnr)!
    struct.pack_into("<H", in_s, 0x14, gain_x)
    struct.pack_into("<I", in_s, 0x1c, c0_flag)
    struct.pack_into("<I", in_s, 0x5c, api_idx)
    struct.pack_into("<I", in_s, 0x60, nr_idx)
    struct.pack_into("<I", in_s, 0x68, cnr_idx)
    struct.pack_into("<I", in_s, 0x9c, 1)
    mu.mem_write(IN, bytes(in_s))

    mu.mem_write(OUT, b"\x00" * 0x40)
    mu.reg_write(UC_ARM_REG_SP, STK + 0x8000)
    mu.reg_write(UC_ARM_REG_R0, OUT)
    mu.reg_write(UC_ARM_REG_R1, IN)
    mu.reg_write(UC_ARM_REG_LR, RET | 1)
    mu.emu_start(0x639a5a3c | 1, RET, count=50000)
    onoff = bytes(mu.mem_read(OUT, 5))

    mu.mem_write(OUT, b"\x00" * 0x40)
    mu.reg_write(UC_ARM_REG_SP, STK + 0x8000)
    mu.reg_write(UC_ARM_REG_R0, OUT)
    mu.reg_write(UC_ARM_REG_R1, IN)
    mu.reg_write(UC_ARM_REG_LR, RET | 1)
    mu.emu_start(0x639a6428 | 1, RET, count=50000)
    go = mu.mem_read(OUT, 0x30)

    mu.mem_write(OUT, b"\x00" * 0x40)
    mu.reg_write(UC_ARM_REG_SP, STK + 0x8000)
    mu.reg_write(UC_ARM_REG_R0, OUT)
    mu.reg_write(UC_ARM_REG_R1, IN)
    mu.reg_write(UC_ARM_REG_LR, RET | 1)
    mu.emu_start(0x639a7204 | 1, RET, count=50000)
    co = mu.mem_read(OUT, 0x34)

    mu.mem_write(IN, b"\x01")
    mu.reg_write(UC_ARM_REG_SP, STK + 0x8000)
    mu.reg_write(UC_ARM_REG_R0, IN)
    mu.reg_write(UC_ARM_REG_LR, RET | 1)
    mu.emu_start(0x639a2f48 | 1, RET, count=50000)
    dfenr_dis = mu.reg_read(UC_ARM_REG_R0)

    gnr = struct.unpack_from("<HHHH", go, 4) + (struct.unpack_from("<H", go, 0x22)[0], struct.unpack_from("<H", go, 0x26)[0])
    cnr_tap = tuple(co[0:4])
    cnr = (
        struct.unpack_from("<H", co, 4)[0],
        struct.unpack_from("<H", co, 8)[0],
        *struct.unpack_from("<HHHH", co, 0xc),
        *struct.unpack_from("<HH", co, 0x26),
    )
    return onoff, gnr, cnr, cnr_tap, dfenr_dis


class CineCleanNRTests(unittest.TestCase):
    def test_header_submenu_and_stock_got_zero_text_writes(self):
        c = Cam()
        self.assertEqual(c.magic, 0x444F4D53)
        self.assertEqual(c.nh, 0)
        self.assertEqual(c.bss_size, 4)
        self.assertEqual(c.smnu, SUBMENU)
        self.assertEqual(len(GOTS), 41)
        self.assertEqual(struct.unpack_from("<I", c.mem, GOT_A_PA - AVCAM_PHYS)[0], 0x6433f8e0)
        self.assertEqual(struct.unpack_from("<I", c.mem, GOT_B_PA - AVCAM_PHYS)[0], 0x64341bf8)
        for gva, sva, _shm, _lbl in GOTS:
            o = (gva - PHYS_DELTA) - AVCAM_PHYS
            self.assertEqual(struct.unpack_from("<I", c.mem, o)[0], sva)

    def test_dataram_got_movie_1080p_and_4k_across_gains(self):
        c = Cam(opts=[1, 0, 0, 0])  # Clean + Smooth
        c.mem[DFENR_PA - AVCAM_PHYS] = 0x33  # sentinel original byte to verify exact DFENR restore!
        self.assertEqual(c.on(), 0)
        # Verify GOT_A and GOT_B stayed on Sony's live .bss!
        self.assertEqual(struct.unpack_from("<I", c.mem, GOT_A_PA - AVCAM_PHYS)[0], 0x6433f8e0)
        self.assertEqual(struct.unpack_from("<I", c.mem, GOT_B_PA - AVCAM_PHYS)[0], 0x64341bf8)
        # Verify ONLY bytes inside the 41 table .got slots + 1 DFENR byte changed in av-cam!
        allowed = {((gva - PHYS_DELTA) - AVCAM_PHYS) + k for gva, _sva, _shm, _lbl in GOTS for k in range(4)}
        allowed.add(DFENR_PA - AVCAM_PHYS)
        diffs = set(c.av_diffs())
        self.assertTrue(diffs and diffs.issubset(allowed))
        for gva, _sva, shm, lbl in GOTS:
            o = (gva - PHYS_DELTA) - AVCAM_PHYS
            self.assertEqual(struct.unpack_from("<I", c.mem, o)[0], shm, lbl)

        # Clean + Smooth at gain_x=1536 (knot 1 = ISO 6400) & gain_x=2048 (knot 2) & gain_x=4096 (clamped!)
        # across 1080p (gnr=13, cnr=2,3) and 4K (gnr=16,17,19,20; cnr=14,15,17,18)!
        for gnr_idx, cnr_idx in ((13, 2), (13, 3), (16, 14), (17, 15), (19, 17), (20, 18)):
            onoff, gnr, cnr, tap, dfe_dis = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=1536, nr_idx=gnr_idx, cnr_idx=cnr_idx)
            self.assertEqual(onoff, b"\x01\x01\x01\x01\x01")
            self.assertEqual(tap, (1, 0, 0, 2), f"CnrTap wiped! tap={tap}")
            self.assertEqual(gnr, (2047, 2047, 128, 128, 2047, 96))
            self.assertEqual(cnr, (2047, 96, 48, 48, 48, 48, 1023, 1023))
            self.assertEqual(dfe_dis, 0)

            _o, gnr_hi, cnr_hi, tap_hi, _d = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=4096, nr_idx=gnr_idx, cnr_idx=cnr_idx)
            self.assertEqual(tap_hi, (1, 0, 0, 2))
            self.assertEqual(gnr_hi, (2047, 2047, 640, 640, 2047, 512))
            self.assertEqual(cnr_hi, (2047, 240, 108, 108, 108, 108, 1023, 1023))

        # Mid-knot linear interpolation check (1280 = 2/3 between 768 and 1536)
        _o, gnr_m, cnr_m, _tap, _d = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=1280, nr_idx=19, cnr_idx=17)
        self.assertEqual(gnr_m[:4], (2047, 2047, 88, 88))
        self.assertTrue(0 < cnr_m[1] < 96)

        # Case 2 (alternate movie/LV CNR path) also sees boosted curves + live CnrTap
        _o, _g, cnr_c2, tap_c2, _d = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=2, gain_x=2048, nr_idx=13, cnr_idx=17)
        self.assertEqual(tap_c2, (1, 0, 0, 2))
        self.assertEqual(cnr_c2[:6], (2047, 192, 80, 80, 80, 80))

        # Live switch -> Max + Sharp
        c.set_opts([2, 1])
        c.cfg(2)
        _o, gnr, cnr, tap, dfe_dis = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=2048, nr_idx=16, cnr_idx=14)
        self.assertEqual(gnr, (2047, 2047, 448, 448, 2047, 384))
        self.assertEqual(cnr, (2047, 224, 96, 96, 96, 96, 1023, 1023))
        self.assertEqual(dfe_dis, 1)

        # Live switch -> Max + Smooth (verify cnr1 <= 255 and cnr2..5 <= 127!)
        c.set_opts([2, 0])
        c.cfg(2)
        _o, gnr, cnr, tap, dfe_dis = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=2560, nr_idx=13, cnr_idx=2)
        self.assertEqual(gnr, (2047, 2047, 1024, 1024, 2047, 896))
        self.assertEqual(cnr, (2047, 255, 124, 124, 124, 124, 1023, 1023))
        self.assertLessEqual(cnr[1], 255)
        self.assertTrue(all(x <= 127 for x in cnr[2:6]))
        self.assertEqual(dfe_dis, 0)

        # Live switch -> Light + Smooth
        c.set_opts([0, 0])
        c.cfg(2)
        _o, gnr, cnr, tap, dfe_dis = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=768, nr_idx=19, cnr_idx=17)
        self.assertEqual(gnr, (2047, 2047, 0, 0, 2047, 0))
        self.assertEqual(cnr, (2047, 0, 2, 2, 2, 2, 1023, 1023))
        self.assertEqual(dfe_dis, 0)

        # Repeated on() is a 0-write idempotent no-op
        self.assertEqual(c.on(), 0)
        self.assertIn("ccn_on 0000", c.logs["/tmp_bt/mods/cine_clean_nr.log"])

        # OFF restores 100% of av-cam.bin INCLUDING original DFENR sentinel byte 0x33!
        self.assertEqual(c.off(), 0)
        self.assertEqual(c.mem[DFENR_PA - AVCAM_PHYS], 0x33)
        c.mem[DFENR_PA - AVCAM_PHYS] = STOCK_IMG[DFENR_PA - AVCAM_PHYS]
        self.assertEqual(c.av_diffs(), [])
        onoff, gnr, cnr, tap, dfe_dis = eval_sony_nr(bytes(c.mem), bytes(c.shm), api_idx=7, gain_x=1536, nr_idx=2, cnr_idx=2)
        self.assertEqual(onoff, b"\x01\x01\x01\x01\x01")
        self.assertEqual(gnr, (2047, 2047, 16, 16, 2047, 0))
        self.assertEqual(cnr[:6], (2047, 16, 8, 8, 8, 8))
        self.assertEqual(tap, (1, 0, 0, 2))
        self.assertEqual(dfe_dis, 1)

    def test_guards_and_rollback(self):
        self.assertEqual(Cam(opts=[1, 0, 0, 0], rec=1).on(), -10)

        c2 = Cam(opts=[1, 0, 0, 0])
        c2.fail_pa = GOTS[10][0] - PHYS_DELTA
        self.assertEqual(c2.on(), -7)
        self.assertEqual(c2.av_diffs(), [])

        c3 = Cam(opts=[1, 0, 0, 0])
        c3.mem[G3C_PA - AVCAM_PHYS] = 0x40
        self.assertEqual(c3.on(), -4)

        # Foreign non-fill data in tail RAM must abort cleanly with -25 (0 GOT changes)
        c4 = Cam(opts=[1, 0, 0, 0], fill_word=0x12345678)
        self.assertEqual(c4.on(), -25)
        self.assertEqual(c4.av_diffs(), [])

        # Zeroed tail RAM (QEMU) or decayed boot fill also passes cleanly
        c5 = Cam(opts=[1, 0, 0, 0], fill_word=0x00000000)
        self.assertEqual(c5.on(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
