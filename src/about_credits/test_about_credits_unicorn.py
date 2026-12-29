#!/usr/bin/env python3
"""Unicorn + binary format tests for AboutCredits.mod (ACTION + RLC1 + PRH1 GPU Privacy-Notice modal)."""
import os
import json
import pathlib
import struct
import unittest
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_INTR, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_CPSR,
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_SP,
)

HERE = pathlib.Path(__file__).resolve().parent
MOD = HERE / "build" / "AboutCredits.mod"
SYMS_JSON = HERE / "build" / "symbols.json"
LIBOBJ = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib") + "/libObj.so")

LIBOBJ_REF = 0x062c0000
ASLR_DELTA = 0x01000000  # test runtime ASLR shift (+16 MiB)
LIBOBJ_RUN = LIBOBJ_REF + ASLR_DELTA

MOD_BASE = 0x54000000
STACK_TOP = 0x54800000
GFXENG_ADDR = 0x55000000
CANVAS_ADDR = 0x55010000
EV_MGR_ADDR = 0x55020000
EV_OBJ_ADDR = 0x55021000
EV_VT_TARGET = 0x55022000
PRH_MMAP_BASE = 0x56000000

SENT_RET = 0x540ff000
SENT_RESUME = 0x540ff100
SENT_SWALLOW = 0x540ff200
STUB_GET_INST = 0x55030001
STUB_GET_CANVAS = 0x55030011
STUB_SET_SCISSOR = 0x55030021
STUB_BEGIN_SCENE = 0x55030031
STUB_END_SCENE = 0x55030041
STUB_FILL_RECT = 0x55030051
STUB_FULL_REDRAW = 0x55030061
STUB_EV_DISPATCH = 0x55030071

KEY_ENTER_PRESS = 0x15010062
KEY_ENTER_REL = 0x15010061
KEY_UP_PRESS = 0x15010072
KEY_UP_REL = 0x15010071
KEY_DOWN_PRESS = 0x15010082
KEY_DOWN_HOLD = 0x15010084
KEY_DOWN_REL = 0x15010081
KEY_RIGHT_PRESS = 0x15010092
KEY_RIGHT_REL = 0x15010091
KEY_LEFT_PRESS = 0x150100a2
KEY_LEFT_REL = 0x150100a1
KEY_MENU_EVENT = 0x15010112
KEY_CORE_MENU_POST = 0x15010102
KEY_DIAL_POS_M = 0x11012002
KEY_DIAL_POS_MV = 0x11012003


def parse_smod_v2(raw: bytes):
    magic, ver, flags, name_b, csz, fnv, bss_sz, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
    assert magic == 0x444F4D53 and ver == 2
    assert flags & 4, "FLAG_RELOC expected"
    assert flags & 16, "FLAG_ACTION expected"
    assert not (flags & 32), "privacy notice must not be SMNU"
    assert not (flags & 8), "action modal must not auto-open on boot"
    assert off_off == 0, "ACTION without off_off so repeated clicks call on(1)"
    assert nh == 1
    hooks = []
    pos = 68
    for _ in range(nh):
        tgt, nbytes, fix, orig_b, tmpl_b = struct.unpack_from("<IBB2x16s16s", raw, pos)
        hooks.append((tgt, orig_b[:nbytes], tmpl_b[:nbytes], fix))
        pos += 40
    code = bytearray(raw[pos:pos + csz])
    pos += csz
    rmag, rlibs, rcnt = struct.unpack_from("<IHH", raw, pos)
    assert rmag == 0x31434C52  # "RLC1"
    pos += 8
    libs = []
    for _ in range(rlibs):
        lo, hi, lname = struct.unpack_from("<II24s", raw, pos)
        libs.append((lo, hi, lname.split(b"\0", 1)[0].decode("ascii")))
        pos += 32
    rels = struct.unpack_from(f"<{rcnt}I", raw, pos)
    pos += 4 * rcnt
    pos += 4  # fnv
    assert pos == len(raw), f"trailing bytes: {len(raw) - pos}"
    return {
        "name": name_b.split(b"\0", 1)[0].decode("ascii"),
        "flags": flags,
        "hooks": hooks,
        "code": code,
        "bss_sz": bss_sz,
        "on_off": on_off,
        "libs": libs,
        "rels": rels,
    }


def relocate_code(info, delta):
    code = bytearray(info["code"])
    for ent in info["rels"]:
        lib_idx = ent >> 24
        off = ent & 0xffffff
        lo, hi, name = info["libs"][lib_idx]
        assert name == "libObj.so"
        v = struct.unpack_from("<I", code, off)[0]
        assert lo <= v < hi
        struct.pack_into("<I", code, off, v + delta)
    return bytes(code)


class TestAboutCredits(unittest.TestCase):
    def test_01_header_hooks_and_real_firmware_bytes(self):
        raw = MOD.read_bytes()
        info = parse_smod_v2(raw)
        self.assertEqual(info["name"], "About & Credits")
        tgt, orig, tmpl, fix = info["hooks"][0]
        self.assertEqual(tgt, 0x06b23fac)
        self.assertEqual(len(orig), 12)
        self.assertEqual(orig.hex(), "2268a368294652f828009847")
        # Must not overlap RecipeLab (0x06b23f88..94) or FilmSims3D (0x06b23f9c..a8)
        self.assertGreaterEqual(tgt, 0x06b23fa8)

        libobj = LIBOBJ.read_bytes()
        off = tgt - LIBOBJ_REF
        self.assertEqual(libobj[off:off + 12], orig, "stock bytes mismatch in real FW 4.04 libObj.so")

    def _setup_uc(self, bad_fp=False):
        raw = MOD.read_bytes()
        info = parse_smod_v2(raw)
        syms = json.loads(SYMS_JSON.read_text())
        code = bytearray(relocate_code(info, ASLR_DELTA))

        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x10000, 0x10000)
        uc.mem_map(0x55000000, 0x100000)
        uc.mem_map(PRH_MMAP_BASE, 0x10000)
        # Map libObj code regions + pending byte at +0x12f3430 (ASLR shifted)
        uc.mem_map(LIBOBJ_RUN + 0x5e0000, 0x40000)
        uc.mem_map(LIBOBJ_RUN + 0x860000, 0x10000)
        uc.mem_map(LIBOBJ_RUN + 0x12f0000, 0x10000)

        libobj = LIBOBJ.read_bytes()
        for start, size in [(0x5e0000, 0x40000), (0x860000, 0x10000)]:
            uc.mem_write(LIBOBJ_RUN + start, libobj[start:start + size])

        # Copy full_redraw (32B), postRender (16B), pend reader (48B), render (36B) match stock;
        # optionally corrupt postRender byte 0 to verify fail-closed guard.
        if bad_fp:
            uc.mem_write(LIBOBJ_RUN + 0x5e1426, b"\x00\x00")

        # Patch runtime hook at relocated 0x06b23fac + ASLR_DELTA (like mlv2_core)
        tgt, _, tmpl, fix = info["hooks"][0]
        patched_tmpl = bytearray(tmpl)
        entry_off = struct.unpack_from("<I", patched_tmpl, fix)[0]
        struct.pack_into("<I", patched_tmpl, fix, MOD_BASE + entry_off)
        uc.mem_write(tgt + ASLR_DELTA, bytes(patched_tmpl))

        # Stop hooks at exact Sony resume & swallow continuation sites
        for stop_pc in (LIBOBJ_RUN + 0x863fb8, LIBOBJ_RUN + 0x864026):
            uc.hook_add(UC_HOOK_CODE, lambda u, _a, _sz, _d: u.emu_stop(), begin=stop_pc, end=stop_pc + 2)

        uc.mem_write(MOD_BASE, bytes(code))
        bss = MOD_BASE + len(code)
        uc.mem_write(bss, b"\x00" * info["bss_sz"])

        # Wire about_obj_api[0, 2, 3, 4, 5, 6, 7] -> stubs (leaving [1] and [8] pointing to real FW fingerprints!)
        # Write actual Thumb `bx lr` (0x4770) at each stub so UC_HOOK_CODE never mutates PC.
        api_off = syms["about_obj_api"]
        stubs = {0: STUB_GET_INST, 2: STUB_GET_CANVAS, 3: STUB_SET_SCISSOR,
                 4: STUB_BEGIN_SCENE, 5: STUB_END_SCENE, 6: STUB_FILL_RECT, 7: STUB_FULL_REDRAW}
        for idx, stub in stubs.items():
            uc.mem_write(MOD_BASE + api_off + idx * 4, struct.pack("<I", stub))
            uc.mem_write(stub & ~1, b"\x70\x47")
        uc.mem_write(STUB_EV_DISPATCH & ~1, b"\x70\x47")

        # Setup EventManager object at EV_MGR_ADDR: [0]=vt_array, [8]=dispatch_fn
        uc.mem_write(EV_MGR_ADDR, struct.pack("<III", EV_MGR_ADDR + 0x40, 0, STUB_EV_DISPATCH))
        uc.mem_write(EV_MGR_ADDR + 0x40 + 4, struct.pack("<I", EV_VT_TARGET))

        log = {"syscalls": [], "scenes": [], "rects": [], "redraws": 0, "dispatches": [], "next_mmap": PRH_MMAP_BASE}
        state = {"in_scene": 0}

        def on_intr(u, intno, _):
            nr = u.reg_read(UC_ARM_REG_R7)
            log["syscalls"].append(nr)
            if nr == 192:  # mmap2 -> return PRH_MMAP_BASE
                addr = log["next_mmap"]
                log["next_mmap"] += 0x1000
                u.reg_write(UC_ARM_REG_R0, addr)
            elif nr == 0x0f0002 or nr == 162:  # cacheflush / nanosleep
                u.reg_write(UC_ARM_REG_R0, 0)
            elif nr == 5:  # open("/tmp_bt/mods/about_credits.log", ...) -> -2 (ENOENT/stub in Unicorn)
                u.reg_write(UC_ARM_REG_R0, 0xfffffffe)
            else:
                raise AssertionError(f"Unexpected syscall {nr}")

        def on_code(u, addr, size, _):
            a = addr | 1
            if a == STUB_GET_INST:
                u.reg_write(UC_ARM_REG_R0, GFXENG_ADDR)
            elif a == STUB_GET_CANVAS:
                uc.mem_write(CANVAS_ADDR + 0x404, bytes([state["in_scene"]]))
                u.reg_write(UC_ARM_REG_R0, CANVAS_ADDR)
            elif a == STUB_BEGIN_SCENE:
                log["scenes"].append(("begin", u.reg_read(UC_ARM_REG_R0)))
            elif a == STUB_END_SCENE:
                log["scenes"].append(("end",))
            elif a == STUB_FILL_RECT:
                cptr = u.reg_read(UC_ARM_REG_R1)
                rptr = u.reg_read(UC_ARM_REG_R2)
                col = uc.mem_read(cptr, 4)
                rx, ry, rw, rh = struct.unpack("<hhHH", uc.mem_read(rptr, 8))
                log["rects"].append((rx, ry, rw, rh, tuple(col)))
            elif a == STUB_FULL_REDRAW:
                log["redraws"] += 1
            elif a == STUB_EV_DISPATCH:
                log["dispatches"].append((
                    u.reg_read(UC_ARM_REG_R0),
                    u.reg_read(UC_ARM_REG_R1),
                    struct.unpack("<I", uc.mem_read(EV_OBJ_ADDR + 4, 4))[0],
                ))

        uc.hook_add(UC_HOOK_INTR, on_intr)
        for saddr in (STUB_GET_INST, STUB_GET_CANVAS, STUB_SET_SCISSOR, STUB_BEGIN_SCENE,
                      STUB_END_SCENE, STUB_FILL_RECT, STUB_FULL_REDRAW, STUB_EV_DISPATCH):
            uc.hook_add(UC_HOOK_CODE, on_code, begin=saddr & ~1, end=(saddr & ~1) + 2)

        return uc, info, syms, bss, log, state

    def test_02_bad_fingerprint_fails_closed(self):
        uc, info, _, bss, log, _ = self._setup_uc(bad_fp=True)
        uc.reg_write(UC_ARM_REG_R0, 1)
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.emu_start(MOD_BASE + (info["on_off"] & ~1) | 1, SENT_RET, count=50000)
        self.assertEqual(struct.unpack("<I", uc.mem_read(GFXENG_ADDR + 0x22c, 4))[0], 0)
        self.assertEqual(log["syscalls"], [5], "logs ab_fp and fails closed without mmap2")

    def test_03_full_lifecycle_pages_nav_and_close(self):
        uc, info, syms, bss, log, state = self._setup_uc(bad_fp=False)
        pend_addr = LIBOBJ_RUN + 0x12f3430

        def call_on(val):
            uc.reg_write(UC_ARM_REG_R0, val)
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
            uc.emu_start(MOD_BASE + (info["on_off"] & ~1) | 1, SENT_RET, count=100000)

        def call_post_render():
            hub_cb = struct.unpack("<I", uc.mem_read(GFXENG_ADDR + 0x22c, 4))[0]
            self.assertNotEqual(hub_cb, 0)
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
            uc.emu_start(hub_cb, SENT_RET, count=400000)

        def push_event(ev_id):
            uc.mem_write(EV_OBJ_ADDR, struct.pack("<IIII", 0, ev_id, 0, 0))
            uc.reg_write(UC_ARM_REG_R4, EV_MGR_ADDR)
            uc.reg_write(UC_ARM_REG_R5, EV_OBJ_ADDR)
            uc.reg_write(UC_ARM_REG_R6, 0x1234)
            uc.reg_write(UC_ARM_REG_R8, 1)
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
            # Run until resume or swallow site in libObj
            uc.emu_start(LIBOBJ_RUN + 0x863fac | 1, 0, count=100000)
            pc = uc.reg_read(UC_ARM_REG_PC) & ~1
            # Verify r4..r6, r8 preserved intact for Sony's continuation
            self.assertEqual(uc.reg_read(UC_ARM_REG_R4), EV_MGR_ADDR)
            self.assertEqual(uc.reg_read(UC_ARM_REG_R5), EV_OBJ_ADDR)
            self.assertEqual(uc.reg_read(UC_ARM_REG_R6), 0x1234)
            self.assertEqual(uc.reg_read(UC_ARM_REG_R8), 1)
            if pc == (LIBOBJ_RUN + 0x863fb8):
                return "pass"
            if pc == (LIBOBJ_RUN + 0x864026):
                return "swallow"
            raise AssertionError(f"Unexpected hook exit PC {pc:#x}")

        # 1. Select About & Credits in MENU -> creates PRH1 hub, sets open=1, pend=1
        call_on(1)
        self.assertEqual(uc.mem_read(PRH_MMAP_BASE, 4), b"PRH1")
        self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1)
        uc.mem_write(pend_addr, b"\x00")
        self.assertEqual(log["syscalls"], [5, 192, 0x0f0002, 5])
        log["syscalls"].clear()

        # While waiting for post_menu_key(), postRender holds off drawing frame 1
        call_post_render()
        self.assertEqual(log["rects"], [])

        # core.c posts KEY_CORE_MENU_POST -> retags to KEY_MENU_EVENT and passes through to close MENU
        ev_syscalls_before = len(log["syscalls"])
        self.assertEqual(push_event(KEY_CORE_MENU_POST), "pass")
        self.assertEqual(len(log["syscalls"]), ev_syscalls_before, "ZERO syscalls inside about_ev_push")
        self.assertEqual(log["dispatches"][-1], (EV_VT_TARGET, EV_OBJ_ADDR, KEY_MENU_EVENT))
        self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1, "*pend must be set on MENU close")
        uc.mem_write(pend_addr, b"\x00")

        # Initial Sony dial-position announcement (0x11012002) after MENU close must NOT dismiss modal!
        self.assertEqual(push_event(KEY_DIAL_POS_M), "pass")
        self.assertEqual(len(log["syscalls"]), ev_syscalls_before, "ZERO syscalls inside about_ev_push")

        # 2. Draw all 5 pages & verify *pend=1 is set immediately on every DOWN / HOLD / RIGHT press!
        page_rects = []
        for expected_page in range(5):
            log["rects"].clear()
            log["scenes"].clear()
            call_post_render()
            n_rects = len(log["rects"])
            page_rects.append(n_rects)
            self.assertGreater(n_rects, 400)
            self.assertLessEqual(n_rects, 800, f"Page {expected_page+1} used {n_rects} > 800 rects")
            self.assertEqual(log["scenes"], [("begin", 0), ("end",)])
            uc.mem_write(pend_addr, b"\x00")
            key = KEY_DOWN_HOLD if expected_page == 2 else KEY_DOWN_PRESS
            self.assertEqual(push_event(key), "swallow")
            self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1, "page scroll MUST set *pend=1 immediately!")
            self.assertEqual(push_event(KEY_DOWN_REL), "swallow")
        self.assertEqual(len(page_rects), 5)

        # DOWN wrapped 4 -> 0; now LEFT wraps 0 -> 4 & also sets *pend=1
        uc.mem_write(pend_addr, b"\x00")
        self.assertEqual(push_event(KEY_LEFT_PRESS), "swallow")
        self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1)
        self.assertEqual(push_event(KEY_LEFT_REL), "swallow")
        log["rects"].clear()
        call_post_render()
        self.assertEqual(len(log["rects"]), page_rects[4])

        # in_scene=1 must NOT call begin_scene / end_scene
        state["in_scene"] = 1
        log["scenes"].clear()
        call_post_render()
        self.assertEqual(log["scenes"], [])
        state["in_scene"] = 0

        # 3. Close via ENTER -> swallows press+rel, closes open=0, sets *pend=1 immediately, next postRender draws nothing
        uc.mem_write(pend_addr, b"\x00")
        self.assertEqual(push_event(KEY_ENTER_PRESS), "swallow")
        self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1)
        log["rects"].clear()
        call_post_render()
        self.assertEqual(log["rects"], [])
        self.assertEqual(push_event(KEY_ENTER_REL), "swallow")
        self.assertEqual(push_event(KEY_ENTER_REL), "pass")  # unrelated ENTER_REL passes once unmasked!

        # 4. Re-open by tapping About & Credits a second time -> reuses PRH1 slot 4 (0 extra mmap2)
        log["syscalls"].clear()
        call_on(1)
        self.assertEqual(log["syscalls"], [5], "only open(log) on re-open, no extra mmap2")
        self.assertEqual(push_event(KEY_CORE_MENU_POST), "pass")
        log["rects"].clear()
        call_post_render()
        self.assertEqual(len(log["rects"]), page_rects[0])  # reset to Page 1/5

        # Different dial position (0x11012003) MUST close cleanly; next postRender sets *pend=1 and draws 0 rects
        uc.mem_write(pend_addr, b"\x00")
        self.assertEqual(push_event(KEY_DIAL_POS_M), "pass")
        self.assertEqual(push_event(KEY_DIAL_POS_MV), "pass")
        self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1)
        log["rects"].clear()
        call_post_render()
        self.assertEqual(log["rects"], [])

        # Re-open once more & close via MENU -> closes modal cleanly AND passes MENU event through to Sony!
        call_on(1)
        self.assertEqual(push_event(KEY_CORE_MENU_POST), "pass")
        uc.mem_write(pend_addr, b"\x00")
        self.assertEqual(push_event(KEY_MENU_EVENT), "pass")
        self.assertEqual(uc.mem_read(pend_addr, 1)[0], 1)
        log["rects"].clear()
        call_post_render()
        self.assertEqual(log["rects"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
