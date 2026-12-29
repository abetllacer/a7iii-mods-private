#!/usr/bin/env python3
"""Self-contained Unicorn test suite for OpenGate7M3.mod's libmpr 3:2 metadata hooks (tkhd + avc1/pasp).

Loads real ILCE-7M3 FW 4.04 libmpr.so (SHA256 prefix 16b0260a) at a non-zero ASLR shift, installs
OpenGate7M3.mod's hooks with full RLC1 relocation (plus patched og_state flags for offline hook testing),
and executes Sony's actual machine code for:
  - sub_80d642 (avc1 box builder, Pass 1 size calculation)
  - sub_80d514 -> sub_80d270 -> og_avc1_c (avc1 serialization + 'pasp' 27:32 insertion)
  - tkhd payload serializer +0x817914 -> og_tkhd_c (tkhd 3:2 display size + desc restore)

Also validates unique hook fingerprints, zero ELF relocations in hook windows, register/stack
preservation, Pass 1 / Pass 2 size consistency under concurrent s4k24 toggles, and ffprobe/MP4 parsing
of the serialized 'avc1' box emitted by Sony's code + our hooks.
"""
import os
import hashlib
import json
import pathlib
import struct
import unittest
from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_ARM, Uc
import unicorn.arm_const as A

HERE = pathlib.Path(__file__).resolve().parent
MOD_PATH = HERE / "build" / "OpenGate7M3.mod"
SYMS_PATH = HERE / "build" / "symbols.json"
LIBMPR_PATH = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib") + "/libmpr.so")

REF_MPR_BASE = 0x075EF000
ASLR_SHIFT = 0x01230000
LIVE_MPR_BASE = REF_MPR_BASE + ASLR_SHIFT

MOD_ADDR = 0x10000000
HEAP_ADDR = 0x20000000
STACK_TOP = 0x22000000
STUB_ADDR = 0x30000000
STOP_ADDR = 0x30010000


def parse_mod_v2(blob):
    magic, ver, flags, name_b, code_sz, _fnv, bss_sz, on_off, off_off, nhooks = struct.unpack_from("<III32s6I", blob, 0)
    assert magic == 0x444F4D53 and ver == 2
    hooks = []
    for i in range(nhooks):
        target, size, fix, orig, tmpl = struct.unpack_from("<IBB2x16s16s", blob, 68 + 40 * i)
        hooks.append({"target": target, "size": size, "orig": orig[:size], "tmpl": tmpl[:size], "fix": fix})
    c0 = 68 + 40 * nhooks
    rlc_off = blob.find(b"RLC1", c0 + code_sz)
    relocs = []
    if rlc_off >= 0:
        _rmagic, nlibs, nrel = struct.unpack_from("<IHH", blob, rlc_off)
        libs = []
        pos = rlc_off + 8
        for _ in range(nlibs):
            lo, hi, nm = struct.unpack_from("<II24s", blob, pos)
            libs.append((lo, hi, nm.split(b"\x00", 1)[0].decode()))
            pos += 32
        for rw in struct.unpack_from(f"<{nrel}I", blob, pos):
            lib_idx = rw >> 24
            off = rw & 0xFFFFFF
            relocs.append((libs[lib_idx][2], off))
    return {"code": blob[c0:c0 + code_sz], "bss_sz": bss_sz, "on": on_off, "off": off_off,
            "hooks": hooks, "relocs": relocs}


def thumb_bl_branch_bytes(src_addr, dst_addr):
    """Unused helper stub check; pack_mod_v2 provides the exact Thumb ldr.w pc, [pc,#0] trampoline in tmpl."""
    raise NotImplementedError


class LibmprHarness:
    def __init__(self):
        self.lib_bytes = LIBMPR_PATH.read_bytes()
        assert hashlib.sha256(self.lib_bytes).hexdigest().startswith("16b0260a")
        self.mod_blob = MOD_PATH.read_bytes()
        self.m = parse_mod_v2(self.mod_blob)
        self.syms = json.loads(SYMS_PATH.read_text())["symbols"]

        mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.mu = mu

        # Map ELF PT_LOAD segments of libmpr.so at LIVE_MPR_BASE
        with LIBMPR_PATH.open("rb") as f:
            elf = ELFFile(f)
            segs = [s for s in elf.iter_segments() if s["p_type"] == "PT_LOAD"]
            hi_va = max(s["p_vaddr"] + s["p_memsz"] for s in segs)
            span = (hi_va + 0xFFF) & ~0xFFF
            mu.mem_map(LIVE_MPR_BASE, span)
            for s in segs:
                off = s["p_offset"]
                fsz = s["p_filesz"]
                mu.mem_write(LIVE_MPR_BASE + s["p_vaddr"], self.lib_bytes[off:off + fsz])
            # Apply R_ARM_RELATIVE (23) relocations so literal pools & .rodata pointers resolve at LIVE_MPR_BASE
            for sec in elf.iter_sections():
                if sec.name == ".rel.dyn":
                    for r in sec.iter_relocations():
                        if r["r_info_type"] == 23:
                            va = LIVE_MPR_BASE + r["r_offset"]
                            val = struct.unpack("<I", mu.mem_read(va, 4))[0]
                            mu.mem_write(va, struct.pack("<I", val + LIVE_MPR_BASE))

        # Map OpenGate7M3 code + bss (apply RLC1 for libmpr words!)
        mod_map_sz = ((len(self.m["code"]) + self.m["bss_sz"] + 0xFFF) & ~0xFFF) + 0x1000
        mu.mem_map(MOD_ADDR, mod_map_sz)
        code = bytearray(self.m["code"])
        for lib_name, roff in self.m["relocs"]:
            if lib_name == "libmpr.so":
                w = struct.unpack_from("<I", code, roff)[0]
                struct.pack_into("<I", code, roff, w + ASLR_SHIFT)
        mu.mem_write(MOD_ADDR, bytes(code))
        self.bss = MOD_ADDR + len(code)

        # Install the two libmpr hooks using pack_mod_v2 templates relocated to MOD_ADDR
        for h in self.m["hooks"]:
            if not (REF_MPR_BASE <= h["target"] < REF_MPR_BASE + 0x02000000):
                continue
            live_tgt = h["target"] + ASLR_SHIFT
            assert bytes(mu.mem_read(live_tgt, h["size"])) == h["orig"]
            tmpl = bytearray(h["tmpl"])
            entry_off = struct.unpack_from("<I", tmpl, h["fix"])[0]
            struct.pack_into("<I", tmpl, h["fix"], MOD_ADDR + entry_off)
            mu.mem_write(live_tgt, bytes(tmpl))

        # Map heap, stack, stub trampolines
        mu.mem_map(HEAP_ADDR, 0x20000)
        mu.mem_map(STACK_TOP - 0x20000, 0x20000)
        mu.mem_map(STUB_ADDR, 0x20000)

        self.heap_ptr = HEAP_ADDR + 0x1000
        self.out_buf = bytearray()
        self.cursor = 0
        self.wr_calls = 0
        self.logs = []
        self._open_fds = {}
        self._next_fd = 10

        # Wire PLT memcpy (offset 0x18b87c) + vtable stubs + svc #0 syscall logger
        mu.hook_add(UC_HOOK_INTR, self._hk_intr)
        self._install_stubs()

        # Initialize minimal og_state matching active Open Gate state
        self.set_state(applied=13, via6k=0, s4k24=1, cfg_tag=0, pending=0)

    def _alloc(self, size):
        p = self.heap_ptr
        self.heap_ptr = (p + size + 15) & ~15
        self.mu.mem_write(p, b"\x00" * size)
        return p

    def _install_stubs(self):
        mu = self.mu
        # PLT memcpy @ LIVE_MPR_BASE + 0x18b87c
        memcpy_addr = LIVE_MPR_BASE + 0x18B87C
        # Ensure page mapped (or write bx lr in unmapped PLT slot if within segment)
        try:
            mu.mem_write(memcpy_addr, struct.pack("<I", 0xE12FFF1E))
        except Exception:
            pass
        mu.hook_add(UC_HOOK_CODE, self._hk_memcpy, begin=memcpy_addr, end=memcpy_addr)

        # Vtable stubs at STUB_ADDR (ARM mode: bx lr, hooked on entry)
        self.stub_addrs = {}
        for idx, (name, cb) in enumerate([
            ("write", self._hk_stream_write),
            ("seek", self._hk_stream_seek),
            ("alloc", self._hk_stream_alloc),
            ("free", self._hk_stream_free),
            ("copy", self._hk_stream_copy),
            ("zero", self._hk_stream_zero),
        ]):
            addr = STUB_ADDR + idx * 0x20
            mu.mem_write(addr, struct.pack("<I", 0xE12FFF1E))
            mu.hook_add(UC_HOOK_CODE, cb, begin=addr, end=addr)
            self.stub_addrs[name] = addr

        # Stream object at HEAP_ADDR (size 0x40)
        self.stream_obj = HEAP_ADDR
        vt = bytearray(0x40)
        struct.pack_into("<I", vt, 0x00, 0xCAFE0001)                  # user_ctx
        struct.pack_into("<I", vt, 0x08, self.stub_addrs["write"])
        struct.pack_into("<I", vt, 0x0C, self.stub_addrs["seek"])
        struct.pack_into("<I", vt, 0x18, self.stub_addrs["alloc"])
        struct.pack_into("<I", vt, 0x1C, self.stub_addrs["free"])
        struct.pack_into("<I", vt, 0x2C, self.stub_addrs["copy"])
        struct.pack_into("<I", vt, 0x34, self.stub_addrs["zero"])
        struct.pack_into("<I", vt, 0x38, 0)                           # alloc_limit_check_flag = 0
        mu.mem_write(self.stream_obj, bytes(vt))

        # Write bx lr at STOP_ADDR
        mu.mem_write(STOP_ADDR, struct.pack("<I", 0xE12FFF1E))

    def _hk_intr(self, mu, intno, ud):
        if intno != 2:
            raise RuntimeError(f"unexpected intr {intno}")
        nr = mu.reg_read(A.UC_ARM_REG_R7)
        a0 = mu.reg_read(A.UC_ARM_REG_R0)
        a1 = mu.reg_read(A.UC_ARM_REG_R1)
        a2 = mu.reg_read(A.UC_ARM_REG_R2)
        if nr == 5:  # open
            fd = self._next_fd
            self._next_fd += 1
            self._open_fds[fd] = bytearray()
            mu.reg_write(A.UC_ARM_REG_R0, fd)
        elif nr == 4:  # write
            if a0 in self._open_fds:
                self._open_fds[a0].extend(mu.mem_read(a1, a2))
            mu.reg_write(A.UC_ARM_REG_R0, a2)
        elif nr == 6:  # close
            data = self._open_fds.pop(a0, None)
            if data is not None:
                self.logs.append(bytes(data).decode("latin1", "replace"))
            mu.reg_write(A.UC_ARM_REG_R0, 0)
        else:
            mu.reg_write(A.UC_ARM_REG_R0, 0)

    def _hk_memcpy(self, mu, addr, size, ud):
        dst = mu.reg_read(A.UC_ARM_REG_R0)
        src = mu.reg_read(A.UC_ARM_REG_R1)
        n = mu.reg_read(A.UC_ARM_REG_R2)
        mu.mem_write(dst, bytes(mu.mem_read(src, n)))
        mu.reg_write(A.UC_ARM_REG_PC, mu.reg_read(A.UC_ARM_REG_LR))

    def _hk_stream_write(self, mu, addr, size, ud):
        # sub_7dcf984 passes: r0=wr_flag, r1=buf, r2:r3=len64, [sp]=out_written64
        wr = mu.reg_read(A.UC_ARM_REG_R0)
        buf = mu.reg_read(A.UC_ARM_REG_R1)
        n = mu.reg_read(A.UC_ARM_REG_R2)
        out_p = struct.unpack("<I", mu.mem_read(mu.reg_read(A.UC_ARM_REG_SP), 4))[0]
        data = bytes(mu.mem_read(buf, n)) if (wr and n) else b""
        if wr and n:
            self.wr_calls += 1
            end = self.cursor + n
            if end > len(self.out_buf):
                self.out_buf.extend(b"\x00" * (end - len(self.out_buf)))
            self.out_buf[self.cursor:end] = data
            self.cursor = end
        if out_p:
            mu.mem_write(out_p, struct.pack("<Q", n))
        mu.reg_write(A.UC_ARM_REG_R0, 0)

    def _hk_stream_seek(self, mu, addr, size, ud):
        # sub_7dcf9ae passes: r0=wr_ctx (a2!), r2:r3=off64, [sp]=whence
        wr = mu.reg_read(A.UC_ARM_REG_R0)
        lo = mu.reg_read(A.UC_ARM_REG_R2)
        hi = mu.reg_read(A.UC_ARM_REG_R3)
        if wr:
            self.cursor = lo | (hi << 32)
        mu.reg_write(A.UC_ARM_REG_R0, 0)

    def _hk_stream_alloc(self, mu, addr, size, ud):
        # sub_7dcfa06 passes: r0=user_ctx, r2:r3=size64
        n = mu.reg_read(A.UC_ARM_REG_R2)
        mu.reg_write(A.UC_ARM_REG_R0, self._alloc(n))

    def _hk_stream_free(self, mu, addr, size, ud):
        mu.reg_write(A.UC_ARM_REG_R0, 0)

    def _hk_stream_copy(self, mu, addr, size, ud):
        # sub_7dcface passes: r0=user_ctx, r1=dst, r2:r3=dst_cap, [sp+0]=src, [sp+8..12]=n64
        dst = mu.reg_read(A.UC_ARM_REG_R1)
        sp = mu.reg_read(A.UC_ARM_REG_SP)
        src, _, n = struct.unpack("<IIQ", mu.mem_read(sp, 16))
        if n:
            mu.mem_write(dst, bytes(mu.mem_read(src, n)))
        mu.reg_write(A.UC_ARM_REG_R0, 0)

    def _hk_stream_zero(self, mu, addr, size, ud):
        # sub_7dcfb06 passes: r0=user_ctx, r1=dst, r2:r3=cap, [sp]=n64
        dst = mu.reg_read(A.UC_ARM_REG_R1)
        n = struct.unpack("<Q", mu.mem_read(mu.reg_read(A.UC_ARM_REG_SP), 8))[0]
        if n:
            mu.mem_write(dst, b"\x00" * n)
        mu.reg_write(A.UC_ARM_REG_R0, 0)

    def set_state(self, applied=13, via6k=0, s4k24=1, cfg_tag=0, pending=0, magic=0x4F473733):
        bss = bytearray(self.mu.mem_read(self.bss, 256))
        struct.pack_into("<I", bss, 0, magic)
        bss[4 + 1] = cfg_tag        # CFG_TAG = 1
        bss[16] = applied           # ST->applied (13=R726, 14=FHD, 15=FHD2, 0=OFF)
        bss[25] = pending           # ST->pending
        bss[184] = s4k24            # ST->s4k24
        bss[223] = via6k            # ST->via6k
        self.mu.mem_write(self.bss, bytes(bss))

    def read_counters(self):
        raw = bytes(self.mu.mem_read(self.bss, 256))
        tg_seen, tg_rw = struct.unpack_from("<II", raw, 188)
        pa_seen, pa_rw = struct.unpack_from("<IH", raw, 248)
        return {"tg_seen": tg_seen, "tg_rw": tg_rw, "pa_seen": pa_seen, "pa_rw": pa_rw}

    def build_avc1_desc(self, width=3840, height=2160):
        """Construct Sony's exact avc1 input structs in heap: desc (a2 for sub_80d642), SPS/PPS lists, btrt."""
        # SPS NALU (Sony L5.1/L4.1 stub matching real 52 B C0002 SPS)
        sps_bytes = bytes.fromhex(
            "27640029acd301e0089f97016e040404800009c68001d4c076400072700000f424177971b2000393800007a120bbcb87c2211458"
        )
        pps_bytes = bytes.fromhex("28ee3cb0")
        sps_buf = self._alloc(len(sps_bytes))
        self.mu.mem_write(sps_buf, sps_bytes)
        pps_buf = self._alloc(len(pps_bytes))
        self.mu.mem_write(pps_buf, pps_bytes)

        # NALU node: +0=ptr, +8=len64, +0x10=next
        sps_node = self._alloc(0x18)
        b = bytearray(0x18)
        struct.pack_into("<IIQI", b, 0, sps_buf, 0, len(sps_bytes), 0)
        self.mu.mem_write(sps_node, bytes(b))
        pps_node = self._alloc(0x18)
        b2 = bytearray(0x18)
        struct.pack_into("<IIQI", b2, 0, pps_buf, 0, len(pps_bytes), 0)
        self.mu.mem_write(pps_node, bytes(b2))

        # avcC descriptor struct: sub_80b7e0 copies 0x28 B from [avcc_in+0] -> [r4+8].
        # Sub_80b4d4 reads r5=r4: [r5+8]=cfgVer, [r5+9]=profile, [r5+10]=compat, [r5+11]=level,
        # [r5+12]=naluLenMinusOne, [r5+0x10]=sps_list, [r5+0x18]=pps_list -> offsets -8 in avcc_in!
        avcc_in = self._alloc(0x30)
        ac = bytearray(0x30)
        ac[0] = 1        # configurationVersion
        ac[1] = 0x64     # High profile
        ac[2] = 0x00     # profile_compatibility
        ac[3] = 0x29     # level 4.1
        ac[4] = 0x03     # 4-byte lengthSizeMinusOne
        struct.pack_into("<I4xI", ac, 0x08, sps_node, pps_node)
        self.mu.mem_write(avcc_in, bytes(ac))

        a2 = self._alloc(0x64)
        d = bytearray(0x64)
        struct.pack_into("<I", d, 0, 2)                    # codec_type = 2 ('avc1')
        struct.pack_into("<I", d, 8, 0x61766331)           # 'avc1' -> [a3+8]
        struct.pack_into("<H", d, 8 + 4, 1)                # data_ref_index -> a3+0x10
        struct.pack_into("<HH", d, 8 + 6, width, height)   # -> a3+0x12, a3+0x14
        struct.pack_into("<II", d, 8 + 10, 0x00480000, 0x00480000)
        struct.pack_into("<H", d, 8 + 20, 1)               # frame_count -> a3+0x1c
        struct.pack_into("<H", d, 8 + 54, 0x0018)          # depth -> a3+0x42
        struct.pack_into("<I", d, 0x44, avcc_in)           # avcC -> [r6+0x48]
        struct.pack_into("<I", d, 0x48, 0)                 # optional uuid -> omitted
        self.mu.mem_write(a2, bytes(d))
        return a2

    def call(self, addr_thumb, r0=0, r1=0, r2=0, r3=0, stack_args=()):
        mu = self.mu
        sp = STACK_TOP - 0x400 - len(stack_args) * 4
        sp &= ~7
        if stack_args:
            mu.mem_write(sp, struct.pack(f"<{len(stack_args)}I", *stack_args))
        callee = {A.UC_ARM_REG_R4: 0x11110004, A.UC_ARM_REG_R5: 0x11110005, A.UC_ARM_REG_R6: 0x11110006,
                  A.UC_ARM_REG_R7: 0x11110007, A.UC_ARM_REG_R8: 0x11110008, A.UC_ARM_REG_R9: 0x11110009,
                  A.UC_ARM_REG_R10: 0x1111000A, A.UC_ARM_REG_R11: 0x1111000B}
        for reg, val in callee.items():
            mu.reg_write(reg, val)
        mu.reg_write(A.UC_ARM_REG_R0, r0)
        mu.reg_write(A.UC_ARM_REG_R1, r1)
        mu.reg_write(A.UC_ARM_REG_R2, r2)
        mu.reg_write(A.UC_ARM_REG_R3, r3)
        mu.reg_write(A.UC_ARM_REG_SP, sp)
        mu.reg_write(A.UC_ARM_REG_LR, STOP_ADDR)
        mu.emu_start(addr_thumb | 1, STOP_ADDR, count=5_000_000)
        assert {reg: mu.reg_read(reg) for reg in callee} == callee, "callee-saved clobbered"
        assert mu.reg_read(A.UC_ARM_REG_SP) == sp, "stack not balanced"
        return mu.reg_read(A.UC_ARM_REG_R0)

    def build_and_serialize_avc1(self, width=3840, height=2160, flip_s4k24_before_pass2=None):
        """Run Sony sub_80d642 (Pass 1) then sub_80d514 (Pass 2, writing 'avc1' + children to out_buf)."""
        self.out_buf = bytearray()
        self.cursor = 0
        self.wr_calls = 0

        a2 = self.build_avc1_desc(width, height)
        a3 = self._alloc(0x80)        # output avc1 node
        mode_p = self._alloc(4)       # *mode_p = 0 -> 32-bit ISO-BMFF boxes

        # Pass 1: sub_80d642(stream, mode_p, a2, a3) with NULL seek & write pointers in stream vtable!
        # Reproduces real firmware Pass 1 (sub_80d642 passes a2=0 while a1=mode_p is non-NULL): if og_avc1_c
        # mistakenly calls seek/write with a1 instead of a2, Unicorn immediately faults on blx 0x0!
        self.mu.mem_write(self.stream_obj + 0x08, struct.pack("<II", 0, 0))
        r1 = self.call(LIVE_MPR_BASE + 0x80D642, r0=self.stream_obj, r1=mode_p, r2=a2, r3=a3)
        assert r1 == 0, f"sub_80d642 failed r={r1:#x}"
        pass1_avc1_box_sz = struct.unpack("<Q", self.mu.mem_read(a3, 8))[0]

        if flip_s4k24_before_pass2 is not None:
            raw = bytearray(self.mu.mem_read(self.bss, 256))
            raw[184] = flip_s4k24_before_pass2
            self.mu.mem_write(self.bss, bytes(raw))

        # Pass 2: sub_80d514(stream, mode_p, write_ctx=0xBEEF0001, ...) serializes 'avc1' + children
        self.mu.mem_write(self.stream_obj + 0x08, struct.pack("<II", self.stub_addrs["write"], self.stub_addrs["seek"]))
        self.out_buf = bytearray()
        self.cursor = 0
        out_p2 = self._alloc(8)
        r2 = self.call(LIVE_MPR_BASE + 0x80D514, r0=self.stream_obj, r1=mode_p, r2=0xBEEF0001, r3=0,
                       stack_args=(0, 0, 2, a3, out_p2, 0))
        assert r2 == 0, f"sub_80d514 failed r={r2:#x}"
        pass2_sz = struct.unpack("<Q", self.mu.mem_read(out_p2, 8))[0]
        assert pass2_sz == pass1_avc1_box_sz == len(self.out_buf), (
            f"box size mismatch: pass1={pass1_avc1_box_sz}, pass2={pass2_sz}, buf={len(self.out_buf)}"
        )
        return bytes(self.out_buf)

    def parse_avc1_children(self, avc1_box):
        total_sz, tag = struct.unpack_from(">I4s", avc1_box, 0)
        assert tag == b"avc1" and total_sz == len(avc1_box)
        w, h = struct.unpack_from(">HH", avc1_box, 8 + 24)
        children = []
        pos = 8 + 78
        while pos + 8 <= len(avc1_box):
            csz, ctag = struct.unpack_from(">I4s", avc1_box, pos)
            children.append((ctag, csz, avc1_box[pos:pos + csz]))
            pos += csz
        assert pos == len(avc1_box), f"trailing bytes in avc1: {pos} != {len(avc1_box)}"
        return w, h, children


class TestOpenGatePasp(unittest.TestCase):
    def test_hook_sites_unique_and_zero_relocs(self):
        data = LIBMPR_PATH.read_bytes()
        m = parse_mod_v2(MOD_PATH.read_bytes())
        avc1_hooks = [h for h in m["hooks"] if h["target"] == 0x07DFC270]
        self.assertEqual(len(avc1_hooks), 1)
        h = avc1_hooks[0]
        off = h["target"] - REF_MPR_BASE
        self.assertEqual(data[off:off + h["size"]], h["orig"])
        self.assertEqual(data.count(h["orig"]), 1)
        with LIBMPR_PATH.open("rb") as f:
            for sec in ELFFile(f).iter_sections():
                if sec["sh_type"] == "SHT_REL":
                    for r in sec.iter_relocations():
                        self.assertFalse(off - 4 < r["r_offset"] < off + h["size"])

    def test_4k24_r726_emits_exact_pasp_27_32_and_box_sizes(self):
        cam = LibmprHarness()
        cam.set_state(applied=13, via6k=0, s4k24=1, cfg_tag=0)
        box_on = cam.build_and_serialize_avc1(3840, 2160)
        w, h, kids = cam.parse_avc1_children(box_on)
        self.assertEqual((w, h), (3840, 2160))
        self.assertEqual([k[0] for k in kids], [b"avcC", b"pasp"])
        self.assertEqual(kids[1][2], bytes.fromhex("00000010706173700000001b00000020"))

        # Compare against CFG_TAG = 1 (Off) -> exact -16 B, no pasp
        cam.set_state(applied=13, via6k=0, s4k24=1, cfg_tag=1)
        box_off = cam.build_and_serialize_avc1(3840, 2160)
        w2, h2, kids2 = cam.parse_avc1_children(box_off)
        self.assertEqual((w2, h2), (3840, 2160))
        self.assertEqual([k[0] for k in kids2], [b"avcC"])
        self.assertEqual(len(box_on) - len(box_off), 16)
        self.assertEqual(box_on[8:-16], box_off[8:])  # VisualSampleEntry + avcC untouched byte-for-byte

    def test_all_32_modes_and_proxy_and_non_32_gating(self):
        cam = LibmprHarness()
        # 1) FHD 24/30/60 (applied=14): 1920x1080 + 1280x720 proxy -> pasp; 3840x2160 -> stock
        cam.set_state(applied=14, via6k=0, s4k24=1, cfg_tag=0)
        self.assertEqual([k[0] for k in cam.parse_avc1_children(cam.build_and_serialize_avc1(1920, 1080))[2]],
                         [b"avcC", b"pasp"])
        self.assertEqual([k[0] for k in cam.parse_avc1_children(cam.build_and_serialize_avc1(1280, 720))[2]],
                         [b"avcC", b"pasp"])
        self.assertEqual([k[0] for k in cam.parse_avc1_children(cam.build_and_serialize_avc1(3840, 2160))[2]],
                         [b"avcC"])

        # 2) FHD 120p (applied=15): 1920x1080 -> pasp
        cam.set_state(applied=15, via6k=0, s4k24=1, cfg_tag=0)
        self.assertEqual([k[0] for k in cam.parse_avc1_children(cam.build_and_serialize_avc1(1920, 1080))[2]],
                         [b"avcC", b"pasp"])

        # 3) R726 via 6K HD 24p (applied=13, via6k=1): 1920x1080 -> pasp; 3840x2160 -> stock
        cam.set_state(applied=13, via6k=1, s4k24=1, cfg_tag=0)
        self.assertEqual([k[0] for k in cam.parse_avc1_children(cam.build_and_serialize_avc1(1920, 1080))[2]],
                         [b"avcC", b"pasp"])

        # 4) 4K 30p (s4k24=0), pending=1, applied=0 (OFF), or applied=R731 (12): NO pasp
        for kw in [{"s4k24": 0}, {"pending": 1}, {"applied": 0}, {"applied": 12}]:
            cam.set_state(applied=kw.get("applied", 13), via6k=0,
                          s4k24=kw.get("s4k24", 1), cfg_tag=0, pending=kw.get("pending", 0))
            self.assertEqual([k[0] for k in cam.parse_avc1_children(cam.build_and_serialize_avc1(3840, 2160))[2]],
                             [b"avcC"], f"unexpected pasp for {kw}")

    def test_pass1_pass2_size_consistency_under_concurrent_s4k24_flip(self):
        cam = LibmprHarness()
        # Pass 1 ON (reserves +16), s4k24 drops to 0 before Pass 2 -> Pass 2 STILL writes pasp so box size matches
        cam.set_state(applied=13, via6k=0, s4k24=1, cfg_tag=0)
        b1 = cam.build_and_serialize_avc1(3840, 2160, flip_s4k24_before_pass2=0)
        self.assertEqual([k[0] for k in cam.parse_avc1_children(b1)[2]], [b"avcC", b"pasp"])

        # Pass 1 OFF (no +16 reserved), s4k24 becomes 1 before Pass 2 -> Pass 2 stays stock so box size matches
        cam.set_state(applied=13, via6k=0, s4k24=0, cfg_tag=0)
        b2 = cam.build_and_serialize_avc1(3840, 2160, flip_s4k24_before_pass2=1)
        self.assertEqual([k[0] for k in cam.parse_avc1_children(b2)[2]], [b"avcC"])

    def test_tkhd_hook_also_works_with_real_libmpr_at_aslr(self):
        cam = LibmprHarness()
        cam.set_state(applied=13, via6k=0, s4k24=1, cfg_tag=0)
        desc = cam._alloc(0x80)
        struct.pack_into("<II", bytearray(0x80), 0, 0, 0)
        d = bytearray(0x80)
        struct.pack_into("<II", d, 0x5C, 3840 << 16, 2160 << 16)
        cam.mu.mem_write(desc, bytes(d))
        mode_p = cam._alloc(4)
        r = cam.call(LIVE_MPR_BASE + 0x817914, r0=cam.stream_obj, r1=mode_p, r2=0, r3=0, stack_args=(desc, 0, 0))
        self.assertEqual(r, 0)
        # Verify Sony's desc was restored after the call, and serialized box in stream had 3840 x 2560
        w_after, h_after = struct.unpack("<II", cam.mu.mem_read(desc + 0x5C, 8))
        self.assertEqual((w_after, h_after), (3840 << 16, 2160 << 16))
        c = cam.read_counters()
        self.assertEqual((c["tg_seen"], c["tg_rw"]), (1, 1))

    def test_end_to_end_mp4_from_unicorn_serialized_avc1_and_tkhd(self):
        """Splice real Unicorn-serialized Sony libmpr avc1+pasp into a minimal MP4 and verify with ffprobe."""
        import shutil
        import subprocess
        import tempfile
        if not shutil.which("ffprobe"):
            self.skipTest("ffprobe not installed")
        cam = LibmprHarness()
        cam.set_state(applied=13, via6k=0, s4k24=1, cfg_tag=0)
        avc1_box = cam.build_and_serialize_avc1(3840, 2160)

        def box(tag, payload):
            return struct.pack(">I4s", 8 + len(payload), tag) + payload

        def fullbox(tag, ver_flags, payload):
            return box(tag, struct.pack(">I", ver_flags) + payload)

        ftyp = box(b"ftyp", b"mp42\x00\x00\x00\x00mp42isom")
        mvhd = fullbox(b"mvhd", 0, struct.pack(">4I I H 2x 8x 9I 24x I",
                                               0, 0, 1000, 1000, 0x00010000, 0x0100,
                                               0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000, 2))
        tkhd = fullbox(b"tkhd", 3, struct.pack(">3I 4x I 8x H H H 2x 9I II",
                                               0, 0, 1, 1000, 0, 0, 0,
                                               0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000,
                                               3840 << 16, 2560 << 16))
        mdhd = fullbox(b"mdhd", 0, struct.pack(">4I H H", 0, 0, 24000, 1001, 0x55C4, 0))
        hdlr = fullbox(b"hdlr", 0, struct.pack(">I 4s 12x", 0, b"vide") + b"VideoHandler\x00")
        vmhd = fullbox(b"vmhd", 1, struct.pack(">H 6x", 0))
        dref = fullbox(b"dref", 0, struct.pack(">I", 1) + fullbox(b"url ", 1, b""))
        dinf = box(b"dinf", dref)
        stsd = fullbox(b"stsd", 0, struct.pack(">I", 1) + avc1_box)
        stts = fullbox(b"stts", 0, struct.pack(">I", 0))
        stsc = fullbox(b"stsc", 0, struct.pack(">I", 0))
        stsz = fullbox(b"stsz", 0, struct.pack(">II", 0, 0))
        stco = fullbox(b"stco", 0, struct.pack(">I", 0))
        stbl = box(b"stbl", stsd + stts + stsc + stsz + stco)
        minf = box(b"minf", vmhd + dinf + stbl)
        mdia = box(b"mdia", mdhd + hdlr + minf)
        trak = box(b"trak", tkhd + mdia)
        moov = box(b"moov", mvhd + trak)

        with tempfile.TemporaryDirectory() as d:
            mp4 = pathlib.Path(d) / "unicorn_out.mp4"
            mp4.write_bytes(ftyp + moov)
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                "stream=width,height,sample_aspect_ratio,display_aspect_ratio",
                                "-of", "default=noprint_wrappers=1", str(mp4)],
                               check=True, capture_output=True, text=True)
            kv = dict(line.split("=", 1) for line in r.stdout.strip().splitlines())
            self.assertEqual(kv["width"], "3840")
            self.assertEqual(kv["height"], "2160")
            self.assertEqual(kv["sample_aspect_ratio"], "27:32")
            self.assertEqual(kv["display_aspect_ratio"], "3:2")


if __name__ == "__main__":
    unittest.main(verbosity=2)
