#!/usr/bin/env python3
"""Unicorn + binary format tests for ModsControl.mod & updated core.bin (MlModsApi)."""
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
MOD = HERE / "build" / "ModsControl.mod"
CORE = HERE / "build" / "core.bin"
SYMS_JSON = HERE / "build" / "symbols.json"
LIBOBJ = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib") + "/libObj.so")

LIBOBJ_REF = 0x062c0000
LIBOBJ_DELTA = 0x01000000
LIBOBJ_RUN = LIBOBJ_REF + LIBOBJ_DELTA

TC_REF = 0x0567a000
TC_DELTA = 0x00200000
TC_CAVE_RUN = 0x0567c800 + TC_DELTA

MOD_BASE = 0x54000000
CORE_BASE = 0x54400000
STACK_TOP = 0x54800000
SHIM_PAGE = 0x54900000
GFXENG_ADDR = 0x55000000
CANVAS_ADDR = 0x55010000
EV_MGR_ADDR = 0x55020000
EV_OBJ_ADDR = 0x55021000
EV_VT_TARGET = 0x55022000
PRH_MMAP_BASE = 0x56000000

SENT_RET = 0x540ff000
SENT_CONT = 0x540ff100
SENT_SKIP = 0x540ff180
SENT_SWALLOW = 0x540ff200
SENT_SWALLOW_QUIET = 0x540ff240
SENT_WS_CONT = 0x540ff300
SENT_WS_SKIP = 0x540ff340

STUB_GET_INST = 0x55030001
STUB_GET_CANVAS = 0x55030011
STUB_SET_SCISSOR = 0x55030021
STUB_BEGIN_SCENE = 0x55030031
STUB_END_SCENE = 0x55030041
STUB_FILL_RECT = 0x55030051
STUB_FULL_REDRAW = 0x55030061
STUB_EV_DISPATCH = 0x55030071

# Fake MlModsApi stubs in Python (for testing UI independently of real core syscalls)
STUB_MAPI_COUNT = 0x55030101
STUB_MAPI_INFO = 0x55030111
STUB_MAPI_SUB_INFO = 0x55030121
STUB_MAPI_SUB_OPT = 0x55030131
STUB_MAPI_TOGGLE = 0x55030141
STUB_MAPI_SET_SUB = 0x55030151
STUB_MAPI_ACTION = 0x55030161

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
KEY_S1_LOCK_PRESS = 0x15010022
KEY_S1_ALT1_PRESS = 0x15010252
KEY_S1_PRESS = 0x15010042
KEY_S1_REL = 0x15010041
KEY_DIAL_POS_M = 0x11012002
KEY_DIAL_POS_MV = 0x11012003

MAPI_OFF = 0x100
MAPI_MAGIC = 0x4950414d
SHIM_MAGIC = 0x4853324d


def parse_smod_v2(raw: bytes):
    magic, ver, flags, name_b, csz, fnv, bss_sz, on_off, off_off, nh = struct.unpack_from("<III32sIIIIII", raw, 0)
    assert magic == 0x444F4D53 and ver == 2
    assert flags & 4, "FLAG_RELOC expected"
    assert flags & 16, "FLAG_ACTION expected"
    assert not (flags & 32)
    assert not (flags & 8)
    assert off_off == 0
    assert nh == 2
    hooks = []
    pos = 68
    for _ in range(nh):
        tgt, nbytes, fix, orig_b, tmpl_b = struct.unpack_from("<IBB2x16s16s", raw, pos)
        hooks.append((tgt, orig_b[:nbytes], tmpl_b[:nbytes], fix))
        pos += 40
    code = bytearray(raw[pos:pos + csz])
    pos += csz
    rmag, rlibs, rcnt = struct.unpack_from("<IHH", raw, pos)
    assert rmag == 0x31434C52
    pos += 8
    libs = []
    for _ in range(rlibs):
        lo, hi, lname = struct.unpack_from("<II24s", raw, pos)
        libs.append((lo, hi, lname.split(b"\0", 1)[0].decode("ascii")))
        pos += 32
    rels = struct.unpack_from(f"<{rcnt}I", raw, pos)
    pos += 4 * rcnt + 4
    assert pos == len(raw)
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


def relocate_code(info):
    code = bytearray(info["code"])
    for ent in info["rels"]:
        lib_idx = ent >> 24
        off = ent & 0xffffff
        lo, hi, name = info["libs"][lib_idx]
        v = struct.unpack_from("<I", code, off)[0]
        assert lo <= v < hi
        if name == "libObj.so":
            struct.pack_into("<I", code, off, v + LIBOBJ_DELTA)
        elif name == "libtestcmd.so":
            struct.pack_into("<I", code, off, v + TC_DELTA)
        else:
            raise AssertionError(f"unexpected lib {name}")
    return bytes(code)


def sample_mods():
    """Return 15 realistic loaded mods (including self & About & Credits) in alphabetical core.bin order."""
    def sm(name, enabled=True, err=False, flags=32, subs=None):
        return {
            "name": name, "enabled": 1 if enabled else 0, "err": 1 if err else 0,
            "flags": 4 | flags, "subs": subs or [],
        }

    hud_subs = [
        ("Cine View", 1, ["Off", "On"]),
        ("Sony Info", 1, ["Show", "Hide: Segments", "Hide: Lines", "Hide: Butterfly"]),
        ("Red Frame", 3, ["Off", "Thin", "Medium", "Thick"]),
        ("Frame Blink", 0, ["Off", "On"]),
        ("Social Guide", 0, ["Off", "1:1", "4:5", "9:16"]),
        ("Guide Area", 0, ["Auto", "16:9 video", "Open Gate 3:2"]),
        ("HDMI 4K Info+Face", 2, ["Off", "On", "Both Screens"]),
        ("Focus Frame", 1, ["Stock", "Yellow"]),
    ]
    og_subs = [
        ("Movie NR", 0, ["Stock", "Off"]),
        ("LV Desqueeze", 2, ["Off", "Centred", "Top"]),
        ("HD 120p OpenGate", 1, ["Off", "On"]),
        ("4K OpenGate", 0, ["R726", "R731", "R739", "A3rL17"]),
    ]
    xsi_subs = [
        ("Mode", 0, ["All-I", "Short GOP"]),
        ("Bitrate", 2, ["4K300M / HD200M", "200M (Safe)", "300M (All V90)"]),
    ]
    p4_subs = [
        ("4K 24p", 2, ["100M", "150M", "200M"]),
        ("HD", 1, ["100M", "194M"]),
    ]
    nr_subs = [
        ("Clean Level", 1, ["Light", "Clean", "Max"]),
        ("Shadow Detail", 1, ["Smooth", "Sharp"]),
    ]
    fc_subs = [
        ("Palette", 4, ["Off", "Rec709", "S-Log3", "Atomos", "Skin"]),
        ("Legend", 1, ["Off", "On"]),
    ]
    ac_subs = [
        ("Curve", 0, ["Arri Classic", "S-Cinetone"]),
    ]
    # Alphabetical order as sorted by core.c!
    return sorted([
        sm("  MODS Control", enabled=True, flags=16),
        sm("6K 24p/30p", enabled=True, flags=8),
        sm("About & Credits", enabled=False, flags=16),
        sm("Arri Curves", enabled=False, flags=32, subs=ac_subs),
        sm("Cinema HUD", enabled=True, flags=32 | 8, subs=hud_subs),
        sm("Cine Clean NR", enabled=True, flags=32, subs=nr_subs),
        sm("Face Track 120p", enabled=True, flags=8),
        sm("False Color", enabled=True, flags=32 | 8, subs=fc_subs),
        sm("Film Sims 3D", enabled=False, flags=16),
        sm("Full Touch Menu", enabled=True, flags=8),
        sm("Mods Tab Look", enabled=True, flags=8),
        sm("Open Gate 3:2", enabled=True, flags=32 | 8, subs=og_subs),
        sm("Pro 422 Advanced", enabled=False, flags=32, subs=p4_subs),
        sm("Recipe Lab", enabled=False, flags=16),
        sm("XAVC S-I", enabled=True, flags=32, subs=xsi_subs),
    ], key=lambda m: m["name"])


class McHarness:
    def __init__(self, with_mapi=True):
        self.raw = MOD.read_bytes()
        self.info = parse_smod_v2(self.raw)
        self.syms = json.loads(SYMS_JSON.read_text())
        self.libobj = LIBOBJ.read_bytes()
        self.mods = sample_mods()
        self.toggles = []
        self.sub_changes = []
        self.actions = []

        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc = self.uc
        uc.mem_map(MOD_BASE, 0x200000)
        uc.mem_map(STACK_TOP - 0x20000, 0x20000)
        uc.mem_map(SHIM_PAGE, 0x1000)
        uc.mem_map(TC_CAVE_RUN & ~0xfff, 0x2000)
        uc.mem_map(GFXENG_ADDR, 0x40000)
        uc.mem_map(PRH_MMAP_BASE, 0x4000)
        uc.mem_map(LIBOBJ_RUN + 0x5e0000, 0x40000)
        uc.mem_map(LIBOBJ_RUN + 0x860000, 0x10000)
        uc.mem_map(LIBOBJ_RUN + 0x12b0000, 0x80000)

        # Write real libObj.so code slices for FP checks and trampoline tests
        uc.mem_write(LIBOBJ_RUN + 0x5e0000, self.libobj[0x5e0000:0x620000])
        uc.mem_write(LIBOBJ_RUN + 0x860000, self.libobj[0x860000:0x870000])

        # Stub out API slots in our runtime mod copy
        code = bytearray(relocate_code(self.info))
        api_off = self.syms["mc_api"]
        stubs = [
            STUB_GET_INST,
            LIBOBJ_RUN + 0x5e1427,
            STUB_GET_CANVAS,
            STUB_SET_SCISSOR,
            STUB_BEGIN_SCENE,
            STUB_END_SCENE,
            STUB_FILL_RECT,
            LIBOBJ_RUN + 0x5e1321,
            LIBOBJ_RUN + 0x614ca9,
            TC_CAVE_RUN,
        ]
        for idx, val in enumerate(stubs):
            struct.pack_into("<I", code, api_off + idx * 4, val)

        # Redirect mc_ev_hook_entry and mc_ws_hook_entry resume targets to test sentinels
        hook_off = self.syms["mc_ev_hook_entry"] & ~1
        for off in range(hook_off, hook_off + 112, 4):
            w = struct.unpack_from("<I", code, off)[0]
            if w == 0x06b23fc5 + LIBOBJ_DELTA:
                struct.pack_into("<I", code, off, SENT_CONT | 1)
            elif w == 0x06b23fc9 + LIBOBJ_DELTA:
                struct.pack_into("<I", code, off, SENT_SKIP | 1)
            elif w == 0x06b24007 + LIBOBJ_DELTA:
                struct.pack_into("<I", code, off, SENT_SWALLOW | 1)
            elif w == 0x06b24027 + LIBOBJ_DELTA:
                struct.pack_into("<I", code, off, SENT_SWALLOW_QUIET | 1)
        ws_off = self.syms["mc_ws_hook_entry"] & ~1
        for off in range(ws_off, ws_off + 96, 4):
            w = struct.unpack_from("<I", code, off)[0]
            if w == 0x06ac584d + LIBOBJ_DELTA:
                struct.pack_into("<I", code, off, SENT_WS_CONT | 1)
            elif w == 0x06ac5887 + LIBOBJ_DELTA:
                struct.pack_into("<I", code, off, SENT_WS_SKIP | 1)

        uc.mem_write(MOD_BASE, bytes(code))
        self.bss = MOD_BASE + len(code)

        # Write ShimState + MlModsApi
        uc.mem_write(TC_CAVE_RUN, struct.pack("<I", SHIM_PAGE))
        uc.mem_write(SHIM_PAGE, struct.pack("<I", SHIM_MAGIC))
        if with_mapi:
            uc.mem_write(SHIM_PAGE + MAPI_OFF, struct.pack(
                "<9I",
                MAPI_MAGIC, 1,
                STUB_MAPI_COUNT, STUB_MAPI_INFO, STUB_MAPI_SUB_INFO,
                STUB_MAPI_SUB_OPT, STUB_MAPI_TOGGLE, STUB_MAPI_SET_SUB, STUB_MAPI_ACTION,
            ))

        self.pend_addr = LIBOBJ_RUN + 0x614ca8 + 0xcde788
        uc.mem_write(self.pend_addr, b"\x00")
        uc.mem_write(CANVAS_ADDR + 0x404, b"\x00")
        uc.mem_write(EV_MGR_ADDR, struct.pack("<I4xII", EV_MGR_ADDR + 0x40, EV_VT_TARGET, EV_VT_TARGET))
        uc.mem_write(EV_MGR_ADDR + 0x40, struct.pack("<4I", EV_OBJ_ADDR, 0x1111, 0x2222, 0x3333))

        self.in_scene = False
        self.fills = []
        self.full_redraws = 0
        self.mmap_used = 0
        self.open_logs = []
        self.now_ms = 1000

        uc.hook_add(UC_HOOK_INTR, self._on_svc)
        uc.hook_add(UC_HOOK_CODE, self._on_code)

    def _on_svc(self, uc, intno, _user):
        nr = uc.reg_read(UC_ARM_REG_R7)
        if nr == 192:  # mmap2
            addr = PRH_MMAP_BASE + self.mmap_used
            self.mmap_used += 0x1000
            uc.reg_write(UC_ARM_REG_R0, addr)
        elif nr == 5:  # open
            p = uc.reg_read(UC_ARM_REG_R0)
            s = uc.mem_read(p, 48).split(b"\0", 1)[0].decode("ascii", "replace")
            self.open_logs.append(s)
            uc.reg_write(UC_ARM_REG_R0, 0xffffffff)
        elif nr == 263:  # clock_gettime
            ts_ptr = uc.reg_read(UC_ARM_REG_R1)
            uc.mem_write(ts_ptr, struct.pack("<II", self.now_ms // 1000, (self.now_ms % 1000) * 1000000))
            self.now_ms += 4
            uc.reg_write(UC_ARM_REG_R0, 0)
        elif nr in (162, 0x0f0002):
            uc.reg_write(UC_ARM_REG_R0, 0)
        else:
            raise AssertionError(f"unexpected SVC {nr}")

    def _on_code(self, uc, addr, size, _user):
        a = addr | 1
        if a == STUB_GET_INST:
            uc.reg_write(UC_ARM_REG_R0, GFXENG_ADDR)
        elif a == STUB_GET_CANVAS:
            uc.reg_write(UC_ARM_REG_R0, CANVAS_ADDR)
        elif a == STUB_SET_SCISSOR:
            pass
        elif a == STUB_BEGIN_SCENE:
            self.in_scene = True
            uc.mem_write(CANVAS_ADDR + 0x404, b"\x01")
        elif a == STUB_END_SCENE:
            self.in_scene = False
            uc.mem_write(CANVAS_ADDR + 0x404, b"\x00")
        elif a == STUB_FILL_RECT:
            cv = uc.reg_read(UC_ARM_REG_R0)
            cp = uc.reg_read(UC_ARM_REG_R1)
            rp = uc.reg_read(UC_ARM_REG_R2)
            assert cv == CANVAS_ADDR
            col = struct.unpack("<4B", uc.mem_read(cp, 4))
            rect = struct.unpack("<2h2H", uc.mem_read(rp, 8))
            self.fills.append((col, rect))
        elif a == LIBOBJ_RUN + 0x5e1321:
            self.full_redraws += 1
        elif a in (SENT_CONT | 1, SENT_SKIP | 1, SENT_SWALLOW | 1, SENT_SWALLOW_QUIET | 1, SENT_WS_CONT | 1, SENT_WS_SKIP | 1):
            uc.emu_stop()
            return
        elif a == EV_VT_TARGET + 1:
            pass
        elif a == STUB_MAPI_COUNT:
            uc.reg_write(UC_ARM_REG_R0, len(self.mods))
        elif a == STUB_MAPI_INFO:
            i = uc.reg_read(UC_ARM_REG_R0)
            p_name = uc.reg_read(UC_ARM_REG_R1)
            p_out4 = uc.reg_read(UC_ARM_REG_R2)
            if i >= len(self.mods):
                uc.reg_write(UC_ARM_REG_R0, 0)
            else:
                m = self.mods[i]
                nb = m["name"].encode("ascii")[:31].ljust(32, b"\0")
                uc.mem_write(p_name, nb)
                uc.mem_write(p_out4, struct.pack("<4B", m["enabled"], m["err"], m["flags"], len(m["subs"])))
                uc.reg_write(UC_ARM_REG_R0, 1)
        elif a == STUB_MAPI_SUB_INFO:
            i = uc.reg_read(UC_ARM_REG_R0)
            si = uc.reg_read(UC_ARM_REG_R1)
            p_lbl = uc.reg_read(UC_ARM_REG_R2)
            p_out2 = uc.reg_read(UC_ARM_REG_R3)
            p_val = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_ARM_REG_SP), 4))[0]
            if i >= len(self.mods) or si >= len(self.mods[i]["subs"]):
                uc.reg_write(UC_ARM_REG_R0, 0)
            else:
                lbl, cur, opts = self.mods[i]["subs"][si]
                uc.mem_write(p_lbl, lbl.encode("ascii")[:23].ljust(24, b"\0"))
                uc.mem_write(p_out2, struct.pack("<2B", cur, len(opts)))
                uc.mem_write(p_val, opts[cur].encode("ascii")[:17].ljust(18, b"\0"))
                uc.reg_write(UC_ARM_REG_R0, 1)
        elif a == STUB_MAPI_TOGGLE:
            i = uc.reg_read(UC_ARM_REG_R0)
            self.mods[i]["enabled"] ^= 1
            self.toggles.append((self.mods[i]["name"], self.mods[i]["enabled"]))
            uc.reg_write(UC_ARM_REG_R0, self.mods[i]["enabled"])
        elif a == STUB_MAPI_SET_SUB:
            i = uc.reg_read(UC_ARM_REG_R0)
            si = uc.reg_read(UC_ARM_REG_R1)
            val = uc.reg_read(UC_ARM_REG_R2)
            lbl, _, opts = self.mods[i]["subs"][si]
            self.mods[i]["subs"][si] = (lbl, val, opts)
            self.sub_changes.append((self.mods[i]["name"], lbl, opts[val]))
            uc.reg_write(UC_ARM_REG_R0, val)
        elif a == STUB_MAPI_ACTION:
            i = uc.reg_read(UC_ARM_REG_R0)
            self.actions.append(self.mods[i]["name"])
            uc.reg_write(UC_ARM_REG_R0, 1)
        else:
            return
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def call(self, off, r0=0, r1=0, r2=0):
        self.uc.reg_write(UC_ARM_REG_CPSR, 0x30)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        self.uc.reg_write(UC_ARM_REG_R0, r0)
        self.uc.reg_write(UC_ARM_REG_R1, r1)
        self.uc.reg_write(UC_ARM_REG_R2, r2)
        self.uc.emu_start(MOD_BASE + off, SENT_RET, count=300000)
        return self.uc.reg_read(UC_ARM_REG_R0)

    def push_key(self, ev_id, r8_cat=1):
        ev_addr = EV_MGR_ADDR + 0x100
        self.uc.mem_write(ev_addr, struct.pack("<II", 0, ev_id))
        self.uc.reg_write(UC_ARM_REG_CPSR, 0x30)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        self.uc.reg_write(UC_ARM_REG_R4, EV_MGR_ADDR)
        self.uc.reg_write(UC_ARM_REG_R5, ev_addr)
        self.uc.reg_write(UC_ARM_REG_R6, 1)
        self.uc.reg_write(UC_ARM_REG_R8, r8_cat)
        self.uc.emu_start(MOD_BASE + self.syms["mc_ev_hook_entry"], 0x540ffff0, count=80000)
        pc = self.uc.reg_read(UC_ARM_REG_PC) & ~1
        out_id = struct.unpack("<I", self.uc.mem_read(ev_addr + 4, 4))[0]
        return pc, out_id

    def render_hub(self):
        self.fills.clear()
        hub = struct.unpack("<I", self.uc.mem_read(GFXENG_ADDR + 0x22c, 4))[0]
        assert hub & 1
        self.uc.reg_write(UC_ARM_REG_CPSR, 0x30)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        self.uc.emu_start(hub, SENT_RET, count=400000)
        assert not self.in_scene
        return list(self.fills)

    def ws_render_step(self, ws_ptr=GFXENG_ADDR + 0x74):
        self.uc.reg_write(UC_ARM_REG_CPSR, 0x30)
        self.uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        self.uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        self.uc.reg_write(UC_ARM_REG_R0, ws_ptr)
        self.uc.emu_start(MOD_BASE + self.syms["mc_ws_hook_entry"], 0x540ffff0, count=80000)
        pc = self.uc.reg_read(UC_ARM_REG_PC) & ~1
        r4 = self.uc.reg_read(UC_ARM_REG_R4)
        r5 = self.uc.reg_read(UC_ARM_REG_R5)
        r7 = self.uc.reg_read(UC_ARM_REG_R7)
        sp = self.uc.reg_read(UC_ARM_REG_SP)
        return pc, r4, r5, r7, sp

    def read_state(self):
        # magic, pend, gfxeng, mode_evt (4xI), then 24 bytes of flags
        vals = struct.unpack_from("<4I24B", self.uc.mem_read(self.bss, 40), 0)
        return {
            "magic": vals[0], "pend": vals[1], "pr_ok": vals[4], "redraw_ok": vals[5],
            "pr_in_chain": vals[6], "api_ok": vals[7], "open": vals[8], "focus": vals[9],
            "about_open": vals[10], "about_page": vals[11], "tab": vals[12], "ins_row": vals[13],
            "guide_open": vals[24],
        }


class TestModsControl(unittest.TestCase):
    def test_01_header_hooks_and_real_libobj_bytes(self):
        raw = MOD.read_bytes()
        info = parse_smod_v2(raw)
        self.assertEqual(info["name"], "  MODS Control")
        tgt, orig, _, _ = info["hooks"][0]
        self.assertEqual(tgt, 0x06b23fb8)
        self.assertEqual(len(orig), 12)
        self.assertEqual(orig.hex(), "b8f1010f04d122682946e368")
        # Non-overlapping with RecipeLab (88..94), FilmSims3D (9c..a8), AboutCredits (ac..b8)
        self.assertGreaterEqual(tgt, 0x06b23fb8)
        libobj = LIBOBJ.read_bytes()
        off = tgt - LIBOBJ_REF
        self.assertEqual(libobj[off:off + 12], orig)

        tgt_ws, orig_ws, _, _ = info["hooks"][1]
        self.assertEqual(tgt_ws, 0x06ac5842)
        self.assertEqual(len(orig_ws), 10)
        self.assertEqual(orig_ws.hex(), "b0b582b000af04463946")
        off_ws = tgt_ws - LIBOBJ_REF
        self.assertEqual(libobj[off_ws:off_ws + 10], orig_ws)

        # Confirm updated core.bin has valid MLCR header and zero relocs issues
        core_raw = CORE.read_bytes()
        cmagic, cver, csz, cfnv, cinit = struct.unpack_from("<5I", core_raw, 0)
        self.assertEqual(cmagic, 0x52434C4D)
        self.assertEqual(cver, 2)
        self.assertEqual(cinit, 1)
        self.assertEqual(20 + csz, len(core_raw))

    def test_02_core_bin_ml_mods_api_in_unicorn(self):
        """Boot real compiled core.bin in Unicorn, check ShimState + MlModsApi functions live."""
        core_raw = CORE.read_bytes()
        _, _, csz, _, cinit = struct.unpack_from("<5I", core_raw, 0)
        core_code = core_raw[20:]

        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.mem_map(CORE_BASE, 0x10000)
        uc.mem_map(STACK_TOP - 0x10000, 0x10000)
        uc.mem_map(SHIM_PAGE, 0x1000)
        uc.mem_map(0x05662000, 0x2000)    # MLV2_REF_SHIM_ADDR (0x05662800) used by core.bin
        uc.mem_map(0x16073000, 0x2000)    # MLV2_V1_ANCHOR
        uc.mem_map(0x41000000, 0x40000)   # mmap pool for core Ctx
        # Fake live libObj.so (+0x00815a00 page) at real A7M3 camera base (0x06615000)
        libobj_live = 0x06615000
        mtl_page = (libobj_live + 0x00815a00) & ~0xfff
        uc.mem_map(mtl_page, 0x1000)
        uc.mem_write(libobj_live + 0x00815a00, b"\x00\x00\x00\x00")
        maps_blob = f"{libobj_live:08x}-{libobj_live + 0x1200000:08x} r-xp 00000000 fc:0f 26693      /usr/lib/libObj.so\n".encode("ascii")

        uc.mem_write(CORE_BASE, core_code)
        uc.mem_write(0x05662800, struct.pack("<I", SHIM_PAGE))
        uc.mem_write(SHIM_PAGE, struct.pack("<I", SHIM_MAGIC))

        mmap_cur = [0x41000000]

        mock_code = b"\x70\x47\x00\xbf"  # bx lr; nop
        mock_blob = b"\x00" * 68 + mock_code
        fnv = 0x811c9dc5
        for b in mock_code:
            fnv = ((fnv ^ b) * 0x01000193) & 0xffffffff
        fds = {}

        def on_svc(u, intno, _):
            nr = u.reg_read(UC_ARM_REG_R7)
            if nr == 192:  # mmap2
                ln = (u.reg_read(UC_ARM_REG_R1) + 0xfff) & ~0xfff
                a = mmap_cur[0]
                mmap_cur[0] += ln
                u.reg_write(UC_ARM_REG_R0, a)
            elif nr == 5:  # open
                p = u.mem_read(u.reg_read(UC_ARM_REG_R0), 32).split(b"\0", 1)[0]
                if p == b"/mock/ch.mod":
                    fds[7] = [0, mock_blob]
                    u.reg_write(UC_ARM_REG_R0, 7)
                elif p == b"/proc/self/maps":
                    fds[8] = [0, maps_blob]
                    u.reg_write(UC_ARM_REG_R0, 8)
                else:
                    u.reg_write(UC_ARM_REG_R0, 0xffffffff)
            elif nr == 19:  # lseek
                fd = u.reg_read(UC_ARM_REG_R0)
                if fd in fds:
                    fds[fd][0] = u.reg_read(UC_ARM_REG_R1)
                    u.reg_write(UC_ARM_REG_R0, fds[fd][0])
                else:
                    u.reg_write(UC_ARM_REG_R0, 0xffffffff)
            elif nr == 3:  # read
                fd, buf, ln = u.reg_read(UC_ARM_REG_R0), u.reg_read(UC_ARM_REG_R1), u.reg_read(UC_ARM_REG_R2)
                if fd in fds:
                    pos, blob_d = fds[fd]
                    chunk = blob_d[pos:pos + ln]
                    u.mem_write(buf, chunk)
                    fds[fd][0] = pos + len(chunk)
                    u.reg_write(UC_ARM_REG_R0, len(chunk))
                else:
                    u.reg_write(UC_ARM_REG_R0, 0xffffffff)
            elif nr == 6:  # close
                fds.pop(u.reg_read(UC_ARM_REG_R0), None)
                u.reg_write(UC_ARM_REG_R0, 0)
            elif nr in (125, 0x0f0002):
                u.reg_write(UC_ARM_REG_R0, 0)
            else:
                u.reg_write(UC_ARM_REG_R0, 0)

        uc.hook_add(UC_HOOK_INTR, on_svc)

        # Call core_init(SHIM_PAGE) (zeroing ~82 KiB Ctx takes ~400k instructions)
        uc.reg_write(UC_ARM_REG_CPSR, 0x30)
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, SHIM_PAGE)
        uc.emu_start(CORE_BASE + cinit, SENT_RET, count=2000000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 0)

        magic, ver, fn_cnt, fn_info, fn_sub, fn_opt, fn_tgl, fn_set, fn_act = struct.unpack(
            "<9I", uc.mem_read(SHIM_PAGE + MAPI_OFF, 36)
        )
        self.assertEqual(magic, MAPI_MAGIC)
        self.assertEqual(ver, 1)
        self.assertTrue(all(f & 1 for f in (fn_cnt, fn_info, fn_sub, fn_opt, fn_tgl, fn_set, fn_act)))

        # Call mapi_count() -> 0 on empty Ctx
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.emu_start(fn_cnt, SENT_RET, count=50000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 0)

        # Inject mod_count = 1 with SMNU + DANGLING c->last_menu = 0xDEAD0000 (unmapped!),
        # proving mapi_toggle() and mapi_set_sub() never dereference closed Sony Menu widgets.
        ctx_ptr = struct.unpack("<I", uc.mem_read(SHIM_PAGE + 16, 4))[0]
        self.assertGreaterEqual(ctx_ptr, 0x41000000)

        uc.mem_write(ctx_ptr + 8, struct.pack("<I", 1))              # c->mod_count = 1
        uc.mem_write(ctx_ptr + 0x20, struct.pack("<I", 0xDEAD0000))    # c->last_menu = UNMAPPED!
        mod0 = ctx_ptr + 0x528                                         # &c->mods[0]
        uc.mem_write(mod0, b"Open Gate 3:2\x00")
        mod_code = 0x41030000
        uc.mem_write(mod_code + 0x40, b"\x70\x47\x00\xbf")             # bx lr; nop at +0x40 (Thumb +0x41)
        uc.mem_write(mod0 + 0xac, struct.pack("<4B", 2, 1, 0, 32))     # kind=2 (V2), enabled=1, invalid=0, flags=SUBMENU
        uc.mem_write(mod0 + 0xb0, struct.pack("<4B", 0, 1, 0, 0))      # hook_count=0, present=1
        uc.mem_write(mod0 + 0xb4, struct.pack("<2I", 0, 0x100))        # code_size=0 (no munmap), extra_size=0x100
        uc.mem_write(mod0 + 0xbc, struct.pack("<2I", mod_code, 0x1000))# addr, map_size
        uc.mem_write(mod0 + 0xc4, struct.pack("<3I", mod_code + 0x100, 0x41, 0x41)) # state_addr, on_off, off_off
        uc.mem_write(mod0 + 0x214, struct.pack("<B", 1))               # sub_count = 1
        uc.mem_write(mod0 + 0x218, b"\x00" * 8)                        # sub_vals[0] = 0
        uc.mem_write(mod0 + 0x220, struct.pack("<I", 0x41))            # sub_cfg_off = 0x41
        uc.mem_write(mod0 + 0x224, struct.pack("<2B", 3, 0))           # sub_items[0].opt_count = 3, default = 0
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_R1, SHIM_PAGE + 0x400)
        uc.reg_write(UC_ARM_REG_R2, SHIM_PAGE + 0x440)
        uc.emu_start(fn_info, SENT_RET, count=50000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 1)
        self.assertEqual(uc.mem_read(SHIM_PAGE + 0x400, 13), b"Open Gate 3:2")

        # mapi_set_sub(0, 0, 2) with dangling c->last_menu=0xDEAD0000 MUST NOT crash!
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_R1, 0)
        uc.reg_write(UC_ARM_REG_R2, 2)
        uc.emu_start(fn_set, SENT_RET, count=100000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 2)

        # mapi_toggle(0) OFF with dangling c->last_menu=0xDEAD0000 MUST NOT crash!
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.emu_start(fn_tgl, SENT_RET, count=100000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 0)

        # Verify Cinema HUD wiring in core.bin via real load_code() + enable_loaded():
        # toggling ON sets Cine View [0]=1 & Sony Info [1]=1; changing either keeps the pair wired.
        uc.mem_write(mod0, b"Cinema HUD\x00".ljust(32, b"\x00"))
        uc.mem_write(mod0 + 32, b"/mock/ch.mod\x00".ljust(112, b"\x00"))
        uc.mem_write(mod0 + 0xa8, struct.pack("<I", fnv))
        uc.mem_write(mod0 + 0xac, struct.pack("<4B", 2, 0, 0, 32))   # enabled=0 -> real load_code ON
        uc.mem_write(mod0 + 0xb4, struct.pack("<2I", 4, 0x100))      # code_size=4
        uc.mem_write(mod0 + 0xbc, struct.pack("<2I", 0, 0))
        uc.mem_write(mod0 + 0xc4, struct.pack("<4I", 0, 1, 1, 68))   # on_off=1, off_off=1, data_off=68
        uc.mem_write(mod0 + 0x214, struct.pack("<B", 2))             # sub_count = 2
        uc.mem_write(mod0 + 0x218, b"\x00\x00" + b"\x00" * 6)        # stale [0]=0 (Off), [1]=0 (Show)
        uc.mem_write(mod0 + 0x220, struct.pack("<I", 0))             # sub_cfg_off=0 (Thumb bx lr at +1 handled cleanly)
        uc.mem_write(mod0 + 0x224, struct.pack("<2B", 2, 1))         # Cine View opt_count=2
        uc.mem_write(mod0 + 0x2ac, struct.pack("<2B", 4, 1))         # Sony Info opt_count=4
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.emu_start(fn_tgl, SENT_RET, count=200000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 1)
        self.assertEqual(tuple(uc.mem_read(mod0 + 0x218, 2)), (1, 1))
        ch_addr = struct.unpack("<I", uc.mem_read(mod0 + 0xbc, 4))[0]
        self.assertEqual(tuple(uc.mem_read(ch_addr + 4, 2)), (1, 1)) # synced into mod BSS too!
        # Turning Cine View [0] Off automatically restores Sony Info [1] = Show (0)
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_R1, 0)
        uc.reg_write(UC_ARM_REG_R2, 0)
        uc.emu_start(fn_set, SENT_RET, count=100000)
        self.assertEqual(tuple(uc.mem_read(mod0 + 0x218, 2)), (0, 0))
        # Setting Sony Info [1] to Hide: Butterfly (3) automatically re-enables Cine View [0] = On (1)
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, 0)
        uc.reg_write(UC_ARM_REG_R1, 1)
        uc.reg_write(UC_ARM_REG_R2, 3)
        uc.emu_start(fn_set, SENT_RET, count=100000)
        self.assertEqual(tuple(uc.mem_read(mod0 + 0x218, 2)), (1, 3))
        # Re-toggling Cinema HUD OFF -> ON preserves Hide: Butterfly (3) while keeping Cine View On (1)
        for _ in range(2):
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
            uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.emu_start(fn_tgl, SENT_RET, count=200000)
        self.assertEqual(tuple(uc.mem_read(mod0 + 0x218, 2)), (1, 3))

        # Verify ModsTabLook icon detection in node_resid_prop (c->vtable[32]):
        # returns 0 without hook, and 0x020cc012/19/1a once ModsTabLook hook is installed at libObj + 0x008159fe.
        fn_resid = struct.unpack("<I", uc.mem_read(ctx_ptr + 0x24 + 32 * 4, 4))[0]
        tab_node = ctx_ptr + 0x164
        out_res = SHIM_PAGE + 0x480
        uc.mem_write(out_res, b"\x00\x00\x00\x00")
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
        uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
        uc.reg_write(UC_ARM_REG_R0, tab_node)
        uc.reg_write(UC_ARM_REG_R1, 29)
        uc.reg_write(UC_ARM_REG_R2, out_res)
        uc.emu_start(fn_resid, SENT_RET, count=50000)
        self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 0)

        uc.mem_write(libobj_live + 0x00815a00, struct.pack("<I", 0xf000f8df))
        for prop, exp_res in ((29, 0x020cc012), (30, 0x020cc019), (31, 0x020cc01a)):
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP)
            uc.reg_write(UC_ARM_REG_LR, SENT_RET | 1)
            uc.reg_write(UC_ARM_REG_R0, tab_node)
            uc.reg_write(UC_ARM_REG_R1, prop)
            uc.reg_write(UC_ARM_REG_R2, out_res)
            uc.emu_start(fn_resid, SENT_RET, count=50000)
            self.assertEqual(uc.reg_read(UC_ARM_REG_R0), 1)
            self.assertEqual(struct.unpack("<I", uc.mem_read(out_res, 4))[0], exp_res)

    def test_03_fail_closed_without_mapi(self):
        h = McHarness(with_mapi=False)
        h.call(h.syms["mc_life"], 1)
        st = h.read_state()
        self.assertEqual(st["api_ok"], 0)
        self.assertEqual(st["open"], 0)
        self.assertEqual(st["pr_in_chain"], 0)

    def test_burst_splits_expensive_calls(self):
        h = McHarness(with_mapi=True)
        h.call(h.syms["mc_life"], 1)
        h.push_key(KEY_CORE_MENU_POST)
        for _ in range(5):
            h.render_hub()
        for _ in range(3):
            h.push_key(KEY_ENTER_PRESS)
            h.push_key(KEY_ENTER_REL)
        h.render_hub()
        self.assertEqual(len(h.toggles), 1)
        h.render_hub()
        self.assertEqual(len(h.toggles), 2)
        self.assertEqual(h.toggles[0][0], h.toggles[1][0])
        self.assertNotEqual(h.toggles[0][1], h.toggles[1][1])

    def test_04_dashboard_tabs_inspector_about_and_rect_budget(self):
        h = McHarness(with_mapi=True)
        h.call(h.syms["mc_life"], 1)
        st = h.read_state()
        self.assertEqual((st["pr_ok"], st["redraw_ok"], st["api_ok"], st["open"]), (1, 1, 1, 1))
        self.assertEqual(st["tab"], 0)

        # Slot 7 in PRH1 is occupied (slots 0..6 remain free)
        hub = struct.unpack("<I", h.uc.mem_read(GFXENG_ADDR + 0x22c, 4))[0]
        slots = struct.unpack("<8I", h.uc.mem_read((hub & ~0xfff) + 8, 32))
        self.assertTrue(slots[7] != 0 and all(slots[k] == 0 for k in range(7)))

        # First core menu post gets retagged to KEY_MENU_EVENT and lets hook pass
        pc, ev_out = h.push_key(KEY_CORE_MENU_POST)
        self.assertEqual((pc, ev_out), (SENT_CONT, KEY_MENU_EVENT))
        for _ in range(5):
            fills_boot = h.render_hub()
        self.assertGreater(len(fills_boot), 100)
        self.assertLessEqual(len(fills_boot), 880, f"Tab 1 rects too high: {len(fills_boot)}")

        # Tab 1 shows 4 visible rows + scrollbar; scrolling down to row 5 ("Face Track 120p") updates scroll cleanly
        for _ in range(5):
            self.assertEqual(h.push_key(KEY_DOWN_PRESS)[0], SENT_SWALLOW)
            self.assertEqual(h.push_key(KEY_DOWN_REL)[0], SENT_SWALLOW_QUIET)
        fills_scroll = h.render_hub()
        self.assertLessEqual(len(fills_scroll), 880)
        # Back up to row 1 ("6K 24p/30p") -> SET opens Screen 2 (Power + inline guide!), second SET toggles it!
        for _ in range(4):
            self.assertEqual(h.push_key(KEY_UP_PRESS)[0], SENT_SWALLOW)
            self.assertEqual(h.push_key(KEY_UP_REL)[0], SENT_SWALLOW_QUIET)
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        fills_6k = h.render_hub()
        self.assertLessEqual(len(fills_6k), 880, f"6K screen rects too high: {len(fills_6k)}")
        self.assertEqual(h.read_state()["focus"], 1)
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        h.render_hub()
        self.assertEqual(h.toggles[-1], ("6K 24p/30p", 0))
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_SWALLOW)
        h.render_hub()
        self.assertEqual(h.read_state()["focus"], 0)

        # Back to row 0 ("Open Gate 3:2") -> SET enters Screen 2, check Guide row & toggle POWER!
        self.assertEqual(h.push_key(KEY_UP_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_UP_REL)[0], SENT_SWALLOW_QUIET)
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        fills_og_focus = h.render_hub()
        self.assertLessEqual(len(fills_og_focus), 880, f"Open Gate inspector rects too high: {len(fills_og_focus)}")
        self.assertEqual(h.read_state()["focus"], 1)
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        h.render_hub()
        self.assertEqual(h.toggles[-1], ("Open Gate 3:2", 0))
        # Open Gate has Power + 4 options + Guide row (idx 5): press DOWN 5x -> SET opens Screen 3 Guide!
        for _ in range(5):
            h.push_key(KEY_DOWN_PRESS); h.push_key(KEY_DOWN_REL)
        h.push_key(KEY_ENTER_PRESS); h.push_key(KEY_ENTER_REL)
        fills_og_guide = h.render_hub()
        self.assertLessEqual(len(fills_og_guide), 880)
        self.assertEqual(h.read_state()["guide_open"], 1)
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        h.render_hub()
        self.assertEqual(h.read_state()["guide_open"], 0)
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_SWALLOW)
        h.render_hub()
        self.assertEqual(h.read_state()["focus"], 0)

        # Switch to Tab 2 (2 MON): Cinema HUD -> SET enters Inspector (focus=1)
        h.push_key(KEY_RIGHT_PRESS)
        h.push_key(KEY_RIGHT_REL)
        h.render_hub()
        self.assertEqual(h.read_state()["tab"], 1)
        h.push_key(KEY_ENTER_PRESS)
        h.push_key(KEY_ENTER_REL)
        h.render_hub()
        self.assertEqual(h.read_state()["focus"], 1)

        # DOWN 3x selects option 2 ("Red Frame" = Thick, below Cine View & Sony Info) -> LEFT cycles to Medium!
        for _ in range(3):
            h.push_key(KEY_DOWN_PRESS)
            h.push_key(KEY_DOWN_REL)
        h.push_key(KEY_LEFT_PRESS)
        h.push_key(KEY_LEFT_REL)
        fills_mon = h.render_hub()
        self.assertLessEqual(len(fills_mon), 880)
        self.assertEqual(h.sub_changes[-1], ("Cinema HUD", "Red Frame", "Medium"))

        # Navigate down 4x to option 6 ("HDMI 4K Info+Face", triggers inspector page 2/2) -> renders cleanly
        for _ in range(4):
            h.push_key(KEY_DOWN_PRESS)
            h.push_key(KEY_DOWN_REL)
        fills_p2 = h.render_hub()
        self.assertLessEqual(len(fills_p2), 880)
        self.assertEqual(h.read_state()["ins_row"], 7)

        # MENU inside focus=1 returns cleanly to focus=0 (swallowed, keeps dashboard open)
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_SWALLOW)
        h.render_hub()
        self.assertEqual((h.read_state()["open"], h.read_state()["focus"]), (1, 0))

        # Tab 3 (3 COL): Film Sims 3D -> SET closes dashboard cleanly & invokes api->action!
        h.push_key(KEY_RIGHT_PRESS)
        h.push_key(KEY_RIGHT_REL)
        h.render_hub()
        self.assertEqual(h.read_state()["tab"], 2)
        h.push_key(KEY_ENTER_PRESS)
        h.push_key(KEY_ENTER_REL)
        h.render_hub()
        self.assertEqual(h.read_state()["open"], 0)
        self.assertEqual(h.actions, ["Film Sims 3D"])

        # Re-open -> Tab 4 (4 SYS) -> About & Credits row -> built-in 5-page About viewer
        h.call(h.syms["mc_life"], 1)
        h.push_key(KEY_CORE_MENU_POST)
        for _ in range(5):
            h.render_hub()
        for _ in range(3):
            h.push_key(KEY_RIGHT_PRESS)
            h.push_key(KEY_RIGHT_REL)
        for _ in range(2):
            h.push_key(KEY_DOWN_PRESS)
            h.push_key(KEY_DOWN_REL)
        h.push_key(KEY_ENTER_PRESS)
        h.push_key(KEY_ENTER_REL)
        fills_ab = h.render_hub()
        self.assertLessEqual(len(fills_ab), 880)
        self.assertEqual((h.read_state()["about_open"], h.read_state()["about_page"]), (1, 0))

        # Check all 8 About pages stay <= 880 rects
        for p in range(1, 8):
            h.push_key(KEY_RIGHT_PRESS)
            h.push_key(KEY_RIGHT_REL)
            fp = h.render_hub()
            self.assertLessEqual(len(fp), 880, f"About page {p + 1} rects too high: {len(fp)}")
        # Wrap around cleanly (7 -> 0 -> 1)
        for _ in range(2):
            h.push_key(KEY_RIGHT_PRESS)
            h.push_key(KEY_RIGHT_REL)
        h.render_hub()
        self.assertEqual(h.read_state()["about_page"], 1)
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_SWALLOW)
        h.render_hub()
        self.assertEqual((h.read_state()["about_open"], h.read_state()["open"]), (0, 1))
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_CONT)
        self.assertEqual(h.read_state()["open"], 0)

        # Verify r8=3 dispatch path in EventManager::push trampoline hits SENT_SKIP cleanly
        self.assertEqual(h.push_key(KEY_ENTER_PRESS, r8_cat=3)[0], SENT_SKIP)

        # Verify release swallow returns SENT_SWALLOW_QUIET (0x06b24027) & HOLD coalescing avoids overshoot
        h.call(h.syms["mc_life"], 1)
        self.assertEqual(h.push_key(KEY_CORE_MENU_POST)[0], SENT_CONT)
        h.render_hub()
        self.assertEqual(h.read_state()["tab"], 0)
        self.assertEqual(h.push_key(KEY_DOWN_PRESS)[0], SENT_SWALLOW)
        # Redundant HOLD while DOWN press is still unrendered in ring -> coalesced quietly!
        self.assertEqual(h.push_key(KEY_DOWN_HOLD)[0], SENT_SWALLOW_QUIET)
        self.assertEqual(h.push_key(KEY_DOWN_REL)[0], SENT_SWALLOW_QUIET)
        h.render_hub()
        # Only 1 DOWN step applied (0 -> 1, not 2!)
        tab0_sel = h.uc.mem_read(h.bss + 48, 1)[0]
        self.assertEqual(tab0_sel, 1)
        # First HOLD on an empty ring does enqueue and trigger wakeup notify!
        self.assertEqual(h.push_key(KEY_DOWN_HOLD)[0], SENT_SWALLOW)
        h.render_hub()
        self.assertEqual(h.uc.mem_read(h.bss + 48, 1)[0], 2)
        self.assertEqual(h.push_key(KEY_DOWN_REL)[0], SENT_SWALLOW_QUIET)
        # Tracked release swallow returns SENT_SWALLOW_QUIET
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        h.render_hub()
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_SWALLOW)  # back from S2 -> S1
        h.render_hub()
        self.assertEqual(h.push_key(KEY_MENU_EVENT)[0], SENT_CONT)     # exit dashboard
        h.render_hub()
        self.assertIn("/tmp_bt/mods/mods_control.log", h.open_logs)

        # Half-shutter press (KEY_S1_LOCK_PRESS 0x15010022 + KEY_S1_ALT1_PRESS + KEY_S1_PRESS) exits dashboard immediately!
        for s1_ev in (KEY_S1_LOCK_PRESS, KEY_S1_ALT1_PRESS, KEY_S1_PRESS):
            h.call(h.syms["mc_life"], 1)
            self.assertEqual(h.push_key(KEY_CORE_MENU_POST)[0], SENT_CONT)
            fills = h.render_hub()
            self.assertEqual(fills[0][1], (0, 0, 640, 480))  # opaque full-screen backdrop
            self.assertEqual(h.read_state()["open"], 1)
            # While open & ready, WidgetSystem::render is skipped (0x06ac5887 with r5 == 0)
            pc, r4, r5, r7, sp = h.ws_render_step()
            self.assertEqual((pc, r4, r5, r7, sp), (SENT_WS_SKIP, GFXENG_ADDR + 0x74, 0, STACK_TOP - 24, STACK_TOP - 24))

            # Clear simulated pend byte, then press half-shutter S1
            h.uc.mem_write(h.pend_addr, b"\x00")
            self.assertEqual(h.push_key(s1_ev)[0], SENT_CONT)
            self.assertEqual(h.read_state()["open"], 0)
            self.assertEqual(h.uc.mem_read(h.pend_addr, 1)[0], 1)

            # While closing/closed, WidgetSystem::render continues normally (0x06ac584d)
            pc, r4, _, r7, sp = h.ws_render_step()
            self.assertEqual((pc, r4, r7, sp), (SENT_WS_CONT, GFXENG_ADDR + 0x74, STACK_TOP - 24, STACK_TOP - 24))

            # Exit triggers CLR_RENDERS = 4 consecutive full-screen *pend=1 flushes
            for _ in range(4):
                h.uc.mem_write(h.pend_addr, b"\x00")
                h.render_hub()
                self.assertEqual(h.uc.mem_read(h.pend_addr, 1)[0], 1)
            # 5th render stops re-triggering *pend (0 idle wakeups)
            h.uc.mem_write(h.pend_addr, b"\x00")
            h.render_hub()
            self.assertEqual(h.uc.mem_read(h.pend_addr, 1)[0], 0)
            self.assertEqual(h.push_key(KEY_S1_REL)[0], SENT_CONT)

        # Half-shutter KEY_TACT_LOCK (0x15010022) also exits cleanly from Screen 2 Mod Settings!
        h.call(h.syms["mc_life"], 1)
        self.assertEqual(h.push_key(KEY_CORE_MENU_POST)[0], SENT_CONT)
        h.render_hub()
        self.assertEqual(h.push_key(KEY_ENTER_PRESS)[0], SENT_SWALLOW)
        self.assertEqual(h.push_key(KEY_ENTER_REL)[0], SENT_SWALLOW_QUIET)
        h.render_hub()
        self.assertEqual(h.read_state()["focus"], 1)
        self.assertEqual(h.push_key(KEY_S1_LOCK_PRESS)[0], SENT_CONT)
        self.assertEqual((h.read_state()["open"], h.read_state()["focus"]), (0, 0))
        h.render_hub()


if __name__ == "__main__":
    unittest.main(verbosity=2)
