#!/usr/bin/env python3
"""Unicorn tests of the ARM build/OpenGate7M3.mod (public menu) -- the a7mods changes on top of upstream v27.
a6/a8: LV desqueeze is one av-cam branch (a8: 0x63D7B22E 03d0 -> 05d0, the LCD bar chooser; written with R726,
put back first at restore). TestSonyBars runs Sony's own bar code from av-cam with the stock and the patched byte.

Reuses the upstream test helpers (stock 4.04 image with the boot-built rows, unit tables, ArmMachine syscall
emulation) from bionz-x-research d4d4581 tests/test_opengate_7m3_mod.py. Set:
  OG_UPSTREAM_BIONZ  checkout of AlexAzarcoya97/bionz-x-research at d4d4581 (tests/, tools/research/)
  OG_KIT_HEADER, A7M3_FW_DEV, PRISM_MODS_DIR   as the upstream tests need them
Covers: R726/R731/R739/A3rL17 apply byte-exact and restore to stock; guard byte never written; lifecycle gate
(movie mode, recording, unknown isMovieRecording, Record Setting, libbackup missing) refuses with nothing written;
6K / Face Track 120p / G+0x3c lockouts; Pro 422 Advanced 4K rows held -> apply + restore without touching them;
a foreign byte next to them still refuses; OFF in movie keeps the mode held, ON+OFF in stills restores; Probe
stores nothing; cfg writes nothing; forbidden addresses never written.
"""
import json
import os
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
UP = Path(os.environ.get("OG_UPSTREAM_BIONZ", ""))
sys.path.insert(0, str(UP))
import tests.test_opengate_7m3_mod as up  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
import unicorn.arm_const as A  # noqa: E402

_UP_PARSE = up.parse_mod


def parse_mod_any(blob):
    """a4: hook records (40 B each) sit between the header and the code; SMNU trailer with the two a4 items."""
    magic, ver, flags, _name, code_sz, _fnv, bss, on_off, off_off, nhooks = struct.unpack_from("<III32s6I", blob, 0)
    assert magic == 0x444F4D53 and ver == 2
    hooks = []
    for i in range(nhooks):
        target, size, fix, orig, tmpl = struct.unpack_from("<IBB2x16s16s", blob, 68 + 40 * i)
        hooks.append({"target": target, "size": size, "orig": orig[:size], "tmpl": tmpl[:size],
                      "entry": struct.unpack_from("<I", tmpl, fix)[0], "fix": fix})
    c0 = 68 + 40 * nhooks
    m = {"code": blob[c0:c0 + code_sz], "bss": bss, "on": on_off, "off": off_off, "cfg": 0, "bss_off": None,
         "items": [], "has_reloc": blob.find(b"RLC1", c0 + code_sz) > 0, "hooks": hooks, "flags": flags}
    sm = blob.find(b"SMNU", c0 + code_sz)
    if sm > 0:
        _m, n_items, bss_off, cfg_off = struct.unpack_from("<IBB2xI", blob, sm)
        for i in range(n_items):
            base = sm + 12 + i * (28 + 6 * 18)
            nopts, dflt, lbl = struct.unpack_from("<BB2x24s", blob, base)
            opts = [blob[base + 28 + 18 * k: base + 28 + 18 * (k + 1)].split(b"\0", 1)[0].decode()
                    for k in range(nopts)]
            m["items"].append((lbl.split(b"\0", 1)[0].decode(), dflt, opts))
        m["cfg"], m["bss_off"] = cfg_off, bss_off
    return m


up.parse_mod = parse_mod_any       # ArmMachine looks parse_mod up in its module at call time

# a11: the boot builder copies every NTSC ROM timing row into T14 (row n at 0x64200000 + 0x78 n, pair 2 at +0x68;
# upstream QEMU saw rows 24, 25, 26 and 28 as ROM copies). The upstream image fills only the rows of its own modes:
# add row 19 (910, 1154 = ROM row 19 H2 / V2), which FHD24 writes and every other mode checks as stock.
T14_ROW19_PA = 0x04200950
# a13u: the public FHD table (HD 24p / 30p / 60p, pace 800) also writes T14 row 18 (HD 60p / 30p: 910, 1154) and the
# derived bytes of rows 18 / 19 (round(24 * 910 / 455) = 48), read on the camera by test a13t (2026-12-23).
T14_ROW18_PA, DRV18_PA, DRV19_PA = 0x042008D8, 0x0420198C, 0x042019BC
# a14z: HD 120p (mode FHD2 = LV +180): timing row 20 copies (boot-built)
T14_ROW20_PA, RT10_ROW20_PA, RT18_ROW20_PA, RT40_ROW20_PA = 0x04200960, 0x042019C8, 0x041FF0F8, 0x041FFA84
_UP_STOCK_IMAGE = up.stock_image


def stock_image_a11(sys=up.NTSC):
    img = _UP_STOCK_IMAGE(sys)
    if sys == up.NTSC:
        img[T14_ROW19_PA - up.PA0:T14_ROW19_PA - up.PA0 + 8] = struct.pack("<II", 910, 1154)
        img[T14_ROW18_PA - up.PA0:T14_ROW18_PA - up.PA0 + 8] = struct.pack("<II", 910, 1154)
        img[DRV18_PA - up.PA0] = 48
        img[DRV19_PA - up.PA0] = 48
        # a14z: the public HD 120p table (LV +180) writes boot-built timing row 20 and its side tables; every mode checks
        # them as stock. Values exactly as the camera showed them (a14t-a14y ON logs 2026-12-23: row20
        # t14=46,0,455,1320,455,1320 rt10=923,1,24 rt18=3236,00000293,02940294,2135467 rt40=the same).
        o = T14_ROW20_PA - up.PA0
        img[o:o + 16] = struct.pack("<IIII", 0x46, 0, 455, 1320)
        img[o + 0x68:o + 0x70] = struct.pack("<II", 455, 1320)
        o = RT10_ROW20_PA - up.PA0
        img[o + 0x12:o + 0x14] = struct.pack("<H", 923)
        img[o + 0x18:o + 0x1A] = struct.pack("<H", 1)
        img[o + 0x24] = 24
        for base in (RT18_ROW20_PA, RT40_ROW20_PA):
            o = base - up.PA0
            img[o + 4:o + 8] = struct.pack("<I", 3236)
            img[o + 0x10:o + 0x14] = struct.pack("<I", 0x00000293)
            img[o + 0x18:o + 0x1C] = struct.pack("<I", 0x02940294)
            img[o + 0x24:o + 0x28] = struct.pack("<I", 2135467)
    return img


up.stock_image = stock_image_a11

MOD = HERE / "build" / "OpenGate7M3.mod"
SYMS = json.loads((HERE / "build" / "symbols.json").read_text())
PA0, NTSC = up.PA0, up.NTSC
ISREC = 0x14659DB2                      # viewUnified2 at its reference base: the RLC1 word needs no bias
ISREC_FP = bytes.fromhex("80b5162200af0323bde8804071f60dbb")
ISPB = 0x1465B584                       # WrapperSettingUtil::isPlaybackOpen at the same reference base
ISPB_FP = bytes.fromhex("80b500af6df694ed40280bd003dc1028")
LB_BASE = 0x05000000                    # libbackup.so text (test layout)
LB_DSIZE, LB_READ = 0x1174, 0x1204
FP_DSIZE = bytes.fromhex("80b584b002af07f108034ff0ff32074943f8042d01320090")
FP_READ = bytes.fromhex("80b584b002af07f108034ff0ff3243f8042d04328de80300")
STILLS = ("40000000-40096000 rw-s 22a80000 00:05 2 /dev/stream\n"
          "40100000-40196000 rw-s 22b16000 00:05 2 /dev/stream\n")
GUARD_PA = 0x0433CD5E
SIXK_PA, G3C_PA = 0x03957624, 0x0433CCAC
F120 = [(0x03B2F67E, bytes([0x4F, 0xF0, 0x01, 0x00]))]
FORBIDDEN = [0x6433CCAC, 0x635D6106, 0x63957D66, 0x63957FE2, 0x63957624, 0x63689922]
MODES = {"R726": 0, "R731": 1, "R739": 2, "A3rL17": 3, "P": 4}
# a7: libObj GraphicsEngine API (reference base: the RLC1 words need no bias), the instance and anonymous pages
GETINST, POSTR = 0x068A1078, 0x068A1426
GETINST_FP = bytes.fromhex("034b044a7b4480b500af9b58186880bd")
POSTR_FP = bytes.fromhex("90f83132b0b5054600af9bb1d0f82c32")
GE = 0x21900000
ANON_BASE = 0x31000000
HUB_SLOT = 6
# Pro 422 Advanced 4K 24p 200M row (avc 6 B) -- a non-stock value inside the coordinated bytes
P4A_4K24_AVC = (0x03E34209, bytes.fromhex("7a3302010406"))


class Cam(up.ArmMachine):
    def __init__(self, img, stills=True, rec=0, isrec_fp=True, fmt=6, fps=3, backup=True, pb=0, ispb_fp=True,
                 obj_fp=True):
        super().__init__(MOD.read_bytes(), img, None)
        assert SYMS["symbols"]["__smod_bss"] == len(self.m["code"]), "bss must follow code"
        self.stills, self.rec, self.fmt, self.fps, self.backup, self.pb = stills, rec, fmt, fps, backup, pb
        self.low_mem = {}          # a11b: pages below the av-cam image (camera log area), PA -> 4096 bytes
        self.files = {}            # a11b: files other than the log written by the mod, path -> bytes
        mu = self.mu
        mu.mem_map(ISREC & ~0xFFF, 0x2000)
        mu.mem_write(ISREC, ISREC_FP if isrec_fp else b"\x70\x47" * 8)
        mu.mem_map(ISPB & ~0xFFF, 0x1000)
        mu.mem_write(ISPB, ISPB_FP if ispb_fp else b"\x70\x47" * 8)
        mu.mem_map(LB_BASE, 0x2000)
        mu.mem_write(LB_BASE + LB_DSIZE, FP_DSIZE)
        mu.mem_write(LB_BASE + LB_READ, FP_READ)
        mu.hook_add(UC_HOOK_CODE, self._isrec, begin=ISREC, end=ISREC + 1)
        mu.hook_add(UC_HOOK_CODE, self._ispb, begin=ISPB, end=ISPB + 1)
        mu.hook_add(UC_HOOK_CODE, self._bread, begin=LB_BASE + LB_READ, end=LB_BASE + LB_READ + 1)
        mu.mem_map(GETINST & ~0xFFF, 0x1000)                 # a7: getInstance + postRender fingerprints
        mu.mem_write(GETINST, GETINST_FP if obj_fp else b"\x70\x47" * 8)
        mu.mem_write(POSTR, POSTR_FP)
        mu.mem_map(GE, 0x1000)
        mu.hook_add(UC_HOOK_CODE, self._getinst, begin=GETINST, end=GETINST + 1)
        self.isrec_calls = 0
        self.ispb_calls = 0
        self.getinst_calls = 0
        self.bread = []
        self.now_ms = 5000
        self.naps = []
        self.anon = []
        self.map3_hook = None

    def _ret(self, mu, r0):
        mu.reg_write(A.UC_ARM_REG_R0, r0)
        mu.reg_write(A.UC_ARM_REG_PC, mu.reg_read(A.UC_ARM_REG_LR))

    def _isrec(self, mu, addr, size, ud):
        self.isrec_calls += 1
        self._ret(mu, self.rec)

    def _ispb(self, mu, addr, size, ud):
        self.ispb_calls += 1
        self._ret(mu, self.pb)

    def _getinst(self, mu, addr, size, ud):
        self.getinst_calls += 1
        self._ret(mu, GE)

    def _bread(self, mu, addr, size, ud):
        bid, buf = mu.reg_read(A.UC_ARM_REG_R0), mu.reg_read(A.UC_ARM_REG_R1)
        self.bread.append(bid)
        val = {0x01070C9C: self.fmt, 0x01070C9A: self.fps}.get(bid)
        if val is None:
            self._ret(mu, 0)
            return
        mu.mem_write(buf, bytes([val]))
        self._ret(mu, 1)

    def _svc(self, mu, i, ud):
        nr = mu.reg_read(A.UC_ARM_REG_R7)
        r = [mu.reg_read(x) for x in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3,
                                      A.UC_ARM_REG_R4, A.UC_ARM_REG_R5)]
        if nr == 192 and r[4] == 0xFFFFFFFF:                 # a7: the shared hub page (anonymous RWX)
            assert r[1] == 4096 and r[2] == 7 and r[3] == 0x22, r
            va = ANON_BASE + 0x1000 * len(self.anon)
            mu.mem_map(va, 0x1000)
            self.anon.append(va)
            mu.reg_write(A.UC_ARM_REG_R0, va)
            return
        if nr == 162:                                        # nanosleep: record, no time passes
            sec, nsec = struct.unpack("<ii", mu.mem_read(r[0], 8))
            self.naps.append(sec * 1000 + nsec // 1000000)
            mu.reg_write(A.UC_ARM_REG_R0, 0)
            return
        if nr == 192 and r[4] in self.fds and self.fds[r[4]][0] == "/dev/mem" and (r[5] << 12) < PA0:
            assert r[1] == 4096 and r[2] == 1 and r[3] == 1, r          # a11b: below the image: read-only maps only
            va = self.next_va
            self.next_va += 0x1000
            mu.mem_map(va, 0x1000, 1)
            mu.mem_write(va, bytes(self.low_mem.get(r[5] << 12, bytes(0x1000))))
            self.maps[va] = r[5] << 12
            self.prots.append(1)
            mu.reg_write(A.UC_ARM_REG_R0, va)
            return
        if nr == 91 and self.maps.get(r[0], PA0) < PA0:
            self.maps.pop(r[0])
            mu.mem_unmap(r[0], 0x1000)
            mu.reg_write(A.UC_ARM_REG_R0, 0)
            return
        if nr == 4 and r[0] in self.fds and self.fds[r[0]][0] in self.files:
            self.files[self.fds[r[0]][0]] += bytes(mu.mem_read(r[1], r[2]))
            mu.reg_write(A.UC_ARM_REG_R0, r[2])
            return
        if nr == 192 and r[2] == 3 and self.map3_hook:       # a test changes memory as a page is mapped for stores
            self.map3_hook(r[5] << 12)
        if nr == 263:                                        # clock_gettime(CLOCK_MONOTONIC)
            assert r[0] == 1
            mu.mem_write(r[1], struct.pack("<ii", self.now_ms // 1000, (self.now_ms % 1000) * 1000000))
            mu.reg_write(A.UC_ARM_REG_R0, 0)
            return
        if nr == 5:
            path = bytes(mu.mem_read(mu.reg_read(A.UC_ARM_REG_R0), 64)).split(b"\0", 1)[0].decode()
            if path == "/tmp_bt/mods/og_camlog.txt":
                assert r[1] == 0x241, hex(r[1])                     # O_WRONLY|O_CREAT|O_TRUNC
                fd = 3 + len(self.fds)
                while fd in self.fds:
                    fd += 1
                self.fds[fd] = [path, b"", 0]
                self.files[path] = b""
                mu.reg_write(A.UC_ARM_REG_R0, fd)
                return
            if path == "/proc/self/maps":
                txt = "00008000-00100000 r-xp 00000000 1f:00 1 /usr/bin/im.elf\n"
                if self.backup:
                    txt += f"{LB_BASE:08x}-{LB_BASE + 0x2000:08x} r-xp 00000000 1f:00 7 /usr/lib/libbackup.so\n"
                if self.stills:
                    txt += STILLS
                txt += "4a000000-4a096000 rw-s fe33a000 00:05 3 /dev/mem\n"
                fd = 3 + len(self.fds)
                while fd in self.fds:
                    fd += 1
                self.fds[fd] = [path, txt.encode(), 0]
                mu.reg_write(A.UC_ARM_REG_R0, fd)
                return
        super()._svc(mu, i, ud)

    @property
    def bss_va(self):
        return up.MOD_BASE + len(self.m["code"])

    def tick(self, dt=250):
        """One postRender call of the hub slot (render thread): og_tick_cb, dt ms after the last one."""
        self.now_ms += dt
        mu = self.mu
        mu.reg_write(A.UC_ARM_REG_SP, up.STACK)
        mu.reg_write(A.UC_ARM_REG_LR, up.STOP | 1)
        self.log = b""
        mu.emu_start((up.MOD_BASE + (SYMS["symbols"]["og_tick_cb"] & ~1)) | 1, up.STOP, count=400_000_000)
        return self.log.decode()

    def rp(self):
        raw = bytes(self.mu.mem_read(self.bss_va, 256))
        ge, tick_ms, ticks, checks, fixed = struct.unpack_from("<IIIHH", raw, 200)
        lock, live, pb_prev, rp_state, nlog = raw[216:221]
        return {"ge": ge, "ticks": ticks, "checks": checks, "fixed": fixed, "lock": lock, "live": live,
                "pb_prev": pb_prev, "state": rp_state, "nlog": nlog, "dsq_held": raw[187], "dsq_want": raw[221],
                "applied": raw[16],
                "pending": raw[25],
                "sig": struct.unpack_from("<I", raw, 228)[0], "res": raw[232], "auto_stop": raw[234],
                "au_n": struct.unpack_from("<H", raw, 236)[0]}

    def hub(self):
        cur = struct.unpack("<I", self.mu.mem_read(GE + 0x22C, 4))[0]
        if not cur:
            return None, []
        page = cur & ~0xFFF
        return cur, list(struct.unpack("<8I", self.mu.mem_read(page + 8, 32)))


def cfg(mode):
    return (MODES[mode], 0, 0, 0)


def writes_outside(img_before, img_after, allowed):
    return [PA0 + i for i in range(len(img_before)) if img_before[i] != img_after[i] and PA0 + i not in allowed]


DSQ_PA = 0x03D7B22E                     # a8: av-cam 0x63D7B22E beq (03d0 stock, 05d0 desqueeze)
DSQ_STOCK, DSQ_PATCH = b"\x03\xd0", b"\x05\xd0"
TOP_PA = 0x03A6E92A                     # a9: av-cam 0x63A6E92A, 3:2 centred -> top code (two halfwords)
TOP_STOCK, TOP_PATCH = bytes.fromhex("3bd1408a"), bytes.fromhex("12d03ae0")


def unit_bytes(mode, dsq=False):
    s = set()
    for u in up.units_of(mode, NTSC):
        s.update(range(u["pa"], u["pa"] + u["width"]))
    if dsq:
        s.update((DSQ_PA, DSQ_PA + 1))
        s.update(range(TOP_PA, TOP_PA + 4))
    return s


def expected(mode, dsq=None):
    """Image after apply. dsq: None = the public default for R726 (menu byte 0 = LV Desqueeze Top), True = top
    (both sites), "centred" = the a8 branch alone, False = both stock."""
    img = up.stock_image()
    for u in up.units_of(mode, NTSC):
        o = u["pa"] - PA0
        img[o:o + u["width"]] = u["target"].to_bytes(u["width"], "little")
    lay = ("top" if mode == "R726" else None) if dsq is None else ("top" if dsq is True else (dsq or None))
    if lay:
        img[DSQ_PA - PA0:DSQ_PA - PA0 + 2] = DSQ_PATCH
    if lay == "top":
        img[TOP_PA - PA0:TOP_PA - PA0 + 4] = TOP_PATCH
    return img


class TestOpenGateA7Mods(unittest.TestCase):
    def test_header_and_menu(self):
        blob = MOD.read_bytes()
        m = up.parse_mod(blob)
        # a4: R726 only (no Mode item); two options, both On by default; cfg[0] / cfg[1] at bss + 4
        self.assertEqual(m["items"], [("LV Desqueeze", 0, ["Top", "Centred", "Off"]), ("3/2 File Tag", 0, ["On", "Off"])])
        self.assertEqual(m["bss_off"], 4)
        self.assertEqual(m["cfg"], SYMS["symbols"]["og_cfg"])
        self.assertTrue(struct.unpack_from("<I", blob, 8)[0] & 32)       # FLAG_SUBMENU
        self.assertTrue(m["has_reloc"])
        self.assertNotIn(b"og_test_build", MOD.read_bytes())

    def test_tables_never_touch_forbidden(self):
        units = up.inputs()[2]["units"]
        for f in FORBIDDEN:
            pa = f - 0x60000000
            for u in units:
                self.assertFalse(u["pa"] < pa + 4 and pa < u["pa"] + u["width"], f"{f:#x}")

    def test_modes_apply_restore_exact_guard_untouched(self):
        # a3: whatever is in the old menu byte (R726, R731, R739, A3rL17, Probe, out of range), R726 is applied.
        for sel in (0, 1, 2, 3, 4, 0xff):
            mode, nbytes = "R726", 409
            with self.subTest(sel=sel):
                img = up.stock_image()
                vm = Cam(img)
                log = vm.run(vm.m["on"], (sel, 0, 0, 0))
                self.assertIn(" apply mode=R726 ", log)
                self.assertIn(" gate stills_views=3 playback=closed rec=no gate=ok (photo)", log)
                self.assertIn(" setting=4k24", log)
                self.assertIn(" lockout sixk=stock f120=stock g3c=00 guard_ro=00", log)
                self.assertIn(f"final_rb=ok units={len(up.units_of(mode, NTSC))} bytes={nbytes}", log)
                self.assertIn(" st=ok", log)
                self.assertNotIn(" guard=", log.split("final_rb")[0].split("apply mode")[1])
                lay = {0: True, 1: "centred"}.get(sel, False)   # public build: cfg[0] = LV Desqueeze Top|Centred|Off
                want = expected(mode, dsq=lay)
                self.assertIn({0: " dsq=top:written(top)", 1: " dsq=centred:written(centred)"}.get(
                    sel, " dsq=off:already(stock)"), log)
                self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
                self.assertEqual(img[GUARD_PA - PA0], up.stock_image()[GUARD_PA - PA0])
                self.assertEqual(vm.max_live, 1)
                log = vm.run(vm.m["off"], cfg(mode), reason=0)
                self.assertIn(f"units restored={len(up.units_of(mode, NTSC))} stock=0 skipped=0 err=0", log)
                self.assertIn(" dsq=written(stock)" if sel in (0, 1) else " dsq=already(stock)", log)
                self.assertIn(" st=off", log)
                self.assertTrue(img == up.stock_image())

    def _refused(self, want, **kw):
        img = up.stock_image()
        for pa, b in kw.pop("poke", []):
            img[pa - PA0:pa - PA0 + len(b)] = b
        snap = bytes(img)
        vm = Cam(img, **kw)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(want, log)
        self.assertIn("nothing_written", log)
        self.assertEqual(bytes(img), snap)
        return log, vm

    def test_gate_movie_mode(self):
        log, vm = self._refused("st=refused_not_stills", stills=False)
        self.assertIn("stills_views=0", log)

    def test_gate_recording(self):
        self._refused("st=refused_recording", rec=1)

    def test_gate_unknown_isrec(self):
        log, vm = self._refused("st=refused_recording", isrec_fp=False)
        self.assertIn("rec=unknown_fp", log)
        self.assertEqual(vm.isrec_calls, 0)

    def test_gate_record_setting(self):
        for fmt, fps in ((6, 2), (6, 0), (6, 4)):   # a13u: XAVC S HD 24p / 30p / 60p are FHD; a14z: HD 120p is FHD120
            with self.subTest(fmt=fmt, fps=fps):
                self._refused("st=refused_record_setting", fmt=fmt, fps=fps)

    def test_gate_libbackup_missing(self):
        self._refused("st=refused_setting_unreadable", backup=False)

    def test_lockout_6k(self):
        self._refused("st=refused_6k_on", poke=[(SIXK_PA, b"\x00\xbf\x00\xbf")])

    def test_face120p_on_is_allowed(self):
        """a15c: Face Track 120p ON no longer refuses (no shared byte); its sites are read, logged, never written."""
        img = up.stock_image()
        for pa, b in F120:
            img[pa - PA0:pa - PA0 + len(b)] = b
        vm = Cam(img)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(" lockout sixk=stock f120=on g3c=00", log)
        self.assertIn(" st=ok", log)
        self.assertNotIn("refused", log)
        want = expected("R726")
        for pa, b in F120:
            want[pa - PA0:pa - PA0 + len(b)] = b
        self.assertTrue(img == want)

    def test_lockout_g3c(self):
        self._refused("st=refused_g3c", poke=[(G3C_PA, b"\x01")])

    def test_pro422_4k_rows_coordinated(self):
        img = up.stock_image()
        pa, b = P4A_4K24_AVC
        img[pa - PA0:pa - PA0 + len(b)] = b
        before = bytes(img)
        vm = Cam(img)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(" coord p4a_bytes=36 nonstock=", log)
        self.assertNotIn("nonstock=0", log)
        self.assertIn("xdirty=0", log)
        self.assertIn(" st=ok", log)
        self.assertEqual(writes_outside(before, img, unit_bytes("R726", dsq=True)), [])
        self.assertEqual(bytes(img[pa - PA0:pa - PA0 + len(b)]), b)
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn(" st=off", log)
        self.assertEqual(bytes(img), before)

    def test_foreign_byte_next_to_pro422_rows_refuses(self):
        pa, b = P4A_4K24_AVC
        self._refused("xdirty=1 st=refused_not_stock", poke=[(pa, b), (pa + 6, b"\xee")])

    def test_off_in_movie_keeps_held_then_stills_restores(self):
        img = up.stock_image()
        vm = Cam(img)
        self.assertIn(" st=ok", vm.run(vm.m["on"], cfg("R726")))
        applied = bytes(img)
        vm.stills = False
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn("st=refused_not_stills", log)
        self.assertEqual(bytes(img), applied)
        vm.stills = True
        self.assertIn("ok_unchanged", vm.run(vm.m["on"], cfg("R726")))
        self.assertIn(" st=off", vm.run(vm.m["off"], cfg("R726"), reason=0))
        self.assertTrue(img == up.stock_image())

    def test_no_probe_in_public_and_cfg_stores_nothing(self):
        """a3: the old Probe index no longer reaches the read-only Probe: it is an R726 ON, so it passes the gate
        (here: movie shooting while recording: refused, nothing written). og_cfg (unreachable without a submenu) still writes nothing."""
        img = up.stock_image()
        snap = bytes(img)
        vm = Cam(img, stills=False, rec=1)
        log = vm.run(vm.m["on"], cfg("P"))
        self.assertIn(" mode=R726 ", log)
        self.assertNotIn("probe", log)
        self.assertIn("st=refused_not_stills", log)
        self.assertIn("nothing_written", log)
        self.assertEqual(vm.write_faults, [])
        self.assertEqual(bytes(img), snap)
        log = vm.run(SYMS["symbols"]["og_cfg"], cfg("R731"), reason=2)
        self.assertIn(" held=0 ", log)
        self.assertNotIn("OG_DSQ", log)                          # nothing held: a pick writes nothing
        self.assertEqual(vm.write_faults, [])
        self.assertEqual(bytes(img), snap)

    def test_playback_apply_and_restore(self):
        """Dial on Movie, Playback open (no photo views): R726 applies byte-exact and OFF in Playback restores."""
        img = up.stock_image()
        vm = Cam(img, stills=False, pb=1)
        log = vm.run(vm.m["on"], cfg("R726"))
        self.assertIn(" gate stills_views=0 playback=open rec=no gate=ok (playback)", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected("R726"))
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn("gate=ok (playback)", log)
        self.assertIn(" st=off", log)
        self.assertTrue(img == up.stock_image())

    def test_playback_while_recording_refuses(self):
        self._refused("st=refused_recording", stills=False, pb=1, rec=1)

    def test_playback_unknown_fp_refuses(self):
        log, vm = self._refused("st=refused_not_stills", stills=False, pb=1, ispb_fp=False)
        self.assertIn("playback=unknown_fp", log)
        self.assertEqual(vm.ispb_calls, 0)

    def test_movie_shooting_refuses(self):
        log, vm = self._refused("st=refused_not_stills", stills=False, pb=0)
        self.assertIn("stills_views=0 playback=closed", log)

    def test_off_with_nothing_held_needs_no_gate(self):
        img = up.stock_image()
        vm = Cam(img, stills=False, rec=1)
        log = vm.run(vm.m["off"], cfg("R726"), reason=0)
        self.assertIn(" st=off", log)
        self.assertNotIn("gate", log)
        self.assertEqual(vm.isrec_calls, 0)



# ---------------------------------------------------------------- a6: LV desqueeze branch + 3:2 file tag hook
FW_LIB = Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib"))
REF = {"libObj.so": 0x062C0000, "libmpr.so": 0x075EF000}
HOOK_LIBS = ["libObj.so", "libmpr.so", "libmpr.so"]
COL_RESUME, TKHD_RESUME = 0x06562DB2, 0x07E06920
DESC = 0x21500000
TK_STACK = 0x20800000
STACK, STOP = up.STACK, up.STOP
DSQ_CTX = bytes.fromhex("4368012b03d006d3022b0ed1")      # av-cam 0x63D7B22A, branch at +4


class HookCam(Cam):
    """Cam plus a stand-in for the libmpr serializer body the tag hook returns to (reference-layout address)."""

    def __init__(self, img, **kw):
        super().__init__(img, **kw)
        mu = self.mu
        mu.mem_map(TKHD_RESUME & ~0xFFF, 0x1000)
        mu.mem_map(COL_RESUME & ~0xFFF, 0x1000)
        mu.mem_map(DESC, 0x1000)
        mu.mem_map(TK_STACK - 0x8000, 0x10000)
        mu.hook_add(UC_HOOK_CODE, self._tkhd_body, begin=TKHD_RESUME, end=TKHD_RESUME)
        self.tk_seen = []
        self.hk = {h["target"]: h for h in self.m["hooks"]}

    @property
    def bss(self):
        return up.MOD_BASE + len(self.m["code"])

    def _tkhd_body(self, mu, addr, size, ud):
        """The tkhd serializer after its 12-byte prologue: read desc = [r7+0xf0] (first stack argument), w/h at
        desc+0x5C/+0x60 as the 4.04 code does, then its epilogue (add sp,#0xdc; pop {r4-r11,pc}), r0 = 0."""
        r7 = mu.reg_read(A.UC_ARM_REG_R7)
        desc = struct.unpack("<I", mu.mem_read(r7 + 0xF0, 4))[0]
        w, h = struct.unpack("<II", mu.mem_read(desc + 0x5C, 8))
        self.tk_seen.append((desc, w, h, mu.reg_read(A.UC_ARM_REG_R8)))
        sp = r7 - 0x10 + 0xDC
        regs = struct.unpack("<9I", mu.mem_read(sp, 36))
        for i, reg in enumerate((A.UC_ARM_REG_R4, A.UC_ARM_REG_R5, A.UC_ARM_REG_R6, A.UC_ARM_REG_R7, A.UC_ARM_REG_R8,
                                 A.UC_ARM_REG_R9, A.UC_ARM_REG_R10, A.UC_ARM_REG_R11)):
            mu.reg_write(reg, regs[i])
        mu.reg_write(A.UC_ARM_REG_SP, sp + 36)
        mu.reg_write(A.UC_ARM_REG_R0, 0)
        mu.reg_write(A.UC_ARM_REG_PC, regs[8])

    def _go(self, entry, stop, sp, regs):
        mu = self.mu
        for k, v in regs.items():
            mu.reg_write(k, v)
        mu.reg_write(A.UC_ARM_REG_SP, sp)
        mu.emu_start((up.MOD_BASE + (entry & ~1)) | 1, stop, count=2_000_000)

    def col(self, target):
        """Call the layout dispatcher hook and stop at its resume address; return the replayed registers."""
        entry_sp = STACK - 8
        self.mu.mem_write(entry_sp, struct.pack("<II", 0xCAFE5A5A, 0))
        self._go(self.hk[0x06562DA4]["entry"], COL_RESUME, entry_sp,
                 {A.UC_ARM_REG_R0: 0x21400000, A.UC_ARM_REG_R1: 0x1234, A.UC_ARM_REG_R2: 0, A.UC_ARM_REG_R3: target,
                  A.UC_ARM_REG_R4: 0x44, A.UC_ARM_REG_R5: 0x55, A.UC_ARM_REG_R7: 0x77, A.UC_ARM_REG_R8: 0x88,
                  A.UC_ARM_REG_LR: 0x06563361})
        names = ("R0", "R1", "R2", "R3", "R4", "R5", "R7", "R8", "SP")
        return {n: self.mu.reg_read(getattr(A, f"UC_ARM_REG_{n}")) for n in names}

    def tkhd(self, w, h, ver=0):
        d = bytearray(0x68)
        d[0] = ver
        struct.pack_into("<II", d, 0x5C, w << 16 if w < 0x10000 else w, h << 16 if h < 0x10000 else h)
        self.mu.mem_write(DESC, bytes(d))
        self.tk_seen = []
        entry_sp = TK_STACK - 16
        self.mu.mem_write(entry_sp, struct.pack("<III", DESC, 0xA5A5, 0x5A5A))
        callee = {A.UC_ARM_REG_R4: 0x44, A.UC_ARM_REG_R5: 0x55, A.UC_ARM_REG_R6: 0x66, A.UC_ARM_REG_R7: 0x77,
                  A.UC_ARM_REG_R8: 0x88, A.UC_ARM_REG_R9: 0x99, A.UC_ARM_REG_R10: 0xAA, A.UC_ARM_REG_R11: 0xBB}
        regs = dict(callee)
        regs.update({A.UC_ARM_REG_R0: 0x21600000, A.UC_ARM_REG_R1: 1, A.UC_ARM_REG_R2: 2, A.UC_ARM_REG_R3: 3,
                     A.UC_ARM_REG_LR: STOP | 1})
        self._go(self.hk[0x07E06914]["entry"], STOP, entry_sp, regs)
        assert {k: self.mu.reg_read(k) for k in callee} == callee, "tkhd: callee-saved registers changed"
        assert self.mu.reg_read(A.UC_ARM_REG_SP) == entry_sp, "tkhd: stack not balanced"
        after = struct.unpack("<II", self.mu.mem_read(DESC + 0x5C, 8))
        assert len(self.tk_seen) == 1, "serializer body not reached exactly once"
        assert self.tk_seen[0][0] == DESC and self.tk_seen[0][3] == 0, "replayed prologue: desc slot / r8 = 0"
        return self.tk_seen[0][1], self.tk_seen[0][2], after

    def state(self):
        raw = bytes(self.mu.mem_read(self.bss, 256))
        o = 180                                         # after saved[18][8] (struct og_state)
        lb, s4k24, dsq_st, tnlog, _sp = struct.unpack_from("<IBBBB", raw, o)
        tg = struct.unpack_from("<2I", raw, o + 8)
        lv = struct.unpack_from("<I", raw, o + 16)[0]
        return {"applied": raw[16], "lb": lb, "s4k24": s4k24, "dsq_st": dsq_st, "tg": tg, "lv": lv}


def dsq_bytes(img):
    return bytes(img[DSQ_PA - PA0:DSQ_PA - PA0 + 2])


def top_bytes(img):
    return bytes(img[TOP_PA - PA0:TOP_PA - PA0 + 4])


class TestOpenGateHooks(unittest.TestCase):
    def on(self, dsq=0, tag=0, **kw):
        img = up.stock_image()
        vm = HookCam(img, **kw)
        log = vm.run(vm.m["on"], (dsq, tag, 0, 0))
        return vm, img, log

    def test_hook_records_and_firmware_sites(self):
        blob = MOD.read_bytes()
        m = up.parse_mod(blob)
        want = {0x06562DA4: ("og_ds_col_hook", "2de9f04784b004af054688463c6a"),
                0x07E06914: ("og_tkhd_c", "2de9f04fb7b004af4ff00008"),
                0x07DFC270: ("og_avc1_c", "2de9f04fabb006af90460023")}
        self.assertEqual([h["target"] for h in m["hooks"]], list(want))
        from elftools.elf.elffile import ELFFile
        for h, lib in zip(m["hooks"], HOOK_LIBS):
            sym, orig = want[h["target"]]
            self.assertEqual(h["orig"].hex(), orig)
            self.assertEqual(h["entry"], SYMS["symbols"][sym] | 1)
            data = (FW_LIB / lib).read_bytes()
            off = h["target"] - REF[lib]
            self.assertEqual(data[off:off + h["size"]], h["orig"], f"{sym} {lib}+{off:#x}")
            self.assertEqual(data.count(h["orig"]), 1)
            self.assertLessEqual(12 if h["target"] % 4 == 0 else 10, h["size"])
            with (FW_LIB / lib).open("rb") as f:
                for sec in ELFFile(f).iter_sections():
                    if sec["sh_type"] == "SHT_REL":
                        for r in sec.iter_relocations():
                            self.assertFalse(off - 4 < r["r_offset"] < off + h["size"], f"{lib} reloc {r['r_offset']:#x}")
        for gone in ("og_ds_biz_hook", "og_ds_obj_hook"):
            self.assertNotIn(gone, SYMS["symbols"])

    def test_layout_hook_replays_prologue_and_refreshes_flag(self):
        vm, img, log = self.on()
        self.assertEqual(vm.state()["s4k24"], 1)
        r = vm.col(2)
        self.assertEqual((r["R2"], r["R3"]), (0, 2))
        self.assertEqual((r["R5"], r["R8"]), (0x21400000, 0x1234))
        self.assertEqual(r["R4"], 0xCAFE5A5A)                    # 5th argument through the replayed frame
        self.assertEqual(r["R7"], r["SP"] + 0x10)
        self.assertEqual(vm.state()["lv"], 1)
        before = bytes(img)
        vm.fps = 2                                               # Record Setting changed to 30p while ON
        vm.col(2)
        self.assertEqual(vm.state()["s4k24"], 0)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)     # 30p clip keeps 16:9
        vm.fps = 3
        vm.col(0x0D)
        self.assertEqual(vm.state()["s4k24"], 1)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2560 << 16)
        self.assertEqual(bytes(img), before)                     # the hook writes no camera memory

    def test_layout_hook_before_on_and_when_not_held(self):
        vm = HookCam(up.stock_image())
        vm.col(2)                                                # before ON: pass-through, no state
        self.assertEqual(vm.state()["lv"], 0)
        vm, img, log = self.on(stills=False)                     # ON refused: not live -> no Backup_read
        n = len(vm.bread)
        vm.col(2)
        self.assertEqual(len(vm.bread), n)

    def test_dsq_site_is_stock_av_cam_and_not_forbidden(self):
        img = up.stock_image()
        o = DSQ_PA - 4 - PA0
        self.assertEqual(bytes(img[o:o + 12]), DSQ_CTX)
        self.assertEqual(bytes(img).count(DSQ_CTX), 1)
        for f in FORBIDDEN:
            self.assertFalse(f - 0x60000000 <= DSQ_PA + 1 and DSQ_PA <= f - 0x60000000 + 3, hex(f))

    def test_dsq_on_written_with_r726_and_off_restores(self):
        vm, img, log = self.on()
        self.assertIn(" dsq=top:written(top)", log)
        self.assertEqual((dsq_bytes(img), top_bytes(img)), (DSQ_PATCH, TOP_PATCH))
        self.assertTrue(img == expected("R726", dsq=True))
        self.assertEqual(vm.state()["dsq_st"], 5)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" dsq=written(stock)", log)
        self.assertLess(log.index(" dsq=written(stock)"), log.index("units restored="))   # same restore line
        self.assertTrue(img == up.stock_image())

    def test_dsq_centred_writes_the_branch_only(self):
        vm, img, log = self.on(dsq=1)
        self.assertIn(" dsq=centred:written(centred)", log)
        self.assertEqual((dsq_bytes(img), top_bytes(img)), (DSQ_PATCH, TOP_STOCK))
        self.assertTrue(img == expected("R726", dsq="centred"))
        self.assertEqual(vm.state()["dsq_st"], 2)
        log = vm.run(vm.m["off"], (1, 0, 0, 0), reason=0)
        self.assertIn(" dsq=written(stock)", log)
        self.assertTrue(img == up.stock_image())

    def test_dsq_top_from_an_earlier_centred_branch(self):
        """An earlier session left the a8 branch alone (centred); option Top adds the top site only."""
        img = expected("R726", dsq="centred")
        vm = HookCam(img)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" dsq=top:written(top)", log)
        self.assertTrue(img == expected("R726", dsq=True))

    def test_dsq_half_written_top_site_is_ours(self):
        """Only one halfword of the top site patched (an interrupted write): mixed, brought to the layout asked."""
        for half in (0, 2):
            with self.subTest(half=half):
                img = up.stock_image()
                img[TOP_PA + half - PA0:TOP_PA + half - PA0 + 2] = TOP_PATCH[half:half + 2]
                vm = HookCam(img)
                log = vm.run(vm.m["on"], (2, 0, 0, 0))
                self.assertIn(" dsq=off:written(stock)", log)
                self.assertEqual(top_bytes(img), TOP_STOCK)

    def test_dsq_option_off_leaves_branch_stock(self):
        vm, img, log = self.on(dsq=2)
        self.assertIn(" dsq=off:already(stock)", log)
        self.assertEqual((dsq_bytes(img), top_bytes(img)), (DSQ_STOCK, TOP_STOCK))
        self.assertTrue(img == expected("R726", dsq=False))
        log = vm.run(vm.m["off"], (2, 0, 0, 0), reason=0)
        self.assertIn(" dsq=already(stock)", log)
        self.assertTrue(img == up.stock_image())

    def test_dsq_option_off_puts_back_an_earlier_branch(self):
        """An earlier session left units and branch applied (bss zeroed by the loader): adopt + option Off -> stock."""
        img = expected("R726", dsq=True)
        vm = HookCam(img)
        log = vm.run(vm.m["on"], (2, 0, 0, 0))
        self.assertIn(" adopted_already_applied", log)
        self.assertIn(" dsq=off:written(stock)", log)
        self.assertTrue(img == expected("R726", dsq=False))

    def test_dsq_adopted_when_already_patched(self):
        img = expected("R726", dsq=True)
        vm = HookCam(img)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" adopted_already_applied", log)
        self.assertIn(" dsq=top:already(top)", log)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" dsq=written(stock)", log)
        self.assertTrue(img == up.stock_image())

    def test_dsq_foreign_context_never_written(self):
        for name, poke in {"other branch": (DSQ_PA, b"\x07\xd0"), "context": (DSQ_PA - 2, b"\x02\x2b"),
                           "top site other": (TOP_PA, b"\x00\xbf"), "top context": (TOP_PA - 2, b"\x02\x2b")}.items():
            with self.subTest(case=name):
                img = up.stock_image()
                img[poke[0] - PA0:poke[0] - PA0 + 2] = poke[1]
                vm = HookCam(img)
                log = vm.run(vm.m["on"], (0, 0, 0, 0))
                self.assertIn(" dsq=top:refused(foreign)", log)
                self.assertTrue(dsq_bytes(img) in (DSQ_STOCK, b"\x07\xd0") and top_bytes(img)[2:] == TOP_STOCK[2:],
                                "refused: neither site written")
                self.assertIn(" st=ok", log)                              # Open Gate itself is not refused
                self.assertEqual(bytes(img[poke[0] - PA0:poke[0] - PA0 + 2]), poke[1])
                log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
                self.assertIn(" dsq=refused(foreign)", log)
                self.assertIn(" st=off", log)
                self.assertEqual(bytes(img[poke[0] - PA0:poke[0] - PA0 + 2]), poke[1])

    def test_dsq_nothing_written_in_movie_or_recording(self):
        for kw in (dict(stills=False), dict(rec=1), dict(stills=False, pb=1, rec=1)):
            with self.subTest(**kw):
                vm, img, log = self.on(**kw)
                for w in (" dsq=top:", " dsq=centred:", " dsq=off:"):
                    self.assertNotIn(w, log)
                self.assertTrue(img == up.stock_image())

    def test_dsq_off_in_movie_keeps_branch_until_photo(self):
        vm, img, log = self.on()
        vm.stills = False
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn("st=refused_not_stills", log)
        self.assertEqual(dsq_bytes(img), DSQ_PATCH)
        vm.stills = True
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" dsq=written(stock)", log)
        self.assertTrue(img == up.stock_image())

    def test_before_on_tag_passes_through(self):
        vm = HookCam(up.stock_image())
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)

    def test_tag_main_and_proxy_when_r726_held(self):
        vm, img, log = self.on()
        self.assertEqual(vm.tkhd(3840, 2160), (3840 << 16, 2560 << 16, (3840 << 16, 2160 << 16)))
        self.assertEqual(vm.tkhd(1280, 720), (1280 << 16, 0x03555555, (1280 << 16, 720 << 16)))
        self.assertEqual(vm.tkhd(3840, 2160, ver=1)[1], 2560 << 16)      # w/h offsets are the same in v1
        for w, h, ver in ((1920, 1080, 0), (0, 0, 0), (3840, 2160, 2), (3840, 2560, 0)):
            self.assertEqual(vm.tkhd(w, h, ver)[1], h << 16, f"{w}x{h} v{ver}")
        self.assertEqual(vm.state()["tg"], (7, 3))
        self.assertIn("TKHD live=1 tag=3:2 s4k24=1 v=00 w=0f000000 h=08700000 -> h=0a000000 r=00000000",
                      vm.log.decode())

    def test_tag_off_cases(self):
        for name, kw in {"tag off": dict(tag=1), "not held": dict(stills=False), "30p at ON": dict(fps=2)}.items():
            with self.subTest(case=name):
                vm, img, log = self.on(**kw)
                self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)

    def test_off_restores_and_tag_goes_quiet(self):
        vm, img, log = self.on()
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" hooks(off) dsq=top tag=3:2 live=1", log)   # logged before the restore
        self.assertEqual(vm.state()["applied"], 0)
        self.assertEqual(bytes(img), bytes(up.stock_image()))
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)

    def test_cfg_logs_options_and_tag_needs_no_write(self):
        vm, img, log = self.on()
        before = bytes(img)
        log = vm.run(SYMS["symbols"]["og_cfg"], (0, 1, 0, 0), reason=2)   # tag Off only
        self.assertIn(" hooks(cfg) dsq=top tag=off live=1", log)
        self.assertIn("desqueeze: now in Playback or a photo mode", log)
        self.assertNotIn("OG_DSQ", log)                          # the layout did not change: nothing to do
        self.assertEqual(bytes(img), before)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)     # tag Off now

    def test_a10_dsq_pick_applies_at_once_in_stills(self):
        """a10: Top -> Centred -> Off -> Top from the menu, in a photo mode: only the two layout sites move."""
        vm, img, log = self.on()
        snap = bytes(img)
        steps = [(1, "top->centred", "written(centred)", "centred"), (2, "centred->off", "written(stock)", False),
                 (0, "off->top", "written(top)", True)]
        for b, chg, res, lay in steps:
            with self.subTest(pick=chg):
                log = vm.run(SYMS["symbols"]["og_cfg"], (b, 0, 0, 0), reason=2)
                self.assertIn("OG_DSQ change=" + chg, log)
                self.assertIn(" gate=ok (photo)", log)
                self.assertIn(" dsq=" + res, log)
                self.assertTrue(img == expected("R726", dsq=lay))
                self.assertEqual(writes_outside(bytearray(snap), img, unit_bytes("R726", dsq=True)), [])
        log = vm.run(SYMS["symbols"]["og_cfg"], (0, 0, 0, 0), reason=2)    # same pick again: nothing
        self.assertNotIn("OG_DSQ", log)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" dsq=written(stock)", log)
        self.assertTrue(img == up.stock_image())

    def test_a10_dsq_pick_from_option_off_at_on(self):
        vm, img, log = self.on(dsq=2)
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn("OG_DSQ change=off->centred", log)
        self.assertTrue(img == expected("R726", dsq="centred"))

    def test_a10_dsq_pick_in_movie_is_deferred(self):
        vm, img, log = self.on()
        vm.stills = False                                        # MENU opened in movie mode
        snap = bytes(img)
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn("OG_DSQ change=top->centred", log)
        self.assertIn(" st=refused_not_stills", log)
        self.assertIn(" dsq=deferred (written at the next Playback entry", log)
        self.assertEqual(bytes(img), snap)
        vm.rec = 1                                               # recording: deferred too, nothing written
        vm.stills = True
        log = vm.run(SYMS["symbols"]["og_cfg"], (2, 0, 0, 0), reason=2)
        self.assertIn(" st=refused_recording", log)
        self.assertEqual(bytes(img), snap)

    def test_a10_dsq_pick_not_held_writes_nothing(self):
        img = up.stock_image()
        vm = HookCam(img, stills=False)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))                   # refused in movie mode: nothing held
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertNotIn("OG_DSQ", log)
        self.assertTrue(img == up.stock_image())

    def test_a10_dsq_pick_foreign_site_refused(self):
        vm, img, log = self.on()
        img[TOP_PA - PA0 + 4] ^= 0xFF                            # a context byte next to the top site changed
        snap = bytes(img)
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn(" dsq=refused(foreign)", log)
        self.assertEqual(bytes(img), snap)
        self.assertEqual(vm.rp()["dsq_want"], 2)                  # still top: the next Playback check sees top

    def test_a10_dsq_pick_waits_for_the_repair_lock(self):
        vm, img, log = self.on()
        snap = bytes(img)
        vm.mu.mem_write(vm.bss_va + 216, b"\x01")             # a Playback-entry check holds the lock
        n = len(vm.naps)
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn(" busy (the power-on check did not finish in 0.5 s) nothing_written: pick it again", log)
        self.assertEqual(vm.naps[n:], [10] * 50)
        self.assertEqual(bytes(img), snap)
        vm.mu.mem_write(vm.bss_va + 216, b"\x00")
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn(" dsq=written(centred)", log)
        self.assertEqual(vm.rp()["lock"], 0)


REGLIST = [u for u in up.units_of("R726", NTSC) if 0x046F0000 <= u["pa"] < 0x046F2000]


def put(img, u, val):
    img[u["pa"] - PA0:u["pa"] - PA0 + u["width"]] = val.to_bytes(u["width"], "little")


def power_cycle(img, units=REGLIST):
    """What the camera log of 2026-12-22 shows after a power switch OFF/ON: these units back at stock."""
    for u in units:
        put(img, u, u["stock"])


class TestOpenGateRepair(unittest.TestCase):
    """a7: power-on repair in the PRH1 hub slot 6 (og_tick_cb), at each Playback entry."""

    def on(self, dsq=0, **kw):
        kw.setdefault("stills", False)
        kw.setdefault("pb", 1)                               # ON from Playback, as on the camera
        img = up.stock_image()
        vm = Cam(img, **kw)
        log = vm.run(vm.m["on"], (dsq, 0, 0, 0))
        self.assertIn(" st=ok", log)
        return vm, img, log

    def enter_playback(self, vm):
        vm.pb = 0
        self.assertEqual(vm.tick(), "")                      # back in movie: nothing
        vm.pb = 1
        return vm.tick()

    def test_reglist_is_the_seven_data_units(self):
        self.assertEqual(len(REGLIST), 7)
        self.assertEqual(sorted(u["cls"] for u in REGLIST), [1] * 7)
        self.assertEqual(len(up.units_of("R726", NTSC)), 209)

    def test_on_publishes_tick_in_slot6(self):
        vm, img, log = self.on()
        self.assertIn(" repair_tick=on (slot 6", log)
        self.assertLess(log.index(" st=ok"), log.index(" repair_tick=on"))
        cur, slots = vm.hub()
        self.assertEqual(cur & 0xFFF, 0x41)
        self.assertEqual(slots[HUB_SLOT], (up.MOD_BASE + SYMS["symbols"]["og_tick_cb"]) | 1)
        self.assertEqual([x for i, x in enumerate(slots) if i != HUB_SLOT], [0] * 7)
        self.assertEqual(vm.mu.mem_read(GE + 0x231, 1), b"\x01")
        st = vm.rp()
        self.assertEqual((st["ge"], st["live"], st["pb_prev"], st["lock"], st["dsq_held"]), (GE, 1, 1, 0, 1))

    def test_no_tick_when_on_is_refused_or_libobj_differs(self):
        img = up.stock_image()
        vm = Cam(img, stills=False, pb=0)                    # movie mode: refused
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn("st=refused_not_stills", log)
        self.assertNotIn("repair_tick", log)
        self.assertEqual(vm.hub(), (None, []))
        vm, img, log = self.on(obj_fp=False)
        self.assertIn(" repair_tick=off (libObj is not the 4.04 one)", log)
        self.assertEqual(vm.getinst_calls, 0)
        self.assertEqual(vm.hub(), (None, []))

    def test_power_cycle_units_repaired_at_playback_entry(self):
        vm, img, log = self.on()
        power_cycle(img)
        mixed = bytes(img)
        log = self.enter_playback(vm)
        self.assertIn("OG_FIX playback_check=1 mode=R726 units target=202 stock=7 foreign=0 map_err=0 "
                      "dsq=top mmdbg=0", log)
        self.assertEqual(log.count(" at_stock pa="), 7)
        for u in REGLIST:
            self.assertIn(f" at_stock pa={u['pa']:08x} cur={u['stock']:08x}", log)
        self.assertIn(" lockout sixk=stock f120=stock g3c=00", log)
        self.assertIn(" repair stored=7 final_rb=ok st=ok", log)
        self.assertTrue(img == expected("R726", dsq=True), up.first_diff(bytes(img), bytes(expected("R726", True))))
        changed = {PA0 + i for i in range(len(img)) if img[i] != mixed[i]}
        self.assertTrue(changed <= unit_bytes("R726"))
        self.assertTrue(all(f - 0x60000000 not in changed for f in FORBIDDEN))
        st = vm.rp()
        self.assertEqual((st["checks"], st["fixed"], st["state"], st["lock"]), (1, 7, 2, 0))
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" repair checks/stored=1/7", log)
        self.assertIn("units restored=209 stock=0 skipped=0 err=0", log)
        self.assertTrue(img == up.stock_image())

    def test_byte_units_and_code_byte_repaired_too(self):
        vm, img, log = self.on()
        small = [u for u in up.units_of("R726", NTSC) if u["width"] == 1]
        self.assertEqual(sorted(u["pa"] for u in small), [0x035D6432, 0x04201B6C])   # CalcRC tbb, derived byte
        power_cycle(img, REGLIST + small)
        log = self.enter_playback(vm)
        self.assertIn("units target=200 stock=9 foreign=0", log)
        self.assertIn(" at_stock pa=04201b6c cur=00000026 stock=00000026 og=00000021", log)
        self.assertIn(" at_stock pa=035d6432 cur=00000014 stock=00000014 og=0000000e", log)
        self.assertIn(" repair stored=9 final_rb=ok st=ok", log)
        self.assertTrue(img == expected("R726", dsq=True))

    def test_clean_entry_writes_and_logs_nothing(self):
        vm, img, log = self.on()
        before = bytes(img)
        maps0 = len(vm.prots)
        self.assertEqual(self.enter_playback(vm), "")
        self.assertEqual(bytes(img), before)
        self.assertTrue(all(p == 1 for p in vm.prots[maps0:]))   # the check maps read-only
        self.assertEqual(vm.rp()["checks"], 1)
        self.assertEqual(vm.rp()["state"], 1)
        self.assertEqual(vm.tick(), "")                      # still in Playback: no new entry, no check
        self.assertEqual(vm.rp()["checks"], 1)

    def test_throttle_200ms(self):
        vm, img, log = self.on()
        n = vm.ispb_calls
        vm.tick(250)
        vm.tick(50)
        vm.tick(100)
        self.assertEqual(vm.ispb_calls, n + 1)
        vm.tick(60)
        self.assertEqual(vm.ispb_calls, n + 2)

    def test_foreign_value_refuses_nothing_written(self):
        vm, img, log = self.on()
        power_cycle(img)
        other = [u for u in up.units_of("R726", NTSC) if u not in REGLIST][5]
        put(img, other, other["target"] ^ 0x1)
        snap = bytes(img)
        for k in range(5):
            log = self.enter_playback(vm)
            if k < 3:
                self.assertIn("stock=7 foreign=1", log)
                self.assertIn(f" foreign pa={other['pa']:08x}", log)
                self.assertIn(" st=refused (a value is neither stock nor Open Gate) nothing_written", log)
            else:
                self.assertEqual(log, "")                    # same refusal: quiet
            self.assertEqual(bytes(img), snap)
        self.assertEqual(vm.rp()["state"], 3)

    def test_recording_movie_or_unknown_playback_never_check(self):
        for kw in (dict(rec=1), dict(isrec_fp=False)):
            with self.subTest(**kw):
                vm, img, log = self.on()
                vm.rec = kw.get("rec", 0)
                if "isrec_fp" in kw:
                    vm.mu.mem_write(ISREC, b"\x70\x47" * 8)
                power_cycle(img)
                snap = bytes(img)
                self.assertEqual(self.enter_playback(vm), "")
                self.assertEqual(bytes(img), snap)
        vm, img, log = self.on()
        power_cycle(img)
        snap = bytes(img)
        vm.pb = 0
        for _ in range(5):
            self.assertEqual(vm.tick(), "")                  # movie shooting: never a check
        vm.mu.mem_write(ISPB, b"\x70\x47" * 8)               # not the 4.04 isPlaybackOpen: counts as closed
        vm.pb = 1
        self.assertEqual(vm.tick(), "")
        self.assertEqual(bytes(img), snap)
        self.assertEqual(vm.rp()["checks"], 0)

    def test_desqueeze_branch_put_back_only_when_held(self):
        vm, img, log = self.on()
        img[DSQ_PA - PA0:DSQ_PA - PA0 + 2] = DSQ_STOCK
        img[TOP_PA - PA0:TOP_PA - PA0 + 4] = TOP_STOCK
        log = self.enter_playback(vm)
        self.assertIn("units target=209 stock=0 foreign=0 map_err=0 dsq=stock", log)
        self.assertIn(" repair stored=0 dsq=written(top) final_rb=ok st=ok", log)
        self.assertEqual((dsq_bytes(img), top_bytes(img)), (DSQ_PATCH, TOP_PATCH))
        img[TOP_PA - PA0:TOP_PA - PA0 + 4] = TOP_STOCK       # only the top site back at stock: mixed -> top again
        log = self.enter_playback(vm)
        self.assertIn(" dsq=centred", log)
        self.assertIn(" dsq=written(top)", log)
        self.assertEqual(top_bytes(img), TOP_PATCH)
        vm, img, log = self.on(dsq=2)                        # option Off: the branch is not ours to put back
        self.assertEqual(vm.rp()["dsq_held"], 0)
        power_cycle(img)
        log = self.enter_playback(vm)
        self.assertNotIn(" dsq=", log)
        self.assertEqual(dsq_bytes(img), DSQ_STOCK)
        self.assertTrue(img == expected("R726", dsq=False))

    def test_a10_deferred_pick_written_at_playback_entry(self):
        """a10: picked in movie mode (MENU), written by the next Playback-entry check; Off too."""
        vm, img, log = self.on()
        vm.pb = 0
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn(" dsq=deferred", log)
        self.assertTrue(img == expected("R726", dsq=True))       # still top
        log = self.enter_playback(vm)
        self.assertIn(" dsq=top", log)                           # what the check saw
        self.assertIn(" repair stored=0 dsq=written(centred) final_rb=ok st=ok", log)
        self.assertTrue(img == expected("R726", dsq="centred"))
        vm.pb = 0
        log = vm.run(SYMS["symbols"]["og_cfg"], (2, 0, 0, 0), reason=2)
        log = self.enter_playback(vm)
        self.assertIn(" dsq=written(stock)", log)
        self.assertTrue(img == expected("R726", dsq=False))
        self.assertEqual(self.enter_playback(vm), "")            # done: quiet afterwards
        power_cycle(img)                                         # power-on: units repaired, sites stay stock
        log = self.enter_playback(vm)
        self.assertIn(" repair stored=7 final_rb=ok st=ok", log)
        self.assertTrue(img == expected("R726", dsq=False))

    def test_a10_pick_in_playback_writes_now(self):
        vm, img, log = self.on()                                 # Playback open (pb=1), not a photo mode
        log = vm.run(SYMS["symbols"]["og_cfg"], (1, 0, 0, 0), reason=2)
        self.assertIn(" gate=ok (playback)", log)
        self.assertIn(" dsq=written(centred)", log)
        self.assertTrue(img == expected("R726", dsq="centred"))
        self.assertEqual(vm.rp()["lock"], 0)

    def test_off_clears_slot_then_tick_is_quiet(self):
        vm, img, log = self.on()
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(" st=off", log)
        cur, slots = vm.hub()
        self.assertEqual(cur & 0xFFF, 0x41)                  # the hub stays at [ge+0x22c] (never NULL)
        self.assertEqual(slots[HUB_SLOT], 0)
        self.assertIn(20, vm.naps)                           # the 20 ms drain
        self.assertEqual(vm.rp()["live"], 0)
        power_cycle(img)
        snap = bytes(img)
        self.assertEqual(self.enter_playback(vm), "")
        self.assertEqual(bytes(img), snap)

    def test_lock_held_tick_waits_and_menu_reports_busy(self):
        vm, img, log = self.on()
        power_cycle(img)
        snap = bytes(img)
        vm.mu.mem_write(vm.bss_va + 216, b"\x01")             # a repair (or og_run) holds the lock
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        self.assertEqual(vm.tick(), "")
        self.assertEqual(vm.rp()["pb_prev"], 0)              # the entry is kept for the next tick
        self.assertEqual(bytes(img), snap)
        n = len(vm.naps)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn("OG_OFF busy (the power-on check did not finish in 0.5 s) nothing_done", log)
        self.assertEqual(vm.naps[n:], [10] * 50)
        self.assertEqual(bytes(img), snap)
        vm.mu.mem_write(vm.bss_va + 216, b"\x00")
        log = vm.tick()
        self.assertIn(" repair stored=7 final_rb=ok st=ok", log)
        self.assertEqual(vm.rp()["lock"], 0)

    def test_value_changing_during_repair_rolls_back_and_stops(self):
        vm, img, log = self.on()
        power_cycle(img)
        last = REGLIST[-1]

        def on_map3(pa):                                     # the store pass maps its pages read-write
            if pa == last["pa"] & ~0xFFF:
                put(img, last, last["stock"] ^ 0x100)        # changed after the check

        vm.map3_hook = on_map3
        log = self.enter_playback(vm)
        self.assertIn(" repair stored=6 st=store_failed rollback=ok (repairs stopped until the next ON", log)
        for u in REGLIST[:-1]:
            self.assertEqual(bytes(img[u["pa"] - PA0:u["pa"] - PA0 + u["width"]]),
                             u["stock"].to_bytes(u["width"], "little"))
        st = vm.rp()
        self.assertEqual((st["state"], st["pending"], st["lock"]), (4, 0, 0))
        snap = bytes(img)
        self.assertEqual(self.enter_playback(vm), "")        # stopped: no retry
        self.assertEqual(bytes(img), snap)

    def test_lockout_change_restores_and_idles(self):
        """a15: a 6K change is a setting change: the switch restores R726 (every check) and the apply's lockout
        refuses, so Open Gate idles with nothing held (before a15 the repair refused and kept R726 half-reset)."""
        vm, img, log = self.on()
        power_cycle(img)
        img[SIXK_PA - PA0] ^= 0xFF                           # 6K bytes changed after Open Gate
        want = up.stock_image()
        want[SIXK_PA - PA0] ^= 0xFF
        log = self.enter_playback(vm)
        self.assertIn("OG_AUTO setting fmt=06 fps=03 6k=3 f120=0", log)
        self.assertIn(" restore mode=R726", log)
        self.assertIn("refused_6k_on", log)
        self.assertIn("OG_AUTO st=idle", log)
        self.assertNotIn(" repair stored=", log)
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
        self.assertEqual((vm.rp()["applied"], vm.rp()["pending"], vm.rp()["res"]), (0, 0, 2))



# ---------------------------------------------------------------- a8: Sony's own LCD bar code, stock vs desqueeze
AVCAM_BIN = Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
AVCAM_VA = 0x635C6000
BARS_FN = 0x63D7B354                    # bar chooser: r0 flag (1 = LCD/EVF output), r1 info, r2 margins
BARS_INFO, BARS_OUT, BARS_STACK, BARS_STOP = 0x20000000, 0x20000100, 0x20100000, 0x20200000


class TestSonyBars(unittest.TestCase):
    """Runs av-cam 0x63D7B354 (flag 1, as 0x635DA380 calls it for the LCD/EVF) in Unicorn on the real 4.04 code."""

    @classmethod
    def setUpClass(cls):
        from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB
        cls.Uc, cls.arch, cls.mode = Uc, UC_ARCH_ARM, UC_MODE_THUMB
        cls.code = AVCAM_BIN.read_bytes()

    def bars(self, disp, aspect, place, w, h, patched, top=False):
        mu = self.Uc(self.arch, self.mode)
        size = (len(self.code) + 0xFFF) & ~0xFFF
        mu.mem_map(AVCAM_VA, size)
        code = bytearray(self.code)
        o = DSQ_PA + 0x60000000 - AVCAM_VA
        self.assertEqual(bytes(code[o:o + 2]), DSQ_STOCK)
        if patched:
            code[o:o + 2] = DSQ_PATCH
        t = TOP_PA + 0x60000000 - AVCAM_VA
        self.assertEqual(bytes(code[t:t + 4]), TOP_STOCK)
        if top:
            code[t:t + 4] = TOP_PATCH
        mu.mem_write(AVCAM_VA, bytes(code))
        mu.mem_map(BARS_INFO, 0x1000)
        mu.mem_map(BARS_STACK - 0x10000, 0x10000)
        mu.mem_map(BARS_STOP, 0x1000)
        info = struct.pack("<III", disp, aspect, place) + b"\0" * 4 + struct.pack("<HH", w, h) + b"\0" * 12
        mu.mem_write(BARS_INFO, info)
        mu.mem_write(BARS_OUT, b"\0" * 16)
        mu.reg_write(A.UC_ARM_REG_R0, 1)
        mu.reg_write(A.UC_ARM_REG_R1, BARS_INFO)
        mu.reg_write(A.UC_ARM_REG_R2, BARS_OUT)
        mu.reg_write(A.UC_ARM_REG_SP, BARS_STACK - 0x100)
        mu.reg_write(A.UC_ARM_REG_LR, BARS_STOP | 1)
        mu.emu_start(BARS_FN | 1, BARS_STOP, count=20000)
        self.assertEqual(mu.reg_read(A.UC_ARM_REG_PC) & ~1, BARS_STOP)
        m = struct.unpack("<8H", bytes(mu.mem_read(BARS_OUT, 16)))
        return {"left": m[2], "right": m[3], "top": m[4], "bottom": m[5], "w": m[6], "h": m[7]}

    def test_movie_16_9_centred_stock_is_60_60(self):
        r = self.bars(0, 1, 1, 640, 480, patched=False)
        self.assertEqual((r["top"], r["bottom"], r["w"], r["h"]), (60, 60, 640, 360))   # LCD Check movie: 003c003c

    def test_movie_16_9_centred_patched_is_26_26(self):
        r = self.bars(0, 1, 1, 640, 480, patched=True)
        self.assertEqual((r["top"], r["bottom"], r["w"], r["h"]), (26, 26, 640, 428))

    def test_photo_3_2_top_is_0_52_either_way(self):
        for patched in (False, True):
            r = self.bars(0, 2, 9, 640, 480, patched=patched)
            self.assertEqual((r["top"], r["bottom"], r["h"]), (0, 52, 428))          # LCD Check photo: 00000034

    def test_4_3_picture_unchanged(self):
        for patched in (False, True):
            r = self.bars(0, 0, 1, 640, 480, patched=patched)
            self.assertEqual((r["top"], r["bottom"], r["h"]), (0, 0, 480))

    def test_1024x768_raster_patched_gets_3_2_bars(self):
        self.assertEqual(self.bars(0, 1, 1, 1024, 768, patched=False)["h"], 576)
        r = self.bars(0, 1, 1, 1024, 768, patched=True)
        self.assertEqual((r["top"], r["bottom"], r["h"]), (43, 43, 682))   # 0x63A6E94E: both 0x2b at 1024 x 768

    def test_top_movie_16_9_is_0_52(self):
        r = self.bars(0, 1, 1, 640, 480, patched=True, top=True)
        self.assertEqual((r["top"], r["bottom"], r["w"], r["h"]), (0, 52, 640, 428))   # photo-mode look

    def test_top_photo_3_2_unchanged(self):
        r = self.bars(0, 2, 9, 640, 480, patched=True, top=True)
        self.assertEqual((r["top"], r["bottom"], r["h"]), (0, 52, 428))

    def test_top_changes_only_display0_placement1(self):
        """Every display type 0-2 x aspect 0-3 x placement 0-11 x 4 rasters: the top site changes the result only for
        display type 0 with placement 1 (centred), and there only into Sony's own top (placement 9) bars."""
        for disp in (0, 1, 2):
            for aspect in range(4):
                for place in range(12):
                    for w, h in ((640, 480), (1024, 768), (720, 480), (800, 600)):
                        for a8 in (False, True):
                            a = self.bars(disp, aspect, place, w, h, patched=a8)
                            b = self.bars(disp, aspect, place, w, h, patched=a8, top=True)
                            if disp == 0 and place == 1 and (aspect == 2 or (aspect == 1 and a8)):
                                c = self.bars(disp, 2, 9, w, h, patched=a8)      # what photo mode gets
                                self.assertEqual(b, c, (disp, aspect, place, w, h, a8))
                            else:
                                self.assertEqual(a, b, (disp, aspect, place, w, h, a8))

    def test_other_display_types_never_reach_the_site(self):
        for disp in (1, 2):
            for aspect in (0, 1, 2):
                self.assertEqual(self.bars(disp, aspect, 1, 640, 480, False),
                                 self.bars(disp, aspect, 1, 640, 480, True), (disp, aspect))

# ---------------------------------------------------------------- a11: FHD24 (XAVC S HD 24p 3:2)
import re  # noqa: E402
import subprocess  # noqa: E402

_UNIT_RE = (r"\{0x([0-9a-f]+)u, 0x([0-9a-f]+)u, 0x([0-9a-f]+)u, (\d), (\d), 0x([0-9a-f]+), (\d)\}, "
            r"/\* ([^*]*)\*/")
SITES = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), sys=int(s_), modes=int(m, 16),
              cls=int(k), name=n.strip())
         for a, b, c, w, s_, m, k, n in re.findall(_UNIT_RE, (HERE / "og_avcam_sites.h").read_text())]
FHD_BIT = 0x40
FHD = [u for u in SITES if u["modes"] & FHD_BIT and u["sys"] in (0, NTSC)]
FHD_REGLIST = [u for u in FHD if u["cls"] == 1]
FHD2_BIT = 0x400                                                         # a14z: HD 120p (LV +180)
FHD2 = [u for u in SITES if u["modes"] & FHD2_BIT and u["sys"] in (0, NTSC)]
GEN = HERE.parents[1] / "tools" / "opengate" / "gen_og_fhd.py"


def fhd_changed_bytes():
    return sum(1 for u in FHD for i in range(u["width"])
               if (u["stock"] >> 8 * i) & 0xFF != (u["target"] >> 8 * i) & 0xFF)


def expected_fhd(dsq=True):
    img = up.stock_image()
    for u in FHD:
        o = u["pa"] - PA0
        assert img[o:o + u["width"]] == u["stock"].to_bytes(u["width"], "little"), hex(u["pa"])
        img[o:o + u["width"]] = u["target"].to_bytes(u["width"], "little")
    if dsq:
        img[DSQ_PA - PA0:DSQ_PA - PA0 + 2] = DSQ_PATCH
        img[TOP_PA - PA0:TOP_PA - PA0 + 4] = TOP_PATCH
    return img


class TestOpenGateFHD(unittest.TestCase):
    """a13u: FHD = 1080p 3:2 on Sony's HD drives (0x07 HD 24p, 0x05 HD 30p / 60p): the a12u front-end recipe
    (camera-tested at HD 24p) with transfer pace 800 on timing rows 18 + 19 = test a13t "Full P800" (camera-tested at
    HD 60p, tripod squeeze 1.182). Picked at ON by the Record Setting: HD 30p / 60p, and HD 24p with 6K OFF."""

    def test_generator_output_is_current(self):
        r = subprocess.run([sys.executable, str(GEN), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_table(self):
        avcam = up.inputs()[0]
        self.assertEqual(len(FHD), 93)                                    # 92 own units + the shared CalcRC byte
        tbb = [u for u in FHD if u["cls"] == 5]
        self.assertEqual(len(tbb), 1)
        self.assertEqual((tbb[0]["pa"], tbb[0]["target"]), (0x035D6432, 0x0E))
        self.assertTrue(tbb[0]["modes"] & 0x8000)                        # the same unit R726 writes
        self.assertEqual(len(FHD_REGLIST), 6)
        for u in FHD:
            with self.subTest(pa=hex(u["pa"])):
                if u["cls"] not in (2, 3):                              # T14 rows, derived bytes: boot-built
                    o = u["pa"] - PA0
                    self.assertEqual(avcam[o:o + u["width"]], u["stock"].to_bytes(u["width"], "little"))
                self.assertTrue(0x02E68000 <= u["pa"] < 0x048C6000)
                for f in FORBIDDEN:
                    self.assertFalse(u["pa"] < f - 0x60000000 + 4 and f - 0x60000000 < u["pa"] + u["width"])
                if u["cls"] != 5:
                    for v in SITES:
                        if v is not u and not v["modes"] & (FHD_BIT | FHD2_BIT):   # a14z: FHD120 is never held with FHD
                            self.assertFalse(v["pa"] < u["pa"] + u["width"] and u["pa"] < v["pa"] + v["width"],
                                             f"{u['name']} {u['pa']:#x} overlaps {v['name']} {v['pa']:#x}")
        # R726 kept unit for unit (only the CalcRC unit gained the FHD bit)
        mine = sorted((u["pa"], u["stock"], u["target"], u["width"], u["cls"]) for u in SITES
                      if u["modes"] & 0x8000 and u["sys"] in (0, NTSC))
        theirs = sorted((u["pa"], u["stock"], u["target"], u["width"], u["cls"]) for u in up.units_of("R726", NTSC))
        self.assertEqual(mine, theirs)
        # exactly the camera-tested a13t "Full P800" units (og_avcam_sites_hd60.h, bit 0x1000)
        hd60 = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), modes=int(m, 16), cls=int(k))
                for a, b, c, w, s_, m, k, nm in re.findall(_UNIT_RE, (HERE / "og_avcam_sites_hd60.h").read_text())]
        p800 = sorted((u["pa"], u["stock"], u["target"], u["width"], u["cls"]) for u in hd60 if u["modes"] & 0x1000)
        self.assertEqual(sorted((u["pa"], u["stock"], u["target"], u["width"], u["cls"]) for u in FHD), p800)
        # the key values: sensor window, transfer, timing rows 18 + 19, derived bytes, FE step, kept FE output
        by = {u["pa"]: u for u in FHD}
        self.assertEqual(by[0x03E1C24C]["target"], 799 << 16 | 1361)    # transfer: pace 800, 1362 lines
        self.assertNotIn(0x03E1C254, by)                                # lead kept (as R726)
        for pa in (0x03E21114, 0x03E2112C, T14_ROW18_PA, T14_ROW19_PA):  # H2 of rows 18 / 19 (ROM, boot-built)
            self.assertEqual((by[pa]["stock"], by[pa]["target"]), (910, 800), hex(pa))
        for pa in (0x03E21118, 0x03E21130, T14_ROW18_PA + 4, T14_ROW19_PA + 4):   # V2
            self.assertEqual((by[pa]["stock"], by[pa]["target"]), (1154, 1362), hex(pa))
        for pa in (DRV18_PA, DRV19_PA):
            self.assertEqual((by[pa]["width"], by[pa]["cls"], by[pa]["stock"], by[pa]["target"]), (1, 3, 48, 42))
        self.assertEqual(by[0x03E0E424]["target"], 4846 << 16 | 4096)   # FE V step 4846, H step 4096
        self.assertNotIn(0x03E0E420, by)                                # FE output 2016 x 1136 untouched
        self.assertEqual(by[0x046F13CC]["target"] >> 8 & 0xFF, 59)      # window start 371 -> 59 (low byte)
        self.assertEqual(by[0x046F13FC]["target"] >> 8 & 0xFF, 673 & 0xFF)
        self.assertLessEqual(800 * 1362, 0.98 * 455 * 2640)             # inside the 59.94 Hz frame (90.7 %)

    def test_hd_rates_apply_restore_exact(self):
        for fps, name in ((3, "hd24"), (2, "hd30"), (0, "hd60")):
            with self.subTest(setting=name):
                img = up.stock_image()
                vm = Cam(img, fmt=1, fps=fps)
                log = vm.run(vm.m["on"], (0, 0, 0, 0))
                self.assertIn("OG_ON rsn=1 mode=FHD ", log)
                self.assertIn(" build=a7mods-a15c", log)
                self.assertIn(f" setting={name}", log)
                self.assertNotIn("via=6k", log)
                self.assertNotIn("path=hd24_via_6k", log)
                self.assertIn(" fhd row19=910,1154 row18=910,1154 drv18,19=48,48", log)
                self.assertIn(" lockout sixk=stock f120=stock g3c=00", log)
                self.assertIn(f"final_rb=ok units={len(FHD)} bytes={fhd_changed_bytes()}", log)
                self.assertIn(" NEXT: movie mode in XAVC S HD 24p, 30p or 60p", log)
                self.assertIn(" st=ok", log)
                want = expected_fhd(dsq=True)
                self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
                self.assertIn(" st=ok_unchanged", vm.run(vm.m["on"], (0, 0, 0, 0)))
                log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
                self.assertIn(f"units restored={len(FHD)} stock=0 skipped=0 err=0", log)
                self.assertTrue(img == up.stock_image(), up.first_diff(bytes(img), bytes(up.stock_image())))

    def test_hd_rate_change_while_held_is_unchanged(self):
        """HD 24p / 30p / 60p share one table: an ON after a Record Setting change finds it already applied."""
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=0)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        vm.fps = 3
        self.assertIn(" st=ok_unchanged", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertTrue(img == expected_fhd(dsq=True))

    def test_switch_4k_then_hd(self):
        img = up.stock_image()
        vm = Cam(img, fmt=6, fps=3)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        vm.fmt, vm.fps = 1, 0
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn("units restored=209 stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=FHD ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected_fhd(dsq=True))

    def test_boot_built_mismatch_refuses(self):
        for pa, val in ((DRV18_PA, 47), (DRV19_PA, 0), (T14_ROW18_PA + 4, 1155)):
            with self.subTest(pa=hex(pa)):
                img = up.stock_image()
                if pa in (DRV18_PA, DRV19_PA):
                    img[pa - PA0] = val
                else:
                    img[pa - PA0:pa - PA0 + 4] = struct.pack("<I", val)
                snap = bytes(img)
                vm = Cam(img, fmt=1, fps=0)
                log = vm.run(vm.m["on"], (0, 0, 0, 0))
                self.assertIn("st=refused_not_stock nothing_written", log)
                self.assertEqual(bytes(img), snap)

    def test_tag_hd_rates(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=2)
        self.assertIn(" mode=FHD ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        vm.fps = 0
        vm.col(2)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)
        vm.fps = 4                                                       # HD 120p (another drive): no tag
        vm.col(2)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1080 << 16)

    def test_6k_on_while_fhd_held_switches_to_6k_path(self):
        """a15: HD 24p with 6K turned ON while FHD is held: at the next Playback entry Open Gate restores FHD and
        applies R726 through the 6K path (what Playback, OFF, ON did by hand)."""
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=3, stills=False, pb=1)
        self.assertIn(" mode=FHD ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        six_on(img)
        power_cycle(img, FHD_REGLIST)
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        log = vm.tick()
        self.assertIn("held=FHD switch->R726+6k", log)
        self.assertIn(" setting=hd24 via=6k", log)
        self.assertIn(" final_rb=ok", log)
        want = six_on(expected("R726"))
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn("err=0", log)
        self.assertTrue(img == six_on(up.stock_image()), up.first_diff(bytes(img), bytes(six_on(up.stock_image()))))

    def test_repair_fhd_after_power_cycle(self):
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=0, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        power_cycle(img, FHD_REGLIST)                                    # the .data reglist words back at stock
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        log = vm.tick()
        self.assertIn(f"OG_FIX playback_check=1 mode=FHD units target={len(FHD) - 6} stock=6 foreign=0", log)
        self.assertIn(" repair stored=6 final_rb=ok st=ok", log)
        self.assertTrue(img == expected_fhd(dsq=True))


# ---------------------------------------------------------------- a12: R726 for XAVC S HD 24p through the 6K path
SIXK_SIG_ON = b"\x01\x20\x70\x47"
SIXK_HD24_PA = 0x03937D84


def six_on(img, hd24=True):
    """The two 6K 24p/30p blocks Open Gate reads: signature (pipe-1 getter) and the HD 24p mode id 0x07 -> 0x1f."""
    img[SIXK_PA - PA0:SIXK_PA - PA0 + 4] = SIXK_SIG_ON
    if hd24:
        img[SIXK_HD24_PA - PA0:SIXK_HD24_PA - PA0 + 2] = b"\x1f\x20"
    return img


class TestOpenGate6KPath(unittest.TestCase):
    def test_stock_bytes_are_the_6k_kits(self):
        st = up.stock_image()
        self.assertEqual(bytes(st[SIXK_PA - PA0:SIXK_PA - PA0 + 4]), b"\x01\x4b\x7b\x44")
        self.assertEqual(bytes(st[SIXK_HD24_PA - PA0:SIXK_HD24_PA - PA0 + 2]), b"\x07\x20")
        blocks = (HERE.parent / "sixk_2430" / "sixk_blocks.h").read_text()
        self.assertIn("{ 0x63957624u,    0u,  4u, 0u }, /* pipe1_flag_getter_ret1 */", blocks)
        self.assertIn("{ 0x63937d84u,    4u,  2u, 0u }, /* hd_24p_mode_id_6k */", blocks)
        tgt = blocks.split("TARGET_BYTES[TOTAL_BYTES] = {")[1]
        self.assertTrue(tgt.strip().startswith("0x01, 0x20, 0x70, 0x47, 0x1f, 0x20,"))

    def test_no_overlap_with_6k_blocks(self):
        import re
        blk = [(int(m[1], 16) - 0x60000000, int(m[2])) for m in re.finditer(
            r"\{ (0x[0-9a-f]+)u,\s*\d+u,\s*(\d+)u, 0u \}", (HERE.parent / "sixk_2430" / "sixk_blocks.h").read_text())]
        self.assertEqual(len(blk), 41)
        for u in SITES:
            for pa, n in blk:
                self.assertFalse(u["pa"] < pa + n and pa < u["pa"] + u["width"], (hex(u["pa"]), hex(pa)))

    def test_hd24_without_6k_is_fhd(self):
        """a13u: XAVC S HD 24p with 6K OFF = FHD on Sony's HD 24p drive (no longer refused)."""
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=3)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" mode=FHD ", log)
        self.assertIn(" setting=hd24", log)
        self.assertNotIn("via=6k", log)
        self.assertIn(" lockout sixk=stock f120=stock g3c=00 guard_ro=00", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected_fhd(dsq=True))

    def test_hd24_with_6k_half_on_refuses(self):
        img = six_on(up.stock_image(), hd24=False)
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=3)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" mode=FHD ", log)                                # 6K not fully ON: the HD drive route
        self.assertIn(" lockout sixk=mixed", log)
        self.assertIn("st=refused_6k_on", log)
        self.assertEqual(bytes(img), snap)

    def test_4k24_with_6k_on_refuses(self):
        img = six_on(up.stock_image())
        snap = bytes(img)
        vm = Cam(img, fmt=6, fps=3)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" setting=4k24", log)
        self.assertIn(" lockout sixk=on f120=stock g3c=00 guard_ro=00 st=refused_6k_on (4K and HD 30p / 60p / 120p need 6K OFF;"
                      " with 6K ON use HD 24p) nothing_written", log)
        self.assertEqual(bytes(img), snap)

    def test_hd24_via_6k_apply_restore_exact(self):
        img = six_on(up.stock_image())
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=3)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" mode=R726 ", log)
        self.assertIn(" setting=hd24 via=6k", log)
        self.assertIn(" apply mode=R726 ", log)
        self.assertIn(" lockout sixk=on path=hd24_via_6k f120=stock g3c=00 guard_ro=00", log)
        self.assertIn(f"final_rb=ok units={len(up.units_of('R726', NTSC))} bytes=409", log)
        self.assertIn(" NEXT: movie mode in XAVC S HD 24p only (6K path)", log)
        self.assertIn(" st=ok", log)
        want = six_on(expected("R726", dsq=True))
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
        log = vm.run(vm.m["on"], (0, 0, 0, 0))                          # ON again: same path, nothing to do
        self.assertIn(" st=ok_unchanged", log)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn("units restored=209 stock=0 skipped=0 err=0", log)
        self.assertIn(" st=off", log)
        self.assertEqual(bytes(img), snap)                               # the 6K bytes never touched

    def test_switch_4k_then_hd_via_6k(self):
        img = up.stock_image()
        vm = Cam(img, fmt=6, fps=3)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        six_on(img)                                                      # 6K turned ON, Record Setting HD 24p
        vm.fmt = 1
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertNotIn("ok_unchanged", log)
        self.assertIn("units restored=209 stock=0 skipped=0 err=0", log)
        self.assertIn(" path=hd24_via_6k", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == six_on(expected("R726", dsq=True)))

    def test_other_hd_rates_with_6k_on_refused(self):
        for fps, want in ((2, "st=refused_6k_on"), (0, "st=refused_6k_on"), (4, "st=refused_6k_on")):   # a14z: 120p too
            with self.subTest(fps=fps):
                img = six_on(up.stock_image())
                snap = bytes(img)
                vm = Cam(img, fmt=1, fps=fps)
                log = vm.run(vm.m["on"], (0, 0, 0, 0))
                self.assertIn(want, log)
                self.assertEqual(bytes(img), snap)

    def test_hd30_after_via6k_restores_then_refuses(self):
        img = six_on(up.stock_image())
        snap = bytes(img)
        vm = Cam(img, fmt=1, fps=3)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        vm.fps = 2
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn("units restored=209 stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=FHD ", log)                                # HD 30p: the HD drive route, 6K still ON
        self.assertIn("st=refused_6k_on", log)
        self.assertEqual(bytes(img), snap)

    def test_tag_hd_via_6k(self):
        img = six_on(up.stock_image())
        vm = HookCam(img, fmt=1, fps=3)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" apply mode=R726 ", log)
        self.assertEqual(vm.tkhd(1920, 1080), (1920 << 16, 1280 << 16, (1920 << 16, 1080 << 16)))
        self.assertEqual(vm.tkhd(1280, 720), (1280 << 16, 0x03555555, (1280 << 16, 720 << 16)))
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)
        vm.fps = 2                                                       # Record Setting changed while ON
        vm.col(2)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1080 << 16)

    def test_tag_4k_unchanged_by_6k_code(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=6, fps=3)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2560 << 16)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1080 << 16)

    def test_repair_via_6k_after_power_cycle(self):
        img = six_on(up.stock_image())
        vm = Cam(img, fmt=1, fps=3, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        power_cycle(img)
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        log = vm.tick()
        self.assertIn("OG_FIX playback_check=1 mode=R726 units target=202 stock=7 foreign=0", log)
        self.assertIn(" lockout sixk=on path=hd24_via_6k f120=stock g3c=00 guard_ro=00", log)
        self.assertIn(" repair stored=7 final_rb=ok st=ok", log)
        self.assertNotIn("6k=off_while_held", log)
        self.assertTrue(img == six_on(expected("R726", dsq=True)))

    def test_6k_off_while_held_switches_to_fhd(self):
        """a15: HD 24p through 6K, then 6K OFF (and a power OFF/ON): the next Playback entry restores R726 and
        applies FHD on Sony's own HD 24p drive."""
        img = six_on(up.stock_image())
        vm = HookCam(img, fmt=1, fps=3, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        img[SIXK_PA - PA0:SIXK_PA - PA0 + 4] = b"\x01\x4b\x7b\x44"       # 6K OFF (both blocks back to stock)
        img[SIXK_HD24_PA - PA0:SIXK_HD24_PA - PA0 + 2] = b"\x07\x20"
        power_cycle(img)
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        log = vm.tick()
        self.assertIn("held=R726+6k switch->FHD", log)
        self.assertIn(" restore mode=R726", log)
        self.assertIn(" final_rb=ok", log)
        want = expected_fhd(dsq=True)
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
        vm.col(2)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)


# ---------------------------------------------------------------- a11b: camera-log copy (FHD24 diagnostic)
CAMLOG_PA, CAMLOG_SIZE = 0x031A20E4, 0x2024
CAMLOG_DATA = CAMLOG_SIZE - 0x24


def camlog_pages(wp, magic=0x46554252, new=b"", old=b""):
    """The log area as av-cam leaves it: 0x24-byte header, then the ring; new lines before wp, old ones after it."""
    ring = bytearray(CAMLOG_DATA)
    ring[:len(new)] = new
    ring[wp:wp + len(old)] = old
    head = struct.pack("<6I", magic, CAMLOG_PA + 0x24 + 0x60000000, CAMLOG_DATA, 0x1234, 0, CAMLOG_PA + 0x24 + 0x60000000 + wp)
    area = head + bytes(0x24 - len(head)) + bytes(ring)
    base = CAMLOG_PA & ~0xFFF
    blob = bytes(CAMLOG_PA - base) + area
    blob += bytes(-len(blob) % 0x1000)
    return {base + o: blob[o:o + 0x1000] for o in range(0, len(blob), 0x1000)}


class TestOpenGateCamlog(unittest.TestCase):
    def on(self, six=False):
        img = six_on(up.stock_image()) if six else up.stock_image()
        vm = Cam(img, fmt=1 if six else 6, fps=3, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        return vm, img

    def entry(self, vm):
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        return vm.tick()

    def test_copied_oldest_first_at_playback_entry(self):
        vm, img = self.on()
        snap = bytes(img)
        old = b"[DrvSgc0Start]mode7,syncMode1,H455,V3300,VdNum1\n" + b"Lost CAMOUT_V\x00\n" * 4
        vm.low_mem = camlog_pages(wp=0x40, new=b"S-Ele Refresh!\n", old=old)
        log = self.entry(vm)
        want = old.replace(b"\x00", b"") + b"S-Ele Refresh!\n"
        self.assertEqual(vm.files["/tmp_bt/mods/og_camlog.txt"], b"OG_CAMLOG n=1 mode=R726 st=ok wp=00000040\n" + want)
        self.assertNotIn("OG_CAMLOG", log)                               # the main log stays quiet
        self.assertEqual(bytes(img), snap)                           # reads only

    def test_header_not_as_expected_copies_nothing(self):
        vm, img = self.on()
        vm.low_mem = camlog_pages(wp=0, magic=0x12345678, old=b"x\n")
        log = self.entry(vm)
        self.assertEqual(vm.files["/tmp_bt/mods/og_camlog.txt"],
                         b"OG_CAMLOG n=1 mode=R726 st=header_not_as_expected h=12345678 %08x 00002000\n"
                         % (CAMLOG_PA + 0x24 + 0x60000000))

    def test_bounded_and_only_while_held(self):
        vm, img = self.on(six=True)
        vm.low_mem = camlog_pages(wp=0, old=b"line\n")
        for i in range(8):
            self.assertEqual(self.entry(vm), "")
            head = vm.files["/tmp_bt/mods/og_camlog.txt"].split(b"\n", 1)[0]
            self.assertEqual(head, b"OG_CAMLOG n=%d mode=R726 via6k st=ok wp=00000000" % (i + 1))
        vm.files["/tmp_bt/mods/og_camlog.txt"] = b"kept"
        for _ in range(2):
            self.assertEqual(self.entry(vm), "")
        self.assertEqual(vm.files["/tmp_bt/mods/og_camlog.txt"], b"kept")   # bounded: 8 copies per ON
        vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)                     # nothing held: no copy
        vm.files.clear()
        self.entry(vm)
        self.assertEqual(vm.files, {})

    def test_area_inside_memrsv_and_not_forbidden(self):
        self.assertTrue(0x02E68000 <= CAMLOG_PA and CAMLOG_PA + CAMLOG_SIZE <= 0x048C6000)
        for f in FORBIDDEN:
            self.assertFalse(CAMLOG_PA <= f - 0x60000000 < CAMLOG_PA + CAMLOG_SIZE)



# ---------------------------------------------------------------- a14z: HD 120p 3:2 (mode FHD120, bit 0x400)
def expected_fhd2(dsq=True):
    img = up.stock_image()
    for u in FHD2:
        o = u["pa"] - PA0
        assert img[o:o + u["width"]] == u["stock"].to_bytes(u["width"], "little"), hex(u["pa"])
        img[o:o + u["width"]] = u["target"].to_bytes(u["width"], "little")
    if dsq:
        img[DSQ_PA - PA0:DSQ_PA - PA0 + 2] = DSQ_PATCH
        img[TOP_PA - PA0:TOP_PA - PA0 + 4] = TOP_PATCH
    return img


def fhd2_changed_bytes():
    return sum(1 for u in FHD2 for i in range(u["width"])
               if (u["stock"] >> 8 * i) & 0xFF != (u["target"] >> 8 * i) & 0xFF)


class TestOpenGateFHD120(unittest.TestCase):
    """a14z: FHD120 = XAVC S HD 120p 3:2 on Sony's live-view sensor readout (column 5 copy in column 19, mode 20
    column word 17 -> 19, timing 420 x 1430, +180 rows, CalcRC 3:2 byte) = test a14y "LV +180", camera-verified
    2026-12-23 (97.8 % x 97.7 % of a 3:2 photo, squeeze 1.183, no repeated frames). Picked at ON by XAVC S HD 120p."""

    def test_table_is_a14y_lv180(self):
        self.assertEqual(len(FHD2), 291)                                 # 290 own units + the shared CalcRC byte
        h120 = [dict(pa=int(a, 16), stock=int(b, 16), target=int(c, 16), width=int(w), modes=int(m, 16), cls=int(k))
                for a, b, c, w, s_, m, k, nm in re.findall(_UNIT_RE, (HERE / "og_avcam_sites_hd120.h").read_text())]
        lv180 = sorted((u["pa"], u["stock"], u["target"], u["width"], u["cls"]) for u in h120 if u["modes"] & 0x400)
        self.assertEqual(sorted((u["pa"], u["stock"], u["target"], u["width"], u["cls"]) for u in FHD2), lv180)
        tbb = [u for u in FHD2 if u["cls"] == 5]
        self.assertEqual([(u["pa"], u["target"]) for u in tbb], [(0x035D6432, 0x0E)])   # the 3:2 byte, R726's unit
        self.assertTrue(tbb[0]["modes"] & 0x8000 and tbb[0]["modes"] & FHD_BIT)
        for u in FHD2:
            with self.subTest(pa=hex(u["pa"])):
                self.assertTrue(0x02E68000 <= u["pa"] < 0x048C6000)
                for f in FORBIDDEN:
                    self.assertFalse(u["pa"] < f - 0x60000000 + 4 and f - 0x60000000 < u["pa"] + u["width"])
                if u["cls"] != 5:
                    for v in SITES:
                        if v is not u and not v["modes"] & (FHD_BIT | FHD2_BIT):
                            self.assertFalse(v["pa"] < u["pa"] + u["width"] and u["pa"] < v["pa"] + v["width"],
                                             f"{u['name']} {u['pa']:#x} overlaps {v['name']} {v['pa']:#x}")
        # FHD (HD 24p / 30p / 60p) kept unit for unit next to it
        self.assertEqual(len(FHD), 93)

    def test_hd120_apply_restore_exact(self):
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=4)
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn("OG_ON rsn=1 mode=FHD120 ", log)
        self.assertIn(" build=a7mods-a15c", log)
        self.assertIn(" setting=hd120", log)
        self.assertIn(" row20 t14=46,0,455,1320,455,1320 rt10=923,1,24 rt18=3236,00000293,02940294,2135467 rt40=3236,"
                      "00000293,02940294,2135467", log)
        self.assertIn(" lockout sixk=stock f120=stock g3c=00", log)
        self.assertIn("xdirty=0", log)
        self.assertIn(f"final_rb=ok units={len(FHD2)} bytes={fhd2_changed_bytes()}", log)
        self.assertIn(" tbb=14->0e", log)
        self.assertIn(" NEXT: movie mode in XAVC S HD 120p only", log)
        self.assertIn(" st=ok", log)
        want = expected_fhd2(dsq=True)
        self.assertTrue(img == want, up.first_diff(bytes(img), bytes(want)))
        self.assertIn(" st=ok_unchanged", vm.run(vm.m["on"], (0, 0, 0, 0)))
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn(f"units restored={len(FHD2)} stock=0 skipped=0 err=0", log)
        self.assertTrue(img == up.stock_image(), up.first_diff(bytes(img), bytes(up.stock_image())))

    def test_switch_hd60_hd120_4k(self):
        """Each ON restores the held table first, then applies the one the Record Setting picks."""
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=0)
        self.assertIn(" mode=FHD ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        vm.fps = 4
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(f"units restored={len(FHD)} stock=0 skipped=0 err=0", log)
        self.assertIn(" mode=FHD120 ", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected_fhd2(dsq=True))
        vm.fps = 0
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(f"units restored={len(FHD2)} stock=0 skipped=0 err=0", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected_fhd(dsq=True))
        vm.fmt, vm.fps = 6, 3
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn(" mode=R726 ", log)
        self.assertIn(" st=ok", log)
        vm.fmt, vm.fps = 1, 4
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn("units restored=209 stock=0 skipped=0 err=0", log)
        self.assertIn(" st=ok", log)
        self.assertTrue(img == expected_fhd2(dsq=True))

    def test_tag_hd120(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=4)
        self.assertIn(" mode=FHD120 ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)            # 3:2: 1920 x 1280 (squeeze 1.183 measured)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)
        vm.fps = 0                                                       # HD 60p with the 120p table held: no tag
        vm.col(2)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1080 << 16)
        vm.fps = 4
        vm.col(2)
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)

    def test_repair_fhd120_after_power_cycle(self):
        regl = [u for u in FHD2 if u["cls"] == 1]
        self.assertGreater(len(regl), 0)
        img = up.stock_image()
        vm = Cam(img, fmt=1, fps=4, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        power_cycle(img, regl)
        vm.pb = 0
        vm.tick()
        vm.pb = 1
        log = vm.tick()
        self.assertIn(f"OG_FIX playback_check=1 mode=FHD120 units target={len(FHD2) - len(regl)} stock={len(regl)} "
                      "foreign=0", log)
        self.assertIn(f" repair stored={len(regl)} final_rb=ok st=ok", log)
        self.assertTrue(img == expected_fhd2(dsq=True))

    def test_hd120_lockouts(self):
        for poke, want in ((F120, " final_rb=ok"), (None, "st=refused_6k_on")):
            with self.subTest(want=want):
                img = six_on(up.stock_image()) if poke is None else up.stock_image()
                for pa, b in poke or []:
                    img[pa - PA0:pa - PA0 + len(b)] = b
                snap = bytes(img)
                vm = Cam(img, fmt=1, fps=4)
                log = vm.run(vm.m["on"], (0, 0, 0, 0))
                self.assertIn(" mode=FHD120 ", log)
                self.assertIn(want, log)
                if poke is None:
                    self.assertEqual(bytes(img), snap)
                else:                                        # a15c: Face Track 120p ON, FHD120 applied
                    self.assertIn(" f120=on ", log)
                    self.assertTrue(img == f120_on(expected_fhd2(dsq=True)))

    def test_boot_built_row20_mismatch_refuses_every_mode(self):
        """Row 20 values are boot-built: a value other than the camera's refuses every mode, nothing written."""
        for fmt, fps, mode in ((1, 4, "FHD120"), (1, 0, "FHD"), (6, 3, "R726")):
            for pa, val in ((T14_ROW20_PA + 8, 456), (RT18_ROW20_PA + 4, 3235)):
                with self.subTest(mode=mode, pa=hex(pa)):
                    img = up.stock_image()
                    img[pa - PA0:pa - PA0 + 4] = struct.pack("<I", val)
                    snap = bytes(img)
                    vm = Cam(img, fmt=fmt, fps=fps)
                    log = vm.run(vm.m["on"], (0, 0, 0, 0))
                    self.assertIn(f" mode={mode} ", log)
                    self.assertIn("st=refused_not_stock nothing_written", log)
                    self.assertEqual(bytes(img), snap)



# ---------------------------------------------------------------- a15: switch at a Playback entry
def f120_on(img):
    for pa, b in F120:
        img[pa - PA0:pa - PA0 + len(b)] = b
    return img


class TestOpenGateAuto(unittest.TestCase):
    """a15: at each Playback entry the Record Setting, 6K and Face Track 120p are compared with the last ON or switch.
    A change does what a manual Open Gate ON does in Playback: restore of the held mode with every check, then the
    apply of the mode the setting asks for, with every check. Once per change; a failed switch stops switching."""

    def entry(self, vm):
        vm.pb = 0
        self.assertEqual(vm.tick(), "")                      # movie mode: nothing, whatever the setting
        vm.pb = 1
        return vm.tick()

    def test_120p_to_60p_and_back(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=4, stills=False, pb=1)
        self.assertIn(" mode=FHD120 ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertTrue(img == expected_fhd2(dsq=True))
        vm.fps = 0
        log = self.entry(vm)
        self.assertIn("OG_AUTO setting fmt=01 fps=00 6k=0 f120=0 was=80000401 held=FHD120 switch->FHD", log)
        self.assertIn("OG_ON rsn=3 mode=FHD ", log)
        self.assertIn(" restore mode=FHD120", log)
        self.assertIn(" setting=hd60", log)
        self.assertIn(" final_rb=ok", log)
        self.assertTrue(img == expected_fhd(dsq=True), up.first_diff(bytes(img), bytes(expected_fhd(dsq=True))))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        self.assertEqual(vm.rp()["au_n"], 1)
        vm.fps = 4
        log = self.entry(vm)
        self.assertIn("held=FHD switch->FHD120", log)
        self.assertIn(" setting=hd120", log)
        self.assertTrue(img == expected_fhd2(dsq=True))
        self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        log = vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        self.assertIn("err=0", log)
        self.assertTrue(img == up.stock_image())

    def test_once_per_change(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=4, stills=False, pb=1)
        vm.run(vm.m["on"], (0, 0, 0, 0))
        vm.fps = 0
        self.assertIn("switch->FHD", self.entry(vm))
        snap = bytes(img)
        log = self.entry(vm)                                 # same setting: only the usual repair check
        self.assertNotIn("OG_AUTO", log)
        self.assertNotIn("OG_ON", log)
        self.assertEqual(bytes(img), snap)
        self.assertEqual(vm.rp()["au_n"], 1)

    def test_hd_rates_share_tables(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=0, stills=False, pb=1)
        self.assertIn(" mode=FHD ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        snap = bytes(img)
        for fps in (3, 2, 0):
            vm.fps = fps
            log = self.entry(vm)
            self.assertIn("held=FHD st=same_tables (nothing to rewrite)", log)
            self.assertNotIn("OG_ON", log)
            self.assertEqual(bytes(img), snap)
            self.assertEqual(vm.tkhd(1920, 1080)[1], 1280 << 16)
        self.assertEqual(vm.rp()["au_n"], 0)

    def test_unsupported_setting_idles_then_reapplies(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=6, fps=3, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        vm.fps = 2                                           # XAVC S 4K 30p
        log = self.entry(vm)
        self.assertIn("held=R726 not_supported: restore the held mode, then idle", log)
        self.assertIn(" restore mode=R726", log)
        self.assertIn("st=refused_record_setting", log)
        self.assertIn("OG_AUTO st=idle", log)
        self.assertTrue(img == up.stock_image(), up.first_diff(bytes(img), bytes(up.stock_image())))
        self.assertEqual(vm.rp()["applied"], 0)
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2160 << 16)
        vm.fps = 3                                           # back to XAVC S 4K 24p
        log = self.entry(vm)
        self.assertIn("held=0 switch->R726", log)
        self.assertIn(" final_rb=ok", log)
        self.assertTrue(img == expected("R726"))
        self.assertEqual(vm.tkhd(3840, 2160)[1], 2560 << 16)

    def test_on_refused_by_setting_applies_after_change(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=6, fps=2, stills=False, pb=1)  # XAVC S 4K 30p at ON
        log = vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertIn("st=refused_record_setting", log)
        self.assertIn(" repair_tick=on (slot 6", log)      # idle: the tick watches for a supported setting
        self.assertTrue(img == up.stock_image())
        vm.fmt, vm.fps = 1, 0
        log = self.entry(vm)
        self.assertIn("held=0 switch->FHD", log)
        self.assertIn(" final_rb=ok", log)
        self.assertTrue(img == expected_fhd(dsq=True))

    def test_face_track_120p_on_switches_and_toggles_write_nothing(self):
        """a15c: Face Track 120p ON with Open Gate: 60p -> 120p switches to FHD120 with Face Track's bytes untouched;
        turning Face Track OFF or ON later is the same tables (nothing rewritten)."""
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=0, stills=False, pb=1)
        self.assertIn(" mode=FHD ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        f120_on(img)
        vm.fps = 4
        log = self.entry(vm)
        self.assertIn("f120=1", log)
        self.assertIn("held=FHD switch->FHD120", log)
        self.assertIn(" lockout sixk=stock f120=on", log)
        self.assertIn(" final_rb=ok", log)
        self.assertNotIn("refused", log)
        self.assertTrue(img == f120_on(expected_fhd2(dsq=True)))
        for pa, b in F120:                                   # Face Track 120p OFF
            img[pa - PA0:pa - PA0 + len(b)] = up.stock_image()[pa - PA0:pa - PA0 + len(b)]
        log = self.entry(vm)
        self.assertIn("f120=0", log)
        self.assertIn("st=same_tables", log)
        self.assertTrue(img == expected_fhd2(dsq=True))
        f120_on(img)                                         # and ON again
        log = self.entry(vm)
        self.assertIn("st=same_tables", log)
        self.assertTrue(img == f120_on(expected_fhd2(dsq=True)))

    def test_failed_switch_stops_switching(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=6, fps=3, stills=False, pb=1)
        self.assertIn(" st=ok", vm.run(vm.m["on"], (0, 0, 0, 0)))
        u = up.units_of("R726", NTSC)[40]
        put(img, u, u["stock"] ^ u["target"] ^ 0x1)          # a value that is neither stock nor Open Gate
        if u["stock"] ^ u["target"] ^ 0x1 in (u["stock"], u["target"]):
            put(img, u, (u["stock"] + 3) & ((1 << (8 * u["width"])) - 1))
        vm.fmt, vm.fps = 1, 0
        log = self.entry(vm)
        self.assertIn("switch->FHD", log)
        self.assertNotIn(" apply mode=FHD", log)            # nothing applied on top of a held mode
        self.assertIn("OG_AUTO st=stopped", log)
        snap = bytes(img)
        vm.fps = 2
        log = self.entry(vm)
        self.assertNotIn(" apply mode", log)
        self.assertEqual(bytes(img), snap)

    def test_no_switch_in_movie_mode(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=6, fps=3, stills=False, pb=1)
        vm.run(vm.m["on"], (0, 0, 0, 0))
        snap = bytes(img)
        vm.pb = 0
        vm.fmt, vm.fps = 1, 4
        for _ in range(5):
            self.assertEqual(vm.tick(), "")
        self.assertEqual(bytes(img), snap)

    def test_change_in_playback_switches_without_leaving(self):
        """a15b: Record Setting changed from MENU while Playback stays open: switched within about 1 s, before the
        owner leaves Playback (no movie live view on the old mode's tables)."""
        img = up.stock_image()
        vm = HookCam(img, fmt=1, fps=0, stills=False, pb=1)
        self.assertIn(" mode=FHD ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual("".join(vm.tick() for _ in range(6)), "")   # Playback open, nothing changed: quiet
        vm.fps = 4
        log = "".join(vm.tick() for _ in range(5))
        self.assertIn("held=FHD switch->FHD120", log)
        self.assertIn(" final_rb=ok", log)
        self.assertTrue(img == expected_fhd2(dsq=True))
        self.assertEqual(vm.rp()["au_n"], 1)
        self.assertEqual("".join(vm.tick() for _ in range(8)), "")   # once per change
        power_cycle(img, [u for u in FHD2 if u["cls"] == 1][:3])
        self.assertEqual("".join(vm.tick() for _ in range(8)), "")   # the repair waits for a Playback entry
        log = self.entry(vm)
        self.assertIn(" repair stored=3", log)

    def test_manual_on_resets_the_reference(self):
        img = up.stock_image()
        vm = HookCam(img, fmt=6, fps=3, stills=False, pb=1)
        vm.run(vm.m["on"], (0, 0, 0, 0))
        self.assertEqual(vm.rp()["sig"], 0x80000306)
        vm.run(vm.m["off"], (0, 0, 0, 0), reason=0)
        vm.fmt, vm.fps = 1, 4
        self.assertIn(" mode=FHD120 ", vm.run(vm.m["on"], (0, 0, 0, 0)))
        self.assertEqual(vm.rp()["sig"], 0x80000401)
        self.assertNotIn("OG_AUTO", self.entry(vm))


if __name__ == "__main__":
    unittest.main()
