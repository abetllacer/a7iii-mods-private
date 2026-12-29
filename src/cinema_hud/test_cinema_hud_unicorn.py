#!/usr/bin/env python3
"""Unicorn tests for CinemaHUD.mod (ILCE-7M3 4.04, experimental GPU postRender renderer).

Emulates: syscalls (open/read/write/close/mmap2/nanosleep/clock_gettime/rt_sigprocmask/clone), /proc/self/maps,
the read-only movie OSD plane (640x480 RGBA4444, mapped UC_PROT_READ to prove zero /dev/mem writes),
WrapperSettingUtil::isMovieRecording, GraphicsEngine::sys_getInstance/postRender, ux_get_canvas,
ux_set_scissor, ux_begin_scene, ux_end_scene, and GraphicsContext3DOGL::fillRect.
"""
import json
import os
import pathlib
import re
import struct
import unittest

from unicorn import (
    Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_HOOK_INTR, UC_HOOK_CODE,
    UC_HOOK_MEM_WRITE_PROT, UC_HOOK_MEM_WRITE, UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC, UC_PROT_ALL,
)
from unicorn.arm_const import (UC_ARM_REG_CPSR, UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC,
    UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
    UC_ARM_REG_R5, UC_ARM_REG_R7, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC,
)

HERE = pathlib.Path(__file__).resolve().parent
BUILD = HERE / os.environ.get("CINEMA_HUD_BUILD", "build")   # h15: CINEMA_HUD_BUILD=build_dprobe for the probe build
MOD = BUILD / "CinemaHUD.mod"
SYMS = json.loads((BUILD / "symbols.json").read_text())
DPROBE = "hud_dp_api" in SYMS["symbols"]
FNTILES = "fnt_api" in SYMS["symbols"]
FNT_SETTEXT_FP = bytes.fromhex("d0f8dc322de9f0418b4200af")
FNT_ICON_FP = bytes.fromhex("b0b500af0446fff7bcffb0f1")

MOD_BASE, STACK_TOP = 0x50000000, 0x50400000
ANON_BASE = 0x52000000           # keeper stack (mmap anon)
OSD_VA, OSD2_VA = 0x51000000, 0x51200000
GFXENG_VA = 0x54000000           # emulated ux::gfxeng::GraphicsEngine instance
CANVAS_VA = 0x54010000           # emulated GraphicsContext3DOGL instance

LIVE_VU, REF_VU = 0x18000000, 0x1436c000
LIVE_OBJ, REF_OBJ = 0x19000000, 0x062c0000

ISREC = LIVE_VU + 0x2eddb2
ISREC_FP = bytes.fromhex("80b5162200af0323bde8804071f60dbb")

OBJ_GET_INST   = LIVE_OBJ + 0x5e1078
OBJ_POSTRENDER = LIVE_OBJ + 0x5e1426
OBJ_GET_CANVAS = LIVE_OBJ + 0x60dfb0
OBJ_SET_SCISS  = LIVE_OBJ + 0x611fb4
OBJ_BEGIN_SC   = LIVE_OBJ + 0x6120e8
OBJ_END_SC     = LIVE_OBJ + 0x61211e
OBJ_FILL_RECT  = LIVE_OBJ + 0x812344

POSTRENDER_FP = bytes.fromhex("90f83132b0b5054600af9bb1d0f82c32")
OBJ_REDRAW = LIVE_OBJ + 0x5e1320   # GraphicsEngine full-redraw request (32-byte fingerprint)
REDRAW_FP = bytes.fromhex("98b500af1ef72ce5044640b100f1740024f276fa48f209fc012384f8243298bd")
# Sony's "full redraws pending" count (issue #12 method): reader + count-down, render's use of them, the .bss byte
OBJ_PEND_RD = LIVE_OBJ + 0x614ca8
PEND_FP = bytes.fromhex("044b80b57b4400af1878003818bf012080bd00bf80e7cd00"
                        "044b80b57b4400af1a780ab1013a1a7080bd00bf68e7cd00")
OBJ_RENDER = LIVE_OBJ + 0x5e84a0
# h8: render's entry (the loader hooks its first 12 bytes), the call it makes there (render table +0x0c) and where the
# hook's replay hands back (+0x5e849c, bl +0x6121b8)
OBJ_RENDER_IN, OBJ_RTAB, OBJ_RENDER_BACK = LIVE_OBJ + 0x5e8490, LIVE_OBJ + 0x60de5c, LIVE_OBJ + 0x5e849c
RENDER_IN_FP = bytes.fromhex("b0b5044682b000af25f0e0fc")
RENDER_FP = bytes.fromhex("94f8323273b925f0e5fc40b104f174001df2b6f941f249fb25f0e8fc02e02046f8f747ff")
PEND_BYTE = LIVE_OBJ + 0x12f3430
# Sony Info (test h2): Sony's view-status getters (viewUnified2), Widget::getParent + helper, setMode and ~Widget
# (libObj) 4.04
SI_MOVST, SI_PBBASE = LIVE_VU + 0x2f37f4, LIVE_VU + 0x2f35a8
SI_MOVST_FP = bytes.fromhex("044b054a7b4480b500af9b581868c0f3c02080bd38005f0054540000")
SI_PBBASE_FP = bytes.fromhex("0e4b0f4a7b4480b500af9b58186810f0800f0bd110f0400f0ad110f0200f09d110f0100f08d100f0005080bd"
                             "802080bd402080bd202080bd102080bd84025f0054540000")
OBJ_SETMODE, OBJ_GETPARENT, OBJ_GPH = LIVE_OBJ + 0x5e255c, LIVE_OBJ + 0x5e2808, LIVE_OBJ + 0x5fb828
OBJ_SETFILTER, OBJ_RA_SETFILTER = LIVE_OBJ + 0x5e2524, LIVE_OBJ + 0x5f6bf4
FFC_SETFILTER_FP = bytes.fromhex("80b5303000afbde8804014f061bb80b5")
FFC_RA_SETFILTER_FP = bytes.fromhex("b0b50a4600af00f13c010446ecf748fc")
FFC_UI_CLASSES = [0x8dc020, 0x8d9fa8, 0x8d5a20, 0x8d1b70, 0x8d8980, 0x8db1c0, 0x8bb4b8, 0x8dced0, 0x8d9c10]
OBJ_QUAD, OBJ_QUADUV = LIVE_OBJ + 0x80aa40, LIVE_OBJ + 0x80a758
QUAD_FP = bytes.fromhex("2de9f04f2ded068b87b09846")
QUADUV_FP = bytes.fromhex("2de9f04f2ded068b87b09946")
SETMODE_FP = bytes.fromhex("b0b5c9b290f8213000af0446")       # the 12 bytes the loader checks and replaces
OBJ_WDTOR = LIVE_OBJ + 0x5e25f8                                 # ux::wgtsys::Widget::~Widget() D2
WDTOR_FP = bytes.fromhex("98b50446094b00af094a7b44")
WDTOR_GOT = 0x00c88852 + LIVE_OBJ + 0x5e2606                     # r3 after Sony's ldr r3,[pc,#0x24]; add r3,pc
SI_GP_FP = bytes.fromhex("80b500af19f01cf8")
SI_GPH_FP = bytes.fromhex("98b5041d00af20462bf28dfb38b120462bf289fb2bf287fb003818bf012098bdb0b500af0446fff7ebff38b1"
                          "201df7f79bf818b1bde8b040f7f788b8b0bd")
# the 48 class vtables (viewUnified2 offsets), in the mod's class-index order: [0..13] since test h, [14..47] test h3
SI_VT = [0x8c75d8, 0x8bb120, 0x8b7bf0, 0x8c7970, 0x8b2fa0, 0x8aea70, 0x8c5d18, 0x8c12a8, 0x8c7410, 0x8babd0,
         0x8b9308, 0x8c6420, 0x8c6978, 0x8cb238, 0x8b9f70, 0x8b0c18, 0x8bc9f0, 0x8c7248, 0x8c77a8, 0x8c27e8,
         0x8b4a48, 0x8c4600, 0x8ae358, 0x8b2dd8, 0x8c8408, 0x8ad8b0, 0x8c2298, 0x8c2450, 0x8bf480, 0x8ade08,
         0x8bcd88, 0x8be648, 0x8b2328, 0x8bfd50, 0x8c5ed0, 0x8c9b28, 0x8b56b0, 0x8b26b8, 0x8c3450, 0x8c5268,
         0x8bd9e8, 0x8c4d18, 0x8b6bf0, 0x8b5a30, 0x8c4ee8, 0x8aefc0, 0x8c0d58, 0x8b06c8,
         # [48..69] test h5 (hud_si_vt2): PictureProfile, ArtFilter, RemoteControl, MediaMovieDualRec,
         # LabelMovieRemainRelayRec, AfPoint, SmileShutter, MovieFileFormat, CautionSteady, Bluetooth, NFCShooting,
         # Airplane, LocationInfoDisp, CopyrightInformation, TransferStatus, CtrlWithSmartphone, SLogDispAssist,
         # SteadyShotBody, HfrRecFramerate, HfrRecTiming, RelayRecMediaWritingAnimation, RemainMediaWritingAnimation
         0x8bf648, 0x8ba850, 0x8c85d8, 0x8b34f8, 0x8bc4b0, 0x8bd2e0, 0x8be0f8, 0x8b7698, 0x8ba140, 0x8c1470,
         0x8c10e0, 0x8bd660, 0x8b6dc0, 0x8c2d38, 0x8b0178, 0x8b3c00, 0x8bbf50, 0x8b24f0, 0x8c9eb8, 0x8c5b50,
         0x8bf810, 0x8bcbb8]
assert len(SI_VT) == 70 and len(set(SI_VT)) == 70
# test h4: Widget::getPrevSibling / getNextSibling / getFirstChild (entries) and the bytes the mod checks (libObj 4.04)
OBJ_PREVSIB, OBJ_NEXTSIB, OBJ_FIRSTCH = LIVE_OBJ + 0x5e283e, LIVE_OBJ + 0x5e2848, LIVE_OBJ + 0x5e2878
SI_TW_FP = {   # libObj offset -> bytes, in hud_si_api order [4], [7]..[11]
    0x5e283e: bytes.fromhex("80b500af19f010f880bd80b500af19f016f880bd80b5002000af80bd80b5002000af80bd80b5002000af80bd"
                            "80b5043000afbde8804044f299bb80b5043000af44f2fafa18b1bde8804010f074b880bd"),
    0x5fb866: bytes.fromhex("80b5043000af2bf275fb18b1bde88040f7f77db880bd80b5043000af2bf20cfb18b1bde88040f7f772b880bd"),
    0x826e76: bytes.fromhex("036880b500afdb68984720b108f09dfa08b1043880bd80bd80b5043000af08f002fa00b1043880bd80b5043000af"
                            "08f085f800b1043880bd"),
    0x826f4e: bytes.fromhex("c06880b520f0030000af80bd80b5043000af08f039f800b1043880bd"),
    0x82efb2: bytes.fromhex("80b500af006880bd036880b503f0030341ea030300af036080bd80b520f0030000af80bd80b500af4068bde88040"
                            "fff7f4bf"),
    0x82f3c0: bytes.fromhex("80b500af0068bde88040fff7ffbd"),
}
ST_NODE_MAX, ST_DEPTH, ST_VT_MAX = 2048, 32, 160
SI_TRK = 128                 # SI_TRK_MAX
SI_EV = 16                   # SI_EV_MAX
LIB_DIR = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib"))

LR_SENT = 0x500ff000
PLANE_PA, PLANE2_PA = 0xfe33a000, 0xfe3d0000
OSD_BYTES = 640 * 480 * 2
W, H = 640, 480
COL_RED = (255, 0, 0, 255)
COL_YELLOW = (255, 232, 0, 255)
COL_CYAN = (0, 232, 255, 255)
COL_WHITE = (255, 255, 255, 255)

def cross_rects(og=0):
    y = 0 if og == 3 else 26 if og == 2 else 60
    h = 428 if og >= 2 else 360
    cy = y + h // 2
    return [("rect", COL_WHITE, (312, cy, 16, 1)), ("rect", COL_WHITE, (320, cy - 8, 1, 16))]
AVCAM_VA, AVCAM_PA = 0x55000000, 0x03e0d000   # page holding Open Gate's fe_rec_0a rows (read-only)
DSQ_VA, DSQ_PA = 0x55100000, 0x03d7b000       # a13: page holding Open Gate's LV Desqueeze branch (read-only)
DSQ_CTX_STOCK = bytes.fromhex("4368012b03d006d3022b0ed1")    # a17: at +0x22A; +0x22E = 03d0 stock / 05d0 desqueezed
DSQ_CTX_ON = bytes.fromhex("4368012b05d006d3022b0ed1")
TOP_VA, TOP_PA = 0x55200000, 0x03a6e000       # a19: page holding Open Gate a9's top site (read-only)
TOP_CTX_STOCK = bytes.fromhex("012b3bd1408a122171f706f3")    # at +0x928; +0x92A..D = 3bd1 408a / 12d0 3ae0 (top)
TOP_CTX_ON = bytes.fromhex("012b12d03ae0122171f706f3")
HD_VA, HD_PA = 0x55300000, 0x03e15000         # HD Open Gate's fhd_dfe_drv words at +0x7d0 / +0x810 (read-only)
ANAM_VA, ANAM_PA = 0x55800000, 0x04696000     # Anamorphic mailbox page (read-only)
# h13 Focus Frame: the real 4.04 av-cam pages (MapGen's idle-frame run tables; the four MapGen stubs, read only)
AVCAM_BIN = LIB_DIR.parents[2] / "a7m3_inputs" / "av-cam.bin"
AV_BASE, AV_PA_DELTA = 0x635C6000, 0x60000000
FFC_VA, FFC_PA = 0x55400000, 0x04743000
FFC_CODE_VA, FFC_CODE_PA = 0x55500000, 0x03765000
P422_VA, P422_PA = 0x55600000, 0x03e34000     # Pro 422 Advanced avc + br encoder table page (read-only)
FFC_TAB_OFFS = (0xd88, 0x9b8)                 # thick (OSD type 0x1e), thin (0x1f, 0x24, 0x25)
FFC_GREY, FFC_YELLOW = 0xaaaf, 0xfe0f
_AV = AVCAM_BIN.read_bytes()
FFC_PAGE0 = _AV[FFC_PA + AV_PA_DELTA - AV_BASE:FFC_PA + AV_PA_DELTA - AV_BASE + 0x1000]
FFC_CODE0 = _AV[FFC_CODE_PA + AV_PA_DELTA - AV_BASE:FFC_CODE_PA + AV_PA_DELTA - AV_BASE + 0x1000]
P422_PAGE0 = _AV[P422_PA + AV_PA_DELTA - AV_BASE:P422_PA + AV_PA_DELTA - AV_BASE + 0x1000]
del _AV


def _ffc_grey():
    """Page offsets of the grey colour halfwords, parsed here from the image (not from the mod's header)."""
    out = []
    for t in FFC_TAB_OFFS:
        p = t
        while struct.unpack_from("<H", FFC_PAGE0, p)[0] != 0xffff:
            if struct.unpack_from("<H", FFC_PAGE0, p + 6)[0] == FFC_GREY:
                out.append(p + 6)
            p += 8
    return sorted(out)


FFC_GREY_OFFS = _ffc_grey()
assert len(FFC_GREY_OFFS) == 28, len(FFC_GREY_OFFS)
HD_STOCK = (0x00080470, 0x00060470)
HD_FHD = (0x00080540, 0x00060540)              # HD 24p / 30p / 60p (+208 rows)
HD_F120 = (0x00080524, 0x00060524)             # HD 120p (+180 rows)
# Exposure Info getters (viewUnified2.so 4.04): address and first bytes (the mod's fingerprints)
EX_FN = {
    1: (LIVE_VU + 0x2e603c, "90b587b000af0021381d77f6f4e80f4835213a1d7844002377f6ccef40b1381d4ff4dc717bf6"),
    2: (LIVE_VU + 0x2e608c, "90b587b000af0021381d77f6cce80f4835213a1d7844002377f6a4ef40b1381d40f2b9117bf6"),
    3: (LIVE_VU + 0x2dc27c, "90b587b000af0021381d80f6d4ef104848213a1d7844002381f6acee48b1381d4ff4fa7185f6b8fa18b185f6b1fa"),
    4: (LIVE_VU + 0x2dc428, "0022094bb0b5114600af7b44074c1c5915191459844208bf69680832b2f5f07ff4d10846"),
    5: (LIVE_VU + 0x456210, "2de9f04f87b0002400af0c608946146021461c60381d92469b4607f502e82e4834213a1d2346784407f5daee"
                            "002843d0381d40f27e210bf585fa044600283cd0381d40f2b5110bf5ddfa054670b3381d4ff4db710bf5d6fa"
                            "064648b3381d40f2b7110bf5cffa"),
    6: (LIVE_VU + 0x2ccf9c, "90b587b000af0021381d90f644e90f4833213a1d7844002391f61ce840b1381d4ff4d77194f6"),
    7: (LIVE_VU + 0x2cd074, "90b587b000af0021381d90f6d8e80f4833213a1d7844002390f6b0ef40b1381d40f2b11194f6"),
    # model reader (test c): getModelInfo, CmnModelAndTreeId::getInstance / movie / still model names
    8: (LIVE_VU + 0x2db39a, "2de9f04182b00d461446064602af98467df6eeef31462a462346cdf80080c0f0dafcbd46"),
    9: (LIVE_VU + 0x3de0d0, "b0b500af0c4d0d4c7d447c442b6813f0010f0ed128467bf56eee50b1284681f5"),
    10: (LIVE_VU + 0x3de2c8, "b0b5054600af074c16f786fb28467c44fff7e2ff10b104487844b0bd034be058b0bd"),
    11: (LIVE_VU + 0x3de328, "90b583b000af0446381d7cf532e97ff5c2ea78b1381d002111f7b0f910b32046fff7d6fff0b92046fff7a6ff40b10f4c"),
    # battery request element (test f): parameter clone (new + ctor from (*src)+0x10) and the integer ctor
    20: (LIVE_VU + 0x1617f4, "b0b5054600af1420f6f73eef29690446fff7e2ff2046b0bd"),
    21: (LIVE_VU + 0x1617cc, "f8b50e4600af0121054c0546fcf75eeb044b7c442846e3582e6108332b60f8bd"),
}
# model names in viewUnified2 .rodata (data words, no Thumb bit) and libObj ParamList ctor / dtor / get
EX_STR = {12: (LIVE_VU + 0x63fc55, b"@M00B\0"), 13: (LIVE_VU + 0x641a1d, b"@M007\0"),
          14: (LIVE_VU + 0x652b94, b"model/POWER\0"), 15: (LIVE_VU + 0x63fcaa, b"model/CAMERA\0"),
          22: (LIVE_VU + 0x64029b, b"@M00A\0")}
MR_OBJ = {
    16: (LIVE_OBJ + 0x863aaa, "2de9f041044600af0c200e469cf4cee74ff000080546fff76cf9256004209cf4"),
    17: (LIVE_OBJ + 0x862e4c, "4268b0b50446136800af013b1360abb9fff749ff25682db12846fff7baff2846"),
    18: (LIVE_OBJ + 0x863894, "2de9f04389b0dff80c8100af04460369f8440e4615461b78002b50d083681b78002b43d000213846a5f4c0f138463146"),
    19: (LIVE_OBJ + 0x863c02, "f0b583b000af04460d467a601646cab11046fff707f8a8b9a368294607f1080518703046fef7d4ffe36855f8040d1968"),
}
# h12 HDMI 4K Info+Face: the three sites and their patched bytes (klauckter's tested_sites.json, issue #13); the stock
# bytes are read from the real 4.04 libraries
HDMI_SITES = [
    (LIVE_VU + 0x2d2b3c, "viewUnified2.so", 0x2d2b3c,
     "314603b10021fef77ffcfef7f9fe00bbfef7defee8b1fef783fb10b12046fff7affd404690b999f17ff950b17860391d054887f672e8"
     "7968014302d1fef7f8fe04e0fef745ff01e0e60e0701"),
    (LIVE_VU + 0x2d2b88, "viewUnified2.so", 0x2d2b88, "2046fef767ff07f11000"),
    (LIVE_OBJ + 0xb49444, "libObj.so", 0xb49444, "42f2da31002973f0f7a84cf2a102934273f0f5a80123336042f2dd3342f2de32"),
]
HDMI_PAGES = ((LIVE_VU + 0x2d2000, "viewUnified2.so", 0x2d2000), (LIVE_OBJ + 0xb49000, "libObj.so", 0xb49000))


def _lib_bytes(lib, off, n):
    with open(LIB_DIR / lib, "rb") as f:
        f.seek(off)
        return f.read(n)


HDMI_STOCK = [_lib_bytes(lib, off, len(bytes.fromhex(t)) ) for _, lib, off, t in HDMI_SITES]
# h14 audio meter: the two model names Sony's meter widget queries and the PLT stub it calls for
# BackupManager::Bkup_Read(int, void *) (ARM code), real viewUnified2.so 4.04 bytes
AM_PARTS = {"alm": (LIVE_VU + 0x743a5e, _lib_bytes("viewUnified2.so", 0x743a5e, 24)),
            "mic": (LIVE_VU + 0x72619c, _lib_bytes("viewUnified2.so", 0x72619c, 10)),
            "bk": (LIVE_VU + 0x159c54, _lib_bytes("viewUnified2.so", 0x159c54, 12))}
assert AM_PARTS["alm"][1] == b"model/AUDIO_LEVEL_METER\0" and AM_PARTS["mic"][1] == b"model/MIC\0"
assert AM_PARTS["bk"][1] == bytes.fromhex("07c68fe28aca8ce288f6bce5")
AM_BKUP = AM_PARTS["bk"][0]


def _lib_va(lib, va, n):
    """Bytes at a virtual address of a library (its data segment is not at the same file offset)."""
    from elftools.elf.elffile import ELFFile
    with open(LIB_DIR / lib, "rb") as f:
        for seg in ELFFile(f).iter_segments():
            if seg["p_type"] == "PT_LOAD" and seg["p_vaddr"] <= va < seg["p_vaddr"] + seg["p_filesz"]:
                f.seek(seg["p_offset"] + va - seg["p_vaddr"])
                return f.read(n)
    raise KeyError(f"{lib} {va:#x}")


# h15 display probe (build_dprobe only, cinema_dprobe.inc.h): hud_dp_api [0]..[10], real 4.04 bytes. The pages are
# mapped READ-ONLY in every build (any write = a test failure); with dprobe=False they stay zero (probe fails closed).
DP_PARTS = [(LIVE_OBJ + 0x102cf4, "libObj.so", 0x102cf4, 12),     # PLT stub Backup_get_datasize (ARM)
            (LIVE_OBJ + 0x1058f0, "libObj.so", 0x1058f0, 12),     # PLT stub Backup_read (ARM)
            (LIVE_OBJ + 0x12ef15c, "libObj.so", 0x12ef15c, 56),   # ObjDisplay's 14 pair-count ids (.data)
            (LIVE_OBJ + 0x12ef194, "libObj.so", 0x12ef194, 56),   # ObjDisplay's 14 record ids (.data)
            (LIVE_OBJ + 0xcbb75c, "libObj.so", 0xcbb75c, 8),      # 0x2a0003, 0x2a0040
            (LIVE_OBJ + 0xcbba10, "libObj.so", 0xcbba10, 8),      # 0x2a0024, 0x2a0023
            (LIVE_OBJ + 0xcbbbd4, "libObj.so", 0xcbbbd4, 8),      # 0x5f0007, 0x5f0023
            (LIVE_OBJ + 0xcbba52, "libObj.so", 0xcbba52, 4),      # mov.w r0, #0x600000
            (LIVE_OBJ + 0xcbbb04, "libObj.so", 0xcbbb04, 4),      # 0x60001c
            (LIVE_OBJ + 0xcf0a64, "libObj.so", 0xcf0a64, 4),      # 0x2a0006
            (LIVE_VU + 0x6400df, "viewUnified2.so", 0x6400df, 14)]  # "model/DISPLAY"
DP_REAL = [_lib_va(lib, va, n) for _, lib, va, n in DP_PARTS]
DP_PAGES = sorted({a & ~0xfff for a, _, _, _ in DP_PARTS})
DP_SIZE_STUB, DP_READ_STUB = DP_PARTS[0][0], DP_PARTS[1][0]
DP_CNT = [0x2a0026, 0x2a0028, 0x2a002a, 0x2a002c, 0x2a002e, 0x2a0030, 0x2a0032, 0x2a0034, 0x2a003c, 0x2a0043,
          0x2a004f, 0x2a0051, 0x2a0054, 0x2a0056]
DP_REC = [0x2a0025, 0x2a0027, 0x2a0029, 0x2a002b, 0x2a002d, 0x2a002f, 0x2a0031, 0x2a0033, 0x2a003b, 0x2a0042,
          0x2a004e, 0x2a0050, 0x2a0053, 0x2a0055]
DP_HEAD = [0x2a0003, 0x2a0040, 0x2a0006, 0x2a0024, 0x5f0007, 0x5f0023, 0x600000, 0x60001c, 0x2a0023]
# h16 Keep Screen (build_dscreen only, cinema_dscreen.inc.h): hud_ds_api [0]..[4], real viewUnified2 4.04 bytes. The page
# is mapped READ-ONLY in every build; with dscreen=False it stays zero (Keep Screen fails closed).
DS_PARTS = [(LIVE_VU + 0x2d1a0c, 0x2d1a0c, 80),   # Sony's helper: ("model/DISPLAY", 0x13, {0x12006010: 0}) (Thumb)
            (LIVE_VU + 0x2d196c, 0x2d196c, 80),   # Sony's helper: ("model/DISPLAY", 0x13, {0x12006010: 1}) (Thumb)
            (LIVE_VU + 0x2d1968, 0x2d1968, 4),    # literal 0x01070a47 (HDMI Info. Display)
            (LIVE_VU + 0x2d1938, 0x2d1938, 4),    # literal 0x01070b63
            (LIVE_VU + 0x2d1280, 0x2d1280, 4)]    # literal 0x12006007 (line-out type)
DS_REAL = [_lib_bytes("viewUnified2.so", off, n) for _, off, n in DS_PARTS]
DS_PAGE = LIVE_VU + 0x2d1000
DS_SCREEN_ON, DS_HDMI_ONLY = DS_PARTS[0][0], DS_PARTS[1][0]
# h17d additions on HDINFO: Face Box @M00B 0x78 {0x36f: 7/3} helpers + enterConcurrentHdmiMode 18-byte site (+0x2d2b80)
HD_PARTS = DS_PARTS + [
    (LIVE_VU + 0x2d1a5c, 0x2d1a5c, 76),   # Sony's helper: ("@M00B", 0x78, {0x36f: 7}) Face Box on (Thumb)
    (LIVE_VU + 0x2d19bc, 0x2d19bc, 76),   # Sony's helper: ("@M00B", 0x78, {0x36f: 3}) Face Box stock (Thumb)
    (LIVE_VU + 0x2d2b80, 0x2d2b80, 18),   # enterConcurrentHdmiMode 18-byte patch site
]
HD_REAL = [_lib_bytes("viewUnified2.so", off, n) for _, off, n in HD_PARTS]
DS_DISPLAY_OFF = 0x6400df
DS_DISPLAY_REAL = _lib_va("viewUnified2.so", DS_DISPLAY_OFF, 14)
assert DS_DISPLAY_REAL == b"model/DISPLAY\0"
DS_FB_ON, DS_FB_OFF = HD_PARTS[5][0], HD_PARTS[6][0]
DS_PATCH_ADDR = HD_PARTS[7][0]
DS_PATCH_STOCK = bytes.fromhex("02d12046fef742ff2046fef717ff07f11000")
DS_PATCH_TARGET = bytes.fromhex("02d12046fef7f2fe2046fef767ff07f11000")
DSCREEN = "hud_ds_api" in SYMS["symbols"]
HDINFO = DSCREEN and b"Both Screens" in (BUILD / "CinemaHUD.mod").read_bytes()   # h17: build_hdinfo vs build_dscreen
AM_THR = [0x0107069f + i for i in range(15)]   # Bkup_Read ids of the 15 step thresholds
AM_SHOW = 0x010703d0                           # Sony's show byte
HDMI_TGT = [bytes.fromhex(t) for _, _, _, t in HDMI_SITES]
HEAP_VA, INST_VA, NAME_VA = 0x56000000, 0x56ff0000, 0x56ff1000   # Sony heap stand-in, model-tree instance, names
EX_BLACK, EX_WHITE, EX_GREY = (0, 0, 0, 255), (0xec, 0xec, 0xec, 255), (0x8c, 0x8c, 0x8c, 255)
EX_DIM, EX_AMBER = (0x3a, 0x3a, 0x3a, 255), (0xff, 0xb2, 0x28, 255)


def _load_expo_fonts():
    t = (HERE / "expo_font.h").read_text()
    chars = re.search(r'EXF_CHARS\[EXF_N \+ 1\] = "((?:[^"\\]|\\.)*)"', t).group(1).replace('\\"', '"')
    fonts = {}
    for cap in (12, 14, 16):
        adv = [int(x) for x in re.search(rf"EXF{cap}_ADV\[EXF_N\] = \{{([^}}]*)\}}", t).group(1).split(",")]
        off = [int(x) for x in re.search(rf"EXF{cap}_OFF\[EXF_N \+ 1\] = \{{([^}}]*)\}}", t).group(1).split(",")]
        body = re.sub(r"/\*.*?\*/", "", re.search(rf"EXF{cap}_RECT\[\] = \{{(.*?)\}};", t, re.S).group(1), flags=re.S)
        flat = [int(x) for x in re.findall(r"-?\d+", body)]
        rects = [[tuple(flat[r * 4:r * 4 + 4]) for r in range(off[i], off[i + 1])] for i in range(len(chars))]
        eoff = [int(x) for x in re.search(rf"EXF{cap}_EOFF\[EXF_N \+ 1\] = \{{([^}}]*)\}}", t).group(1).split(",")]
        ebody = re.sub(r"/\*.*?\*/", "", re.search(rf"EXF{cap}_ERECT\[\] = \{{(.*?)\}};", t, re.S).group(1), flags=re.S)
        eflat = [int(x) for x in re.findall(r"-?\d+", ebody)]
        erects = [[tuple(eflat[r * 4:r * 4 + 4]) for r in range(eoff[i], eoff[i + 1])] for i in range(len(chars))]
        fonts[cap] = (adv, rects, erects)
    return chars, fonts


EXF_CHARS, EXF_FONTS = _load_expo_fonts()


def ex_w(t, cap):
    adv = EXF_FONTS[cap][0]
    w = sum(adv[EXF_CHARS.index(ch)] for ch in t)
    return w - 3 if t and w > 3 else w


def edges(group):
    """h18 see-through: a group's 1 px black edges (each rectangle grown by 1 px), all before the group itself."""
    return [("rect", EX_BLACK, (x - 1, y - 1, w + 2, h + 2)) for _, _, (x, y, w, h) in group] + group


def ex_text(x, y, t, cap, col, dot=EX_GREY, see=False):
    adv, rects, erects = EXF_FONTS[cap]
    out = []
    if see:                                    # h18: every glyph's dark edge first (EXF*_ERECT), then the glyphs
        xe = x
        for ch in t:
            i = EXF_CHARS.index(ch)
            out += [("rect", EX_BLACK, (xe + rx, y + ry, rw, rh)) for rx, ry, rw, rh in erects[i]]
            xe += adv[i]
    for ch in t:
        i = EXF_CHARS.index(ch)
        c = dot if ch == "*" else col
        out += [("rect", c, (x + rx, y + ry, rw, rh)) for rx, ry, rw, rh in rects[i]]
        x += adv[i]
    return out


def expo_rects(line, y0, ev=None, wb=None, top=None, py=60, mx=None, see=None, slot=0, rem=None):
    """The strip exactly as cinema_expo.inc.h draws it. line = the micro line ("A  *  B  *  C[  *  D]"); a strip of 52+
    rows gets layout H (EV scale) from the same values, a shorter one the micro line itself. ev = EV steps for the
    marker (default: from the line's last value). wb = white balance label (right of ISO / end of the micro line).
    top = (record label, PP label or None, battery %): design H's top bar over rows 0..py-1, drawn last (test f).
    mx = the marker's offset from the centre in px (h11: Sony's meter in 1/2 EV steps), instead of 15 x ev.
    see = h18 see-through: always transparent (1 px black outlines, no black top band or bottom strip in Hide or Show)."""
    if see is None:
        see = True
    h = 480 - y0
    out = [] if see else [("rect", EX_BLACK, (0, y0, 640, h))]
    if h < 52:
        if wb:
            line = line + "  *  " + wb
        out = expo_top(out + ex_text(320 - ex_w(line, 14) // 2, y0 + (h - 14) // 2, line, 14, EX_WHITE, see=see),
                       top, py, y0, see, slot=slot)
        return out + (expo_rem(y0, rem, slot, see=see) if top else [])
    parts = line.split("  *  ")
    sh, ir, iso = parts[:3]
    lbl = parts[3] if len(parts) > 3 else None
    b = (h - 52) // 2
    yv, ly, cx = y0 + b + 22, y0 + b + 30, 320
    out += ex_text(18, yv, sh, 16, EX_WHITE, see=see)
    out += ex_text(18 + ex_w(sh, 16) + 20, yv, ir, 16, EX_WHITE, see=see)
    xr = 640 - 18
    if wb:
        xr -= ex_w(wb, 16)
        out += ex_text(xr, yv, wb, 16, EX_WHITE, see=see)
        xr -= 20
    out += ex_text(xr - ex_w(iso, 16), yv, iso, 16, EX_WHITE, see=see)
    scale = [("rect", EX_GREY, (cx - 90, ly, 181, 1))]
    for k in range(-6, 7):                         # -2..+2 EV, 15 px per 1/3 EV
        if k % 3 == 0:
            scale.append(("rect", EX_WHITE if k == 0 else EX_GREY, (cx + 15 * k, ly - 5, 1, 11)))
        else:
            scale.append(("rect", EX_DIM, (cx + 15 * k, ly - 2, 1, 5)))
    scale += [("rect", EX_GREY, (cx - 102, ly, 5, 1)), ("rect", EX_GREY, (cx + 97, ly, 5, 1)),
              ("rect", EX_GREY, (cx + 99, ly - 2, 1, 5))]
    out += edges(scale) if see else scale
    if lbl is not None:
        e = round(float(lbl) * 3) if ev is None else ev
        mx = cx + (15 * max(-6, min(6, e)) if mx is None else mx)
        mark = [("rect", EX_AMBER, (mx - i, ly + 8 + i, 2 * i + 1, 1)) for i in range(5)]
        out += edges(mark) if see else mark
        out += ex_text(mx - ex_w(lbl, 14) // 2, y0 + b + 4, lbl, 14, EX_AMBER, EX_AMBER, see=see)
    return expo_top(out, top, py, y0, see, slot=slot) + (expo_rem(y0, rem, slot, see=see) if top else [])


EX_RED = (0xe8, 0x2c, 0x2c, 255)


def ex_hms(sec):
    return f"{min(9, sec // 3600)}:{sec // 60 % 60:02d}:{sec % 60:02d}"


def expo_timer(x, y, rec_sec=None, see=True):
    """h7 rec timer: "STBY 0:00:00" grey (rec_sec None), else an 8 x 8 red dot and the time white. x None = centred.
    Drawn only with Hide, so see-through (h18) by default."""
    t = "STBY " + ex_hms(0) if rec_sec is None else ex_hms(rec_sec)
    w = ex_w(t, 12) + (0 if rec_sec is None else 13)
    if x is None:
        x = 320 - w // 2
    out = []
    if rec_sec is not None:
        dot = [("rect", EX_RED, r) for r in ((x + 2, y + 2, 4, 1), (x + 1, y + 3, 6, 1), (x, y + 4, 8, 4),
                                              (x + 1, y + 8, 6, 1), (x + 2, y + 9, 4, 1))]
        out += edges(dot) if see else dot
        x += 13
    return out + ex_text(x, y, t, 12, EX_GREY if rec_sec is None else EX_WHITE, EX_DIM, see=see)


def expo_sd(x, y, slot, see=True, col=EX_WHITE):
    """Solid SD card badge (11 x 11 px, chamfered top-right, dark cutout '1' or '2') with h18 1 px black outline."""
    body = [("rect", col, r) for r in ((x, y, 8, 1), (x, y + 1, 9, 1), (x, y + 2, 10, 1), (x, y + 3, 11, 8))]
    out = edges(body) if see else body
    dx, dy = x + (4 if slot == 1 else 3), y + 2
    if slot == 1:
        cut = ((dx, dy + 1, 1, 1), (dx + 1, dy, 1, 6), (dx, dy + 6, 3, 1))
    else:
        cut = ((dx + 1, dy, 3, 1), (dx, dy + 1, 1, 1), (dx + 4, dy + 1, 1, 2),
               (dx + 2, dy + 3, 2, 1), (dx + 1, dy + 4, 1, 1), (dx, dy + 5, 1, 1), (dx, dy + 6, 5, 1))
    return out + [("rect", EX_BLACK, r) for r in cut]


def expo_rem(y0, rem, slot, see=True):
    """Lower-left per-slot remaining recording time labels (x=32, bottom row y0-44); active EX_WHITE, standby EX_GREY."""
    if not rem:
        return []
    v0, v1 = rem[0] is not None, rem[1] is not None
    if not v0 and not v1:
        return []
    base_y = y0 - 44
    out, y = [], (base_y - 16) if (v0 and v1) else base_y
    for s, sec in ((1, rem[0]), (2, rem[1])):
        if sec is None:
            continue
        txt = f"{sec // 3600}H {(sec % 3600) // 60}M" if sec >= 3600 else f"{sec // 60}M {sec % 60}S"
        fg = EX_WHITE if (slot == 3 or slot == s) else EX_GREY
        out += expo_sd(32, y, s, see=see, col=fg) + ex_text(48, y, txt, 12, fg, EX_DIM, see=see)
        y += 16
    return out


def expo_top(out, top, py, y0, see=False, slot=0):
    """py >= 26: black band above the picture; py 0 (Open Gate Top): bottom strip top row unless Sony Info Hide floats
    OPENGATE far-left, timer centred, Pro 422 far-right at y=12. top = (rec_lbl, PP or None, bat %[, rec_sec[, p422]])."""
    if not top:
        return out
    left, pp, pct = top[:3]
    timer = len(top) > 3
    rec_sec = top[3] if timer else None
    p4 = top[4] if len(top) > 4 else ""
    og_top = py < 26 and left.startswith("OPENGATE ") and timer
    if py >= 26:
        y, xl, xr = (py - 12) // 2 + 2, 16, 640 - 16
        if not see:
            out = out + [("rect", EX_BLACK, (0, 0, 640, py))]
    else:
        y, xl, xr = y0 + 4, 20, 640 - 18
    if og_top:
        out = out + ex_text(16, 12, left, 12, EX_GREY, EX_DIM, see=see)
        out += expo_timer(None, 12, rec_sec, see=see)
        if p4:
            out += ex_text(640 - 16 - ex_w(p4, 12), 12, p4, 12, EX_GREY, EX_DIM, see=see)
    else:
        ltxt = f"{left} {p4}".strip()
        out = out + ex_text(xl, y, ltxt, 12, EX_GREY, EX_DIM, see=see)
        if timer:
            tx = None if py >= 26 else xl + ex_w(ltxt, 12) + 16
            out += expo_timer(tx, y, rec_sec, see=see)
    q = f"{pct}%"
    xq = xr - ex_w(q, 12)
    xb = xq - 30
    out += ex_text(xq, y, q, 12, EX_GREY, EX_DIM, see=see)
    bat = [("rect", EX_GREY, r) for r in ((xb, y, 22, 1), (xb, y + 10, 22, 1), (xb, y, 1, 11), (xb + 21, y, 1, 11),
                                          (xb + 22, y + 3, 2, 5), (xb + 2, y + 2, max(1, (18 * pct + 50) // 100), 7))]
    out += edges(bat) if see else bat
    xslot = xb
    if slot == 3:
        xslot = xb - 10 - 25
        out += expo_sd(xslot, y, 1, see=see) + expo_sd(xslot + 14, y, 2, see=see)
    elif slot in (1, 2):
        xslot = xb - 10 - 11
        out += expo_sd(xslot, y, slot, see=see)
    if pp:
        out += ex_text(xslot - (10 if slot else 22) - ex_w(pp, 12), y, pp, 12, EX_GREY, EX_DIM, see=see)
    return out


OG_STOCK = (0x0d620c60, 0x0d400c60)
OG_R726 = (0x0fd20c60, 0x0fb00c60)


def guide_rect(gid):
    """Python twin of cg_guide_rect (cinema_geom.h). a13: 4:3 panel, 16:9 picture 640 x 360 from row 60."""
    ratios = {1: (239, 100), 2: (235, 100), 3: (4, 3), 4: (1, 1), 5: (4, 5), 6: (9, 16)}
    num, den = ratios[gid]
    if num * 9 >= den * 16:
        h = min((640 * den + num // 2) // num, 360)
        return (0, 60 + (360 - h) // 2, 640, h)
    w = min((360 * num + den // 2) // den, 640)
    return ((640 - w) // 2, 60, w, 360)


def crop_rect(an, ad, og):
    """Python twin of cg_crop_rect (cinema_geom.h): og 0 16:9 video, 1 Open Gate squeezed, 2 desqueezed (3:2 window),
    3 desqueezed at the top (a19)."""
    sn, sd = (3, 2) if og else (16, 9)
    iy, ih = {2: (26, 428), 3: (0, 428)}.get(og, (60, 360))
    rnd = lambda a, b: (a + b // 2) // b
    if an * sd >= sn * ad:
        h = min(rnd(ih * sn * ad, sd * an), ih)
        return (0, iy + (ih - h) // 2, 640, h)
    w = min(rnd(640 * an * sd, ad * sn), 640)
    return ((640 - w) // 2, iy, w, ih)


SOCIAL = {1: (1, 1), 2: (4, 5), 3: (9, 16), 4: (9, 16), 5: (4, 5), 6: (1, 1),
          7: (4, 3), 8: (13, 9), 9: (14, 9), 10: (15, 9), 11: (166, 100), 12: (185, 100), 13: (235, 100)}
COL_WHITE = (255, 255, 255, 255)   # solid since a18 (see-through lines blinked on camera)


def thirds(og):
    """Rule of thirds as the HUD draws it: two 1 px vertical lines, then two horizontal, over the picture."""
    iy, ih = {2: (26, 428), 3: (0, 428)}.get(og, (60, 360))
    out = []
    for i in (1, 2):
        out += [("rect", COL_WHITE, (640 * i // 3, iy, 1, ih)), ("rect", COL_WHITE, (0, iy + ih * i // 3, 640, 1))]
    return out


def outline(col, r):
    x, y, w, h = r
    return [("rect", col, (x, y, w, 2)), ("rect", col, (x, y + h - 2, w, 2)),
            ("rect", col, (x, y + 2, 2, h - 4)), ("rect", col, (x + w - 2, y + 2, 2, h - 4))]


class Cam:
    def __init__(self, cfg=None, isrec_fp=True, postrender_fp=True, existing_cb=0, in_scene=0, redraw_fp=True,
                 pend_fp=True, render_fp=True, ex_bad=(), si_bad=(), audio=False, am_bad=(), dprobe=False,
                 dp_bad=(), dscreen=False, ds_bad=()):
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
            if lname == "viewUnified2.so":
                bias.append(LIVE_VU - lo)
            elif lname == "libObj.so":
                bias.append(LIVE_OBJ - lo)
            else:
                bias.append(0)
            pos += 32
        self.relocs = []
        for _ in range(nrel):
            e = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            off, li = e & 0xffffff, e >> 24
            old = struct.unpack_from("<I", code, off)[0]
            struct.pack_into("<I", code, off, (old + bias[li]) & 0xffffffff)
            self.relocs.append((off, self.libs[li], old))
        pos += 4  # RLC1 fnv
        self.smnu_pos = pos
        self.code_size = csz

        self.uc = uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        uc.reg_write(UC_ARM_REG_C1_C0_2, uc.reg_read(UC_ARM_REG_C1_C0_2) | (0xf << 20))
        uc.reg_write(UC_ARM_REG_FPEXC, 0x40000000)
        uc.mem_map(MOD_BASE, 0x100000)
        uc.mem_map(STACK_TOP - 0x20000, 0x20000)
        uc.mem_map(ANON_BASE, 0x20000)
        # OSD buffers mapped READ-ONLY to guarantee zero /dev/mem writes!
        for va in (OSD_VA, OSD2_VA):
            uc.mem_map(va, 0x100000, UC_PROT_READ)
        uc.mem_map(AVCAM_VA, 0x1000, UC_PROT_READ)   # av-cam page: READ-ONLY, any write is a test failure
        uc.mem_map(DSQ_VA, 0x1000, UC_PROT_READ)     # a13: desqueeze branch page, READ-ONLY as well
        uc.mem_map(TOP_VA, 0x1000, UC_PROT_READ)     # a19: top site page, READ-ONLY as well
        uc.mem_map(HD_VA, 0x1000, UC_PROT_READ)      # HD Open Gate words page, READ-ONLY as well
        uc.mem_map(ANAM_VA, 0x1000, UC_PROT_READ)    # Anamorphic mailbox page, READ-ONLY as well
        uc.mem_map(P422_VA, 0x1000, UC_PROT_READ)    # Pro 422 Advanced table page, READ-ONLY as well
        uc.mem_map(FFC_VA, 0x1000, UC_PROT_READ | UC_PROT_WRITE)   # h13: idle-frame tables (checked by snapshots)
        uc.mem_write(FFC_VA, FFC_PAGE0)
        uc.mem_map(FFC_CODE_VA, 0x1000, UC_PROT_ALL)
        uc.mem_write(FFC_CODE_VA, FFC_CODE0)
        uc.mem_protect(FFC_CODE_VA, 0x1000, UC_PROT_READ)          # h13: MapGen stubs page, READ-ONLY
        uc.mem_map(GFXENG_VA, 0x1000, UC_PROT_ALL)
        uc.mem_map(CANVAS_VA, 0x1000, UC_PROT_ALL)
        uc.mem_map(LIVE_VU + 0x2ed000, 0x2000, UC_PROT_READ | UC_PROT_EXEC)
        for pg in (0x5e1000, 0x5e8000, 0x60d000, 0x611000, 0x612000, 0x614000, 0x812000, 0x862000, 0x863000):
            uc.mem_map(LIVE_OBJ + pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_map(PEND_BYTE & ~0xfff, 0x1000, UC_PROT_READ | UC_PROT_WRITE)   # libObj .bss page of the count
        for pg, sz in ((0x2cc000, 0x2000), (0x2dc000, 0x1000), (0x2e6000, 0x1000), (0x456000, 0x1000),
                       (0x2db000, 0x1000), (0x3de000, 0x1000), (0x63f000, 0x1000),
                       (0x641000, 0x1000), (0x652000, 0x1000), (0x161000, 0x1000)):
            uc.mem_map(LIVE_VU + pg, sz, UC_PROT_READ | UC_PROT_EXEC)   # Exposure Info getters & model names
        if FNTILES:
            for pg in (0x104000, 0x10d000, 0x815000):
                uc.mem_map(LIVE_OBJ + pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
            uc.mem_map(0x1547c000, 0x1000, UC_PROT_READ)                # CautionConfig CmnViewSettingNode::initSettingNode page

        uc.mem_map(HEAP_VA, 0x1000000, UC_PROT_READ | UC_PROT_WRITE)   # Sony's heap: lists, elements, names
        for pg in (0x743000, 0x726000, 0x159000):              # h14: audio meter names and the Bkup_Read stub
            uc.mem_map(LIVE_VU + pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        if audio:                                              # absent by default: the older tests draw no meter
            for k, (a, b) in AM_PARTS.items():
                uc.mem_write(a, b if k not in am_bad else b"\x00" * len(b))
        self.bkup = {}            # h14: Bkup_Read id -> bytes it returns (absent = the read fails)
        self.bk_calls = []        # (id, buffer) of every Bkup_Read call
        for pg in DP_PAGES:                                    # h15: the display probe's parts, READ-ONLY
            uc.mem_map(pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        if dprobe:
            for i, ((a, _, _, n), b) in enumerate(zip(DP_PARTS, DP_REAL)):
                uc.mem_write(a, b if i not in dp_bad else b"\x00" * n)
        self.dp_bk = {}           # h15: backup id -> bytes (absent: Backup_get_datasize answers -1)
        uc.mem_map(DS_PAGE, 0x1000, UC_PROT_READ | UC_PROT_EXEC)   # h16: Sony's two helpers + literals, READ-ONLY
        if dscreen:
            parts = HD_PARTS[:7] if HDINFO else DS_PARTS
            real = HD_REAL[:7] if HDINFO else DS_REAL
            for i, ((a, _, n), b) in enumerate(zip(parts, real)):
                uc.mem_write(a, b if i not in ds_bad else b"\x00" * n)
            if HDINFO and not DPROBE:
                uc.mem_write(LIVE_VU + DS_DISPLAY_OFF, DS_DISPLAY_REAL if 8 not in ds_bad else b"\x00" * 14)
        self.ds_calls = []        # h16: ("on" | "off", now_ms) of every call of Sony's two display helpers
        self.fb_calls = []        # h17d: (7 | 3, now_ms) of every @M00B 0x78 {0x36f: v} Face Box helper call
        self.ds_effect = True     # h16: Sony applies the request: the screen value follows it
        self.dp_size_calls = []   # ids of every Backup_get_datasize call
        self.dp_read_calls = []   # (id, buffer) of every Backup_read call
        for pg, lib, off in HDMI_PAGES:                         # h12: the HDMI patch pages, real 4.04 bytes, R-X
            uc.mem_map(pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
            uc.mem_write(pg, _lib_bytes(lib, off, 0x1000))
        self.mprots = []          # (addr, len, prot) of every mprotect
        self.bad_mprot = []       # mprotect outside the two HDMI pages
        self.flushes = []         # (start, end) of every cacheflush
        self.mprot_fail = None    # page whose mprotect(RWX) is refused
        self.flush_spoil = None   # (addr, halfword) written back at the next cacheflush: a write that did not stick
        # Sony Info: view-status getters, getParent (+ helper), and setMode with the loader's jump already written
        uc.mem_map(LIVE_VU + 0x2f3000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_map(LIVE_OBJ + 0x5e2000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_map(LIVE_OBJ + 0x5f6000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_map(LIVE_OBJ + 0x5fb000, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        for pg in (0x80a000, 0x826000, 0x82e000, 0x82f000):     # h4 tree walk + h13c quad batcher pages
            uc.mem_map(LIVE_OBJ + pg, 0x1000, UC_PROT_READ | UC_PROT_EXEC)
        for off, fp in SI_TW_FP.items():
            uc.mem_write(LIVE_OBJ + off, fp if "tw" not in si_bad else b"\x70\x47" * (len(fp) // 2))
        uc.mem_write(OBJ_SETFILTER, FFC_SETFILTER_FP if "ffc_set" not in si_bad else b"\x70\x47" * 8)
        uc.mem_write(OBJ_RA_SETFILTER, FFC_RA_SETFILTER_FP if "ffc_ra" not in si_bad else b"\x70\x47" * 8)
        for key, a, fp in (("movst", SI_MOVST, SI_MOVST_FP), ("pbbase", SI_PBBASE, SI_PBBASE_FP),
                           ("gp", OBJ_GETPARENT, SI_GP_FP), ("gph", OBJ_GPH, SI_GPH_FP)):
            uc.mem_write(a, fp if key not in si_bad else b"\x70\x47" * (len(fp) // 2))
        self.hooks = []                                         # (target, stock bytes) of each hook record
        for i in range(self.nh):                                # the loader's jumps, as it writes them
            t, ln, fix, orig, tmpl = struct.unpack_from("<IBB2x16s16s", raw, 68 + i * 40)
            self.hooks.append((t, orig))
            jump = bytearray(tmpl[:ln])
            struct.pack_into("<I", jump, fix, MOD_BASE + struct.unpack_from("<I", jump, fix)[0])
            uc.mem_write(t - REF_OBJ + LIVE_OBJ, bytes(jump))
        uc.mem_write(OBJ_SETMODE + 12, b"\xb0\xbd")              # Sony's continuation, reduced to its pop {r4,r5,r7,pc}
        uc.mem_write(OBJ_WDTOR + 12, b"\x98\xbd")                # ~Widget's continuation, reduced to pop {r3,r4,r7,pc}
        ep = bytes.fromhex("07b0bdec068bbde8f08f")               # add sp,#0x1c; vpop {d8-d10}; pop.w {r4-fp,pc}
        uc.mem_write(OBJ_QUAD + 12, ep)
        uc.mem_write(OBJ_QUADUV + 12, ep)
        self.quad_seen = []
        self.quad_ret = 1
        self.movie_view, self.pb_base = 1, 0
        self.parents = {}         # widget -> parent widget (Widget::getParent)
        self.setmode_seen = []    # (r0, r1, r3, r4) when Sony's setMode continues at +0x5e2568
        self.wdtor_seen = []      # (r0, r2, r3, r4, r7, sp) when ~Widget continues at +0x5e2604
        self.si_calls = {"movst": 0, "pbbase": 0, "gp": 0, "tw": 0}
        self.ffc_ui_calls = []    # h13c: (w, 4-byte CColor) passed to Widget::setFilterColor
        self.prev, self.next, self.child = {}, {}, {}   # h4 tree links (Widget::getPrevSibling / Next / FirstChild)
        uc.mem_write(MOD_BASE, bytes(code))
        uc.mem_write(ISREC, ISREC_FP if isrec_fp else b"\x70\x47" * 8)
        for i, (a, fp) in EX_FN.items():
            b = bytes.fromhex(fp)
            uc.mem_write(a, b if i not in ex_bad else b"\x70\x47" * (len(b) // 2))
        for i, (a, fp) in MR_OBJ.items():
            b = bytes.fromhex(fp)
            uc.mem_write(a, b if i not in ex_bad else b"\x70\x47" * (len(b) // 2))
        for i, (a, st) in EX_STR.items():
            uc.mem_write(a, st if i not in ex_bad else b"#" * len(st))
        # emulated camera values: shutter 1/50, ISO code 0x2e -> 800, aperture F2.8 (x100), EV +1/3
        self.ex = {"ss": 1, "ssd": 50, "iso_code": 0x2e, "ap": (280, 180, 2200), "ap_ok": 1, "ev": 1, "evs": 3}
        # Sony's settings model: (model name, group) -> [(id, type, value)]; absent = getModelInfo returns false
        self.model = {}
        self.model_req = {}       # (model, group, request value of id 0x107) -> entries: Sony's battery query
        self.el_live = set()      # request elements made by the clone helper and not yet deleted by a list
        self.el_owner = {}        # element -> the list that took it
        self.add_calls = []       # (id, element) of every ParamList::add
        self.add_refuse = False   # ParamList::add keeps the element out of the list
        self.movie_name, self.still_name = "@M0D4", "@M00F"
        self.gmi_calls = []       # (model, group) of every getModelInfo call
        self.opened = []          # every path the mod opened
        self.pl_live = []         # lists constructed and not yet destructed
        self.heap_next = HEAP_VA
        self.get_lie = False      # ParamList::get returns an element outside the list's array (layout check test)
        self.fs = {}              # every file the mod wrote: path -> bytes
        self.iso_table = {0x2e: 800, 0x30: 1250, 0x26: 100}
        self.ex_calls = {i: 0 for i in list(EX_FN) + list(MR_OBJ)}
        uc.mem_write(OBJ_POSTRENDER, POSTRENDER_FP if postrender_fp else b"\x70\x47" * 8)
        uc.mem_write(OBJ_REDRAW, REDRAW_FP if redraw_fp else b"\x70\x47" * 16)
        self.redraws = 0
        uc.mem_write(OBJ_PEND_RD, PEND_FP if pend_fp else b"\x70\x47" * 24)
        uc.mem_write(OBJ_RENDER, RENDER_FP if render_fp else RENDER_FP[:-2] + b"\x00\xbf")
        uc.mem_write(OBJ_RTAB, b"\x70\x47")
        self.rtab_seen = []       # (r0, r4, lr) of each call render's replayed entry makes to +0x60de5c
        self.renders = 0          # render() calls / those that drew (whole screen or dirty)
        self.render_draws = 0
        self.pend_writes = []     # (addr, value) of every write to the count's page
        self.full_repaints = 0    # renders that Sony's count turned into a whole-screen repaint
        self.frame_on_lcd = False # screen model: red pixels stay until a whole-screen repaint
        uc.mem_write(GFXENG_VA + 0x22c, struct.pack("<I", existing_cb))
        uc.mem_write(CANVAS_VA + 0x404, bytes([in_scene]))
        uc.mem_write(LR_SENT & ~0xfff, b"\0")

        self.bss = MOD_BASE + SYMS["symbols"]["__smod_bss"]
        if cfg is None:
            self.set_cfg(self.defaults(), raw=True)
        else:
            self.set_cfg(cfg)
        self.maps_plane = PLANE_PA
        self.rec = 0
        self.isrec_calls = 0
        self.log = []
        self.mmaps = []
        self.files = {}
        self.sleeps = 0
        self.next_fd = 10
        self.bad_writes = []
        self.osd_writes = 0
        self.now_ms = 0
        self.clock_tick = 0       # ms added after each clock read (a slow walk)
        self.gfx_events = []      # ("scissor", ...), ("begin", ...), ("end",), ("rect", color, rect)
        self.gfxeng_null = False
        self.canvas_null = False
        self.avcam_maps = []      # (open flags, prot, length) of every av-cam page map
        self.munmaps = []
        self.avcam_fail = False
        self.dsq_maps = []        # (open flags, prot, length) of every desqueeze-page map
        self.set_og(OG_STOCK)
        self.set_dsq(DSQ_CTX_STOCK)
        self.set_top(TOP_CTX_STOCK)
        self.top_maps = []
        self.hd_maps = []
        self.set_hd(HD_STOCK)
        self.anam_maps = []
        self.set_anam(0, 0, 0, active=False)
        self.p422_maps = []
        self.set_p422(None)
        self.ffc_maps = []        # (open flags, prot, length) of every Focus Frame table-page map
        self.ffc_code_maps = []   # same for the MapGen stubs page
        self.ffc_fail = self.ffc_code_fail = False
        self.mmdbg = b"0\n"      # /sys/module/mmap/parameters/debug (every camera log so far: mmdbg=0)

        uc.hook_add(UC_HOOK_INTR, self._svc)
        for i, (a, _) in EX_FN.items():
            uc.hook_add(UC_HOOK_CODE, self._ex_get, begin=a, end=a + 1, user_data=i)
        for i, (a, _) in MR_OBJ.items():
            uc.hook_add(UC_HOOK_CODE, self._mr_obj, begin=a, end=a + 1, user_data=i)
        uc.hook_add(UC_HOOK_CODE, self._isrec, begin=ISREC, end=ISREC + 1)
        uc.hook_add(UC_HOOK_CODE, self._bkup, begin=AM_BKUP, end=AM_BKUP + 1)
        uc.hook_add(UC_HOOK_CODE, self._dp_size, begin=DP_SIZE_STUB, end=DP_SIZE_STUB + 1)
        uc.hook_add(UC_HOOK_CODE, self._dp_read, begin=DP_READ_STUB, end=DP_READ_STUB + 1)
        ds_hooks = (DS_SCREEN_ON, DS_HDMI_ONLY, DS_FB_ON, DS_FB_OFF) if HDINFO else (DS_SCREEN_ON, DS_HDMI_ONLY)
        for a in ds_hooks:
            uc.hook_add(UC_HOOK_CODE, self._ds_req, begin=a, end=a + 1)
        for a in (OBJ_QUAD + 12, OBJ_QUADUV + 12):
            uc.hook_add(UC_HOOK_CODE, self._quad_api, begin=a, end=a + 1)
        for a in (SI_MOVST, SI_PBBASE, OBJ_GETPARENT, OBJ_SETMODE + 12, OBJ_WDTOR + 12, OBJ_PREVSIB, OBJ_NEXTSIB,
                  OBJ_FIRSTCH, OBJ_SETFILTER):
            uc.hook_add(UC_HOOK_CODE, self._si_api, begin=a, end=a + 1)
        for fn_addr in (OBJ_GET_INST, OBJ_GET_CANVAS, OBJ_SET_SCISS, OBJ_BEGIN_SC, OBJ_END_SC, OBJ_FILL_RECT):
            uc.hook_add(UC_HOOK_CODE, self._obj_api, begin=fn_addr, end=fn_addr + 1)
        uc.hook_add(UC_HOOK_MEM_WRITE_PROT, self._wr_prot)
        uc.hook_add(UC_HOOK_CODE, self._redraw, begin=OBJ_REDRAW, end=OBJ_REDRAW + 1)
        uc.hook_add(UC_HOOK_CODE, self._rtab, begin=OBJ_RTAB, end=OBJ_RTAB + 1)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._pend_wr, begin=PEND_BYTE & ~0xfff, end=(PEND_BYTE | 0xfff))
        # (no write hook on the HDMI pages: a Unicorn memory hook on a store inside a Thumb IT block makes Unicorn skip
        # the instructions after the block; writes are checked by comparing the pages before and after instead)

    def _ex_get(self, uc, addr, size, i):
        self.ex_calls[i] += 1
        e = self.ex
        r0 = uc.reg_read(UC_ARM_REG_R0)
        if i == 1: ret = e["ss"]
        elif i == 2: ret = e["ssd"]
        elif i == 3: ret = e["iso_code"]
        elif i == 4: ret = self.iso_table.get(r0, 0)
        elif i == 5:
            assert r0 == 0, "aperture getter: r0 unused, the mod passes 0"
            ptrs = [uc.reg_read(r) for r in (UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
            for pt in ptrs:
                uc.mem_write(pt, struct.pack("<i", 0))
            if e["ap_ok"]:
                for pt, v in zip(ptrs, e["ap"]):
                    uc.mem_write(pt, struct.pack("<i", v))
            ret = e["ap_ok"]
        elif i == 6: ret = e["ev"]
        elif i == 7: ret = e["evs"]
        elif i == 8:     # CmnViewModelIfWrapper::getModelInfo(model, group, ParamList *, request)
            name = self._cstr(r0)
            grp, pl, req = (uc.reg_read(x) for x in (UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3))
            assert pl in self.pl_live, "only on a list the mod constructed"
            if req:              # battery ("model/POWER" 1 {0x107}) or SD slot existence/remain ("@M00A" 0x40/0x4f {0x12000001})
                assert (name, grp) in (("model/POWER", 1), ("@M00A", 0x40), ("@M00A", 0x4f)), (name, grp)
                assert req in self.pl_live and req != pl
                cont = self._rd32(req)
                els = [self._rd32(q) for q in range(self._rd32(cont), self._rd32(cont + 4), 4)]
                want_eid = 0x107 if name == "model/POWER" else 0x12000001
                assert len(els) == 1 and self._rd32(els[0] + 8) == want_eid and self._rd32(els[0] + 4) == 1, els
                ents = self.model_req.get((name, grp, self._rd32(els[0] + 0x10)))
            else:
                ents = self.model.get((name, grp))
            self.gmi_calls.append((name, grp))
            ret = 0
            if ents is not None:
                arr = self._alloc(4 * max(1, len(ents)))
                for k, (eid, ty, val) in enumerate(ents):
                    el = self._alloc(0x18)
                    for off, v in ((0, 0x0bad0001), (4, ty), (8, eid), (0x10, val)):
                        self._wr32(el + off, v)
                    self._wr32(arr + 4 * k, el)
                cont = self._rd32(pl)
                self._wr32(cont, arr)
                self._wr32(cont + 4, arr + 4 * len(ents))
                self._wr32(cont + 8, arr + 4 * len(ents))
                ret = 1
        elif i == 20:    # parameter clone: a new integer element from (*src)+0x10
            val = self._rd32(r0 + 0x10)
            ret = self._alloc(0x14)
            for off, v in ((0, 0x0bad0002), (4, 1), (8, 0), (0x10, val)):
                self._wr32(ret + off, v)
            self.el_live.add(ret)
        elif i == 21:
            raise AssertionError("the integer ctor is fingerprinted only, never called by the mod")
        elif i == 9: ret = INST_VA
        elif i in (10, 11):
            assert r0 == INST_VA, "a member call on getInstance()'s object"
            ret = NAME_VA + (0 if i == 10 else 0x40)
            uc.mem_write(ret, (self.movie_name if i == 10 else self.still_name).encode() + b"\0")
        uc.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _bkup(self, uc, addr, size, _):
        """BackupManager::Bkup_Read(int id, void *buf) through Sony's PLT stub (entered in ARM state): 0 = read."""
        r0, r1 = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
        assert not (uc.reg_read(UC_ARM_REG_CPSR) & 0x20), "the stub is ARM code: entered with blx to an even address"
        assert HEAP_VA > r1 >= STACK_TOP - 0x20000, "a buffer on the mod's stack"
        self.bk_calls.append((r0, r1))
        b = self.bkup.get(r0)
        if b is not None:
            uc.mem_write(r1, b)
        uc.reg_write(UC_ARM_REG_R0, 0 if b is not None else 0xffffffff)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _ds_req(self, uc, addr, size, _):
        """Sony's helpers +0x2d1a0c/+0x2d196c and +0x2d1a5c/+0x2d19bc (Thumb): one queued requestModelExecute each."""
        assert uc.reg_read(UC_ARM_REG_CPSR) & 0x20, "Thumb code: entered with the Thumb bit set"
        if addr in (DS_FB_ON, DS_FB_OFF):
            self.fb_calls.append((7 if addr == DS_FB_ON else 3, self.now_ms))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            return
        on = addr == DS_SCREEN_ON
        self.ds_calls.append(("on" if on else "off", self.now_ms))
        if self.ds_effect and HDINFO:                # h17: group 0x0c id 0x1200600b follows the info layer request
            self.model[("model/DISPLAY", 0x0c)] = [(0x1200600b, 1, 0 if on else 1)]
        elif self.ds_effect:
            self.model[("model/DISPLAY", 0x20)] = [(0x1200600b, 1, 1 if on else 0)]
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _dp_size(self, uc, addr, size, _):
        """Backup_get_datasize(id) through libObj's PLT stub (ARM code): the size of the id's data, -1 if none."""
        assert not (uc.reg_read(UC_ARM_REG_CPSR) & 0x20), "the stub is ARM code: entered with blx to an even address"
        r0 = uc.reg_read(UC_ARM_REG_R0)
        self.dp_size_calls.append(r0)
        b = self.dp_bk.get(r0)
        uc.reg_write(UC_ARM_REG_R0, len(b) if b is not None else 0xffffffff)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _dp_read(self, uc, addr, size, _):
        """Backup_read(id, buf) through libObj's PLT stub (ARM code): writes the id's whole data, returns its size."""
        assert not (uc.reg_read(UC_ARM_REG_CPSR) & 0x20), "the stub is ARM code: entered with blx to an even address"
        r0, r1 = uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1)
        assert HEAP_VA > r1 >= STACK_TOP - 0x20000, "a buffer on the mod's stack"
        assert self.dp_size_calls and self.dp_size_calls[-1] == r0, "read right after its own size query"
        b = self.dp_bk.get(r0)
        assert b is not None and 0 < len(b) <= 40, "read only when the size fits the 40-byte buffer"
        assert bytes(uc.mem_read(r1, 40)) == b"\0" * 40, "a zeroed 40-byte buffer"
        self.dp_read_calls.append((r0, r1))
        uc.mem_write(r1, b)
        uc.reg_write(UC_ARM_REG_R0, len(b))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def audio(self, a=(0, 0), b=(0, 0), thr=None, mic=6, rule=(1, 1)):
        """Sony's meter values: ids 0x104 (group 2) and 0x105 (group 3) as {CH1, CH2} data blocks, the 15 backup
        thresholds, the mic type and the show rule (backup byte, group 1 id 0x101)."""
        thr = thr if thr is not None else [100 * (i + 1) for i in range(15)]
        for i, t in enumerate(thr):
            if t is None:
                self.bkup.pop(AM_THR[i], None)
            else:
                self.bkup[AM_THR[i]] = struct.pack("<H", t)
        self.bkup[AM_SHOW] = bytes([rule[0]])
        for grp, eid, v in ((2, 0x104, a), (3, 0x105, b)):
            if v is None:
                self.model.pop(("model/AUDIO_LEVEL_METER", grp), None)
                continue
            blk = self._alloc(8)
            self.uc.mem_write(blk, struct.pack("<HHI", v[0], v[1], 4))
            self.model[("model/AUDIO_LEVEL_METER", grp)] = [(eid, 6, blk)]
        self.model[("model/AUDIO_LEVEL_METER", 1)] = [(0x101, 1, rule[1])]
        self.model[("model/MIC", 7)] = [(0x1200c006, 1, mic)]

    def slots(self, prio=0, dual=1, rm=0, relay=0, exist=(1, 1), rem_bytes=(None, None)):
        """Configure Dual Slot backup settings (Bkup_Read), slot presence (@M00A 0x40), and free bytes (@M00A 0x4f)."""
        for bid, val in ((0x01070a45, prio), (0x01070a03, dual), (0x01070a4f, rm), (0x01070a46, relay)):
            if val is None:
                self.bkup.pop(bid, None)
            else:
                self.bkup[bid] = bytes([val])
        for slot, ex in ((1, exist[0]), (2, exist[1])):
            if ex is None:
                self.model_req.pop(("@M00A", 0x40, slot), None)
            else:
                self.model_req[("@M00A", 0x40, slot)] = [(0x40, 5, ex)]
        for slot, rb in ((1, rem_bytes[0]), (2, rem_bytes[1])):
            if rb is None:
                self.model_req.pop(("@M00A", 0x4f, slot), None)
            else:
                blk = self._alloc(16)
                self._wr32(blk + 8, rb & 0xffffffff)
                self._wr32(blk + 12, (rb >> 32) & 0xffffffff)
                self.model_req[("@M00A", 0x4f, slot)] = [(0x53, 6, blk)]

    def _rd32(self, a):
        return struct.unpack("<I", self.uc.mem_read(a, 4))[0]

    def _wr32(self, a, v):
        self.uc.mem_write(a, struct.pack("<I", v & 0xffffffff))

    def _cstr(self, a):
        return bytes(self.uc.mem_read(a, 40)).split(b"\0")[0].decode()

    def _alloc(self, n):
        a = self.heap_next
        self.heap_next += (n + 7) & ~7
        assert self.heap_next < HEAP_VA + 0xf00000
        self.uc.mem_write(a, b"\0" * n)
        return a

    def _mr_obj(self, uc, addr, size, i):
        """libObj ParamList as 4.04 lays it out: +0 -> {begin, end, cap}, elements {vtable, type, id, 0, value}."""
        self.ex_calls[i] += 1
        r0, r1, r2 = (uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        if i == 16:      # ParamList::ParamList(unsigned)
            assert r1 == 0
            self._wr32(r0, self._alloc(12))
            for k in range(1, 5):
                self._wr32(r0 + 4 * k, self._alloc(4))
            self.pl_live.append(r0)
            ret = r0
        elif i == 17:    # ParamList::~ParamList(): deletes the elements it took
            assert r0 in self.pl_live, "destructs only what it constructed"
            self.pl_live.remove(r0)
            for el, owner in list(self.el_owner.items()):
                if owner == r0:
                    self.el_live.discard(el)
                    del self.el_owner[el]
            ret = r0
        elif i == 19:    # ParamList::add(id, ParamBase *)
            assert r0 in self.pl_live and r2 in self.el_live and r2 not in self.el_owner
            self.add_calls.append((r1, r2))
            ret = 0
            if not self.add_refuse:
                self._wr32(r2 + 8, r1)
                cont = self._rd32(r0)
                old = [self._rd32(q) for q in range(self._rd32(cont), self._rd32(cont + 4), 4)]
                arr = self._alloc(4 * (len(old) + 1))
                for k, el in enumerate(old + [r2]):
                    self._wr32(arr + 4 * k, el)
                self._wr32(cont, arr)
                self._wr32(cont + 4, arr + 4 * (len(old) + 1))
                self._wr32(cont + 8, arr + 4 * (len(old) + 1))
                self.el_owner[r2] = r0
        else:            # ParamList::get(id, type) const: the last element with that id and type
            assert r0 in self.pl_live
            cont = self._rd32(r0)
            b, e = self._rd32(cont), self._rd32(cont + 4)
            ret = 0
            for q in range(e - 4, b - 4, -4):
                el = self._rd32(q)
                if self._rd32(el + 8) == r1 and self._rd32(el + 4) == r2:
                    ret = el
                    break
            if ret and self.get_lie:
                cp = self._alloc(0x18)
                self.uc.mem_write(cp, bytes(self.uc.mem_read(ret, 0x18)))
                ret = cp
        uc.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def hdmi_pages(self):
        return [bytes(self.uc.mem_read(pg, 0x1000)) for pg, _, _ in HDMI_PAGES]

    def hdmi_flushes(self):
        return [f for f in self.flushes if any(pg <= f[0] < pg + 0x1000 for pg, _, _ in HDMI_PAGES)]

    def hdmi_read(self):
        return [bytes(self.uc.mem_read(a, len(t))) for (a, _, _, _), t in zip(HDMI_SITES, HDMI_TGT)]

    def hdmi_put(self, sets):
        for (a, _, _, _), b in zip(HDMI_SITES, sets):
            self.uc.mem_write(a, b)

    def _pend_wr(self, uc, access, addr, size, value, ud):
        self.pend_writes.append((addr, value, size))

    def pend(self):
        return self.uc.mem_read(PEND_BYTE, 1)[0]

    def _redraw(self, uc, addr, size, ud):
        self.redraws += 1
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _rtab(self, uc, addr, size, ud):
        self.rtab_seen.append((uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R4), uc.reg_read(UC_ARM_REG_LR)))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def render(self, dirty=False):
        """One UI frame tick: Sony calls GraphicsEngine render(this) through the loader's jump at its entry; our hook
        runs, then Sony's 12 bytes as replayed by the trampoline, back at +0x5e849c. Then Sony's own logic: draw (and
        call postRender) only if its count is not 0 (whole screen) or something of its own is dirty."""
        uc = self.uc
        sp0 = STACK_TOP - 64
        uc.reg_write(UC_ARM_REG_SP, sp0)
        uc.reg_write(UC_ARM_REG_R0, GFXENG_VA)
        for r, v in ((UC_ARM_REG_R4, 0x44444444), (UC_ARM_REG_R5, 0x55555555), (UC_ARM_REG_R7, 0x77777777)):
            uc.reg_write(r, v)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        n = len(self.rtab_seen)
        uc.emu_start(OBJ_RENDER_IN | 1, OBJ_RENDER_BACK, count=200000)
        assert not self.bad_writes, f"bad writes: {[hex(x) for x in self.bad_writes]}"
        assert uc.reg_read(UC_ARM_REG_PC) == OBJ_RENDER_BACK, "back in Sony's render at +0x5e849c"
        sp = uc.reg_read(UC_ARM_REG_SP)
        assert sp == sp0 - 24, "push {r4,r5,r7,lr}; sub sp,#8 as Sony's own entry"
        assert uc.reg_read(UC_ARM_REG_R4) == GFXENG_VA and uc.reg_read(UC_ARM_REG_R7) == sp, "mov r4,r0; add r7,sp,#0"
        assert struct.unpack("<4I", uc.mem_read(sp0 - 16, 16)) == (0x44444444, 0x55555555, 0x77777777, LR_SENT | 1), \
            "Sony's saved r4, r5, r7, lr"
        assert len(self.rtab_seen) == n + 1 and self.rtab_seen[-1][0] == GFXENG_VA, "+0x60de5c called once with this"
        self.renders += 1
        if self.pend() or dirty:
            self.render_draws += 1
            return self.post_render()
        return False

    def ffc_page(self):
        return bytes(self.uc.mem_read(FFC_VA, 0x1000))

    def ffc_put(self, off, data):
        self.uc.mem_write(FFC_VA + off, data)

    def ffc_code_put(self, off, data):
        self.uc.mem_protect(FFC_CODE_VA, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(FFC_CODE_VA + off, data)
        self.uc.mem_protect(FFC_CODE_VA, 0x1000, UC_PROT_READ)

    def ffc_spoil_at_dmb(self, off, value):
        """After the first store into the table page, the next dsb finds one halfword not holding what was stored
        (a store that did not stick). A code hook, not a memory hook (see the note at the hook setup)."""
        state = {"done": False}

        def hook(uc, addr, size, _):
            if state["done"] or bytes(uc.mem_read(addr, 4)) != b"\xbf\xf3\x4f\x8f":   # dsb sy
                return
            if self.ffc_page() != FFC_PAGE0:
                state["done"] = True
                uc.mem_write(FFC_VA + off, struct.pack("<H", value))
        self.uc.hook_add(UC_HOOK_CODE, hook, begin=MOD_BASE, end=MOD_BASE + self.code_size)
        return state

    def submenu(self):
        raw, p = self.raw, self.smnu_pos
        m, cnt, cfg_off, _r, cfg_call = struct.unpack_from("<IBBHI", raw, p)
        items = []
        for i in range(cnt):
            q = p + 12 + i * 136
            oc, dv = raw[q], raw[q + 1]
            label = raw[q + 4: q + 28].split(b"\0")[0].decode()
            opts = [raw[q + 28 + k * 18: q + 46 + k * 18].split(b"\0")[0].decode() for k in range(oc)]
            items.append((label, dv, opts))
        return m, cfg_off, cfg_call, items

    def defaults(self):
        return [dv for _, dv, _ in self.submenu()[3]]

    def set_og(self, words):
        self.uc.mem_protect(AVCAM_VA, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(AVCAM_VA + 0x798, struct.pack("<I", words[0]))
        self.uc.mem_write(AVCAM_VA + 0x7a0, struct.pack("<I", words[1]))
        self.uc.mem_protect(AVCAM_VA, 0x1000, UC_PROT_READ)

    def set_hd(self, words):
        self.uc.mem_protect(HD_VA, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(HD_VA + 0x7d0, struct.pack("<I", words[0]))
        self.uc.mem_write(HD_VA + 0x810, struct.pack("<I", words[1]))
        self.uc.mem_protect(HD_VA, 0x1000, UC_PROT_READ)

    def set_anam(self, top, bot, idx, active=True):
        self.uc.mem_protect(ANAM_VA, 0x1000, UC_PROT_ALL)
        magic = 0x414e414d if active else 0
        tb = (top & 0xffff) | ((bot & 0xffff) << 16)
        self.uc.mem_write(ANAM_VA + 0x240, struct.pack("<III", magic, tb, idx))
        self.uc.mem_protect(ANAM_VA, 0x1000, UC_PROT_READ)

    def set_p422(self, writes):
        """Reset PA 0x03e34000 to real 4.04 stock av-cam.bin bytes, then apply optional (off, data) patches."""
        self.uc.mem_protect(P422_VA, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(P422_VA, P422_PAGE0)
        for off, data in (writes or ()):
            self.uc.mem_write(P422_VA + off, data)
        self.uc.mem_protect(P422_VA, 0x1000, UC_PROT_READ)

    def set_top(self, ctx):
        self.uc.mem_protect(TOP_VA, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(TOP_VA + 0x928, ctx)
        self.uc.mem_protect(TOP_VA, 0x1000, UC_PROT_READ)

    def set_dsq(self, ctx):
        self.uc.mem_protect(DSQ_VA, 0x1000, UC_PROT_ALL)
        self.uc.mem_write(DSQ_VA + 0x22A, ctx)
        self.uc.mem_protect(DSQ_VA, 0x1000, UC_PROT_READ)

    def set_cfg(self, cfg, raw=False):
        if raw:
            self.uc.mem_write(self.bss, bytes(cfg))
            return
        # Map legacy test fixture order [frame, blink, social, area, expo, sony, hdmi, focus]
        # to current SMNU order        [expo, sony, frame, blink, social, area, hdmi, focus].
        c = list(cfg) + [0] * max(0, 8 - len(cfg))
        reordered = [c[4], c[5], c[0], c[1], c[2], c[3], c[6], c[7]]
        self.uc.mem_write(self.bss, bytes(reordered))

    def set_osd_opaque(self, opaque):
        """Fill the emulated OSD buffer with transparent or opaque Sony menu pixels."""
        self.uc.mem_protect(OSD_VA, 0x100000, UC_PROT_ALL)
        px = struct.pack("<H", 0x222f if opaque else 0x0000)
        self.uc.mem_write(OSD_VA, px * (W * H))
        self.uc.mem_protect(OSD_VA, 0x100000, UC_PROT_READ)

    def _wr_prot(self, uc, access, addr, size, value, ud):
        if OSD_VA <= addr < OSD_VA + OSD_BYTES or OSD2_VA <= addr < OSD2_VA + OSD_BYTES:
            self.osd_writes += 1
        else:
            self.bad_writes.append(addr)
        return False

    def _si_api(self, uc, addr, size, ud):
        r0 = uc.reg_read(UC_ARM_REG_R0)
        if addr == OBJ_SETMODE + 12:      # Sony's own setMode carries on: record what it got, then its pop runs
            r1, r3 = uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R3)
            self.setmode_seen.append((r0, r1, r3, uc.reg_read(UC_ARM_REG_R4)))
            if r1 != r3:                  # Sony: mode -> +0x21, Element::setVisible(this + 0x30, mode != 3)
                uc.mem_write(r0 + 0x21, bytes([r1 & 0xff]))
                fl = self._rd32(r0 + 0x38)
                self._wr32(r0 + 0x38, (fl & ~2) | (0 if r1 == 3 else 2))
            return
        if addr == OBJ_WDTOR + 12:        # ~Widget carries on at +0x5e2604 (ldr r3, [r3, r2])
            self.wdtor_seen.append((r0, uc.reg_read(UC_ARM_REG_R2), uc.reg_read(UC_ARM_REG_R3),
                                    uc.reg_read(UC_ARM_REG_R4), uc.reg_read(UC_ARM_REG_R7),
                                    uc.reg_read(UC_ARM_REG_SP)))
            return
        if addr == OBJ_SETFILTER:
            col = bytes(uc.mem_read(uc.reg_read(UC_ARM_REG_R1), 4))
            uc.mem_write(r0 + 0x6c, col)
            self.ffc_ui_calls.append((r0, col))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
            return
        if addr == SI_MOVST:
            self.si_calls["movst"] += 1
            ret = self.movie_view
        elif addr == SI_PBBASE:
            self.si_calls["pbbase"] += 1
            ret = self.pb_base
        elif addr in (OBJ_PREVSIB, OBJ_NEXTSIB, OBJ_FIRSTCH):
            self.si_calls["tw"] += 1
            ret = {OBJ_PREVSIB: self.prev, OBJ_NEXTSIB: self.next, OBJ_FIRSTCH: self.child}[addr].get(r0, 0)
        else:
            self.si_calls["gp"] += 1
            ret = self.parents.get(r0, 0)
        uc.reg_write(UC_ARM_REG_R0, ret)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _quad_api(self, uc, addr, size, ud):
        batcher = uc.reg_read(UC_ARM_REG_R0)
        r1 = uc.reg_read(UC_ARM_REG_R1)
        r2 = uc.reg_read(UC_ARM_REG_R2)
        rgba = uc.reg_read(UC_ARM_REG_R3)
        sp = uc.reg_read(UC_ARM_REG_SP)
        sp0 = self._rd32(sp + 0x58)
        sp1 = self._rd32(sp + 0x5c)
        self.quad_seen.append((addr - 12, batcher, r1, r2, rgba, sp0, sp1))
        if self.quad_ret and batcher:
            vptr = self._rd32(batcher + 0x50)
            col = bytes(uc.mem_read(rgba, 4))
            for i in range(4):
                base = vptr + i * 0x40
                uc.mem_write(base + 0x0c, struct.pack("<ffff", *(b / 255.0 for b in col)))
            self._wr32(batcher + 0x50, vptr + 0x100)
        uc.reg_write(UC_ARM_REG_R0, self.quad_ret)

    def call_quad(self, fn_addr, batcher, r1, r2, rgba_ptr, sp0, sp1):
        uc = self.uc
        sp = STACK_TOP - 64
        self._wr32(sp, sp0)
        self._wr32(sp + 4, sp1)
        uc.reg_write(UC_ARM_REG_SP, sp)
        uc.reg_write(UC_ARM_REG_R0, batcher)
        uc.reg_write(UC_ARM_REG_R1, r1)
        uc.reg_write(UC_ARM_REG_R2, r2)
        uc.reg_write(UC_ARM_REG_R3, rgba_ptr)
        uc.reg_write(UC_ARM_REG_R4, 0x44444444)
        uc.reg_write(UC_ARM_REG_R7, 0x77777777)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start(fn_addr | 1, LR_SENT, count=200000)
        assert not self.bad_writes, f"bad writes: {[hex(x) for x in self.bad_writes]}"
        assert uc.reg_read(UC_ARM_REG_SP) == sp, "stack balanced"
        assert (uc.reg_read(UC_ARM_REG_R4), uc.reg_read(UC_ARM_REG_R7)) == (0x44444444, 0x77777777)
        return uc.reg_read(UC_ARM_REG_R0)

    def widget(self, vt_off, wid, mode=1):
        """A Sony widget: vptr (viewUnified2 vtable address point) at +0, mode at +0x21, ID at +0x24, Element at +0x30
        (node flags at +0x38, bit 1 = visible)."""
        w = self._alloc(0x140)                                   # every Widget in libObj 4.04 is 0x13c+ bytes
        self._wr32(w, LIVE_VU + vt_off)
        self.uc.mem_write(w + 0x21, bytes([mode]))
        self._wr32(w + 0x24, wid)
        self._wr32(w + 0x38, 0 if mode == 3 else 2)
        self._wr32(w + 0x6c, 0xffffffff)
        return w

    def ffilter(self, w):
        return bytes(self.uc.mem_read(w + 0x6c, 4))

    def place(self, w, x, y, ww, hh):
        """h8: Element world position (floats at widget +0x5c / +0x60) and width / height words (+0x88 / +0x8c)."""
        self.uc.mem_write(w + 0x5c, struct.pack("<ff", x, y))
        self.uc.mem_write(w + 0x88, struct.pack("<ff", ww, hh))

    def tree(self, parent, kids):
        """Sony's widget tree: kids become parent's children, in order (parent 0: top-level siblings)."""
        for i, k in enumerate(kids):
            if parent:
                self.parents[k] = parent
            if i:
                self.prev[k], self.next[kids[i - 1]] = kids[i - 1], k
        if parent and kids:
            self.child[parent] = kids[0]

    def wmode(self, w):
        return self.uc.mem_read(w + 0x21, 1)[0]

    def wvis(self, w):
        return (self._rd32(w + 0x38) >> 1) & 1

    def destroy(self, w):
        """Sony destroys a widget: its destructor chain ends in Widget::~Widget (hooked), then C++ rewrites the vptr."""
        uc = self.uc
        n = len(self.wdtor_seen)
        sp0 = STACK_TOP - 64
        uc.reg_write(UC_ARM_REG_SP, sp0)
        uc.reg_write(UC_ARM_REG_R0, w)
        uc.reg_write(UC_ARM_REG_R4, 0x44444444)
        uc.reg_write(UC_ARM_REG_R7, 0x77777777)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start(OBJ_WDTOR | 1, LR_SENT, count=200000)
        assert not self.bad_writes, f"bad writes: {[hex(x) for x in self.bad_writes]}"
        assert uc.reg_read(UC_ARM_REG_SP) == sp0, "stack balanced"
        assert (uc.reg_read(UC_ARM_REG_R4), uc.reg_read(UC_ARM_REG_R7)) == (0x44444444, 0x77777777), "r4/r7 restored"
        assert len(self.wdtor_seen) == n + 1, "Sony's destructor carried on exactly once"
        r0, r2, r3, r4, r7, sp = self.wdtor_seen[-1]
        assert (r0, r4) == (w, w), "Sony's destructor gets the same widget (r0, mov r4, r0)"
        assert (r2, r3) == (0x6a64, WDTOR_GOT), f"Sony's two PC-relative loads replayed: {r2:#x} {r3:#x}"
        assert sp == sp0 - 16 and r7 == sp, "push {r3,r4,r7,lr}; add r7, sp, #0"
        self._wr32(w, LIVE_OBJ + 0x1234)  # Widget's own vtable, then freed
        self._wr32(w + 0x24, 0xdead)

    def set_mode(self, w, mode):
        """Sony calls Widget::setMode(w, mode): through the loader's jump, our hook, then Sony's own code."""
        uc = self.uc
        n = len(self.setmode_seen)
        sp0 = STACK_TOP - 64
        uc.reg_write(UC_ARM_REG_SP, sp0)
        uc.reg_write(UC_ARM_REG_R0, w)
        uc.reg_write(UC_ARM_REG_R1, mode)
        uc.reg_write(UC_ARM_REG_R4, 0x44444444)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        old = self.wmode(w)
        uc.emu_start(OBJ_SETMODE | 1, LR_SENT, count=200000)
        assert not self.bad_writes, f"bad writes: {[hex(x) for x in self.bad_writes]}"
        assert uc.reg_read(UC_ARM_REG_SP) == sp0, "stack balanced"
        assert uc.reg_read(UC_ARM_REG_R4) == 0x44444444, "r4 restored by Sony's pop"
        assert len(self.setmode_seen) == n + 1, "Sony's setMode carried on exactly once"
        r0, r1, r3, r4 = self.setmode_seen[-1]
        assert r0 == w and r4 == w, "Sony's code gets the same widget"
        assert r3 == old, "ldrb.w r3, [r0, #0x21] ran"
        return r1

    def _isrec(self, uc, addr, size, ud):
        self.isrec_calls += 1
        uc.reg_write(UC_ARM_REG_R0, self.rec)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _obj_api(self, uc, addr, size, ud):
        r0 = uc.reg_read(UC_ARM_REG_R0)
        r1 = uc.reg_read(UC_ARM_REG_R1)
        r2 = uc.reg_read(UC_ARM_REG_R2)
        r3 = uc.reg_read(UC_ARM_REG_R3)
        if addr == OBJ_GET_INST:
            uc.reg_write(UC_ARM_REG_R0, 0 if self.gfxeng_null else GFXENG_VA)
        elif addr == OBJ_GET_CANVAS:
            uc.reg_write(UC_ARM_REG_R0, 0 if self.canvas_null else CANVAS_VA)
        elif addr == OBJ_SET_SCISS:
            x = struct.unpack("<h", struct.pack("<H", r0 & 0xffff))[0]
            y = struct.unpack("<h", struct.pack("<H", r1 & 0xffff))[0]
            self.gfx_events.append(("scissor", x, y, r2 & 0xffff, r3 & 0xffff))
        elif addr == OBJ_BEGIN_SC:
            self.gfx_events.append(("begin", r0))
        elif addr == OBJ_END_SC:
            self.gfx_events.append(("end",))
        elif addr == OBJ_FILL_RECT:
            assert r0 == CANVAS_VA, f"fillRect bad canvas {r0:#x}"
            col = tuple(uc.mem_read(r1, 4))
            rect = struct.unpack("<hhhh", uc.mem_read(r2, 8))
            self.gfx_events.append(("rect", col, rect))
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    def _maps(self):
        lines = [
            "00008000-00100000 r-xp 00000000 1f:00 1 /usr/bin/im.elf",
            "40000000-40096000 rw-s 22a80000 00:05 2 /dev/stream",
        ]
        if self.maps_plane:
            lines.append("4a000000-4a096000 rw-s %08x 00:05 3 /dev/mem" % self.maps_plane)
        lines.append("4b000000-4b096000 r--s fe500000 00:05 3 /dev/mem")
        return ("\n".join(lines) + "\n").encode()

    def _svc(self, uc, intno, ud):
        r = [uc.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
                                      UC_ARM_REG_R4, UC_ARM_REG_R5)]
        n = uc.reg_read(UC_ARM_REG_R7)
        ret = 0
        if n == 5:   # open
            path = bytes(uc.mem_read(r[0], 64)).split(b"\0")[0].decode()
            assert not path.startswith("/tmp_bt/mods/cinema_sc"), "h10: the settings scan is gone, no scan files"
            self.opened.append(path)
            fd = self.next_fd
            self.next_fd += 1
            body = self._maps() if path == "/proc/self/maps" else b""
            if path == "/sys/module/mmap/parameters/debug":
                if self.mmdbg is None:
                    ret = 0xfffffffe   # -ENOENT
                    uc.reg_write(UC_ARM_REG_R0, ret)
                    return
                body = self.mmdbg
            self.files[fd] = [path, body, 0, r[1]]
            ret = fd
        elif n == 3:  # read
            f = self.files[r[0]]
            chunk = f[1][f[2]:f[2] + r[2]]
            f[2] += len(chunk)
            uc.mem_write(r[1], chunk)
            ret = len(chunk)
        elif n == 4:  # write
            data = bytes(uc.mem_read(r[1], r[2]))
            path = self.files[r[0]][0]
            self.fs[path] = self.fs.get(path, b"") + data
            if self.files[r[0]][0].endswith("cinema_hud.log"):
                self.log.append(data.decode().strip())
            ret = len(data)
        elif n == 6:  # close
            self.files.pop(r[0], None)
            ret = 0
        elif n == 192:  # mmap2
            length, prot, flags, fd, pgoff = r[1], r[2], r[3], r[4], r[5]
            if flags & 0x20:  # MAP_ANONYMOUS
                ret = ANON_BASE
            elif (pgoff << 12) == HD_PA:
                self.hd_maps.append((self.files[fd][3], prot, length))
                ret = HD_VA
            elif (pgoff << 12) == P422_PA:
                self.p422_maps.append((self.files[fd][3], prot, length))
                ret = P422_VA
            elif (pgoff << 12) == TOP_PA:
                self.top_maps.append((self.files[fd][3], prot, length))
                ret = TOP_VA
            elif (pgoff << 12) == DSQ_PA:
                self.dsq_maps.append((self.files[fd][3], prot, length))
                ret = DSQ_VA
            elif (pgoff << 12) == ANAM_PA:
                self.anam_maps.append((self.files[fd][3], prot, length))
                ret = ANAM_VA
            elif (pgoff << 12) == FFC_PA:
                self.ffc_maps.append((self.files[fd][3], prot, length))
                ret = 0xfffffff3 if self.ffc_fail else FFC_VA
            elif (pgoff << 12) == FFC_CODE_PA:
                self.ffc_code_maps.append((self.files[fd][3], prot, length))
                ret = 0xfffffff3 if self.ffc_code_fail else FFC_CODE_VA
            elif (pgoff << 12) == AVCAM_PA:
                self.avcam_maps.append((self.files[fd][3], prot, length))
                ret = 0xfffffff3 if self.avcam_fail else AVCAM_VA   # -ENOMEM when asked to fail
            else:
                pa = pgoff << 12
                self.mmaps.append((pa, length, prot))
                ret = OSD_VA if pa == PLANE_PA else OSD2_VA
        elif n == 91:  # munmap
            self.munmaps.append((r[0], r[1]))
            ret = 0
        elif n == 162:  # nanosleep
            self.sleeps += 1
            ret = 0
        elif n == 263:  # clock_gettime
            uc.mem_write(r[1], struct.pack("<II", self.now_ms // 1000, (self.now_ms % 1000) * 1000000))
            self.now_ms += self.clock_tick
            ret = 0
        elif n == 120:  # clone (must NEVER be called now that CinemaHUD is threadless)
            self.clone_calls = getattr(self, "clone_calls", 0) + 1
            ret = 4242
        elif n == 175:  # rt_sigprocmask
            ret = 0
        elif n == 125:  # mprotect
            self.mprots.append((r[0], r[1], r[2]))
            if self.mprot_fail is not None and r[0] == self.mprot_fail and r[2] == 7:
                ret = -13
            elif r[0] not in [pg for pg, _, _ in HDMI_PAGES] or r[1] != 0x1000 or r[2] not in (5, 7):
                self.bad_mprot.append((r[0], r[1], r[2]))
                ret = -22
            else:
                uc.mem_protect(r[0], r[1], UC_PROT_ALL if r[2] == 7 else UC_PROT_READ | UC_PROT_EXEC)
                ret = 0
        elif n == 0x0f0002:  # cacheflush
            self.flushes.append((r[0], r[1]))
            if self.flush_spoil and any(pg <= r[0] < pg + 0x1000 for pg, _, _ in HDMI_PAGES):
                a, hw = self.flush_spoil
                self.flush_spoil = None
                uc.mem_write(a, struct.pack("<H", hw))
            ret = 0
        uc.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

    def call(self, sym, *args, count=200000):
        uc = self.uc
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        for i, a in enumerate(args):
            uc.reg_write([UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3][i], a & 0xffffffff)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        addr = MOD_BASE + SYMS["symbols"][sym]
        uc.emu_start(addr | 1, LR_SENT, count=count)
        assert not self.bad_writes, f"bad writes: {[hex(x) for x in self.bad_writes]}"
        assert self.osd_writes == 0, f"unexpected /dev/mem OSD write! count={self.osd_writes}"
        return uc.reg_read(UC_ARM_REG_R0)

    def post_render(self):
        """Simulate Sony's GraphicsEngine::postRender calling our registered callback if enabled."""
        en = self.uc.mem_read(GFXENG_VA + 0x231, 1)[0]
        cb = struct.unpack("<I", self.uc.mem_read(GFXENG_VA + 0x22c, 4))[0]
        if not en or not cb:
            return False
        uc = self.uc
        # GraphicsEngine::render start (+0x5e84a0): count not 0 = whole screen dirty, count down (+0x614cc0)
        n = self.pend()
        if n:
            self.full_repaints += 1
            self.frame_on_lcd = False
            uc.mem_write(PEND_BYTE, bytes([n - 1]))
        first = len(self.gfx_events)
        uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
        uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
        uc.emu_start(cb | 1, LR_SENT, count=200000)
        assert not self.bad_writes, f"bad writes: {[hex(x) for x in self.bad_writes]}"
        assert self.osd_writes == 0, f"unexpected /dev/mem OSD write! count={self.osd_writes}"
        if any(e[0] == "rect" and e[1] == COL_RED for e in self.gfx_events[first:]):
            self.frame_on_lcd = True
        return True

    def ge_slot(self):
        cb = struct.unpack("<I", self.uc.mem_read(GFXENG_VA + 0x22c, 4))[0]
        en = self.uc.mem_read(GFXENG_VA + 0x231, 1)[0]
        return cb, en


class TestCinemaHudGpu(unittest.TestCase):
    def test_01_header_submenu_relocs(self):
        c = Cam()
        self.assertEqual(c.name, "Cinema HUD")
        want_hooks = [(0x068a255c, bytes.fromhex("b0b5c9b290f8213000af0446")),
                      (0x068a25f8, bytes.fromhex("98b50446094b00af094a7b44")),
                      (OBJ_RENDER_IN - LIVE_OBJ + REF_OBJ, RENDER_IN_FP),
                      (OBJ_QUAD - LIVE_OBJ + REF_OBJ, QUAD_FP),
                      (OBJ_QUADUV - LIVE_OBJ + REF_OBJ, QUADUV_FP)]
        if FNTILES:
            want_hooks += [(0x063cdcc4, FNT_SETTEXT_FP), (0x06ad5a7c, FNT_ICON_FP)]
        self.assertEqual(c.nh, len(want_hooks))
        self.assertEqual([(t, orig[:12]) for t, orig in c.hooks], want_hooks)
        self.assertTrue(c.flags & 8, "auto-on: the loader switches it ON when the pack loads")
        want_ds = 8 if (HDINFO and DPROBE) else 9 if HDINFO else 5 if DSCREEN else 0
        self.assertEqual(len(c.relocs), 138 + (11 if DPROBE else 0) + want_ds + (23 if FNTILES else 0))
        libs = [lib for _, lib, _ in c.relocs]
        self.assertEqual(libs.count("viewUnified2.so"),
                         105 + (1 if DPROBE else 0) + want_ds + (4 if FNTILES else 0))
        olds = [old for _, _, old in c.relocs]
        for a, _ in EX_FN.values():
            self.assertIn((a - LIVE_VU + REF_VU) | 1, olds, f"getter {a - LIVE_VU:#x}")
        for a, _ in EX_STR.values():
            self.assertIn(a - LIVE_VU + REF_VU, olds, f"model name {a - LIVE_VU:#x} (data: no Thumb bit)")
        for a, _ in AM_PARTS.values():   # h14: two names (data) and the Bkup_Read stub (ARM: no Thumb bit either)
            self.assertIn(a - LIVE_VU + REF_VU, olds, f"audio meter part {a - LIVE_VU:#x}")
        self.assertEqual(libs.count("libObj.so"), 33 + (10 if DPROBE else 0) + (9 if FNTILES else 0))
        if FNTILES:
            self.assertEqual(libs.count("CautionConfig.so"), 10)
        self.assertIn(0x068a2525, olds, "h13c: Widget::setFilterColor")
        self.assertIn(0x068b6bf5, olds, "h13c: RenderAttr::setFilterColor")
        for vt in FFC_UI_CLASSES:
            self.assertIn(vt + REF_VU, olds, f"h13c AF vtable {vt:#x}")
        self.assertIn((OBJ_RTAB - LIVE_OBJ + REF_OBJ) | 1, olds, "h8: render's call, replayed")
        self.assertIn((OBJ_RENDER_BACK - LIVE_OBJ + REF_OBJ) | 1, olds, "h8: render's return point")
        for va in (0x068a283f, 0x068a2849, 0x068a2879, 0x068bb866, 0x06ae6e76, 0x06ae6f4e, 0x06aeefb2, 0x06aef3c0):
            self.assertIn(va, olds, f"tree walk {va:#x} (h4)")
        for a, _ in MR_OBJ.values():
            self.assertIn((a - LIVE_OBJ + REF_OBJ) | 1, olds, f"ParamList {a - LIVE_OBJ:#x}")
        self.assertIn(0x068a1321, [old for _, _, old in c.relocs], "full-redraw request")
        self.assertIn(0x068d4ca9, [old for _, _, old in c.relocs], "full redraws pending reader")
        m, cfg_off, cfg_call, items = c.submenu()
        self.assertEqual(m, 0x554e4d53)
        self.assertEqual(cfg_off, 0)
        self.assertEqual([lbl for lbl, _, _ in items],
                         ["Cine View", "Sony Info", "Red Frame", "Frame Blink", "Social Guide", "Guide Area",
                          "HDMI 4K Info+Face", "Focus Frame"])
        self.assertEqual(items[0], ("Cine View", 1, ["Off", "On"]))
        self.assertEqual(items[1], ("Sony Info", 1, ["Show", "Hide: Segments", "Hide: Lines", "Hide: Butterfly"]),
                         "default Hide: Segments, wired on with Cine View")
        self.assertEqual(items[5], ("Guide Area", 0, ["Auto", "16:9 video", "Open Gate 3:2"]))

    def test_02_register_and_unregister_postrender(self):
        c = Cam()
        c.call("hud_life", 1)
        cb, en = c.ge_slot()
        expected_cb = (MOD_BASE + SYMS["symbols"]["hud_post_render_cb"]) | 1
        hub_page = cb & ~0xfff
        self.assertEqual(cb & 0xfff, 0x41)
        self.assertEqual(struct.unpack("<I", c.uc.mem_read(hub_page, 4))[0], 0x31485250)  # "PRH1"
        self.assertEqual(struct.unpack("<I", c.uc.mem_read(hub_page + 8, 4))[0], expected_cb)
        self.assertEqual(en, 1)
        self.assertTrue(any("hud_prfp 00000001" in x for x in c.log), c.log)
        self.assertTrue(any("hud_pr_reg" in x for x in c.log))
        # Turn OFF and toggle ON/OFF repeatedly: hub stays at [ge+0x22c] (never NULL -> avoids blx 0 race),
        # while slot 0 is cleared to 0 on OFF (so mlv2_core load_code() can safely reload/zero BSS!) and restored on ON.
        for _ in range(3):
            c.call("hud_life", 0)
            self.assertEqual(c.ge_slot(), (cb, 1))
            self.assertEqual(struct.unpack("<I", c.uc.mem_read(hub_page + 8, 4))[0], 0)
            c.gfx_events.clear()
            c.post_render()
            self.assertEqual(c.gfx_events, [])
            # Simulate mlv2_core zeroing BSS on re-ON!
            c.uc.mem_write(MOD_BASE + c.code_size + 16, b"\x00" * 256)
            c.call("hud_life", 1)
            self.assertEqual(c.ge_slot(), (cb, 1))
            self.assertEqual(struct.unpack("<I", c.uc.mem_read(hub_page + 8, 4))[0], expected_cb)

    def test_03_bad_postrender_fingerprint_fails_closed(self):
        c = Cam(postrender_fp=False)
        c.call("hud_life", 1)
        self.assertEqual(c.ge_slot(), (0, 0))
        self.assertTrue(any("hud_prfp 00000000" in x for x in c.log), c.log)

    def test_04_chains_with_existing_callback(self):
        # Put a valid Thumb stub (bx lr = 0x4770) as an existing mod's postRender callback
        prev_cb = LIVE_OBJ + 0x60d100
        self.addCleanup(lambda: None)
        c = Cam(existing_cb=prev_cb | 1)
        c.uc.mem_write(prev_cb, b"\x70\x47")
        prev_hits = []
        c.uc.hook_add(UC_HOOK_CODE, lambda uc, addr, sz, ud: prev_hits.append(addr),
                      begin=prev_cb, end=prev_cb + 1)
        c.call("hud_life", 1)
        cb, en = c.ge_slot()
        self.assertEqual(cb & 0xfff, 0x41)
        self.assertEqual(en, 1)
        c.post_render()
        self.assertEqual(len(prev_hits), 1)
        # Turn OFF: hub stays at [ge+0x22c] (still forwards to prev_cb, slot 0 cleared to 0, never writes NULL)
        c.call("hud_life", 0)
        self.assertEqual(c.ge_slot(), (cb, 1))
        prev_hits.clear(); c.gfx_events.clear()
        c.post_render()
        self.assertEqual(len(prev_hits), 1)
        self.assertEqual(c.gfx_events, [])

    def test_05_red_frame_rec_and_standby(self):
        c = Cam(cfg=[2, 0, 0], in_scene=0)  # Medium (4px) Red Frame, no blink, no social
        c.call("hud_life", 1)
        # Standby: rec = 0 -> nothing drawn
        c.rec = 0
        c.call("hud_step", 100)
        self.assertEqual(c.mmaps[0][2], 1)  # PROT_READ only!
        c.gfx_events.clear()
        self.assertTrue(c.post_render())
        self.assertEqual(c.gfx_events, [])

        # Recording: rec = 1 -> 4 red border rects wrapped in scissor + begin_scene(NULL) + end_scene
        c.rec = 1
        c.call("hud_step", 400)
        c.gfx_events.clear()
        self.assertTrue(c.post_render())
        self.assertEqual(c.gfx_events[0], ("scissor", 0, 0, 640, 480))
        self.assertEqual(c.gfx_events[1], ("begin", 0))
        self.assertEqual(c.gfx_events[-1], ("end",))
        rects = [e for e in c.gfx_events if e[0] == "rect"]
        self.assertEqual(rects, [
            ("rect", COL_RED, (0, 0, 640, 4)),
            ("rect", COL_RED, (0, 476, 640, 4)),
            ("rect", COL_RED, (0, 4, 4, 472)),
            ("rect", COL_RED, (636, 4, 4, 472)),
        ])

    def test_06_in_scene_already_active_skips_begin_end(self):
        c = Cam(cfg=[1, 0, 0], in_scene=1)  # Thin (2px) Red Frame, already in scene
        c.call("hud_life", 1)
        c.rec = 1
        c.call("hud_step", 100)
        c.gfx_events.clear()
        self.assertTrue(c.post_render())
        self.assertEqual(c.gfx_events[0], ("scissor", 0, 0, 640, 480))
        self.assertFalse(any(e[0] in ("begin", "end") for e in c.gfx_events))
        rects = [e for e in c.gfx_events if e[0] == "rect"]
        self.assertEqual(len(rects), 4)
        self.assertEqual(rects[0], ("rect", COL_RED, (0, 0, 640, 2)))

    def test_07_frame_blink_and_thicknesses(self):
        c = Cam(cfg=[3, 1, 0], in_scene=0)  # Thick (8px), Blink ON
        c.call("hud_life", 1)
        c.rec = 1
        c.now_ms = 100
        c.call("hud_step", 100)  # 100/500 = 0 -> visible
        c.gfx_events.clear()
        c.post_render()
        rects = [e for e in c.gfx_events if e[0] == "rect"]
        self.assertEqual(rects[0], ("rect", COL_RED, (0, 0, 640, 8)))

        c.now_ms = 600
        c.call("hud_step", 600)  # 600/500 = 1 -> blink off
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(c.gfx_events, [])

    def test_08_social_guides_and_combined(self):
        for opt, gid in ((1, 4), (2, 5), (3, 6)):
            c = Cam(cfg=[2, 0, opt], in_scene=0)
            c.call("hud_life", 1)
            c.rec = 1
            c.call("hud_step", 100)
            c.gfx_events.clear()
            c.post_render()
            rects = [e for e in c.gfx_events if e[0] == "rect"]
            self.assertEqual(len(rects), 10)  # 4 yellow social + 2 white center cross + 4 red frame
            gx, gy, gw, gh = guide_rect(gid)
            self.assertEqual(rects[0], ("rect", COL_YELLOW, (gx, gy, gw, 2)))
            self.assertEqual(rects[1], ("rect", COL_YELLOW, (gx, gy + gh - 2, gw, 2)))
            self.assertEqual(rects[6], ("rect", COL_RED, (0, 0, 640, 4)))

    def test_09_overlay_busy_and_photo_mode_suppress_draw(self):
        c = Cam(cfg=[2, 0, 1], in_scene=0)
        c.call("hud_life", 1)
        c.rec = 1
        c.set_osd_opaque(True)
        c.call("hud_step", 100)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(c.gfx_events, [])

        c.set_osd_opaque(False)
        c.call("hud_step", 200)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(len([e for e in c.gfx_events if e[0] == "rect"]), 10)

        # Leave movie mode (no /dev/mem plane) -> stops drawing immediately
        c.maps_plane = 0
        c.call("hud_step", 800)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(c.gfx_events, [])

    def test_10_bad_isrec_fp_suppresses_red_frame_only(self):
        c = Cam(cfg=[2, 0, 1], isrec_fp=False)
        c.call("hud_life", 1)
        c.rec = 1
        c.call("hud_step", 100)
        self.assertEqual(c.isrec_calls, 0)
        c.gfx_events.clear()
        c.post_render()
        rects = [e for e in c.gfx_events if e[0] == "rect"]
        self.assertEqual(len(rects), 6)
        self.assertTrue(all(r[1] in (COL_YELLOW, COL_WHITE) for r in rects))

    def test_11_periodic_pr_log_and_zero_threads(self):
        c = Cam(cfg=[2, 0, 1], in_scene=1)
        c.call("hud_life", 1)
        self.assertEqual(getattr(c, "clone_calls", 0), 0)
        c.now_ms = 100
        c.post_render()
        c.now_ms = 120
        c.post_render()
        c.now_ms = 10200
        c.call("hud_step", 10200)
        self.assertTrue(any("hud_pr 00020002" in x for x in c.log), c.log)
        self.assertTrue(any("hud_pr_sc 00000002" in x for x in c.log), c.log)
        self.assertEqual(getattr(c, "clone_calls", 0), 0)

    def test_12_fn_tile_mailbox(self):
        """FnTiles' Flash Mode tile (movie mode) = Social Guide, through the PRH1 hub mailbox."""
        c = Cam(cfg=[0, 0, 0], in_scene=0)
        c.call("hud_life", 1)
        cb, _ = c.ge_slot()
        mb = (cb & ~0xfff) + 0x100
        rd = lambda a: struct.unpack("<I", c.uc.mem_read(a, 4))[0]
        self.assertEqual(rd(mb), 0x31544e46)
        self.assertEqual(rd(mb + 16), (MOD_BASE + SYMS["symbols"]["hud_tile_get"]) | 1)
        self.assertEqual(rd(mb + 20), (MOD_BASE + SYMS["symbols"]["hud_tile_set"]) | 1)
        self.assertEqual((rd(mb + 8), rd(mb + 12)), (0, 0), "False Color's tile untouched")
        self.assertEqual(c.call("hud_tile_get"), 0)
        c.now_ms += 100
        c.call("hud_step", c.now_ms)                  # plane shown, no menu
        for n, (v, gid) in enumerate(((3, 6), (1, 4), (2, 5))):
            self.assertEqual(c.call("hud_tile_set", v), 1)
            self.assertEqual(c.redraws, n + 1, "Sony asked to redraw the whole screen")
            self.assertEqual(c.call("hud_tile_get"), v)
            self.assertEqual(c.uc.mem_read(c.bss + 4, 1)[0], 0, "the loader's submenu byte is left alone")
            c.gfx_events.clear()
            c.post_render()                           # the very next frame, no step in between
            rects = [e for e in c.gfx_events if e[0] == "rect"]
            self.assertEqual(len(rects), 6, "only the new guide + center cross")
            gx, gy, gw, gh = guide_rect(gid)
            self.assertEqual(rects[0], ("rect", COL_YELLOW, (gx, gy, gw, 2)), v)
        self.assertEqual(c.call("hud_tile_set", 2), 1)
        self.assertEqual(c.redraws, 3, "same guide: no redraw")
        self.assertEqual(c.call("hud_tile_set", 14), 0)
        self.assertEqual(c.call("hud_tile_set", 0xffffffff), 0)
        self.assertEqual(c.call("hud_tile_get"), 2)
        self.assertEqual(c.call("hud_tile_set", 0), 1)
        c.gfx_events.clear()
        c.post_render()
        self.assertFalse([e for e in c.gfx_events if e[0] == "rect"], "Off: no guide, at once")
        c.call("hud_life", 0)
        self.assertEqual((rd(mb + 16), rd(mb + 20)), (0, 0), "MODS OFF greys the tile")
        self.assertEqual(c.call("hud_tile_get"), 0)
        self.assertEqual(c.call("hud_tile_set", 1), 0, "OFF: picks refused")

    def test_13_mods_change_keeps_the_tile_guide(self):
        c = Cam(cfg=[2, 0, 0], in_scene=0)
        c.call("hud_life", 1)
        c.call("hud_tile_set", 3)
        c.set_cfg([1, 0, 0])                          # Red Frame changed in MODS: loader rewrites all bytes
        c.call("hud_cfg", 2)
        self.assertEqual(c.call("hud_tile_get"), 3, "the tile's guide survives")
        c.set_cfg([1, 0, 2])                          # Social Guide changed in MODS: MODS wins
        r = c.redraws
        c.call("hud_cfg", 2)
        self.assertEqual(c.call("hud_tile_get"), 2)
        self.assertEqual(c.redraws, r + 1)

    def test_14_redraw_fingerprint_mismatch_never_calls_it(self):
        c = Cam(cfg=[0, 0, 0], in_scene=0, redraw_fp=False)
        c.call("hud_life", 1)
        self.assertIn("hud_redraw_fp", [l[0] for l in c.log] if c.log and isinstance(c.log[0], tuple) else
                      " ".join(map(str, c.log)))
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        self.assertEqual(c.call("hud_tile_set", 1), 1)
        self.assertEqual(c.redraws, 0)
        c.gfx_events.clear()
        c.post_render()
        gx, gy, gw, gh = guide_rect(4)
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"][0], ("rect", COL_YELLOW, (gx, gy, gw, 2)))

    def test_15_combined_guides_16_9_video(self):
        """Fn tile values 4..6: the 16:9 frame (cyan) and the crop (yellow); singles unchanged."""
        for v in range(1, 7):
            an, ad = SOCIAL[v]
            if v <= 3:
                self.assertEqual(crop_rect(an, ad, 0), guide_rect(3 + v), "same as the camera-tested singles")
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.call("hud_life", 1)
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        for v in range(1, 7):
            self.assertEqual(c.call("hud_tile_set", v), 1)
            c.gfx_events.clear()
            c.post_render()
            rects = [e for e in c.gfx_events if e[0] == "rect"]
            want = (outline(COL_CYAN, (0, 60, 640, 360)) if v >= 4 else []) + outline(COL_YELLOW, crop_rect(*SOCIAL[v], 0)) + cross_rects(0)
            self.assertEqual(rects, want, v)

    def test_16_open_gate_auto_geometry(self):
        """Auto: Open Gate R726 rows in av-cam -> crops of the 3:2 picture; read-only, mapped and unmapped."""
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.set_og(OG_R726)
        c.call("hud_life", 1)
        self.assertTrue(any("hud_og 02d20c60" in x for x in c.log), c.log)
        self.assertTrue(any("hud_area 00000001" in x for x in c.log), c.log)
        for flags, prot, length in c.avcam_maps:
            self.assertEqual(flags, 0x80000, "O_RDONLY|O_CLOEXEC, no O_SYNC")
            self.assertEqual((prot, length), (1, 4096), "PROT_READ, one page")
        self.assertEqual(len(c.dsq_maps), len(c.avcam_maps), "desqueeze branch read once per Open Gate check")
        for flags, prot, length in c.dsq_maps:
            self.assertEqual((flags, prot, length), (0x80000, 1, 4096))
        self.assertEqual(sorted(set(c.munmaps)), [(AVCAM_VA, 4096), (DSQ_VA, 4096), (ANAM_VA, 4096)])
        self.assertEqual(len(c.munmaps), len(c.avcam_maps) + len(c.dsq_maps) + len(c.anam_maps),
                         "every map is unmapped again")
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        expect = {4: ((0, 88, 640, 304), (200, 60, 240, 360)), 5: ((0, 88, 640, 304), (149, 60, 341, 360)),
                  6: ((0, 88, 640, 304), (106, 60, 427, 360)), 3: (None, (200, 60, 240, 360))}
        for v, (fr, cr) in expect.items():
            self.assertEqual(c.call("hud_tile_set", v), 1)
            self.assertEqual(crop_rect(*SOCIAL[v], 1), cr)
            c.gfx_events.clear()
            c.post_render()
            rects = [e for e in c.gfx_events if e[0] == "rect"]
            self.assertEqual(rects, (outline(COL_CYAN, fr) if fr else []) + outline(COL_YELLOW, cr) + cross_rects(1), v)
        # Open Gate OFF (rows back to stock): the next once-a-second check returns to 16:9, no redraw from the render
        c.set_og(OG_STOCK)
        r = c.redraws
        c.now_ms += 1100
        c.call("hud_step", c.now_ms)
        self.assertEqual(c.redraws, r)
        c.gfx_events.clear()
        c.post_render()
        rects = [e for e in c.gfx_events if e[0] == "rect"]
        self.assertEqual(rects, outline(COL_YELLOW, crop_rect(9, 16, 0)) + cross_rects(0))

    def test_17_guide_area_forced_and_unknown(self):
        c = Cam(cfg=[0, 0, 0, 2], in_scene=0)          # Open Gate 3:2 forced: no fe_rec read (desqueeze branch only)
        c.call("hud_life", 1)
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        c.call("hud_tile_set", 4)
        self.assertEqual(c.avcam_maps, [])
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"][0], ("rect", COL_CYAN, (0, 88, 640, 2)))
        c.set_cfg([0, 0, 0, 1])                         # 16:9 video forced in MODS: redraw, normal geometry
        r = c.redraws
        c.call("hud_cfg", 2)
        self.assertEqual(c.redraws, r + 1)
        self.assertEqual(c.call("hud_tile_get"), 4, "the tile's guide survives")
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"][0], ("rect", COL_CYAN, (0, 60, 640, 2)))
        # Auto with unknown rows (another Open Gate mode) or a failed map: 16:9 geometry, logged once
        c2 = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c2.set_og((0x0df60c60, 0x0dd40c60))
        c2.call("hud_life", 1)
        self.assertTrue(any("hud_og 03" in x for x in c2.log) and any("hud_og_w1" in x for x in c2.log), c2.log)
        c2.now_ms += 100
        c2.call("hud_step", c2.now_ms)
        c2.call("hud_tile_set", 3)
        c2.gfx_events.clear()
        c2.post_render()
        self.assertEqual([e for e in c2.gfx_events if e[0] == "rect"], outline(COL_YELLOW, crop_rect(9, 16, 0)) + cross_rects(0))
        c3 = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c3.avcam_fail = True
        c3.call("hud_life", 1)
        self.assertTrue(any("hud_og 04" in x for x in c3.log), c3.log)
        self.assertEqual(c3.munmaps, [], "nothing to unmap after a failed map")
        n = len([x for x in c3.log if "hud_og" in x])
        for k in range(3):
            c3.now_ms += 1100
            c3.call("hud_step", c3.now_ms)
        self.assertEqual(len([x for x in c3.log if "hud_og" in x]), n, "a failure is logged once, not every second")


    def test_18b_anamorphic_guides(self):
        """Anamorphic 2.0x in Open Gate (top=133, bot=133, h=214) -> Grid and 2.35:1 guide fit inside y=133..347."""
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.set_anam(133, 133, 4, active=True)   # 2.0x Open Gate -> 3.0:1 (640x214 centred)
        c.call("hud_life", 1)
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        c.call("hud_grid_set", 1)               # Rule of thirds
        c.call("hud_tile_set", 13)              # 2.35:1 marker
        c.gfx_events.clear()
        c.post_render()
        rects = [e for e in c.gfx_events if e[0] == "rect"]
        self.assertTrue(any(r[2][1] == 133 and r[2][3] == 214 for r in rects), rects)
        yellow = [r for r in rects if r[1] == COL_YELLOW]
        self.assertEqual(yellow, outline(COL_YELLOW, (69, 133, 501, 214)), yellow)

    def test_18_open_gate_desqueeze_geometry(self):
        """a13: Open Gate R726 + LV Desqueeze branch (07d0) -> crops of the 3:2 picture in Sony's 3:2 window."""
        self.assertEqual(crop_rect(16, 9, 2), (0, 59, 640, 361))
        self.assertEqual(crop_rect(9, 16, 2), (200, 26, 240, 428))
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.call("hud_life", 1)
        self.assertTrue(any("hud_area 00000002" in x for x in c.log), c.log)
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        for v in (1, 2, 3, 4, 5, 6):
            self.assertEqual(c.call("hud_tile_set", v), 1)
            c.gfx_events.clear()
            c.post_render()
            rects = [e for e in c.gfx_events if e[0] == "rect"]
            want = (outline(COL_CYAN, crop_rect(16, 9, 2)) if v >= 4 else []) + outline(COL_YELLOW, crop_rect(*SOCIAL[v], 2)) + cross_rects(2)
            self.assertEqual(rects, want, v)
        # desqueeze put back (Open Gate still on): next check -> squeezed geometry
        c.set_dsq(DSQ_CTX_STOCK)
        c.now_ms += 1100
        c.call("hud_step", c.now_ms)
        c.call("hud_tile_set", 3)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"], outline(COL_YELLOW, crop_rect(9, 16, 1)) + cross_rects(1))

    def test_19_desqueeze_read_only_when_open_gate(self):
        """No Open Gate rows -> the branch is never read; a foreign context counts as not desqueezed."""
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.set_dsq(DSQ_CTX_ON)                         # branch patched but Open Gate rows stock: 16:9 geometry
        c.call("hud_life", 1)
        self.assertEqual(c.dsq_maps, [])
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        c.call("hud_tile_set", 3)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"], outline(COL_YELLOW, crop_rect(9, 16, 0)) + cross_rects(0))
        c2 = Cam(cfg=[0, 0, 0, 2], in_scene=0)        # forced Open Gate, context not Sony's: squeezed geometry
        c2.set_dsq(bytes.fromhex("4368012b07d004d3022b06d2"))
        c2.call("hud_life", 1)
        c2.now_ms += 100
        c2.call("hud_step", c2.now_ms)
        c2.call("hud_tile_set", 3)
        c2.gfx_events.clear()
        c2.post_render()
        self.assertEqual([e for e in c2.gfx_events if e[0] == "rect"], outline(COL_YELLOW, crop_rect(9, 16, 1)) + cross_rects(1))
        c3 = Cam(cfg=[0, 0, 0, 2], in_scene=0)        # forced Open Gate + desqueeze
        c3.set_dsq(DSQ_CTX_ON)
        c3.call("hud_life", 1)
        self.assertTrue(any("hud_area 00000202" in x for x in c3.log), c3.log)

    def test_20_sony_aspect_markers(self):
        """Guides 7..13 = Sony's aspect markers, crops of the recorded picture (yellow), in all three geometries."""
        self.assertEqual(crop_rect(4, 3, 0), (80, 60, 480, 360))
        self.assertEqual(crop_rect(235, 100, 0), (0, 104, 640, 272))
        self.assertEqual(crop_rect(185, 100, 0), (0, 67, 640, 346))
        self.assertEqual(crop_rect(13, 9, 1), (12, 60, 616, 360), "Open Gate 3:2: 13:9 is narrower -> side lines")
        self.assertEqual(crop_rect(14, 9, 1)[2], 640, "Open Gate 3:2: 14:9 is wider -> lines top and bottom")
        for area, og in ((1, 0), (2, 1)):
            c = Cam(cfg=[0, 0, 0, area], in_scene=0)
            c.call("hud_life", 1)
            c.now_ms += 100
            c.call("hud_step", c.now_ms)
            for v in range(7, 14):
                self.assertEqual(c.call("hud_tile_set", v), 1)
                self.assertEqual(c.call("hud_tile_get"), v)
                c.gfx_events.clear()
                c.post_render()
                rects = [e for e in c.gfx_events if e[0] == "rect"]
                self.assertEqual(rects, outline(COL_YELLOW, crop_rect(*SOCIAL[v], og)) + cross_rects(og), (og, v))
                for _, _, (x, y, w, h) in rects:
                    self.assertTrue(0 <= x and x + w <= 640 and 60 <= y and y + h <= 420, (v, x, y, w, h))

    def test_21_grid_tile_thirds(self):
        """FnTiles' Wireless Flash tile (movie mode) = Grid: thirds over the picture, with or without a guide."""
        c = Cam(cfg=[0, 0, 0, 1], in_scene=0)
        c.call("hud_life", 1)
        cb, _ = c.ge_slot()
        mb = (cb & ~0xfff) + 0x100
        rd = lambda a: struct.unpack("<I", c.uc.mem_read(a, 4))[0]
        self.assertEqual(rd(mb + 24), 0, "FNT_TILE_GRID is owned by OpenGate7M3, not CinemaHUD")
        self.assertEqual(rd(mb + 28), 0)
        self.assertEqual(c.call("hud_grid_get"), 0, "Off at ON")
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        c.gfx_events.clear()
        c.post_render()
        self.assertFalse([e for e in c.gfx_events if e[0] == "rect"])
        r = c.redraws
        self.assertEqual(c.call("hud_grid_set", 1), 1)
        self.assertEqual(c.call("hud_grid_get"), 1)
        self.assertEqual(c.redraws, r + 1, "Sony asked to redraw at once")
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"], thirds(0))
        self.assertEqual(thirds(0)[0][2], (213, 60, 1, 360))
        self.assertEqual(c.call("hud_tile_set", 12), 1)  # 1.85:1 + thirds
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"],
                         thirds(0) + outline(COL_YELLOW, crop_rect(185, 100, 0)) + cross_rects(0), "thirds first, guide on top")
        self.assertEqual(c.call("hud_grid_set", 2), 0)
        self.assertEqual(c.call("hud_grid_set", -1), 0)
        self.assertEqual(c.call("hud_grid_get"), 1)
        self.assertEqual(c.call("hud_grid_set", 0), 1)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"], outline(COL_YELLOW, crop_rect(185, 100, 0)) + cross_rects(0))
        c.call("hud_life", 0)
        self.assertEqual((rd(mb + 24), rd(mb + 28)), (0, 0), "MODS OFF greys the Grid tile too")
        self.assertEqual(c.call("hud_grid_set", 1), 0, "OFF: picks refused")
        c.call("hud_life", 1)
        self.assertEqual(c.call("hud_grid_get"), 0, "ON again starts Off")

    def test_22_grid_desqueeze_window(self):
        """Open Gate with LV Desqueeze: thirds over Sony's 3:2 window (640 x 428 from row 26)."""
        c = Cam(cfg=[0, 0, 0, 2], in_scene=0)
        c.set_dsq(DSQ_CTX_ON)
        c.call("hud_life", 1)
        c.now_ms += 100
        c.call("hud_step", c.now_ms)
        c.call("hud_grid_set", 1)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"], thirds(2))

    def test_22b_top_layout_geometry(self):
        """a19: Open Gate a9 LV Desqueeze Top (both sites patched): guides and thirds over the window at rows 0..427;
        the top page is read only while the branch is patched, read-only, and unmapped again."""
        self.assertEqual(crop_rect(16, 9, 3), (0, 33, 640, 361))
        self.assertEqual(crop_rect(9, 16, 3), (200, 0, 240, 428))
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_STOCK)
        c.set_top(TOP_CTX_ON)                         # top site alone (branch stock): not desqueezed
        c.call("hud_life", 1)
        self.assertTrue(any("hud_area 00000001" in x for x in c.log), c.log)
        self.assertEqual(c.top_maps, [], "branch stock: the top page is never read")
        c.set_dsq(DSQ_CTX_ON)
        c.now_ms += 1100
        c.call("hud_step", c.now_ms)
        self.assertTrue(any("hud_area 00000003" in x for x in c.log), c.log)
        self.assertTrue(c.top_maps and all(m == (0x80000, 1, 4096) for m in c.top_maps))
        self.assertIn((TOP_VA, 4096), c.munmaps)
        c.call("hud_grid_set", 1)
        c.call("hud_tile_set", 4)                     # 16:9 + 9:16
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"],
                         thirds(3) + outline(COL_CYAN, crop_rect(16, 9, 3)) + outline(COL_YELLOW, crop_rect(9, 16, 3)) + cross_rects(3))
        self.assertEqual(thirds(3)[0][2], (213, 0, 1, 428))
        c.set_top(TOP_CTX_STOCK)                      # Open Gate switched to Centred: next check -> rows 26..453
        c.now_ms += 1100
        c.call("hud_step", c.now_ms)
        self.assertTrue(any("hud_area 00000002" in x for x in c.log), c.log)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"][:4], thirds(2))

    def test_24_red_frame_cleaned_after_recording(self):
        """Camera 2026-12-23: the red frame stayed on the LCD after a recording (Sony repaints only what changed).
        When the frame goes off, the render callback sets Sony's "full redraws pending" count to 1, and the next
        render repaints the whole screen. Only that byte is written, only once per clean-up."""
        c = Cam(cfg=[2, 0, 0], in_scene=0)
        c.call("hud_life", 1)
        self.assertIn("hud_pendfp 00000001", c.log)
        c.rec = 1
        c.now_ms = 100
        c.call("hud_step", c.now_ms)
        for _ in range(3):
            c.post_render()
        self.assertTrue(c.frame_on_lcd)
        self.assertEqual((c.pend_writes, c.redraws), ([], 0), "nothing asked while the frame is drawn")
        c.rec = 0
        c.now_ms = 400
        c.call("hud_step", c.now_ms)
        self.assertEqual(c.pend_writes, [], "the step itself never asks")
        c.gfx_events.clear()
        c.post_render()                      # frame goes off here: count set for the next render
        self.assertEqual(c.gfx_events, [])
        self.assertEqual(c.pend_writes, [(PEND_BYTE, 1, 1)])
        self.assertEqual(c.pend(), 1)
        self.assertTrue(c.frame_on_lcd, "still on the LCD until Sony repaints")
        for _ in range(4):
            c.gfx_events.clear()
            c.post_render()
            self.assertEqual(c.gfx_events, [], "nothing drawn after the recording")
        self.assertEqual(c.full_repaints, 3)
        self.assertFalse(c.frame_on_lcd, "the whole-screen repaint removed the frame")
        self.assertEqual(len(c.pend_writes), 3, "3-buffer swapchain flush")
        self.assertEqual(c.redraws, 0, "the old in-render request is not used")
        i = c.log.index("hud_clr 00000002")
        self.assertEqual(c.log[i + 1], "hud_clr_n 00000001", c.log)
        # a new recording draws again, and its end asks again
        c.rec = 1
        c.now_ms = 800
        c.call("hud_step", c.now_ms)
        c.post_render()
        self.assertTrue(c.frame_on_lcd)
        c.rec = 0
        c.now_ms = 1200
        c.call("hud_step", c.now_ms)
        for _ in range(5):
            c.post_render()
        self.assertEqual(c.full_repaints, 6)
        self.assertFalse(c.frame_on_lcd)
        self.assertEqual(len(c.pend_writes), 6)

    def test_25_blink_off_phase_also_cleaned(self):
        c = Cam(cfg=[3, 1, 0], in_scene=0)  # Thick, Blink ON
        c.call("hud_life", 1)
        c.rec = 1
        c.now_ms = 100
        c.call("hud_step", c.now_ms)        # visible
        c.post_render()
        self.assertTrue(c.frame_on_lcd)
        c.now_ms = 600
        c.call("hud_step", c.now_ms)        # blink off
        for _ in range(3):
            c.post_render()
        self.assertEqual(c.full_repaints, 1)
        self.assertFalse(c.frame_on_lcd, "blink-off phase cleaned at the next render")
        self.assertEqual(c.redraws, 0)
        self.assertFalse([x for x in c.log if x.startswith("hud_clr")], "blink phases are not logged")
        c.rec = 0
        c.now_ms = 1200
        c.call("hud_step", c.now_ms)
        c.post_render()
        self.assertIn("hud_clr_n 00000001", c.log, "the blink-off clean-up was counted (REC stop: frame already off)")

    def test_27_blink_follows_sony_renders(self):
        """Camera 2026-12-23: Sony draws 1.6-4.5 times a second while recording; a 500/500 ms wall-clock blink can land
        in the same phase every time. The phase flips at each render >= 450 ms later, and every off phase is cleaned."""
        c = Cam(cfg=[2, 1, 0], in_scene=0)  # Medium, Blink ON
        c.call("hud_life", 1)
        c.rec = 1
        seen, lcd = [], []
        for k in range(8):
            c.now_ms = 100 + 1000 * k        # one render a second, the old blink's phase 0 every time
            c.call("hud_step", c.now_ms)
            c.gfx_events.clear()
            c.post_render()
            seen.append(bool([e for e in c.gfx_events if e[0] == "rect"]))
            c.now_ms += 60                   # Sony's next tick: the count's whole-screen repaint, if one was asked
            c.post_render()
            lcd.append(c.frame_on_lcd)
        self.assertEqual(seen, [True, False] * 4)
        self.assertEqual(lcd, [True, False] * 4, "the LCD follows the blink, never stuck on")
        self.assertEqual(c.full_repaints, 4)
        # renders closer than 450 ms keep the phase
        c.now_ms += 200
        c.call("hud_step", c.now_ms)
        c.gfx_events.clear()
        c.post_render()
        self.assertFalse([e for e in c.gfx_events if e[0] == "rect"])
        # a new recording starts with the frame shown
        c.rec = 0
        c.now_ms += 300
        c.call("hud_step", c.now_ms)
        c.rec = 1
        c.now_ms += 300
        c.call("hud_step", c.now_ms)
        c.gfx_events.clear()
        c.post_render()
        self.assertTrue([e for e in c.gfx_events if e[0] == "rect"])

    def test_26_clean_up_falls_back_without_the_count(self):
        """Count fingerprints (reader/count-down or render) not matching: never write the byte; the old 4-render
        request cleans up instead, and with no redraw fingerprint either, nothing is asked at all."""
        for kw, want_redraws in (({"pend_fp": False}, 4), ({"render_fp": False}, 4),
                                 ({"pend_fp": False, "redraw_fp": False}, 0)):
            c = Cam(cfg=[2, 0, 0], in_scene=0, **kw)
            c.call("hud_life", 1)
            self.assertIn("hud_pendfp 00000000", c.log, kw)
            c.rec = 1
            c.now_ms = 100
            c.call("hud_step", c.now_ms)
            c.post_render()
            c.rec = 0
            c.now_ms = 400
            c.call("hud_step", c.now_ms)
            for _ in range(5):
                c.post_render()
            self.assertEqual(c.pend_writes, [], kw)
            self.assertEqual(c.redraws, want_redraws, kw)
            self.assertIn("hud_clr %08x" % (1 if want_redraws else 0), c.log, kw)

    def test_29_sony_count_already_set_is_left_alone(self):
        """Sony sets the count itself (OSD gain change = 1, another path += 2): if it is not 0, the mod does not write."""
        c = Cam(cfg=[2, 0, 0], in_scene=0)
        c.call("hud_life", 1)
        c.rec = 1
        c.now_ms = 100
        c.call("hud_step", c.now_ms)
        c.post_render()
        c.uc.mem_write(PEND_BYTE, b"\x02")
        c.pend_writes.clear()
        c.rec = 0
        c.now_ms = 400
        c.call("hud_step", c.now_ms)
        c.post_render()                      # Sony repaints (2 -> 1); the frame goes off in this render's callback
        self.assertEqual(c.pend_writes, [], "count already 1: no write")
        for _ in range(4):
            c.post_render()                  # Sony repaints + 3-buffer flush completes
        self.assertEqual(c.full_repaints, 4)
        self.assertFalse(c.frame_on_lcd)
        self.assertEqual(c.pend(), 0)

    def test_28_hd_open_gate_detected(self):
        """Camera 2026-12-23: with HD Open Gate (FHD / FHD120) the R726 rows stay stock (hud_og 01620c60), so the grid
        used the 16:9 geometry. Auto now also reads the HD drive's two front-end words: FHD and FHD120 give the
        Open Gate geometry, desqueeze Top / Centred / Off included; stock or foreign words keep 16:9 video."""
        for words, cls in ((HD_FHD, 5), (HD_F120, 6)):
            c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
            c.set_hd(words)
            c.set_dsq(DSQ_CTX_ON)
            c.set_top(TOP_CTX_ON)
            c.call("hud_life", 1)
            self.assertTrue(any(f"hud_og {cls:02x}{words[0] & 0xffffff:06x}" in x for x in c.log), c.log)
            self.assertTrue(any("hud_area 00000003" in x for x in c.log), c.log)
            self.assertTrue(c.hd_maps and all(m == (0x80000, 1, 4096) for m in c.hd_maps), "O_RDONLY, PROT_READ, 1 page")
            self.assertIn((HD_VA, 4096), c.munmaps)
            c.now_ms += 100
            c.call("hud_step", c.now_ms)
            c.call("hud_grid_set", 1)
            c.call("hud_tile_set", 4)
            c.gfx_events.clear()
            c.post_render()
            self.assertEqual([e for e in c.gfx_events if e[0] == "rect"],
                             thirds(3) + outline(COL_CYAN, crop_rect(16, 9, 3)) + outline(COL_YELLOW, crop_rect(9, 16, 3)) + cross_rects(3))
            c.set_top(TOP_CTX_STOCK)                  # Centred
            c.now_ms += 1100
            c.call("hud_step", c.now_ms)
            self.assertTrue(any("hud_area 00000002" in x for x in c.log), c.log)
            c.set_dsq(DSQ_CTX_STOCK)                  # LV Desqueeze Off: squeezed in 16:9
            c.now_ms += 1100
            c.call("hud_step", c.now_ms)
            self.assertTrue(any("hud_area 00000001" in x for x in c.log), c.log)
            c.set_hd(HD_STOCK)                        # Open Gate OFF: back to 16:9 video
            c.now_ms += 1100
            c.call("hud_step", c.now_ms)
            self.assertTrue(any("hud_area 00000000" in x for x in c.log), c.log)
            c.gfx_events.clear()
            c.post_render()
            self.assertEqual([e for e in c.gfx_events if e[0] == "rect"][:4], thirds(0))
        # mixed or foreign words: not Open Gate
        for words in ((0x00080540, 0x00060524), (0x00080600, 0x00060600), (0x00080540, 0x00060470)):
            c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
            c.set_hd(words)
            c.set_dsq(DSQ_CTX_ON)
            c.call("hud_life", 1)
            self.assertFalse(any(x.startswith("hud_area") and not x.endswith("00000000") for x in c.log), (words, c.log))
            self.assertEqual(c.dsq_maps, [], "not Open Gate: the desqueeze branch is not read")
        # 4K R726 held: the HD page is never read
        c = Cam(cfg=[0, 0, 0, 0], in_scene=0)
        c.set_og(OG_R726)
        c.set_hd(HD_FHD)
        c.call("hud_life", 1)
        self.assertEqual(c.hd_maps, [])
        self.assertTrue(any("hud_og 02d20c60" in x for x in c.log), c.log)

    def test_23_grid_hidden_under_sony_menu(self):
        """The thirds follow the guides' gate: nothing while Sony paints a menu, nothing outside movie mode, and the
        HUD's own white lines never count as a Sony menu."""
        c = Cam(cfg=[0, 0, 0, 1], in_scene=0)
        c.call("hud_life", 1)
        c.call("hud_grid_set", 1)
        c.set_osd_opaque(True)
        c.call("hud_step", 100)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(c.gfx_events, [], "Sony menu up")
        c.set_osd_opaque(False)
        c.call("hud_step", 200)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual([e for e in c.gfx_events if e[0] == "rect"], thirds(0))
        c.maps_plane = 0
        c.call("hud_step", 800)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(c.gfx_events, [], "left movie mode")


def strip_events(c):
    return [e for e in c.gfx_events if e[0] == "rect"]


class TestExposureInfo(unittest.TestCase):
    LINE = "1/50  *  F2.8  *  ISO 800  *  +0.3"

    def on(self, cfg=(0, 0, 0, 0, 1), **kw):
        c = Cam(cfg=list(cfg), in_scene=0, **kw)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        return c

    def draw(self, c, dt=200):
        c.now_ms += dt
        c.gfx_events.clear()
        c.post_render()
        return strip_events(c)

    def test_30_default_off_reads_nothing(self):
        c = self.on(cfg=(0, 0, 0, 0))
        self.assertTrue(any("hud_exp_fp 007ffffe" in x for x in c.log), c.log)
        self.assertEqual(self.draw(c), [])
        self.assertEqual(sum(c.ex_calls.values()), 0, "Exposure Info off: Sony's getters are never called")

    def test_31_micro_line_16_9(self):
        c = self.on()
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420))
        self.assertEqual(c.gfx_events[0], ("scissor", 0, 0, 640, 480))
        self.assertEqual(c.gfx_events[1], ("begin", 0))
        self.assertEqual(c.gfx_events[-1], ("end",))
        self.assertTrue(all(c.ex_calls[i] == 1 for i in range(1, 8)), c.ex_calls)
        self.assertEqual((c.ex_calls[8], c.ex_calls[16], c.ex_calls[17]), (5, 5, 5),
                         "meter (h11), WB, PP, record setting, battery queries; lists freed")
        self.assertEqual((c.ex_calls[9], c.ex_calls[10], c.ex_calls[11]), (1, 1, 0),
                         "record setting: movie model name only (no scan, still model not asked)")
        self.assertEqual(c.gmi_calls, [("@M00B", 0x2f), ("@M00B", 0x13), ("model/CAMERA", 0x4a), ("@M0D4", 0x0a),
                                       ("model/POWER", 0)])
        self.assertIn("hud_exp_pp ffffffff", c.log, "group absent: PP not read")
        self.assertIn("hud_exp_mm ffffffff", c.log, "h11: meter group absent: the exposure comp is shown")
        self.assertEqual(c.pl_live, [])
        for tag, val in (("hud_exp_ss", 0x00010032), ("hud_exp_iso", 0x002e0320), ("hud_exp_ap", 0x011800b4),
                         ("hud_exp_ap3", 2200), ("hud_exp_ev", 0x00010003), ("hud_exp_wb", 0xffff0000)):
            self.assertIn(f"{tag} {val:08x}", c.log)
        n = len(expo_rects(self.LINE, 420))
        self.assertLess(n, 420, f"layout H transparent: {n} rectangles")

    def test_32_formats(self):
        cases = [
            (dict(ss=8, ssd=10), '0.8"  *  F2.8  *  ISO 800  *  +0.3'),
            (dict(ss=300, ssd=10), '30"  *  F2.8  *  ISO 800  *  +0.3'),
            (dict(ss=4, ssd=10), '0.4"  *  F2.8  *  ISO 800  *  +0.3'),
            (dict(ss=13, ssd=10), '1.3"  *  F2.8  *  ISO 800  *  +0.3'),
            (dict(ss=1, ssd=1), '1"  *  F2.8  *  ISO 800  *  +0.3'),
            (dict(ss=1, ssd=3), "1/3  *  F2.8  *  ISO 800  *  +0.3"),
            (dict(ss=1, ssd=8000), "1/8000  *  F2.8  *  ISO 800  *  +0.3"),
            (dict(iso_code=0), "1/50  *  F2.8  *  ISO AUTO  *  +0.3"),
            (dict(iso_code=0x3a), "1/50  *  F2.8  *  ISO AUTO  *  +0.3"),
            (dict(iso_code=0x30), "1/50  *  F2.8  *  ISO 1250  *  +0.3"),
            (dict(iso_code=0x55), "1/50  *  F2.8  *  ISO --  *  +0.3"),
            (dict(ap=(1100, 0, 0)), "1/50  *  F11  *  ISO 800  *  +0.3"),
            (dict(ap=(400, 0, 0)), "1/50  *  F4  *  ISO 800  *  +0.3"),
            (dict(ap_ok=0), "1/50  *  F--  *  ISO 800  *  +0.3"),
            (dict(ev=-2), "1/50  *  F2.8  *  ISO 800  *  -0.7"),
            (dict(ev=0), "1/50  *  F2.8  *  ISO 800  *  0.0"),
            (dict(ev=9), "1/50  *  F2.8  *  ISO 800  *  +3.0"),
            (dict(ss=0), "--  *  F2.8  *  ISO 800  *  +0.3"),
        ]
        for vals, line in cases:
            with self.subTest(line=line):
                c = self.on()
                c.ex.update(vals)
                self.assertEqual(self.draw(c), expo_rects(line, 420))

    def test_33_fingerprints_fail_closed(self):
        c = self.on(ex_bad=(1,))
        self.assertTrue(any("hud_exp_fp 007ffffc" in x for x in c.log), c.log)
        self.assertEqual(self.draw(c), [], "shutter getter not 4.04: no strip at all")
        self.assertEqual(sum(c.ex_calls.values()), 0)
        c = self.on(ex_bad=(5, 6))
        self.assertEqual(self.draw(c), expo_rects("1/50  *  F--  *  ISO 800", 420), "no aperture, no EV marker")
        self.assertEqual((c.ex_calls[5], c.ex_calls[6], c.ex_calls[7]), (0, 0, 1))
        c = self.on(ex_bad=(8, 10, 14))
        self.assertTrue(any("hud_exp_fp 007fbafe" in x for x in c.log), c.log)
        c.model[("@M00B", 0x13)] = [(0x138, 1, 1), (0x141, 1, 52)]
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420), "no model reader: the strip without WB")
        self.assertEqual((c.ex_calls[8], c.ex_calls[16]), (0, 0), "getModelInfo / ParamList never called")

    def test_34_open_gate_layouts(self):
        c = Cam(cfg=[0, 0, 0, 0, 1], in_scene=0)
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.set_top(TOP_CTX_ON)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.assertTrue(any("hud_area 00000003" in x for x in c.log), c.log)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 428), "LV Top: the 52 rows under the 3:2 window")
        c.set_top(TOP_CTX_STOCK)
        c.now_ms += 1100
        c.call("hud_step", c.now_ms)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 454), "centred: the 26-row bar")
        c.set_dsq(DSQ_CTX_STOCK)
        c.now_ms += 1100
        c.call("hud_step", c.now_ms)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420), "squeezed Open Gate: 16:9 screen layout")

    def test_35_switching_off_cleans_the_strip(self):
        c = self.on()
        self.assertTrue(self.draw(c))
        c.set_cfg([0, 0, 0, 0, 0])
        self.assertEqual(self.draw(c), [])
        self.assertEqual(c.pend(), 1, "Sony's count set: the next render repaints the whole screen")
        self.assertIn("hud_exp_clr 00000002", c.log)
        self.assertEqual(self.draw(c), [])
        self.assertEqual((c.full_repaints, c.pend()), (1, 0))
        self.draw(c)
        self.assertEqual(c.full_repaints, 1, "once")
        c = self.on(pend_fp=False)
        self.draw(c)
        c.set_cfg([0, 0, 0, 0, 0])
        r0 = c.redraws
        for _ in range(5):
            self.draw(c)
        self.assertEqual(c.redraws - r0, 4, "no count: the old 4-render request")

    def test_36_gates_menu_and_photo(self):
        c = self.on()
        c.set_osd_opaque(True)
        c.call("hud_step", 300)
        self.assertEqual(self.draw(c), [], "Sony menu up")
        self.assertEqual(sum(c.ex_calls.values()), 0)
        c.set_osd_opaque(False)
        c.call("hud_step", 400)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420))
        c.maps_plane = 0
        c.call("hud_step", 1000)
        self.assertEqual(self.draw(c), [], "left movie mode")

    def test_37_read_throttle_and_value_log(self):
        c = self.on()
        self.draw(c)
        self.draw(c, dt=5)
        self.draw(c, dt=5)
        self.assertEqual(c.ex_calls[1], 1, "Sony's fast exposure getters at most every 50 ms")
        self.draw(c, dt=45)
        self.assertEqual(c.ex_calls[1], 2)
        n = sum(1 for x in c.log if x.startswith("hud_exp_ss"))
        self.assertEqual(n, 1, "unchanged values: logged once")
        c.ex["ssd"] = 100
        self.assertEqual(self.draw(c, dt=55), expo_rects("1/100  *  F2.8  *  ISO 800  *  +0.3", 420))
        self.assertIn("hud_exp_ss 00010064", c.log)
        self.assertEqual(sum(1 for x in c.log if x.startswith(("hud_exp_iso", "hud_exp_ev"))), 2,
                         "a shutter change logs only the shutter")
        tags = ("hud_exp_ss ", "hud_exp_iso ", "hud_exp_ap ", "hud_exp_ap3 ", "hud_exp_ev ", "hud_exp_wb ", "hud_exp_pp ",
                "hud_exp_rec ", "hud_exp_bat ", "hud_exp_mm ", "hud_exp_slot ")
        before = sum(1 for x in c.log if x.startswith(tags))
        self.assertEqual(before, 12, "first read: 5 values + meter + WB + PP + record + battery + slot, then the shutter")
        for k in range(450):                      # the value log stops at 400 lines per ON
            c.ex["ssd"] = 200 + k
            self.draw(c, dt=210)
        self.assertEqual(sum(1 for x in c.log if x.startswith(tags)), 400, "all value lines share 400")
        self.assertIn("hud_exp_ss 0001024b", c.log, "388 more shutter changes fit (1/200 .. 1/587)")
        self.assertNotIn("hud_exp_ss 0001024c", c.log)

    def test_38_red_frame_stays_on_top(self):
        c = self.on(cfg=(2, 0, 0, 0, 1))
        c.rec = 1
        c.call("hud_step", 400)
        ev = self.draw(c)
        exp = expo_rects(self.LINE, 420)
        self.assertEqual(ev[:len(exp)], exp)
        self.assertEqual(ev[len(exp):], [("rect", COL_RED, (0, 0, 640, 4)), ("rect", COL_RED, (0, 476, 640, 4)),
                                         ("rect", COL_RED, (0, 4, 4, 472)), ("rect", COL_RED, (636, 4, 4, 472))])

    def test_39_cost_log_and_no_threads(self):
        c = self.on()
        for _ in range(5):
            self.draw(c)
        c.now_ms += 10000
        c.call("hud_step", c.now_ms)
        line = [x for x in c.log if x.startswith("hud_exp_cost")]
        self.assertTrue(line, c.log)
        v = int(line[-1].split()[1], 16)
        self.assertEqual(v >> 16, len(expo_rects(self.LINE, 420)))
        self.assertEqual(v & 0xff, 5)
        self.assertEqual(getattr(c, "clone_calls", 0), 0)
        self.assertEqual(c.sleeps, 0)

    def test_40_scale_marker_and_clamp(self):
        for ev, lbl in ((0, "0.0"), (-2, "-0.7"), (3, "+1.0"), (6, "+2.0"), (-6, "-2.0"), (9, "+3.0"), (-11, "-3.7")):
            with self.subTest(ev=ev):
                c = self.on()
                c.ex["ev"] = ev
                exp = expo_rects(f"1/50  *  F2.8  *  ISO 800  *  {lbl}", 420, ev=ev)
                got = self.draw(c)
                self.assertEqual(got, exp)
                tri = [e for e in got if e[1] == EX_AMBER and e[2][3] == 1 and e[2][1] > 450]
                self.assertEqual(tri[0][2][0], 320 + 15 * max(-6, min(6, ev)), "marker tip on the scale")

    WB = [(0x138, 1, 1), (0x141, 1, 52)]

    def test_41_white_balance_label(self):
        for mode, t, lbl in ((1, 52, "AWB"), (2, 52, "DAY"), (4, 70, "SHADE"), (3, 60, "CLOUD"), (9, 32, "TUNG"),
                             (8, 0, "FL-1"), (5, 0, "FL0"), (6, 0, "FL+1"), (7, 0, "FL+2"), (0x0a, 0, "FLASH"),
                             (0x12, 0, "UW"), (0x0e, 56, "5600K"), (0x0e, 0, "K--"), (0x0b, 0, "C1"),
                             (0x0c, 0, "C2"), (0x0d, 0, "C3"), (0x30, 0, "WB--")):
            with self.subTest(lbl=lbl):
                c = self.on()
                c.model[("@M00B", 0x13)] = [(0x138, 1, mode), (0x141, 1, t)]
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb=lbl))
                self.assertIn(f"hud_exp_wb {mode << 16 | t:08x}", c.log)
                self.assertEqual(c.pl_live, [])
        c = Cam(cfg=[0, 0, 0, 0, 1], in_scene=0)          # centred Open Gate bar: the micro line ends with WB
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        c.model[("@M00B", 0x13)] = self.WB
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 454, wb="AWB"))

    def test_42_white_balance_every_third_read(self):
        c = self.on()
        c.model[("@M00B", 0x13)] = self.WB
        self.assertEqual(self.draw(c, dt=210), expo_rects(self.LINE, 420, wb="AWB"))
        c.model[("@M00B", 0x13)] = [(0x138, 1, 0x0e), (0x141, 1, 32)]
        for _ in range(2):
            self.assertEqual(self.draw(c, dt=210), expo_rects(self.LINE, 420, wb="AWB"))
        self.assertEqual(self.draw(c, dt=210), expo_rects(self.LINE, 420, wb="3200K"))
        self.assertIn("hud_exp_wb 000e0020", c.log)
        del c.model[("@M00B", 0x13)]
        for _ in range(3):
            got = self.draw(c, dt=210)
        self.assertEqual(got, expo_rects(self.LINE, 420), "group gone: no WB label")
        self.assertEqual(c.pl_live, [])

    def test_43_model_reader_fails_closed(self):
        for bad, why in (((8,), "getModelInfo"), ((16,), "ParamList ctor"), ((17,), "ParamList dtor"),
                         ((18,), "ParamList get")):
            with self.subTest(why=why):
                c = self.on(ex_bad=bad)
                c.model[("@M00B", 0x13)] = self.WB
                c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, 8)]
                for _ in range(40):
                    got = self.draw(c, dt=110)
                self.assertEqual(got, expo_rects(self.LINE, 420), "no WB or PP label")
                self.assertEqual((c.ex_calls[8], c.ex_calls[16]), (0, 0), "nothing of the reader is called")
        c = self.on(ex_bad=(12,))                          # "@M00B" name not 4.04: no WB, PP still read
        c.model[("@M00B", 0x13)] = self.WB
        c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, 8)]
        for _ in range(40):
            got = self.draw(c, dt=110)
        self.assertEqual(got, expo_rects(self.LINE, 420))
        self.assertIn("hud_exp_pp 00000008", c.log)
        self.assertEqual(set(c.gmi_calls), {("model/CAMERA", 0x4a), ("@M0D4", 0x0a), ("model/POWER", 0)})
        c = self.on(ex_bad=(10,))                          # movie name getter not 4.04: no record setting read
        c.model[("@M00B", 0x13)] = self.WB
        for _ in range(40):
            self.draw(c, dt=110)
        self.assertEqual(c.ex_calls[10], 0)
        self.assertFalse([m for m, g in c.gmi_calls if m == "@M0D4"])
        self.assertIn("hud_exp_rec ffffffff", c.log)

    def test_44_no_settings_scan(self):
        """h10: the test c-f settings scan is gone. Many reads, gaps like a menu visit, every group Sony has filled:
        the HUD asks only for its six groups (h11: the meter), opens no scan file and logs no scan lines."""
        c = self.on()
        c.model.update({("@M00B", 0x13): self.WB,
                        ("@M00B", 0x18): [(0x154, 1, 3), (0x155, 1, 7)],
                        ("@M0D4", 0x0a): [(0x200, 1, 0x0a), (0x206, 1, 0), (0x207, 1, 3)],
                        ("@M00F", 0x30): [(0x1bc, 1, 8), (0x1bd, 1, 2)],
                        ("@M007", 0x05): [(0x110, 5, 1)],
                        ("model/CAMERA", 0x4a): [(0x275, 1, 8)],
                        ("model/CAMERA", 0x18): [(0x157, 1, 0x60)]})
        self.power(c)
        for k in range(80):
            self.draw(c, dt=5000 if k in (20, 50) else 110)
        allowed = {("@M00B", 0x2f), ("@M00B", 0x13), ("model/CAMERA", 0x4a), ("@M0D4", 0x0a), ("model/POWER", 0),
                   ("model/POWER", 1)}
        self.assertTrue(c.gmi_calls)
        self.assertLessEqual(set(c.gmi_calls), allowed, "only the six groups the HUD draws from")
        self.assertFalse([p for p in c.opened if "cinema_sc" in p])
        self.assertFalse([p for p in c.fs if "cinema_sc" in p])
        self.assertFalse([x for x in c.log if x.startswith("hud_sc")], "no scan lines in the HUD log")
        self.assertIn("hud_exp_pp 00000008", c.log)
        self.assertIn("hud_exp_rec 0000030a", c.log)

    def test_47_picture_profile_read_not_drawn(self):
        for pp in (0, 1, 8, 10, 11, 0x30):                 # logged as read; the strip has no PP (design H: top bar)
            with self.subTest(pp=pp):
                c = self.on()
                c.model[("@M00B", 0x13)] = self.WB
                c.model[("model/CAMERA", 0x4a)] = [(0x274, 1, 3), (0x275, 1, pp)]
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB"))
                self.assertIn(f"hud_exp_pp {pp:08x}", c.log)
                self.assertEqual(c.pl_live, [])
        c = Cam(cfg=[0, 0, 0, 0, 1], in_scene=0)          # Open Gate centred: the micro line ends at WB
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        c.model[("@M00B", 0x13)] = self.WB
        c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, 10)]
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 454, wb="AWB"))
        c = self.on()                                      # a change is logged at the next WB read (every 3rd)
        c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, 10)]
        self.draw(c, dt=210)
        c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, 0)]
        for _ in range(3):
            got = self.draw(c, dt=210)
        self.assertEqual(got, expo_rects(self.LINE, 420))
        self.assertEqual([x for x in c.log if x.startswith("hud_exp_pp")], ["hud_exp_pp 0000000a", "hud_exp_pp 00000000"])
        c = self.on(ex_bad=(15,))                          # "model/CAMERA" name not 4.04: not queried, no C groups
        c.model[("@M00B", 0x13)] = self.WB
        c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, 10)]
        for _ in range(16):
            got = self.draw(c, dt=110)
        self.assertEqual(got, expo_rects(self.LINE, 420, wb="AWB"))
        self.assertFalse([m for m, g in c.gmi_calls if m == "model/CAMERA"])

    # ---- test f: design H top bar (record setting, picture profile, battery) ----
    POWER0 = [(0x100, 1, 2), (0x102, 5, 1), (0x103, 1, 2), (0x104, 5, 1), (0x105, 1, 1)]

    def power(self, c, pct=72, idx=1, p0=None):
        c.model[("model/POWER", 0)] = list(p0 if p0 is not None else self.POWER0)
        c.model_req[("model/POWER", 1, idx)] = [(0x108, 1, 1), (0x10b, 1, 2), (0x10c, 1, pct)]

    def full(self, c, a=0, f=3, pp=8, pct=72):
        c.model[("@M00B", 0x13)] = self.WB
        c.model[("model/CAMERA", 0x4a)] = [(0x275, 1, pp)]
        c.model[("@M0D4", 0x0a)] = [(0x200, 1, 0x0a), (0x206, 1, a), (0x207, 1, f)]
        self.power(c, pct)

    def test_49_top_bar_record_pp_battery(self):
        c = self.on()
        self.full(c)
        ev = self.draw(c)
        self.assertEqual(ev, expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72)))
        top = ev[len(expo_rects(self.LINE, 420, wb="AWB")):]
        self.assertFalse(any(e[1] == EX_BLACK and (e[2][2] >= 200 or e[2][3] > 20) for e in ev),
                         "always transparent: never draw black top/bottom bars over HDMI Out")
        self.assertTrue(all(r[2][1] + r[2][3] <= 60 for r in top), "nothing of the bar reaches the picture")
        self.assertIn("hud_exp_rec 0000030a", c.log)
        self.assertIn("hud_exp_bat 00010048", c.log)
        pw = [x for x in c.gmi_calls if x[0] == "model/POWER"]
        self.assertEqual(pw, [("model/POWER", 0), ("model/POWER", 1)])
        self.assertEqual(len(c.add_calls), 1)
        self.assertEqual(c.add_calls[0][0], 0x107)
        self.assertEqual((c.pl_live, c.el_live), ([], set()), "lists destructed; the request list deleted its element")
        self.assertLess(len(ev), 750, f"strip + top bar: {len(ev)} rectangles")
        for pct, pp, lab in ((100, 0, "PP OFF"), (5, 10, "PP10"), (0, 11, "PP--")):
            with self.subTest(pct=pct, pp=pp):
                c = self.on()
                self.full(c, pp=pp, pct=pct)
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", lab, pct)))
        c = self.on()                                      # picture profile group absent: no PP label, bar still drawn
        self.full(c)
        del c.model[("model/CAMERA", 0x4a)]
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", None, 72)))

    def test_50_top_bar_record_labels(self):
        for a, f, lab, logv in ((0, 0, "HD 60P", 0x0000000a), (0, 1, "HD 60I", 0x0000010a), (0, 2, "HD 30P", 0x0000020a),
                                (0, 4, "HD 120P", 0x0000040a), (4, 3, "4K 24P", 0x0004030a), (4, 2, "4K 30P", 0x0004020a),
                                (7, 9, "-- --", 0x0007090a)):
            with self.subTest(lab=lab):
                c = self.on()
                self.full(c, a=a, f=f)
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=(lab, "PP8", 72)))
                self.assertIn(f"hud_exp_rec {logv:08x}", c.log)
        c = self.on()                                      # record group absent: "-- --", logged as not read
        self.full(c)
        del c.model[("@M0D4", 0x0a)]
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("-- --", "PP8", 72)))
        self.assertIn("hud_exp_rec ffffffff", c.log)
        c = self.on()                                      # a change shows at the next WB read (every 3rd)
        self.full(c, f=0)
        self.draw(c, dt=210)
        c.model[("@M0D4", 0x0a)] = [(0x200, 1, 0x0e), (0x206, 1, 0), (0x207, 1, 4)]
        for _ in range(3):
            got = self.draw(c, dt=210)
        self.assertEqual(got, expo_rects(self.LINE, 420, wb="AWB", top=("HD 120P", "PP8", 72)))
        self.assertEqual([x for x in c.log if x.startswith("hud_exp_rec")], ["hud_exp_rec 0000000a", "hud_exp_rec 0000040e"])

    def test_51_battery_fails_closed(self):
        bad0 = [("no POWER group", None), ("source not 2", [(0x100, 1, 1)] + self.POWER0[1:]),
                ("byte 0x102 zero", [self.POWER0[0], (0x102, 5, 0)] + self.POWER0[2:]),
                ("0x102 wrong type", [self.POWER0[0], (0x102, 1, 1)] + self.POWER0[2:]),
                ("index 0", self.POWER0[:-1] + [(0x105, 1, 0)])]
        for name, p0 in bad0:
            with self.subTest(name):
                c = self.on()
                self.full(c)
                if p0 is None:
                    del c.model[("model/POWER", 0)]
                else:
                    c.model[("model/POWER", 0)] = p0
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB"), "no bar: Sony's icons stay")
                self.assertEqual(c.add_calls, [])
                self.assertNotIn(("model/POWER", 1), c.gmi_calls)
                self.assertEqual((c.pl_live, c.el_live), ([], set()))
        for name, req in (("no answer", None), ("0x108 not 1", [(0x108, 1, 0), (0x10b, 1, 2), (0x10c, 1, 50)]),
                          ("0x10b not 2", [(0x108, 1, 1), (0x10b, 1, 3), (0x10c, 1, 50)]),
                          ("percent > 100", [(0x108, 1, 1), (0x10b, 1, 2), (0x10c, 1, 101)])):
            with self.subTest(name):
                c = self.on()
                self.full(c)
                if req is None:
                    del c.model_req[("model/POWER", 1, 1)]
                else:
                    c.model_req[("model/POWER", 1, 1)] = req
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB"))
                self.assertIn("hud_exp_bat 0001ffff", c.log)
                self.assertEqual((c.pl_live, c.el_live), ([], set()), "element deleted with the request list")
        for bad in (19, 20, 21, 8, 14, 16, 17, 18):          # any part of the query not 4.04: never asked
            with self.subTest(fp=bad):
                c = self.on(ex_bad=(bad,))
                self.full(c)
                got = self.draw(c)
                self.assertNotIn(("model/POWER", 0), c.gmi_calls)
                self.assertEqual(c.add_calls, [])
                self.assertEqual(c.el_live, set())
                self.assertFalse(any(e == ("rect", EX_BLACK, (0, 0, 640, 60)) for e in got))

    def test_52_battery_list_refuses_element(self):
        c = self.on()
        self.full(c)
        c.add_refuse = True
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB"))
        self.assertIn("hud_exp_bbad 00000001", c.log)
        for _ in range(20):
            self.draw(c, dt=110)
        self.assertEqual(len(c.add_calls), 1, "no more battery reads this ON")
        self.assertEqual(len(c.el_live), 1, "the one element the list did not take is not freed by us: bounded leak")
        self.assertEqual(c.pl_live, [])
        self.assertEqual(sum(1 for x in c.gmi_calls if x == ("model/POWER", 0)), 1)

    # ---- h11: Sony's meter ("@M00B" 0x2f: 0x19d = 0 shown, 0x19f = steps, 0x1a0 = 1 thirds / 2 halves) ----
    @staticmethod
    def meter(v, step=1, flag=0):
        return [(0x19d, 1, flag), (0x19f, 1, v & 0xffffffff), (0x1a0, 1, step)]

    def draw_at(self, c, t):
        c.now_ms = t
        c.gfx_events.clear()
        c.post_render()
        return strip_events(c)

    def test_54_meter_drives_the_scale(self):
        """Sony shows its meter (M.M.): the marker and value follow the meter, not the exposure comp (+0.3 here)."""
        for v, lbl in ((4, "+1.3"), (-2, "-0.7"), (0, "0.0"), (6, "+2.0"), (-6, "-2.0"), (1, "+0.3"), (-5, "-1.7")):
            with self.subTest(v=v):
                c = self.on()
                c.model[("@M00B", 0x2f)] = self.meter(v)
                self.assertEqual(self.draw(c), expo_rects(f"1/50  *  F2.8  *  ISO 800  *  {lbl}", 420, ev=v))
                self.assertIn(f"hud_exp_mm {(1 << 16) | (v & 0xffff):08x}", c.log)
        for v, lbl, mx in ((3, "+1.5", 67), (-3, "-1.5", -67), (1, "+0.5", 22), (-1, "-0.5", -22), (4, "+2.0", 90),
                           (-4, "-2.0", -90), (2, "+1.0", 45)):
            with self.subTest(halves=v):
                c = self.on()
                c.model[("@M00B", 0x2f)] = self.meter(v, step=2)
                self.assertEqual(self.draw(c), expo_rects(f"1/50  *  F2.8  *  ISO 800  *  {lbl}", 420, mx=mx))

    def test_55_meter_not_shown_falls_back_to_exposure_comp(self):
        """Only when Sony's icon would show the meter: id 0x19d = 0 and a 1/3 or 1/2 step, all three ids present."""
        for ents in (self.meter(4, flag=1), self.meter(4, flag=2), self.meter(4, step=0), self.meter(4, step=3),
                     [(0x19d, 1, 0), (0x1a0, 1, 1)], [(0x19f, 1, 4), (0x1a0, 1, 1)], [(0x19d, 1, 0), (0x19f, 1, 4)],
                     []):
            with self.subTest(ents=ents):
                c = self.on()
                c.model[("@M00B", 0x2f)] = ents
                self.assertEqual(self.draw(c), expo_rects(self.LINE, 420), "the exposure comp (+0.3)")
        c = self.on()
        c.model[("@M00B", 0x2f)] = self.meter(4, flag=1)
        self.draw(c)
        self.assertIn("hud_exp_mm 01010004", c.log, "raw: flag << 24 | step << 16 | meter")
        c = self.on(ex_bad=(12,))                          # "@M00B" name not 4.04: the meter group is never asked
        c.model[("@M00B", 0x2f)] = self.meter(4)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420))
        self.assertNotIn(("@M00B", 0x2f), c.gmi_calls)
        c = self.on(ex_bad=(6,))                           # no EV getter, but Sony shows its meter: the meter
        c.model[("@M00B", 0x2f)] = self.meter(-2)
        self.assertEqual(self.draw(c), expo_rects("1/50  *  F2.8  *  ISO 800  *  -0.7", 420, ev=-2))
        c.model[("@M00B", 0x2f)] = self.meter(-2, flag=1)
        self.assertEqual(self.draw(c, dt=210), expo_rects("1/50  *  F2.8  *  ISO 800", 420), "neither: no marker")
        self.assertEqual(c.pl_live, [], "every list freed")

    def test_56_meter_off_the_scale_blinks(self):
        """Past +-2.0 (7 thirds / 5 halves and beyond) Sony shows +-2.0 and blinks it: the marker sits at the end and
        is drawn in 625 ms phases. The micro line (Open Gate centred) shows +-2.0 without blinking."""
        for v, step, lbl, ev in ((7, 1, "+2.0", 6), (12, 1, "+2.0", 6), (-7, 1, "-2.0", -6), (-127, 1, "-2.0", -6),
                                 (5, 2, "+2.0", 6), (-9, 2, "-2.0", -6), (300, 1, "+2.0", 6)):
            with self.subTest(v=v, step=step):
                c = self.on()
                c.model[("@M00B", 0x2f)] = self.meter(v, step)
                on = expo_rects(f"1/50  *  F2.8  *  ISO 800  *  {lbl}", 420, ev=ev)
                off = expo_rects("1/50  *  F2.8  *  ISO 800", 420)
                self.assertEqual(self.draw_at(c, 625 * 4 + 10), on)
                self.assertEqual(self.draw_at(c, 625 * 5 + 10), off)
                self.assertEqual(self.draw_at(c, 625 * 6 + 300), on)
                self.assertEqual(self.draw_at(c, 625 * 7 + 600), off)
        c = Cam(cfg=[0, 0, 0, 0, 1], in_scene=0)
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.set_top(TOP_CTX_STOCK)
        c.model[("@M00B", 0x2f)] = self.meter(9)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        line = "1/50  *  F2.8  *  ISO 800  *  +2.0"
        self.assertEqual(self.draw_at(c, 625 * 4 + 10), expo_rects(line, 454))
        self.assertEqual(self.draw_at(c, 625 * 5 + 10), expo_rects(line, 454), "the micro line does not blink")
        c.model[("@M00B", 0x2f)] = self.meter(-1, 2)
        self.assertEqual(self.draw_at(c, 625 * 6 + 10), expo_rects("1/50  *  F2.8  *  ISO 800  *  -0.5", 454))

    def test_57_meter_log_capped(self):
        c = self.on()
        c.model[("@M00B", 0x2f)] = self.meter(0)
        self.draw(c)
        self.draw(c, dt=210)
        self.assertEqual([x for x in c.log if x.startswith("hud_exp_mm")], ["hud_exp_mm 00010000"], "unchanged: once")
        for k in range(200):                       # the meter moving with the light
            c.model[("@M00B", 0x2f)] = self.meter((k % 13) - 6)
            self.draw(c, dt=210)
        mm = [x for x in c.log if x.startswith("hud_exp_mm")]
        self.assertEqual(len(mm), 120, "at most 120 meter lines per ON")
        self.assertIn("hud_exp_mm 0001fffa", mm, "negative: the low 16 bits")
        self.assertEqual(sum(1 for x in c.log if x.startswith("hud_exp_ss")), 1, "other values still logged")

    def test_53_battery_cadence_and_layouts(self):
        c = self.on()
        self.full(c, pct=72)
        self.draw(c, dt=210)
        c.model_req[("model/POWER", 1, 1)] = [(0x108, 1, 1), (0x10b, 1, 2), (0x10c, 1, 71)]
        for k in range(9):
            got = self.draw(c, dt=210)
            self.assertEqual(got, expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72)), k)
        got = self.draw(c, dt=210)                          # read 10: battery again
        self.assertEqual(got, expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 71)))
        self.assertEqual(sum(1 for x in c.gmi_calls if x == ("model/POWER", 1)), 2)
        self.assertEqual([x for x in c.log if x.startswith("hud_exp_bat")], ["hud_exp_bat 00010048", "hud_exp_bat 00010047"])
        self.assertEqual((c.pl_live, c.el_live), ([], set()))
        for name, dsq, top, y0, py in (("centred", DSQ_CTX_ON, None, 454, 26), ("LV Top", DSQ_CTX_ON, TOP_CTX_ON, 428, 0),
                                        ("squeezed", None, None, 420, 60)):
            with self.subTest(name):                       # Open Gate: band above (Centred A), row in the strip (Top A)
                c = Cam(cfg=[0, 0, 0, 0, 1], in_scene=0)
                c.set_og(OG_R726)
                if dsq:
                    c.set_dsq(dsq)
                if top:
                    c.set_top(top)
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.full(c)
                got = self.draw(c)
                self.assertEqual(got, expo_rects(self.LINE, y0, wb="AWB", top=("OPENGATE HD 24P", "PP8", 72), py=py), name)
                pic = (py, (y0 if py else 428))
                self.assertFalse([e for e in got if e[2][1] < pic[1] and e[2][1] + e[2][3] > pic[0]],
                                 f"{name}: nothing drawn over the picture rows {pic}")
                c.model_req.clear()                         # battery not read: no top info in any layout
                for _ in range(10):
                    got = self.draw(c, dt=210)
                self.assertEqual(got, expo_rects(self.LINE, y0, wb="AWB"), name)

    def test_53b_opengate_record_label_all_modes(self):
        cases = (
            ("4K 24P", 4, 3, "OG4K", None),
            ("HD 24P", 0, 3, "FHD", HD_FHD),
            ("HD 30P", 0, 2, "FHD", HD_FHD),
            ("HD 60P", 0, 0, "FHD", HD_FHD),
            ("HD 120P", 0, 4, "F120", HD_F120),
        )
        for label, a, f, kind, hd_words in cases:
            for dsq_name, top, y0, py in (("centred", None, 454, 26), ("LV Top", TOP_CTX_ON, 428, 0)):
                with self.subTest(label=label, layout=dsq_name):
                    c = Cam(cfg=[0, 0, 0, 0, 1, 1], in_scene=0, audio=True)
                    if kind == "OG4K":
                        c.set_og(OG_R726)
                    else:
                        c.set_hd(hd_words)
                    c.set_dsq(DSQ_CTX_ON)
                    if top:
                        c.set_top(top)
                    c.call("hud_life", 1)
                    c.call("hud_step", 100)
                    self.full(c, a=a, f=f)
                    got = self.draw(c)
                    self.assertEqual(
                        got,
                        expo_rects(self.LINE, y0, wb="AWB", top=(f"OPENGATE {label}", "PP8", 72, None), py=py)
                        + am_rects(1, y0, (0, 0), (0, 0)),
                    )
                    # Switching Open Gate OFF drops OPENGATE prefix at the next 1 s check
                    c.set_og(OG_STOCK)
                    c.set_hd(HD_STOCK)
                    c.set_dsq(DSQ_CTX_STOCK)
                    if top:
                        c.set_top(TOP_CTX_STOCK)
                    c.now_ms += 1100
                    c.call("hud_step", c.now_ms)
                    got_off = self.draw(c)
                    self.assertEqual(
                        got_off,
                        expo_rects(self.LINE, 420, wb="AWB", top=(label, "PP8", 72, None), py=60)
                        + am_rects(1, 420, (0, 0), (0, 0)),
                    )

    def test_53c_pro422_detection_and_lv_top_layout(self):
        """Pro 422 Advanced detection from PA 0x03e34000 across all 6 NTSC modes, plus LV Top far-left/right layout."""
        BR_BYTES = {
            "100M": bytes.fromhex("68201700"),
            "150M": bytes.fromhex("46c32300"),
            "194M": bytes.fromhex("d1402e00"),
            "200M": bytes.fromhex("08af2f00"),
        }
        # Exact (label, a, f, avc_off, avc_422_bytes, br_off, rates, hd_words) from p422a_table.h
        modes = (
            ("4K 24P",  4, 3, 0x209, bytes.fromhex("7a3302010406"), 0x21c, ("100M", "150M", "200M"), None),
            ("4K 30P",  4, 2, 0x079, bytes.fromhex("7a3302010406"), 0x08c, ("100M", "150M", "200M"), None),
            ("HD 24P",  0, 3, 0x5f1, bytes.fromhex("7a2902010406"), 0x604, ("100M", "194M"),         HD_FHD),
            ("HD 30P",  0, 2, 0x529, bytes.fromhex("7a2902010406"), 0x53c, ("100M", "194M"),         HD_FHD),
            ("HD 60P",  0, 0, 0x461, bytes.fromhex("7a2a02010406"), 0x474, ("100M", "194M"),         HD_FHD),
            ("HD 120P", 0, 4, 0x2d1, bytes.fromhex("7a3302010006"), 0x2e4, ("100M", "200M"),         HD_F120),
        )
        # 1. Verify all modes & bitrates against real 4.04 stock av-cam.bin page + Pro 422 writes
        for label, a, f, avc_off, avc_422, br_off, rates, hd_words in modes:
            for rate in rates:
                with self.subTest(mode=label, rate=rate):
                    c = Cam(cfg=[0, 0, 0, 0, 1, 1], in_scene=0, audio=True)
                    c.set_p422([(avc_off, avc_422), (br_off, BR_BYTES[rate])])
                    c.call("hud_life", 1)
                    c.call("hud_step", 100)
                    self.full(c, a=a, f=f)
                    got = self.draw(c)
                    p4 = f"422 {rate}"
                    self.assertEqual(
                        got,
                        expo_rects(self.LINE, 420, wb="AWB", top=(label, "PP8", 72, None, p4), py=60)
                        + am_rects(1, 420, (0, 0), (0, 0)),
                    )
                    # Check Open Gate Centred (py=26) too -> combined "OPENGATE <MODE> 422 <RATE>" left of STBY
                    if hd_words is None:
                        c.set_og(OG_R726)
                    else:
                        c.set_hd(hd_words)
                    c.set_dsq(DSQ_CTX_ON)
                    c.now_ms += 1100
                    c.call("hud_step", c.now_ms)
                    got_og = self.draw(c)
                    self.assertEqual(
                        got_og,
                        expo_rects(self.LINE, 454, wb="AWB", top=(f"OPENGATE {label}", "PP8", 72, None, p4), py=26)
                        + am_rects(1, 454, (0, 0), (0, 0)),
                    )
                    # No overlap between left label and centred STBY 0:00:00
                    self.assertLess(16 + ex_w(f"OPENGATE {label} {p4}", 12), 320 - ex_w("STBY 0:00:00", 12) // 2)

        # 2. LV Desqueeze TOP: OPENGATE <MODE> far-left (x=16, y=12), STBY/REC centred (y=12), 422 <RATE> far-right (y=12)
        for is_rec, rate, a, f, label in ((False, "194M", 0, 3, "HD 24P"), (True, "200M", 4, 3, "4K 24P")):
            with self.subTest(lv_top_rec=is_rec, rate=rate):
                c = Cam(cfg=[0, 0, 0, 0, 1, 1], in_scene=0, audio=True)
                if a == 4:
                    c.set_og(OG_R726)
                    c.set_p422([(0x209, bytes.fromhex("7a3302010406")), (0x21c, BR_BYTES[rate])])
                else:
                    c.set_hd(HD_FHD)
                    c.set_p422([(0x5f1, bytes.fromhex("7a2902010406")), (0x604, BR_BYTES[rate])])
                c.set_dsq(DSQ_CTX_ON)
                c.set_top(TOP_CTX_ON)
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.full(c, a=a, f=f)
                sec = None
                if is_rec:
                    c.rec = 1
                    for _ in range(4):
                        if "hud_rec 00000001" in c.log:
                            break
                        self.draw(c, 300)
                    sec = 12
                    got = self.draw(c, 12000)
                else:
                    got = self.draw(c)
                p4 = f"422 {rate}"
                self.assertEqual(
                    got,
                    expo_rects(self.LINE, 428, wb="AWB", top=(f"OPENGATE {label}", "PP8", 72, sec, p4), py=0)
                    + am_rects(1, 428, (0, 0), (0, 0)),
                )
                top_row = [e for e in got if 11 <= e[2][1] < 25 and e[1] != EX_BLACK]
                self.assertEqual(min(e[2][0] for e in top_row), 16, "OPENGATE flush left x=16")
                self.assertEqual(max(e[2][0] + e[2][2] for e in top_row), 625, "422 <RATE> flush right x=624 (8px M ends at 625)")

                # Switching Pro 422 back to Stock drops right badge cleanly
                c.set_p422(None)
                c.now_ms += 1100
                c.call("hud_step", c.now_ms)
                got_stk = self.draw(c)
                sec_stk = (sec + 1) if is_rec else None
                self.assertEqual(
                    got_stk,
                    expo_rects(self.LINE, 428, wb="AWB", top=(f"OPENGATE {label}", "PP8", 72, sec_stk), py=0)
                    + am_rects(1, 428, (0, 0), (0, 0)),
                )

        # 3. Sony Info: Show in LV Top stays in bottom strip (does not overlap Sony's top icons)
        c = Cam(cfg=[0, 0, 0, 0, 1, 0], in_scene=0)
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.set_top(TOP_CTX_ON)
        c.set_p422([(0x209, bytes.fromhex("7a3302010406")), (0x21c, BR_BYTES["200M"])])
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.full(c, a=4, f=3)
        got_show = self.draw(c)
        self.assertEqual(got_show, expo_rects(self.LINE, 428, wb="AWB", top=("OPENGATE 4K 24P 422 200M", "PP8", 72), py=0))

        # 4. Read-only mmap contract: every P422 map uses O_RDONLY, PROT_READ, 4096 bytes
        self.assertTrue(c.p422_maps)
        self.assertTrue(all((fl & 3) == 0 and prot == 1 and ln == 4096 for fl, prot, ln in c.p422_maps))

        # 5. XAVC S-I (All-I) + 300M detection: 4K 300M, HD 120p 300M Open Gate Centred width < STBY, 6K + XavcSI 194M, LV TOP
        BR_BYTES["300M"] = bytes.fromhex("8b864700")
        ALL_I = bytes.fromhex("010001000100")
        si_cases = (
            ("4K 24P",  4, 3, 0x200, 0x209, bytes.fromhex("7a3302010406"), 0x21c, "300M", True,  "S-I 422 300M"),
            ("4K 30P",  4, 2, 0x070, 0x079, bytes.fromhex("7a3302010406"), 0x08c, "300M", False, "422 300M"),
            ("HD 24P",  0, 3, 0x5e8, 0x5f1, bytes.fromhex("7a2902010406"), 0x604, "194M", True,  "S-I 422 194M"),
            ("HD 120P", 0, 4, 0x2c8, 0x2d1, bytes.fromhex("7a3302010006"), 0x2e4, "300M", True,  "S-I 422 300M"),
        )
        for label, a, f, gop_off, avc_off, avc_422, br_off, rate, is_alli, want_p4 in si_cases:
            with self.subTest(xsi_mode=label, rate=rate, all_i=is_alli):
                c = Cam(cfg=[0, 0, 0, 0, 1, 1], in_scene=0, audio=True)
                patches = [(avc_off, avc_422), (br_off, BR_BYTES[rate])]
                if is_alli:
                    patches.append((gop_off, ALL_I))
                c.set_p422(patches)
                if a == 4:
                    c.set_og(OG_R726)
                else:
                    c.set_hd(HD_F120 if f == 4 else HD_FHD)
                c.set_dsq(DSQ_CTX_ON)
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.full(c, a=a, f=f)
                got_og = self.draw(c)
                self.assertEqual(
                    got_og,
                    expo_rects(self.LINE, 454, wb="AWB", top=(f"OPENGATE {label}", "PP8", 72, None, want_p4), py=26)
                    + am_rects(1, 454, (0, 0), (0, 0)),
                )
                self.assertLess(16 + ex_w(f"OPENGATE {label} {want_p4}", 12), 320 - ex_w("STBY 0:00:00", 12) // 2)

        # LV Desqueeze TOP with S-I 422 300M flush right (ends at x=625) & All-I without 4:2:2 ("S-I")
        for patches, want_p4 in (
            ([(0x200, ALL_I), (0x209, bytes.fromhex("7a3302010406")), (0x21c, BR_BYTES["300M"])], "S-I 422 300M"),
            ([(0x200, ALL_I)], "S-I"),
        ):
            c = Cam(cfg=[0, 0, 0, 0, 1, 1], in_scene=0, audio=True)
            c.set_og(OG_R726)
            c.set_dsq(DSQ_CTX_ON)
            c.set_top(TOP_CTX_ON)
            c.set_p422(patches)
            c.call("hud_life", 1)
            c.call("hud_step", 100)
            self.full(c, a=4, f=3)
            got = self.draw(c)
            self.assertEqual(
                got,
                expo_rects(self.LINE, 428, wb="AWB", top=("OPENGATE 4K 24P", "PP8", 72, None, want_p4), py=0)
                + am_rects(1, 428, (0, 0), (0, 0)),
            )
            top_row = [e for e in got if 11 <= e[2][1] < 25 and e[1] != EX_BLACK]
            self.assertEqual(min(e[2][0] for e in top_row), 16)
            self.assertEqual(max(e[2][0] + e[2][2] for e in top_row), 624 if want_p4 == "S-I" else 625)



    def test_80_rec_timer_and_repaint_request(self):
        """h7: "STBY 0:00:00" in standby; recording: a red dot and our own count, centred in the bar (16:9) or right after
        the record label (Open Gate Top); with Hide on, Sony's setMode asks for a repaint once the second is stale."""
        c = self.on(cfg=(0, 0, 0, 0, 1, 1))
        self.full(c)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, None)))
        w = c.widget(0x123456, 0x42)                        # any widget Sony calls setMode on
        c.clock_tick = 1                                    # standby: the hook reads no clock
        t = c.now_ms
        c.set_mode(w, 1)
        self.assertEqual((c.now_ms, c.redraws), (t, 0), "standby: nothing from the hook")
        c.clock_tick = 0
        c.rec = 1
        ev = self.draw(c, 300)                              # the step sees the recording: our count starts here
        t0 = c.now_ms
        self.assertEqual(ev, expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, 0)))
        ev = self.draw(c, 12345)
        self.assertEqual(ev, expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, 12)))
        dot = [e for e in ev if e[1] == EX_RED]
        self.assertEqual(len(dot), 5)
        self.assertTrue(all(e[2][1] + e[2][3] <= 60 for e in dot), "in the bar above the picture")
        r = c.redraws
        for dt, want in ((12500, 0), (13100, 1), (13300, 1), (13600, 2)):
            c.now_ms = t0 + dt
            c.set_mode(w, 1)
            self.assertEqual(c.redraws - r, want, f"{dt} ms: repaint requests")
        self.draw(c, 100)                                   # 0:00:13 drawn
        c.now_ms = t0 + 13800
        c.set_mode(w, 1)
        self.assertEqual(c.redraws - r, 2, "the second on screen is right: no request")
        self.assertEqual(c.set_mode(w, 2), 2, "Sony's setMode passes through unchanged")
        c.rec = 0
        self.draw(c, 300)
        self.assertEqual([x for x in c.log if x.startswith("hud_tm")],
                         ["hud_tm 00020006", f"hud_tm_d 0003{12345:04x}", "hud_tm_s 0000000e", "hud_tm_f 00000000"])
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, None)),
                         "STBY again")
        c = self.on(cfg=(0, 0, 0, 0, 1, 0))                 # Sony Info Show: Sony's own timer, none of ours (h8)
        self.full(c)
        c.rec = 1
        self.assertEqual(self.draw(c, 300), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72)))
        c.now_ms += 5000
        c.set_mode(w, 1)
        self.assertEqual(c.redraws, 0)
        c = Cam(cfg=[0, 0, 0, 0, 1, 1], in_scene=0)         # Open Gate LV Top: right after the record label
        c.set_og(OG_R726)
        c.set_dsq(DSQ_CTX_ON)
        c.set_top(TOP_CTX_ON)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.full(c, f=4)
        c.rec = 1
        for _ in range(4):                                  # until the step sees the recording (plane check first)
            if "hud_rec 00000001" in c.log:
                break
            self.draw(c, 300)
        ev = self.draw(c, 65000)
        self.assertEqual(ev, expo_rects(self.LINE, 428, wb="AWB", top=("OPENGATE HD 120P", "PP8", 72, 65), py=0))
        tx = [e for e in ev if e[1] in (EX_RED, EX_WHITE) and 12 <= e[2][1] < 24]
        self.assertTrue(tx)
        x0 = 320 - (ex_w("0:01:05", 12) + 13) // 2
        self.assertEqual(min(e[2][0] for e in tx), x0, "LV Top + OPENGATE: timer centred at top-centre y=12")
        self.assertLess(max(e[2][0] + e[2][2] for e in tx), 360)


    RH_OFF = 16 + 256 + 2304 + 3264 + 64             # struct rh_state in the BSS (cinema_expo.inc.h RH_OFF)

    def rh(self, c):
        k = ("calls", "forced", "why", "sig", "sig_last", "want", "full_ms", "tvis", "live", "total", "full_now", "pre",
             "pre_hid", "mm")
        return dict(zip(k, struct.unpack("<14I", c.uc.mem_read(c.bss + self.RH_OFF, 56))))

    def test_86_meter_refreshed_faster_with_hide(self):
        """h11: with Hide on, Sony's own meter is hidden, so nothing makes Sony render when the light changes. While the
        strip shows the meter, the render hook's heartbeat comes after 250 ms instead of 500 (reason bit 3)."""
        def forced(c, t0, t1):
            out = []
            for t in range(t0, t1, 10):
                c.now_ms = t
                if c.render():
                    out.append(t)
            return out
        c = self.on(cfg=(0, 0, 0, 0, 1, 1))
        self.full(c)
        c.model[("@M00B", 0x2f)] = TestExposureInfo.meter(3)
        c.now_ms = 200
        self.assertTrue(c.render(dirty=True))
        c.now_ms = 210
        self.assertTrue(c.render(), "a new drawing: the whole screen")
        ts = forced(c, 220, 2220)
        self.assertGreaterEqual(len(ts), 7, ts)
        self.assertTrue(all(b - a >= 250 for a, b in zip(ts, ts[1:])), ts)
        self.assertEqual(ts[0], 450, "250 ms after our last step (200)")
        self.assertTrue(self.rh(c)["why"] & 8, "reason bit 3: the meter")
        self.assertEqual(self.rh(c)["mm"], 1)
        c = self.on(cfg=(0, 0, 0, 0, 1, 1))                   # Sony shows no meter: the 500 ms heartbeat only
        self.full(c)
        c.model[("@M00B", 0x2f)] = TestExposureInfo.meter(3, flag=1)
        c.now_ms = 200
        c.render(dirty=True)
        c.now_ms = 210
        c.render()
        ts = forced(c, 220, 2220)
        self.assertEqual(ts[0], 700, ts)
        self.assertTrue(all(b - a >= 500 for a, b in zip(ts, ts[1:])), ts)
        self.assertFalse(self.rh(c)["why"] & 8)
        c = self.on(cfg=(0, 0, 0, 0, 1, 0))                   # Show: Sony's meter makes Sony render: no heartbeat
        self.full(c)
        c.model[("@M00B", 0x2f)] = TestExposureInfo.meter(3)
        c.now_ms = 200
        c.render(dirty=True)
        c.now_ms = 210
        c.render()
        self.assertEqual(forced(c, 220, 2220), [])

    def test_82_render_hook_repaints_what_changed(self):
        """h8: Sony renders, and shows, only what changed on its own screen (camera h7: the timer was drawn 11 times in
        11 s and stayed "STBY 0:00:00"). The render hook sets Sony's "full redraws pending" count when our drawing
        changed, the timer's second changed, or Hide applies and Sony has not rendered for 500 ms; at most one every
        150 ms; nothing when OFF, with Show and nothing changing, on a busy plane, or without the count."""
        c = self.on(cfg=(0, 0, 0, 0, 1, 1))
        self.full(c)
        c.now_ms = 200
        self.assertTrue(c.render(dirty=True), "Sony draws something of its own: postRender runs, our strip is drawn")
        self.assertEqual((c.full_repaints, self.rh(c)["want"]), (0, 1), "a new drawing: wanted on screen")
        c.now_ms = 210
        self.assertTrue(c.render(), "the hook set the count: the whole screen this very render")
        self.assertEqual((c.full_repaints, c.pend_writes[-1]), (1, (PEND_BYTE, 1, 1)))
        self.assertEqual(self.rh(c)["want"], 0, "the same drawing again: nothing more wanted")
        for t in (220, 400, 699):
            c.now_ms = t
            self.assertFalse(c.render(), f"{t} ms: nothing changed, Sony rendered {t - 200} ms ago")
        c.now_ms = 700
        self.assertTrue(c.render(), "Hide on, no Sony render for 500 ms: the heartbeat (our step runs)")
        self.assertEqual((c.full_repaints, self.rh(c)["why"]), (2, 1 | 4))
        c.uc.mem_write(c.bss + self.RH_OFF + 20, struct.pack("<I", 1))      # a drawing change right after a repaint
        c.now_ms = 710
        self.assertFalse(c.render(), "dial/drawing changes wait 16 ms frame interval")
        c.now_ms = 720
        self.assertTrue(c.render(), "a drawing change repaints promptly after 16 ms")
        # dial change inside hud_render_hook updates and repaints on Frame 1 itself (no 2-render lag)
        c.ex["ssd"] = 125
        c.now_ms = 770
        c.gfx_events.clear()
        self.assertTrue(c.render(dirty=True), "Frame-1 dial update forces full repaint immediately")
        self.assertEqual(self.rh(c)["want"], 0, "cleared on the same render")
        self.assertEqual(strip_events(c), expo_rects("1/125  *  F2.8  *  ISO 800  *  +0.3", 420, wb="AWB",
                                                     top=("HD 24P", "PP8", 72, None)))
        c.ex["ssd"] = 50
        c.now_ms = 820
        c.render()
        # recording: our timer's second reaches the LCD within one tick of changing
        c.rec = 1
        c.now_ms = 1000
        c.gfx_events.clear()
        self.assertTrue(c.render(dirty=True))
        self.assertIn("hud_rec 00000001", c.log)
        self.assertEqual(strip_events(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, 0)))
        shown, n0, r0 = {}, c.full_repaints, c.renders      # the log window restarts with the recording
        for t in range(1010, 4310, 50):
            c.now_ms = t
            c.gfx_events.clear()
            if c.render():
                ev = strip_events(c)
                for sec in range(5):
                    if ev == expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, sec)):
                        shown.setdefault(sec, t)
        self.assertEqual(shown, {0: 1010, 1: 2010, 2: 3010, 3: 4010}, "each second on the LCD 10 ms after it starts")
        self.assertLessEqual(c.full_repaints - n0, 8, "the timer and the heartbeat: about 2 repaints a second")
        c.rec = 0
        c.now_ms = 4400
        c.render(dirty=True)
        tm = [x for x in c.log if x.startswith("hud_tm")]
        self.assertEqual(tm[-1], "hud_tm_f 00000003", "3 repaints asked for the timer (0:00:01 .. 0:00:03)")
        rh = self.rh(c)
        self.assertEqual(rh["total"], c.renders, "one hook call per render")
        # the 10 s log window: calls << 16 | forced << 8 | reasons (this render's hook call and heartbeat included)
        c.now_ms = 12000
        c.render(dirty=True)
        line = [x for x in c.log if x.startswith("hud_rh ")]
        self.assertEqual(len(line), 1)
        v = int(line[0].split()[1], 16)
        self.assertEqual((v >> 16, (v >> 8) & 0xff, v & 0xff), (c.renders - r0, c.full_repaints - n0, 1 | 2 | 4))
        self.assertEqual(self.rh(c)["calls"], 0, "counted again from the next window")
        # a busy plane (menu): no heartbeat and clears any dangling rh->want (no 100% forced menu redraws!)
        c.uc.mem_write(c.bss + self.RH_OFF + 20, struct.pack("<I", 1))
        c.set_osd_opaque(True)
        c.now_ms = 12100
        c.render(dirty=True)
        self.assertEqual(self.rh(c)["want"], 0)
        n = c.full_repaints
        for t in range(12200, 14000, 20):
            c.now_ms = t
            c.render()
        self.assertEqual(c.full_repaints, n)
        # Show: Sony's own timer and none of ours; a still drawing never repaints by itself
        c = self.on(cfg=(0, 0, 0, 0, 1, 0))
        self.full(c)
        c.now_ms = 200
        c.render(dirty=True)
        c.now_ms = 400
        c.render()
        n = c.full_repaints
        c.rec = 1
        for t in range(500, 5000, 100):
            c.now_ms = t
            c.render()
        self.assertEqual(c.full_repaints, n)
        # OFF, or no count found: never
        for kw, off in (({}, True), ({"pend_fp": False}, False)):
            c = self.on(cfg=(0, 0, 0, 0, 1, 1), **kw)
            self.full(c)
            if off:
                c.call("hud_life", 0)
            w = len(c.pend_writes)
            for t in range(200, 3000, 100):
                c.now_ms = t
                c.render(dirty=not off)
            self.assertEqual((len(c.pend_writes), c.full_repaints), (w, 0), kw)
            if off:
                self.assertEqual(self.rh(c)["calls"], 0)


class TestSonyInfo(unittest.TestCase):
    """Sony Info: Hide (test h2/h3): Widget::setMode only records the 48 live-view classes; hud_step hides them later with
    Sony's own setMode(3); hud_cfg / hud_life / hud_step show them again; Widget::~Widget forgets destroyed ones."""
    SHUTTER, IRIS, ISO, RECCTL, BATREC, AUDIO = 0, 1, 3, 6, 10, 13

    def on(self, cfg=(0, 0, 0, 0, 1, 1), **kw):
        c = Cam(cfg=list(cfg), in_scene=0, **kw)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        return c

    def w(self, c, ci, wid=0x1000, mode=1):
        return c.widget(SI_VT[ci], wid + ci, mode)

    def built(self, c, cis=range(14), mode=2, wid=0x1000):
        """Sony builds the items: one setMode each, passed through unchanged."""
        ws = []
        for ci in cis:
            w = self.w(c, ci, wid, 1)
            self.assertEqual(c.set_mode(w, mode), mode, f"class {ci}: the build is left as Sony makes it")
            self.assertEqual(c.wmode(w), mode)
            ws.append(w)
        return ws

    def step(self, c, n=1):
        for _ in range(n):
            c.now_ms += 60
            c.call("hud_step", c.now_ms)

    def si_lines(self, c):
        return [x for x in c.log if x.startswith("hud_si")]

    def hidden_calls(self, c, since=0):
        return [w for w, mode, _, _ in c.setmode_seen[since:] if mode == 3]

    def test_60_hook_specs_match_real_libobj(self):
        obj = (LIB_DIR / "libObj.so").read_bytes()
        vu = (LIB_DIR / "viewUnified2.so").read_bytes()
        self.assertEqual(obj[0x5e255c:0x5e2568], SETMODE_FP, "the 12 bytes the loader checks are Sony's setMode")
        self.assertEqual(obj[0x5e2568:0x5e256c], bytes.fromhex("8b4216d0"), "the stub returns to cmp r3, r1; beq")
        self.assertEqual(obj[0x5e25f8:0x5e2604], WDTOR_FP, "the 12 bytes the loader checks are Sony's ~Widget")
        self.assertEqual(obj[0x5e2604:0x5e2608], bytes.fromhex("9b580833"), "back to ldr r3, [r3, r2]; adds r3, #8")
        self.assertEqual(struct.unpack_from("<II", obj, 0x5e2624), (0x00c88852, 0x6a64), "Sony's two literals")
        from elftools.elf.elffile import ELFFile
        from elftools.elf.dynamic import DynamicSection
        with (LIB_DIR / "libObj.so").open("rb") as f:
            elf = ELFFile(f)
            pltgot = [t.entry.d_val for s in elf.iter_sections() if isinstance(s, DynamicSection)
                      for t in s.iter_tags() if t.entry.d_tag == "DT_PLTGOT"]
            dsym = elf.get_section_by_name(".dynsym")
            d2 = [x["st_value"] for x in dsym.iter_symbols() if x.name == "_ZN2ux6wgtsys6WidgetD2Ev"]
        self.assertEqual(pltgot, [0x00c88852 + 0x5e2606], "ldr r3, [pc, #0x24]; add r3, pc = libObj's GOT")
        self.assertEqual(d2, [0x5e25f9], "+0x5e25f8 is ux::wgtsys::Widget::~Widget() D2")
        self.assertEqual(obj[0x5e2808:0x5e2810], SI_GP_FP)
        self.assertEqual(obj[0x5fb828:0x5fb866], SI_GPH_FP)
        for off, fp in SI_TW_FP.items():
            self.assertEqual(obj[off:off + len(fp)], fp, f"tree walk bytes +{off:#x} (h4)")
        self.assertEqual(vu[0x2f37f4:0x2f3810], SI_MOVST_FP)
        self.assertEqual(vu[0x2f35a8:0x2f35ec], SI_PBBASE_FP)
        c = Cam()
        for i, (va, fp, entry) in enumerate(((0x5e255c, SETMODE_FP, "hud_setmode_entry"),
                                             (0x5e25f8, WDTOR_FP, "hud_wdtor_entry"))):
            t, ln, fix, orig, tmpl = struct.unpack_from("<IBB2x16s16s", c.raw, 68 + i * 40)
            self.assertEqual((t, ln, orig[:ln]), (REF_OBJ + va, 12, fp), entry)
            self.assertEqual(tmpl[:8], bytes.fromhex("dff804f000bf00bf"), "ldr.w pc, [pc, #4]; nop; nop")
            self.assertEqual(struct.unpack_from("<I", tmpl, fix)[0], SYMS["symbols"][entry])
        o = SYMS["symbols"]["hud_setmode_orig"] & ~1
        stub = c.uc.mem_read(MOD_BASE + o, 20)
        self.assertEqual(bytes(stub[:12]), SETMODE_FP, "the displaced bytes run unchanged")
        self.assertEqual(bytes(stub[12:16]), bytes.fromhex("dff800f0"), "ldr.w pc, [pc, #0]")
        self.assertEqual(struct.unpack_from("<I", stub, 16)[0], LIVE_OBJ + 0x5e2569, "back to setMode + 12 (Thumb)")
        olds = [old for _, _, old in c.relocs]
        self.assertIn(REF_OBJ + 0x126ae58, olds, "libObj's GOT, as Sony's add r3, pc makes it")
        self.assertIn(REF_OBJ + 0x5e2605, olds, "back to ~Widget + 12 (Thumb)")
        # the 48 vtables (data segment: file offset = vaddr - 0x8000): slot +0x18 of every one is the dynamic
        # import of ux::wgtsys::Widget::setMode, i.e. the libObj function the loader hooks
        for off in SI_VT:
            self.assertIn(REF_VU + off, olds)
        with (LIB_DIR / "viewUnified2.so").open("rb") as f:
            elf = ELFFile(f)
            want = {off + 0x18 for off in SI_VT} | {off + 0x10c for off in SI_VT}
            got = {}
            for sec in elf.iter_sections():
                if sec["sh_type"] == "SHT_REL":
                    syms = elf.get_section(sec["sh_link"])
                    for r in sec.iter_relocations():
                        if r["r_offset"] in want and r["r_info_sym"]:
                            got[r["r_offset"]] = syms.get_symbol(r["r_info_sym"]).name
        for off in SI_VT:
            self.assertEqual(got.get(off + 0x18), "_ZN2ux6wgtsys6Widget7setModeENS0_10WidgetModeE", hex(off))
            self.assertEqual(got.get(off + 0x10c), "_ZN20LayoutableWidgetBase16getDefWidgetModeEv", hex(off))

    def test_61_fingerprints_logged(self):
        c = self.on()
        self.assertIn("hud_si_fp 00000007", c.log)
        for bad, want in ((("movst",), 6), (("pbbase",), 6), (("gp",), 1), (("gph",), 1), (("movst", "gp"), 0),
                          (("tw",), 3)):
            c = self.on(si_bad=bad)
            self.assertIn(f"hud_si_fp {want:08x}", c.log, bad)

    def test_62_build_left_alone_then_hidden_after(self):
        c = self.on()
        m0 = dict(c.si_calls)                        # hud_step asks the view status (h3 Playback gate), setMode never
        ws = self.built(c)
        self.assertEqual([c.wvis(w) for w in ws], [1] * 14, "still on screen right after Sony's build")
        self.assertEqual(c.si_calls, m0, "nothing asked of Sony from inside its setMode")
        self.assertEqual(c.pend(), 0)
        n = len(c.setmode_seen)
        self.step(c)
        self.assertEqual(self.hidden_calls(c, n), ws, "Sony's own setMode(3), once per item")
        self.assertEqual(len(c.setmode_seen), n + 14)
        self.assertEqual([(c.wmode(w), c.wvis(w)) for w in ws], [(3, 0)] * 14)
        self.assertEqual(c.pend(), 1, "the next render repaints the whole screen")
        n = len(c.setmode_seen)
        self.step(c, 12)
        self.assertEqual(len(c.setmode_seen), n, "nothing more to do")
        si = self.si_lines(c)
        self.assertEqual(sum(x.startswith("hud_si ") for x in si), 14)
        self.assertIn(f"hud_si {(self.SHUTTER << 24) | (2 << 16) | (0x10 << 8):08x}", si, "mode 2, visible 1 -> 0")
        self.assertIn("hud_si_n 000e0000", si)
        self.assertIn("hud_si_t 000e0000", si)
        self.assertNotIn("hud_si_r", " ".join(si))

    def test_63_step_limit_and_other_widgets(self):
        c = self.on()
        ws = self.built(c, cis=[i % 14 for i in range(70)])
        n = len(c.setmode_seen)
        self.step(c)
        self.assertEqual(len(self.hidden_calls(c, n)), 64, "at most 64 hides per step")
        self.step(c)
        self.assertEqual(sorted(self.hidden_calls(c, n)), sorted(ws))
        for vt in (0x8c75d0, 0x8c75dc, 0x123456, 0):        # near-miss vtables and an empty vptr
            o = c.widget(vt, 0x777, 1)
            for mode in (0, 1, 2, 4, 0x105):
                self.assertEqual(c.set_mode(o, mode), mode & 0xff)
        n = len(c.setmode_seen)
        self.step(c, 3)
        self.assertEqual(len(c.setmode_seen), n, "other widgets never tracked, never touched")
        self.assertEqual(c.call("hud_setmode", 0, 1), 1, "a null widget is passed straight back")
        a = self.w(c, self.ISO, mode=3)
        self.assertEqual(c.set_mode(a, 3), 3, "an item Sony hides itself")
        self.step(c, 2)
        self.assertEqual(len(c.setmode_seen), n + 1, "is not tracked")

    def test_64_shown_again_outside_movie_view_and_in_playback(self):
        c = self.on()
        ws = self.built(c, cis=[self.SHUTTER, self.ISO])
        c.movie_view = 0
        self.step(c, 2)
        self.assertEqual([c.wmode(w) for w in ws], [2, 2], "photo mode: nothing hidden")
        c.movie_view = 1
        self.step(c)
        self.assertEqual([c.wmode(w) for w in ws], [3, 3])
        c.pb_base = 0x40
        self.step(c)
        self.assertEqual([(c.wmode(w), c.wvis(w)) for w in ws], [(2, 1)] * 2, "playback: Sony's own mode back")
        c.pb_base = 0x20000000
        self.step(c)
        self.assertEqual([c.wmode(w) for w in ws], [2, 2])
        c.pb_base = 0
        self.step(c)
        self.assertEqual([c.wmode(w) for w in ws], [3, 3])
        c.movie_view = 0
        self.step(c)
        self.assertEqual([c.wmode(w) for w in ws], [2, 2], "photo mode again: shown")

    def test_65_shown_again_on_show_expo_off_hud_off_and_guards(self):
        c = self.on()
        ws = self.built(c, cis=[self.ISO, self.BATREC], mode=1)
        self.step(c)
        self.assertEqual([c.wmode(w) for w in ws], [3, 3])
        for cfg, want in (([0, 0, 0, 0, 1, 0], 1), ([0, 0, 0, 0, 1, 1], 3), ([0, 0, 0, 0, 0, 1], 1),
                          ([0, 0, 0, 0, 1, 1], 3)):
            c.set_cfg(cfg)
            c.call("hud_cfg", 0)                       # the MODS menu: applied at once
            self.assertEqual([c.wmode(w) for w in ws], [want] * 2, cfg)
            self.assertEqual([c.wvis(w) for w in ws], [int(want != 3)] * 2, cfg)
        c.call("hud_life", 0)
        self.assertEqual([c.wmode(w) for w in ws], [1, 1], "HUD OFF: Sony's items back first")
        n = len(c.setmode_seen)
        self.assertEqual(c.set_mode(ws[0], 2), 2, "OFF: Sony's setMode passes through")
        self.assertEqual(len(c.setmode_seen), n + 1)
        c = self.on(si_bad=("movst",))
        ws = self.built(c, cis=[self.ISO])
        self.step(c, 2)
        self.assertEqual(c.wmode(ws[0]), 2, "getter bytes not 4.04: never hide")
        self.assertEqual(c.si_calls["movst"], 0)
        c = self.on(ex_bad=(1,))
        ws = self.built(c, cis=[self.ISO])
        self.step(c, 2)
        self.assertEqual(c.wmode(ws[0]), 2, "our strip cannot draw: Sony's items stay")
        for cfg in ((0, 0, 0, 0, 1, 0), (0, 0, 0, 0, 0, 1), (0, 0, 0, 0, 0, 0)):
            c = self.on(cfg=cfg)
            ws = self.built(c, cis=[self.ISO])
            self.step(c, 2)
            self.assertEqual(c.wmode(ws[0]), 2, cfg)

    def test_66_no_syscall_or_log_inside_the_hooks(self):
        c = self.on()
        ws = [self.w(c, ci) for ci in range(14)]
        n_log, n_files = len(c.log), len(c.files)
        for w in ws:
            c.set_mode(w, 1)
        for w in ws[:7]:
            c.destroy(w)
        c.destroy(c.widget(0x123456, 0x42))            # an untracked widget
        self.assertEqual(len(c.log), n_log, "nothing logged from inside Sony's setMode / ~Widget")
        self.assertEqual(len(c.files), n_files, "no file opened from inside Sony's setMode / ~Widget")

    def test_67_event_log_and_ancestors(self):
        c = self.on()
        root, mid = c.widget(0x123456, 0xaaaa0001), c.widget(0x123456, 0xaaaa0002)
        w = self.w(c, self.RECCTL, wid=0x5000)
        c.parents = {w: mid, mid: root}
        self.assertEqual(c.set_mode(w, 2), 2)
        self.step(c, 8)
        si = self.si_lines(c)
        self.assertIn(f"hud_si {(self.RECCTL << 24) | (2 << 16) | (0x10 << 8) | 2:08x}", si)
        self.assertIn(f"hud_si_w {0x5000 + self.RECCTL:08x}", si)
        self.assertEqual([x for x in si if x.startswith("hud_si_a")], ["hud_si_a aaaa0002", "hud_si_a aaaa0001"])
        self.assertEqual(c.si_calls["gp"], 3 + 3 * 8, "getParent until it returns 0: the hide's ancestors (3), and "
                                                      "the walk climbing to the top at each of the 8 steps (h6)")
        self.assertEqual(c.set_mode(w, 2), 3, "Sony updates a hidden item: it stays hidden")
        self.assertEqual((c.wmode(w), c.wvis(w)), (3, 0))
        self.step(c, 4)
        self.assertEqual(sum(x.startswith("hud_si ") for x in self.si_lines(c)), 1, "one event per hide")

    def test_68_tables_bounded(self):
        c = self.on()
        loop = c.widget(0x123456, 0xbbbb0000)
        c.parents = {loop: loop}             # a parent chain that never ends: at most SI_ANC (4) parents
        ws = []
        for i in range(SI_TRK + 6):
            w = self.w(c, i % len(SI_VT), wid=0x10000 * (i + 1))
            if i == 0:
                c.parents[w] = loop
            self.assertEqual(c.set_mode(w, 2), 2)
            ws.append(w)
        self.step(c, 60)
        si = self.si_lines(c)
        self.assertEqual(sum(x.startswith("hud_si ") for x in si), SI_EV, "at most SI_EV events per ON")
        self.assertEqual(sum(x.startswith("hud_si_a") for x in si), 4)
        self.assertEqual([c.wmode(w) for w in ws[:SI_TRK]], [3] * SI_TRK, "SI_TRK items tracked and hidden")
        self.assertEqual([c.wmode(w) for w in ws[SI_TRK:]], [2] * 6, "the rest left as Sony made them")
        self.assertIn(f"hud_si_t {(SI_TRK << 16) | 6:08x}", si)
        for tag, v in (("cs", 0xffffffff), ("cs2", 0xffffffff), ("cs3", 0x3f), ("ch", 0xffffffff),
                       ("ch2", 0xffffffff), ("ch3", 0x3f)):
            self.assertIn(f"hud_si_{tag} {v:08x}", si, "all 70 classes seen and hidden")
        c.call("hud_life", 0)
        self.assertEqual([c.wmode(w) for w in ws], [2] * (SI_TRK + 6), "OFF shows them all again")
        c.call("hud_life", 1)                # a new ON starts fresh tables
        c.log.clear()
        w = self.w(c, self.AUDIO, wid=0x9000)
        c.set_mode(w, 2)
        self.step(c, 4)
        self.assertIn(f"hud_si_w {0x9000 + self.AUDIO:08x}", self.si_lines(c))

    def test_69_hud_still_draws_with_hide(self):
        c = self.on()
        c.now_ms += 200
        c.gfx_events.clear()
        c.post_render()
        ev = strip_events(c)
        self.assertEqual(ev, expo_rects(TestExposureInfo.LINE, 420, see=True))
        self.assertFalse([e for e in ev if e[1] == EX_BLACK and e[2][2] >= 200],
                         "h18: Hide is see-through: no black strip, only 1 px edges")

    def test_70_destroyed_items_forgotten(self):
        c = self.on()
        a, b = self.built(c, cis=[self.SHUTTER, self.IRIS])
        c.destroy(a)
        n = len(c.setmode_seen)
        self.step(c, 2)
        self.assertEqual(self.hidden_calls(c, n), [b], "never Sony's setMode on a destroyed item")
        c.destroy(b)                                    # a hidden item destroyed
        n = len(c.setmode_seen)
        c.call("hud_life", 0)
        self.assertEqual(len(c.setmode_seen), n, "nothing to show again: both gone")
        c.call("hud_life", 1)
        d = self.built(c, cis=[self.ISO])[0]
        c._wr32(d, LIVE_OBJ + 0x999)                    # freed without our hook seeing it, memory reused
        n = len(c.setmode_seen)
        self.step(c, 2)
        self.assertEqual(len(c.setmode_seen), n, "vtable changed: dropped, not called")
        e = self.built(c, cis=[self.BATREC])[0]
        c._wr32(e + 0x24, 0x4242)                       # same address, another widget ID
        n = len(c.setmode_seen)
        self.step(c, 2)
        self.assertEqual(len(c.setmode_seen), n, "widget ID changed: dropped, not called")
        ws = self.built(c, cis=[i % len(SI_VT) for i in range(SI_TRK)], wid=0x20000)
        self.step(c, 10)
        self.assertEqual([c.wmode(w) for w in ws], [3] * SI_TRK, "dropped items freed their slots")

    def test_71_reverts_detected(self):
        c = self.on()
        a, b = self.built(c, cis=[self.SHUTTER, self.IRIS])
        self.step(c)
        c.uc.mem_write(a + 0x21, b"\x02")               # mode changed behind our hook
        c._wr32(a + 0x38, 2)
        c._wr32(b + 0x38, 2)                            # element shown again, mode still 3
        self.step(c)
        self.assertEqual((c.wmode(a), c.wvis(a)), (3, 0), "hidden again with Sony's setMode")
        self.assertEqual((c.wmode(b), c.wvis(b)), (3, 0),
                         "h9: setMode(3) on a mode-3 item does nothing, so Sony's mode first, then 3")
        self.assertEqual([m for w, m, _, _ in c.setmode_seen[-2:]], [2, 3], "Sony's own setMode, the mode it asked")
        c._wr32(b + 0x38, 2)                            # shown again a second time: left alone (once per item)
        n = len(c.setmode_seen)
        self.step(c, 40)
        self.assertEqual((len(c.setmode_seen), c.wvis(b)), (n, 1))
        si = self.si_lines(c)
        self.assertIn(f"hud_si_rv {(self.IRIS << 24) | (3 << 16) | 1:08x}", si)
        self.assertEqual(sum(x.startswith("hud_si_rv") for x in si), 1, "once per item")
        self.assertIn("hud_si_r 00010001", si)
        self.assertIn("hud_si_rh 00000001", si)

    def test_72_h3_status_classes_hidden_and_shown(self):
        """test h3: WB, record format, card remaining, creative style / PP, DRO, focus, STBY label, EcoMode."""
        WB, FOCUS, COLOR, DRO, REMAIN, QUALITY, STBY, ECO = 14, 15, 18, 19, 20, 21, 24, 47
        cis = [WB, FOCUS, COLOR, DRO, REMAIN, QUALITY, STBY, ECO]
        c = self.on()
        ws = self.built(c, cis=cis)
        self.step(c, 3)
        self.assertEqual([c.wmode(w) for w in ws], [3] * len(cis), "hidden with Sony's setMode(3)")
        self.assertEqual([c.wvis(w) for w in ws], [0] * len(cis), "element visible bit off")
        si = self.si_lines(c)
        cs = sum(1 << ci for ci in cis if ci < 32)
        cs2 = sum(1 << (ci - 32) for ci in cis if ci >= 32)
        self.assertIn(f"hud_si_cs {cs:08x}", si)
        self.assertIn(f"hud_si_cs2 {cs2:08x}", si)
        self.assertIn(f"hud_si_ch {cs:08x}", si)
        self.assertIn(f"hud_si_ch2 {cs2:08x}", si)
        c.set_cfg([0, 0, 0, 0, 1, 0])                       # Sony Info: Show
        c.call("hud_cfg", 0)
        self.assertEqual([c.wmode(w) for w in ws], [2] * len(cis), "Show: Sony's own mode back at once")
        self.assertEqual([c.wvis(w) for w in ws], [1] * len(cis))

    def test_73_nothing_over_playback_strip_only_in_movie_view(self):
        """test h3: during movie playback the plane stays see-through (no busy), so the view-status getters decide."""
        c = self.on()
        self.assertEqual(c.call("hud_tile_set", 1), 1)      # 1:1 guide on
        self.step(c, 2)
        c.gfx_events.clear()
        c.post_render()
        ev = strip_events(c)
        self.assertTrue(any(e[1] == COL_YELLOW for e in ev), "guide drawn")
        self.assertTrue(set(expo_rects(TestExposureInfo.LINE, 420, see=True)) <= set(ev), "strip drawn")
        self.assertIn("hud_allow 00000003", c.log)
        c.movie_view = 0                                    # not the movie rec view (photo mode)
        self.step(c, 2)
        c.gfx_events.clear()
        c.post_render()
        ev = strip_events(c)
        self.assertTrue(any(e[1] == COL_YELLOW for e in ev), "guide still drawn")
        self.assertFalse(set(expo_rects(TestExposureInfo.LINE, 420, see=True)) & set(ev), "no strip outside the movie view")
        self.assertIn("hud_allow 00000001", c.log)
        c.movie_view, c.pb_base = 1, 0x80                   # a playback view open
        self.step(c, 2)
        c.gfx_events.clear()
        c.post_render()
        self.assertEqual(strip_events(c), [], "nothing of ours over Playback")
        self.assertIn("hud_allow 00000000", c.log)
        c.pb_base = 0
        self.step(c, 2)
        c.gfx_events.clear()
        c.post_render()
        self.assertTrue(set(expo_rects(TestExposureInfo.LINE, 420, see=True)) <= set(strip_events(c)), "back after Playback")
        c = self.on(si_bad=("movst",))                     # getters not 4.04: as before
        c.pb_base = 0x80
        self.step(c, 2)
        c.gfx_events.clear()
        c.post_render()
        self.assertTrue(set(expo_rects(TestExposureInfo.LINE, 420, see=True)) <= set(strip_events(c)),
                        "getters unused; still transparent (no black strip)")
        self.assertEqual(c.si_calls["movst"] + c.si_calls["pbbase"], 0)

    # ---- test h4: Sony's widget tree walk ----

    def lcd(self, c, cis, top_wid=0x7000, mode=2):
        """The LCD's items: built before the mod loaded, so setMode never sees them. top -> group -> items, plus one
        widget of another class (0x8d0000) next to them and one item Sony hid itself."""
        top, grp = c.widget(0x8d1000, top_wid), c.widget(0x8d1000, top_wid + 1)
        items = [self.w(c, ci, wid=0x9000, mode=mode) for ci in cis]
        other = c.widget(0x8d0000, top_wid + 2, mode)
        own = self.w(c, self.AUDIO, wid=0xa000, mode=3)
        c.tree(top, [grp])
        c.tree(grp, items + [other, own])
        return top, items, other, own

    def test_74_walk_finds_items_setmode_never_saw(self):
        """h3 camera: the EVF went clean, the LCD kept its icons (their setMode ran before the mod loaded). h4 walks from a
        tracked item's top to all its siblings' items and hides the 48 classes the proven way."""
        WB, FOCUS = 14, 15
        c = self.on()
        evf_top = c.widget(0x8d1000, 0x6000)
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        c.tree(evf_top, [evf])
        lcd_top, items, other, own = self.lcd(c, [WB, self.ISO, FOCUS, self.SHUTTER])
        c.tree(0, [evf_top, lcd_top])                      # two top-level siblings
        self.assertEqual(c.set_mode(evf, 2), 2)            # only the EVF's item passes through setMode
        self.step(c, 6)
        self.assertEqual([c.wmode(w) for w in items], [3] * 4, "found by the walk and hidden with setMode(3)")
        self.assertEqual([c.wvis(w) for w in items], [0] * 4)
        self.assertEqual(c.wmode(evf), 3)
        self.assertEqual((c.wmode(other), c.wvis(other)), (2, 1), "other classes: counted, never touched")
        self.assertEqual(c.wmode(own), 3, "an item Sony hid itself stays as it is")
        self.assertNotIn(own, self.hidden_calls(c), "and is not tracked")
        st = [x for x in c.log if x.startswith("hud_st")]
        self.assertNotIn(f"hud_st_w {(1 << 16) | 10:08x}", st, "walk 1 added items: the screen isn't settled, no census")
        self.assertIn(f"hud_st_w {(2 << 16) | 10:08x}", st, "walk 2: 10 widgets (2 tops, 2 groups... all of them)")
        self.assertIn("hud_st_r 00000001", st, "one top list")
        self.assertIn(f"hud_st_a {4:08x}", st, "4 items added by the walk")
        self.assertIn(f"hud_st {(SI_VT[WB] << 8) | 0x10:08x}", st, "census: WB, 1 item, hidden by then")
        self.assertIn(f"hud_st {(0x8d1000 << 8) | 0x33:08x}", st, "census: the tops and the group")
        self.assertIn(f"hud_st {(SI_VT[self.SHUTTER] << 8) | 0x20:08x}", st, "after the hide: none visible")
        self.step(c, 18)                                    # more walks: the same census, not logged again
        st = [x for x in c.log if x.startswith("hud_st")]
        self.assertEqual(sum(x.startswith("hud_st_w") for x in st), 1)
        self.assertIn(f"hud_st {(0x8d0000 << 8) | 0x11:08x}", st, "the other class still visible")
        self.assertIn(f"hud_st {(SI_VT[self.AUDIO] << 8) | 0x10:08x}", st, "Sony's own hidden item: 1, not visible")
        self.assertIn("hud_si_fp 00000007", c.log)
        c.set_cfg([0, 0, 0, 0, 1, 0])                       # Sony Info: Show
        c.call("hud_cfg", 0)
        self.assertEqual([c.wmode(w) for w in items], [2] * 4, "Show: the mode each had when found")
        self.assertEqual([c.wvis(w) for w in items], [1] * 4)
        self.assertEqual(c.wmode(own), 3)

    def test_75_walk_paced_gated_and_census_logged_a_few_times(self):
        """h6: a walk at every step (camera h5: DISP showed Sony's full screen until the next once-a-second walk),
        200 ms apart only after a slow walk; census only when settled, ST_DUMPS times, 500 ms apart."""
        c = self.on()
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        lcd_top, items, other, _ = self.lcd(c, [self.ISO])
        c.tree(0, [evf, lcd_top])
        c.set_mode(evf, 2)
        n0 = c.si_calls["tw"]
        for k in range(5):
            self.step(c, 1)
            self.assertGreater(c.si_calls["tw"], n0, f"a walk at step {k + 1}")
            n0 = c.si_calls["tw"]
        new = self.w(c, 15, wid=0x9900, mode=2)             # DISP: a new item (focus mode)
        c.tree(other, [new])
        self.step(c, 1)
        self.assertEqual(c.wmode(new), 3, "a new screen's item is hidden at the very next step")
        self.assertEqual(sum(x.startswith("hud_st_w") for x in c.log), 1, "one census so far (the screen settled)")
        c.clock_tick = 5                                    # walks of 5 ms: the next one waits 200 ms
        self.step(c, 1)
        n1 = c.si_calls["tw"]
        self.step(c, 2)                                     # 2 x 60 ms (+ the clock reads): under 200 ms
        self.assertEqual(c.si_calls["tw"], n1, "after a slow walk: no walk for 200 ms")
        self.step(c, 2)
        self.assertGreater(c.si_calls["tw"], n1, "then walks again")
        c.clock_tick = 0
        for k in range(8):                                  # the screen changes 8 times: at most ST_DUMPS (6) logged
            c.tree(other, [c.widget(0x8d2000 + 8 * k, 0x7800 + k)])
            self.step(c, 12)
        self.assertEqual(sum(x.startswith("hud_st_w") for x in c.log), 6, "ST_DUMPS")
        c = self.on()                                       # while a census is being logged, walks still hide
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        lcd_top, items, other, _ = self.lcd(c, [self.ISO])
        c.tree(other, [c.widget(0x8e0000 + 8 * k, 0x8000 + k) for k in range(60)])   # 60 more kinds: 3 steps of lines
        c.tree(0, [evf, lcd_top])
        c.set_mode(evf, 2)
        self.step(c, 2)                                     # walk 1 adds the LCD's ISO item; walk 2 settled
        n_lines = lambda: sum(x.startswith(("hud_st ", "hud_stx")) for x in c.log)
        self.assertEqual(n_lines(), 24, "census started: ST_DUMP_N lines this step, more to come")
        late = self.w(c, self.ISO, wid=0x9a00, mode=2)
        c.tree(other, [late])
        self.step(c, 1)
        self.assertEqual(n_lines(), 48, "still being written")
        self.assertEqual(c.wmode(late), 3, "hidden at once all the same")
        self.step(c, 30)
        self.assertEqual(sum(x.startswith("hud_st_w") for x in c.log), 2, "the next settled census once logged")
        c.movie_view = 0                                    # Hide doesn't apply (photo mode): no walk
        self.step(c, 2)
        n2 = c.si_calls["tw"]
        self.step(c, 40)
        self.assertEqual(c.si_calls["tw"], n2, "no walk outside the movie view")
        self.assertEqual(c.wmode(items[0]), 2, "and shown again there")
        c = self.on(si_bad=("tw",))                         # tree functions not 4.04: no walk
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        lcd_top, items, _, _ = self.lcd(c, [self.ISO])
        c.tree(0, [evf, lcd_top])
        c.set_mode(evf, 2)
        self.step(c, 40)
        self.assertEqual(c.si_calls["tw"], 0)
        self.assertEqual(c.wmode(items[0]), 2, "not found, not hidden")
        self.assertEqual(c.wmode(evf), 3, "setMode-tracked items still hidden (h3 behaviour)")
        self.assertFalse([x for x in c.log if x.startswith("hud_st")])
        c = self.on()                                       # nothing tracked yet: nothing to start from
        self.step(c, 40)
        self.assertEqual(c.si_calls["tw"], 0)

    def test_76_walk_bounded(self):
        """At most ST_NODE_MAX widgets and ST_DEPTH levels per walk, ST_VT_MAX census classes; all three noted."""
        c = self.on()
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        row = [c.widget(0x8e0000 + 8 * k, 0x20000 + k) for k in range(ST_NODE_MAX + 200)]
        deep = [c.widget(0x8d3000, 0x30000 + k) for k in range(ST_DEPTH + 6)]
        for a, b in zip(deep, deep[1:]):
            c.tree(a, [b])
        hid = self.w(c, self.ISO, wid=0x40000)              # under the deepest level: out of reach
        c.tree(deep[-1], [hid])
        c.tree(0, [evf, deep[0]] + row)
        c.set_mode(evf, 2)
        for _ in range(2):                                  # a 1024-widget walk: more than one step's usual budget
            c.now_ms += 60
            c.call("hud_step", c.now_ms, count=2000000)
        st = [x for x in c.log if x.startswith("hud_st")]
        self.assertIn(f"hud_st_w {(1 << 16) | ST_NODE_MAX:08x}", st, "stopped at ST_NODE_MAX widgets")
        self.assertIn("hud_st_b 00000007", st, "cut short: widgets, depth, census full")
        self.assertEqual(c.wmode(hid), 1, "beyond ST_DEPTH: not reached, left in its mode")
        self.step(c, 8)
        n = sum(x.startswith(("hud_st ", "hud_stx")) for x in c.log)
        self.assertEqual(n, ST_VT_MAX, "census: ST_VT_MAX classes logged, ST_DUMP_N per step")
        self.assertTrue(any(x.startswith("hud_st_ms") for x in c.log), "walk time logged")

    # ---- test h5: 22 more classes, the walk skips what Sony doesn't draw ----

    def test_77_h5_classes_hidden_masks_in_three_words(self):
        """test h4 camera: PP, Picture Effect, remote / card / AF / SteadyShot icons stayed. Now classes 48..69."""
        PP, ART, REMOTE, STEADY, LAST = 48, 49, 50, 56, 69
        cis = [PP, ART, REMOTE, STEADY, LAST, 14]
        c = self.on()
        ws = self.built(c, cis=cis)
        self.step(c, 3)
        self.assertEqual([c.wmode(w) for w in ws], [3] * len(cis))
        self.assertEqual([c.wvis(w) for w in ws], [0] * len(cis))
        si = self.si_lines(c)
        m = sum(1 << ci for ci in cis)
        for k, tag in enumerate(("", "2", "3")):
            word = (m >> (32 * k)) & 0xffffffff
            if word:
                self.assertIn(f"hud_si_cs{tag} {word:08x}", si)
                self.assertIn(f"hud_si_ch{tag} {word:08x}", si)
        self.assertTrue(any(x.startswith("hud_si_ob ") for x in c.log), "getParent's address logged at ON")
        self.assertIn(f"hud_si_ob {OBJ_GETPARENT | 1:08x}", c.log)
        c.set_cfg([0, 0, 0, 0, 1, 0])
        c.call("hud_cfg", 0)
        self.assertEqual([c.wmode(w) for w in ws], [2] * len(cis), "Show: back")

    def test_78_walk_skips_what_sony_doesnt_draw(self):
        """A viewUnified2 item whose visible bit is 0: its children are not drawn and not visited. An item of another
        library is always entered. The census counts an item as visible only if everything above it is."""
        c = self.on()
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        shown = c.widget(0x8b7310, 0x7100)                 # ManageShootingInfo on screen
        off = c.widget(0x8b7310, 0x7200, mode=3)           # ... another one Sony doesn't draw (other screen)
        lib = c.widget(0, 0x7300)                          # an item of another library, flags 0
        c._wr32(lib, 0x50ff0000)                           # vptr outside viewUnified2
        c._wr32(lib + 0x38, 0)
        a = self.w(c, 14, wid=0x8000, mode=2)              # WB, on screen
        b = self.w(c, 15, wid=0x8000, mode=2)              # focus, under the item Sony doesn't draw
        d = self.w(c, 16, wid=0x8000, mode=2)              # AF area, under the other library's item
        c.tree(shown, [a])
        c.tree(off, [b])
        c.tree(lib, [d])
        c.tree(0, [evf, shown, off, lib])
        c.set_mode(evf, 2)
        n0 = c.si_calls["tw"]
        self.step(c, 4)
        self.assertEqual(c.wmode(a), 3, "on screen: hidden")
        self.assertEqual(c.wmode(b), 2, "below an item Sony doesn't draw: not visited, left alone")
        self.assertEqual(c.wmode(d), 3, "below another library's item: visited and hidden")
        st = [x for x in c.log if x.startswith("hud_st")]
        self.assertIn("hud_st_p 00000004", st, "settled census (walk 2): 4 items Sony doesn't draw not entered: the "
                                              "other screen's container and the three items hidden by then")
        self.assertIn(f"hud_st_w {(2 << 16) | 6:08x}", st, "6 items visited (not b)")
        self.assertIn(f"hud_st {(0x8b7310 << 8) | 0x21:08x}", st, "2 containers, 1 drawn")
        self.assertIn(f"hud_st {(SI_VT[16] << 8) | 0x10:08x}", st, "AF area: hidden")
        self.assertIn("hud_stx 50ff0000", st)
        self.assertIn(f"hud_stn {(1 << 16) | 0:08x}", st)

    # ---- test h6: what is still on screen, with its parents ----

    def test_79_items_still_on_screen_logged_with_parents(self):
        """Settled census: then each item on screen that is not one of ours, not a container and not a top, with its
        widget ID and parents (to find camera h5's 0:00)."""
        c = self.on()
        evf = self.w(c, self.SHUTTER, wid=0x6100)
        msi = c.widget(0x8b7310, 0x7100)                   # ManageShootingInfo: a container, not listed
        grp = c.widget(0x8dc570, 0x7110)                   # PAS_ManageChild: container
        lab = c.widget(0x8d0eb0, 0x7120)                   # PAS_LabelFixedFont on screen: listed
        c.place(lab, 24.75, 441.5, 60.0, 20.0)             # h8: with its place on screen and its size
        hid = c.widget(0x8d68d0, 0x7130, mode=3)           # PAS_LabelCustom Sony doesn't draw: not listed
        lm = c.widget(0, 0x7140)                           # a libObj LayoutMaster (container): not listed
        c._wr32(lm, LIVE_OBJ + 0x1248268)
        gl = c.widget(0, 0x7150)                           # a libObj GEN_Label under it: listed, no widget ID read
        c._wr32(gl, LIVE_OBJ + 0x121d5d0)
        rt = self.w(c, 7, wid=0x7160, mode=2)              # LabelMovieRecTime: ours, hidden, not listed
        c.tree(grp, [lab, hid, rt])
        c.tree(msi, [grp])
        c.tree(lm, [gl])
        c.tree(0, [evf, msi, lm])
        c.set_mode(evf, 2)
        self.step(c, 12)
        sv = [x for x in c.log if x.startswith("hud_sv")]
        fw = lambda v: struct.unpack("<I", struct.pack("<f", v))[0]
        self.assertEqual(sv, [f"hud_sv {0x8d0eb0:08x}", "hud_svw 00007120", f"hud_svp {0x8dc570:08x}",
                              "hud_svpw 00007110", f"hud_svq {0x8b7310:08x}",
                              f"hud_svx {(24 << 16) | 441:08x}", f"hud_svs {fw(60.0):08x}", f"hud_svt {fw(20.0):08x}",
                              f"hud_sv {LIVE_OBJ + 0x121d5d0:08x}", "hud_svw 00000000",
                              f"hud_svp {LIVE_OBJ + 0x1248268:08x}", "hud_svpw 00000000", "hud_svq 00000000",
                              "hud_svx 00000000", "hud_svs 00000000", "hud_svt 00000000"])
        self.assertEqual(c.wmode(rt), 3)
        log = c.log
        self.assertLess(max(i for i, x in enumerate(log) if x.startswith(("hud_st ", "hud_stx"))),
                        log.index(sv[0]), "after the census lines")

    def test_81_leftover_0_00_hidden_by_its_place(self):
        """h7: the 0:00 (camera h6: the only item still drawn, a PAS_LabelFixedFont right on a libObj LayoutMaster under a
        WidgetNode) is hidden once it has stayed 2 walks and 250 ms with no Sony menu on the plane; Sony's setMode
        keeps it hidden; Show gives it back. A busy plane, two such labels, or another parent: never."""
        def scene(c, n_lab=1, base=0x7000):
            evf = self.w(c, self.SHUTTER, wid=base + 0x100)
            wn = c.widget(0, base)
            c._wr32(wn, LIVE_OBJ + 0x121d200)
            lms, labs = [], []
            for i in range(n_lab):
                lm = c.widget(0, base + 0x10 + i)
                c._wr32(lm, LIVE_OBJ + 0x1248268)
                ico = c.widget(0x8cded0, base + 0x20 + i)          # a sibling on the same layout (PAS_Icon)
                lab = c.widget(0x8d0eb0, base + 0x30 + i)          # the 0:00
                c.place(lab, 30.0, -2.5, 48.0, 18.0)
                c.tree(lm, [ico, lab])
                lms.append(lm)
                labs.append(lab)
            grp = c.widget(0x8dc570, base + 0x40)                  # PAS_ManageChild
            other = c.widget(0x8d0eb0, base + 0x50)                # same label kind, another parent
            c.tree(grp, [other])
            c.tree(wn, lms)
            c.tree(0, [evf, wn, grp])
            c.set_mode(evf, 2)
            return labs, other

        c = self.on()
        (lab,), other = scene(c)
        self.step(c, 3)
        self.assertEqual(c.wmode(lab), 1, "not yet: 2 walks and 250 ms first")
        self.step(c, 3)
        self.assertEqual((c.wmode(lab), c.wvis(lab)), (3, 0), "hidden with Sony's own setMode(3)")
        self.assertEqual(c.wmode(other), 1, "the same kind under another parent: untouched")
        sl = [x for x in c.log if x.startswith("hud_si_l")]
        fw = lambda v: struct.unpack("<I", struct.pack("<f", v))[0]
        self.assertTrue(sl[0].startswith("hud_si_l ") and sl[0].endswith("7030"), sl)
        self.assertEqual(sl[1:], [f"hud_si_lx {(30 << 16) | 0xfffe:08x}", f"hud_si_ls {fw(48.0):08x}",
                                  f"hud_si_lt {fw(18.0):08x}", f"hud_si_lp {0x8cded0:08x}", f"hud_si_lq {0x8d0eb0:08x}"])
        self.assertEqual(c.set_mode(lab, 1), 3, "Sony shows it again: it stays hidden")
        self.assertEqual(c.set_mode(other, 2), 2, "an untracked label: Sony's mode passes through")
        c.set_cfg([0, 0, 0, 0, 1, 0])
        c.call("hud_cfg", 0)
        self.assertEqual((c.wmode(lab), c.wvis(lab)), (1, 1), "Show: Sony's mode back")
        c.set_cfg([0, 0, 0, 0, 1, 1])
        c.call("hud_cfg", 0)
        self.assertEqual(c.wmode(lab), 3, "Hide again: the tracked label hides at once")
        c.call("hud_life", 0)
        self.assertEqual(c.wmode(lab), 1, "HUD OFF: back")

        c = self.on()                                              # a Sony menu on the plane: never
        (lab,), _ = scene(c)
        c.set_osd_opaque(True)
        self.step(c, 10)
        self.assertEqual(c.wmode(lab), 1)
        c.set_osd_opaque(False)
        self.step(c, 2)
        self.assertEqual(c.wmode(lab), 1, "the wait starts again after the menu")
        self.step(c, 5)
        self.assertEqual(c.wmode(lab), 3)

        c = self.on()                                              # two such labels: neither, logged once
        labs, _ = scene(c, n_lab=2)
        self.step(c, 10)
        self.assertEqual([c.wmode(x) for x in labs], [1, 1])
        self.assertEqual([x for x in c.log if x.startswith("hud_si_l")], ["hud_si_l2 00000002"])

        c = self.on()                                              # destroyed and rebuilt (DISP): the new one hides too
        (lab,), _ = scene(c)
        self.step(c, 6)
        self.assertEqual(c.wmode(lab), 3)
        c.destroy(lab)
        (lab2,), _ = scene(c, base=0x8000)
        self.step(c, 1)
        self.assertEqual(c.wmode(lab2), 3, "h9: at the hidden one's place and size: at the first walk")
        c.now_ms += 2000                                           # Sony Info lines: at most every 2 s
        self.step(c, 6)
        self.assertEqual(sum(1 for x in c.log if x.startswith("hud_si_l ")), 1, "the full rule ran once")
        self.assertIn("hud_si_lf 00000001", c.log)
        self.assertEqual(sum(1 for x in c.log if x.startswith("hud_si_lp")), 1, "parent's children: first one only")

    def test_83_second_0_00_label_kind(self):
        """h8: camera h7 hid the TC/UB group's PAS_LabelFixedFont and a 0:00 stayed; the one label still drawn was a
        PAS_LabelCustom right on a libObj LayoutMaster under a WidgetNode. Same rules, its own candidate state and log
        lines (hud_si_m...). Both kinds on one screen: both hidden. Under another parent, or two of them: never."""
        fw = lambda v: struct.unpack("<I", struct.pack("<f", v))[0]

        def scene(c, kinds=(0x8d68d0,), n=1, base=0x9000):
            evf = self.w(c, self.SHUTTER, wid=base + 0x100)
            wn = c.widget(0, base)
            c._wr32(wn, LIVE_OBJ + 0x121d200)
            lms, labs = [], []
            for i in range(n):
                lm = c.widget(0, base + 0x10 + i)
                c._wr32(lm, LIVE_OBJ + 0x1248268)
                ico = c.widget(0x8cded0, base + 0x20 + i)          # PAS_Icon beside it
                kids = [ico]
                for j, vt in enumerate(kinds):
                    lab = c.widget(vt, base + 0x30 + 0x10 * j + i)
                    c.place(lab, 22.0 + 100 * j, 446.0, 40.0, 16.0)
                    kids.append(lab)
                    labs.append(lab)
                c.tree(lm, kids)
                lms.append(lm)
            grp = c.widget(0x8dc570, base + 0x40)                  # PAS_ManageChild
            other = c.widget(0x8d68d0, base + 0x50)                # same kind, another parent
            c.tree(grp, [other])
            c.tree(wn, lms)
            c.tree(0, [evf, wn, grp])
            c.set_mode(evf, 2)
            return labs, other

        c = self.on()
        (lab,), other = scene(c)
        self.step(c, 3)
        self.assertEqual(c.wmode(lab), 1, "not yet: 2 walks and 250 ms first")
        self.step(c, 3)
        self.assertEqual((c.wmode(lab), c.wvis(lab)), (3, 0), "hidden with Sony's own setMode(3)")
        self.assertEqual(c.wmode(other), 1, "the same kind under another parent: untouched")
        sm = [x for x in c.log if x.startswith("hud_si_m")]
        self.assertTrue(sm[0].startswith("hud_si_m ") and sm[0].endswith("9030"), sm)
        self.assertEqual(sm[1:], [f"hud_si_mx {(22 << 16) | 446:08x}", f"hud_si_ms {fw(40.0):08x}",
                                  f"hud_si_mt {fw(16.0):08x}", f"hud_si_mp {0x8cded0:08x}", f"hud_si_mq {0x8d68d0:08x}"])
        self.assertFalse([x for x in c.log if x.startswith("hud_si_l")], "the h7 kind's lines stay its own")
        self.assertEqual(c.set_mode(lab, 1), 3, "Sony shows it again: it stays hidden")
        self.assertEqual(c.set_mode(other, 2), 2, "an untracked label: Sony's mode passes through")
        c.set_cfg([0, 0, 0, 0, 1, 0])
        c.call("hud_cfg", 0)
        self.assertEqual((c.wmode(lab), c.wvis(lab)), (1, 1), "Show: Sony's mode back")
        c.set_cfg([0, 0, 0, 0, 1, 1])
        c.call("hud_cfg", 0)
        self.assertEqual(c.wmode(lab), 3, "Hide again: at once")
        c.call("hud_life", 0)
        self.assertEqual(c.wmode(lab), 1, "HUD OFF: back")

        c = self.on()                                              # both kinds on one layout: both
        labs, _ = scene(c, kinds=(0x8d0eb0, 0x8d68d0))
        self.step(c, 6)
        self.assertEqual([c.wmode(x) for x in labs], [3, 3])
        self.assertEqual(sum(1 for x in c.log if x.startswith(("hud_si_l ", "hud_si_m "))), 2)

        c = self.on()                                              # two PAS_LabelCustom on layouts: neither
        labs, _ = scene(c, n=2)
        self.step(c, 10)
        self.assertEqual([c.wmode(x) for x in labs], [1, 1])
        self.assertEqual([x for x in c.log if x.startswith("hud_si_m")], ["hud_si_m2 00000002"])

        c = self.on()                                              # a Sony menu on the plane: never
        (lab,), _ = scene(c)
        c.set_osd_opaque(True)
        self.step(c, 10)
        self.assertEqual(c.wmode(lab), 1)

    ST_OFF = 16 + 256 + 2304                            # struct si_tree in the BSS (cinema_sonyinfo.inc.h)

    def walks(self, c):
        return struct.unpack("<I", c.uc.mem_read(c.bss + self.ST_OFF, 4))[0]

    def test_84_new_screen_hidden_before_sony_draws(self):
        """h9: camera h8: after DISP Sony's new screen showed for a moment: its items were hidden by hud_step, after the
        render that drew them. Now the render entry hides what the hooks just recorded, before Sony reads its dirty
        area, and asks a whole-screen repaint. Only when a hook saw something new; never with Show or without the
        count."""
        c = self.on()
        old = self.built(c, cis=[self.SHUTTER, self.IRIS])
        self.step(c, 2)
        self.assertEqual([c.wmode(w) for w in old], [3, 3])
        c.now_ms += 1000
        c.render(dirty=True)                                    # postRender: hud_step at this time
        w0, sm0 = self.walks(c), len(c.setmode_seen)
        for t in (5, 10, 15):                                   # nothing new: no walk, no setMode, no repaint
            c.now_ms += 5
            self.assertFalse(c.render())
        self.assertEqual((self.walks(c), len(c.setmode_seen)), (w0, sm0))
        # DISP: Sony destroys the old screen and builds the new one (setMode 2 on each new item)
        for w in old:
            c.destroy(w)
        new = self.built(c, cis=[self.SHUTTER, self.IRIS, self.ISO], wid=0x2000)
        evf = c.widget(0x8b7310, 0x2100)                        # their top (ManageShootingInfo)
        c.tree(evf, new)
        c.tree(0, [evf])
        self.assertEqual([c.wmode(w) for w in new], [2, 2, 2], "the build is left as Sony makes it")
        c.now_ms += 10                                          # our hud_step ran 25 ms ago: not in this postRender
        n = c.full_repaints
        self.assertTrue(c.render(), "the hook set Sony's count: the whole screen is drawn this render")
        self.assertEqual(([c.wmode(w) for w in new], [c.wvis(w) for w in new]), ([3, 3, 3], [0, 0, 0]),
                         "hidden at the render entry, before Sony drew them")
        self.assertEqual(c.full_repaints, n + 1)
        self.assertEqual(self.walks(c), w0 + 1, "one quiet walk")
        c.now_ms += 5
        self.assertFalse(c.render(), "done: nothing more asked")
        self.step(c)
        self.assertIn("hud_si", " ".join(c.log))
        c.now_ms += 11000                                       # the 10 s log window: passes << 16 | items hidden
        c.render(dirty=True)
        self.assertIn(f"hud_rh_p {(1 << 16) | 3:08x}", c.log)
        # Show: recorded, not hidden
        c = self.on(cfg=(0, 0, 0, 0, 1, 0))
        ws = self.built(c, cis=[self.SHUTTER, self.ISO])
        c.now_ms += 10
        c.render()
        self.assertEqual([c.wmode(w) for w in ws], [2, 2])
        # without Sony's count (its reader not matched): the render hook does nothing, hud_step hides as before
        c = self.on(pend_fp=False)
        ws = self.built(c, cis=[self.SHUTTER, self.ISO])
        c.now_ms += 10
        self.assertFalse(c.render(), "no count set, nothing of Sony's dirty: no draw")
        self.assertEqual([c.wmode(w) for w in ws], [2, 2])
        self.step(c)
        self.assertEqual([c.wmode(w) for w in ws], [3, 3])

    def test_85_0_00_hidden_at_once_at_its_place(self):
        """h9: on a new screen the 0:00 label (same kind, same place and size as the one the full rule hid) is tracked
        by the render entry's quiet walk and hidden before Sony draws it. Another place: the full rule (2 walks,
        250 ms), which then remembers the new place. A Sony menu on the plane: never at once."""
        def scene(c, base, x=30.0, y=-2.5):
            evf = self.w(c, self.SHUTTER, wid=base + 0x100)
            wn = c.widget(0, base)
            c._wr32(wn, LIVE_OBJ + 0x121d200)
            lm = c.widget(0, base + 0x10)
            c._wr32(lm, LIVE_OBJ + 0x1248268)
            ico = c.widget(0x8cded0, base + 0x20)
            lab = c.widget(0x8d0eb0, base + 0x30)
            c.place(lab, x, y, 48.0, 18.0)
            c.tree(lm, [ico, lab])
            c.tree(wn, [lm])
            c.tree(0, [evf, wn])
            c.set_mode(evf, 2)
            return evf, lab

        c = self.on()
        evf, lab = scene(c, 0x7000)
        self.step(c, 6)
        self.assertEqual(c.wmode(lab), 3, "the first one: by the full rule")
        c.now_ms += 1000
        c.render(dirty=True)
        for i, base in enumerate((0x8000, 0x9000)):            # DISP twice: hidden at the render entry each time
            c.destroy(evf)
            c.destroy(lab)
            evf, lab = scene(c, base)
            c.now_ms += 10
            self.assertTrue(c.render())
            self.assertEqual((c.wmode(evf), c.wmode(lab), c.wvis(lab)), (3, 3, 0), f"screen {i + 2}")
            c.now_ms += 1000
            c.render(dirty=True)
        c.now_ms += 2000
        self.step(c)
        self.assertIn("hud_si_lf 00000002", c.log)
        self.assertEqual(sum(1 for x in c.log if x.startswith("hud_si_l ")), 1)
        c.destroy(evf)                                          # another place: not at once
        c.destroy(lab)
        evf, lab = scene(c, 0xa000, x=400.0, y=60.0)
        c.now_ms += 10
        c.render()
        self.assertEqual((c.wmode(evf), c.wmode(lab)), (3, 1), "the item hidden, the label not yet")
        self.step(c, 6)
        self.assertEqual(c.wmode(lab), 3, "then by the full rule")
        self.assertEqual(sum(1 for x in c.log if x.startswith("hud_si_l ")), 2)
        c.destroy(evf)                                          # ... which remembers the new place
        c.destroy(lab)
        evf, lab = scene(c, 0xb000, x=400.0, y=60.0)
        c.now_ms += 1000
        c.render(dirty=True)
        self.assertEqual(c.wmode(lab), 3)
        c.set_osd_opaque(True)                                  # a Sony menu on the plane: never at once
        self.step(c, 2)
        c.destroy(evf)
        c.destroy(lab)
        evf, lab = scene(c, 0xc000, x=400.0, y=60.0)
        c.now_ms += 10
        c.render(dirty=True)
        self.step(c, 3)
        self.assertEqual(c.wmode(lab), 1)


class TestHdmi4K(unittest.TestCase):
    """h12 HDMI 4K Info+Face (cinema_hdmi.inc.h): klauckter's three patches, with readback, rollback and R-X pages."""
    ON = [2, 0, 0, 0, 0, 0, 1]
    OFF = [2, 0, 0, 0, 0, 0, 0]

    def changed(self):
        return sorted(a + k for (a, _, _, _), st, tg in zip(HDMI_SITES, HDMI_STOCK, HDMI_TGT)
                      for k in range(0, len(st), 2) if st[k:k + 2] != tg[k:k + 2])

    @staticmethod
    def diff(before, after):
        """Halfword addresses that differ between two snapshots of the two HDMI pages."""
        return sorted(pg + k for (pg, _, _), b, a in zip(HDMI_PAGES, before, after)
                      for k in range(0, 0x1000, 2) if b[k:k + 2] != a[k:k + 2])

    def test_60_menu_relocs_default_off(self):
        c = Cam(cfg=self.OFF)
        want_def = 2 if HDINFO else 0
        self.assertEqual(c.submenu()[3][6], ("HDMI 4K Info+Face", want_def, ["Off", "On"] + (["Both Screens"] if HDINFO else ["Keep Screen"] if DSCREEN else [])),
                         "Both Screens default 2 in clean/hdinfo build; else Off")
        base = SYMS["symbols"]["hud_hdmi_api"]
        rel = {off: (lib, old) for off, lib, old in c.relocs}
        self.assertEqual([rel.get(base + 4 * i) for i in range(3)],
                         [("viewUnified2.so", REF_VU + 0x2d2b3c), ("viewUnified2.so", REF_VU + 0x2d2b88),
                          ("libObj.so", REF_OBJ + 0xb49444)], "the three sites, relocated (data: no Thumb bit)")
        self.assertEqual([len(b) for b in HDMI_STOCK], [76, 10, 32])
        self.assertEqual(len(self.changed()), 40, "38 + 1 + 1 halfwords differ")
        before = c.hdmi_pages()
        c.call("hud_life", 1)
        c.call("hud_cfg", 2)
        self.assertEqual(c.hdmi_pages(), before, "Off: nothing changes")
        self.assertEqual((c.mprots, c.hdmi_flushes()), ([], []))
        self.assertTrue(any(x.startswith("hud_on 00") for x in c.log), c.log)

    def test_61_on_off_changes_only_the_sites(self):
        c = Cam(cfg=self.OFF)
        c.call("hud_life", 1)
        before = c.hdmi_pages()
        c.set_cfg(self.ON)
        c.call("hud_cfg", 2)
        self.assertEqual(c.hdmi_read(), HDMI_TGT)
        self.assertEqual(self.diff(before, c.hdmi_pages()), self.changed(), "only the 40 patched halfwords change")
        vu, ob = HDMI_PAGES[0][0], HDMI_PAGES[1][0]
        self.assertEqual(c.mprots, [(vu, 0x1000, 7), (vu, 0x1000, 7), (ob, 0x1000, 7),
                                    (vu, 0x1000, 5), (vu, 0x1000, 5), (ob, 0x1000, 5)],
                         "every page opened before the first write, back to R-X after")
        self.assertEqual(c.hdmi_flushes(), [(a, a + len(t)) for (a, _, _, _), t in zip(HDMI_SITES, HDMI_TGT)])
        self.assertEqual(c.bad_mprot, [])
        self.assertIn("hud_hdmi_on 0000002a", c.log)
        self.assertIn("hud_cfg 00120200", c.log, "the item in the option log (bits 20..23)")
        n_mp, n_fl = len(c.mprots), len(c.flushes)
        c.set_cfg([1, 0, 0, 0, 0, 0, 1])                  # another item changes: nothing to do here
        c.call("hud_cfg", 2)
        self.assertEqual((len(c.mprots), len(c.flushes)), (n_mp, n_fl))
        c.set_cfg(self.OFF)
        c.call("hud_cfg", 2)
        self.assertEqual(c.hdmi_pages(), before, "Off: Sony's pages exactly as before")
        self.assertIn("hud_hdmi_off 00000015", c.log)
        self.assertEqual(c.mprots[-3:], [(vu, 0x1000, 5), (vu, 0x1000, 5), (ob, 0x1000, 5)])

    def test_62_hud_off_restores_on_reapplies(self):
        c = Cam(cfg=self.ON)
        before = c.hdmi_pages()
        c.call("hud_life", 1)                              # left On: applied at ON
        self.assertEqual(c.hdmi_read(), HDMI_TGT)
        c.call("hud_life", 0)
        self.assertEqual(c.hdmi_pages(), before, "Cinema HUD OFF puts Sony's bytes back")
        self.assertIn("hud_hdmi_off 00000015", c.log)
        c.call("hud_life", 1)
        self.assertEqual(c.hdmi_read(), HDMI_TGT)
        self.assertEqual(c.bad_mprot, [])

    def test_63_fails_closed_on_unexpected_bytes(self):
        for label, spoil in (("one other byte in the libObj site",
                              lambda st: (st[0], st[1], st[2][:12] + b"\x00" + st[2][13:])),
                             ("a mix: site 0 patched, the rest stock", lambda st: (HDMI_TGT[0], st[1], st[2]))):
            c = Cam(cfg=self.OFF)
            c.hdmi_put(spoil(HDMI_STOCK))
            before = c.hdmi_pages()
            c.call("hud_life", 1)
            c.set_cfg(self.ON)
            c.call("hud_cfg", 2)
            self.assertEqual(c.hdmi_pages(), before, label)
            self.assertEqual((c.mprots, c.hdmi_flushes()), ([], []), label)
            self.assertTrue(any(x.startswith("hud_hdmi_bad ") for x in c.log), (label, c.log))
            c.set_cfg(self.OFF)
            c.call("hud_cfg", 2)
            c.call("hud_life", 0)
            self.assertEqual((c.mprots, c.hdmi_pages()), ([], before), label + ": Off writes nothing either")

    def test_64_leaves_someone_elses_patch_alone(self):
        c = Cam(cfg=self.OFF)
        c.hdmi_put(HDMI_TGT)                               # e.g. Hdmi4K8.mod itself, in another slot
        before = c.hdmi_pages()
        c.call("hud_life", 1)
        c.set_cfg(self.ON)
        c.call("hud_cfg", 2)
        self.assertIn("hud_hdmi_other 0000002a", c.log)
        c.set_cfg(self.OFF)
        c.call("hud_cfg", 2)
        c.call("hud_life", 0)
        self.assertEqual(c.hdmi_pages(), before, "not ours: never restored by Cinema HUD")
        self.assertEqual(c.mprots, [])

    def test_65_mprotect_refused_writes_nothing(self):
        c = Cam(cfg=self.OFF)
        vu, ob = HDMI_PAGES[0][0], HDMI_PAGES[1][0]
        c.mprot_fail = ob
        before = c.hdmi_pages()
        c.call("hud_life", 1)
        c.set_cfg(self.ON)
        c.call("hud_cfg", 2)
        self.assertEqual(c.hdmi_pages(), before)
        self.assertEqual(c.mprots, [(vu, 0x1000, 7), (vu, 0x1000, 7), (ob, 0x1000, 7), (vu, 0x1000, 5), (vu, 0x1000, 5)],
                         "the pages opened so far go back to R-X")
        self.assertIn("hud_hdmi_mprot 00000002", c.log)
        c.mprot_fail = None
        c.set_cfg(self.OFF)
        c.call("hud_cfg", 2)
        c.set_cfg(self.ON)
        c.call("hud_cfg", 2)
        self.assertEqual(c.hdmi_read(), HDMI_TGT, "a later try works")

    def test_66_readback_mismatch_rolls_back(self):
        c = Cam(cfg=self.OFF)
        a0 = HDMI_SITES[0][0]
        c.flush_spoil = (a0, struct.unpack_from("<H", HDMI_STOCK[0], 0)[0])   # site 0's first halfword did not stick
        before = c.hdmi_pages()
        c.call("hud_life", 1)
        c.set_cfg(self.ON)
        c.call("hud_cfg", 2)
        self.assertEqual(c.hdmi_pages(), before, "rolled back to Sony's bytes")
        self.assertIn("hud_hdmi_rollback 00002815", c.log, "after write: sites 1 and 2 patched; after rollback: stock")
        self.assertFalse(any(x.startswith("hud_hdmi_on") for x in c.log))
        self.assertEqual(c.mprots[-3:], [(HDMI_PAGES[0][0], 0x1000, 5)] * 2 + [(HDMI_PAGES[1][0], 0x1000, 5)])
        c.call("hud_life", 0)
        self.assertEqual(c.hdmi_pages(), before)
        c.set_cfg(self.ON)
        c.call("hud_life", 1)
        self.assertEqual(c.hdmi_read(), HDMI_TGT, "the next try works")

class TestFocusFrame(unittest.TestCase):
    """h13 Focus Frame (cinema_ffc.inc.h): Sony's idle AF frame yellow, 28 halfwords of one av-cam RAM page."""
    STOCK = [2, 0, 0, 0, 0, 0, 0, 0]
    YELLOW = [2, 0, 0, 0, 0, 0, 0, 1]

    @staticmethod
    def diff(a, b):
        return [k for k in range(0, 0x1000, 2) if a[k:k + 2] != b[k:k + 2]]

    @staticmethod
    def yellow_page():
        pg = bytearray(FFC_PAGE0)
        for k in FFC_GREY_OFFS:
            struct.pack_into("<H", pg, k, FFC_YELLOW)
        return bytes(pg)

    def test_70_menu_default_stock(self):
        c = Cam()
        items = c.submenu()[3]
        self.assertEqual(len(items), 8, "8 items: the loader's maximum")
        self.assertEqual(items[7], ("Focus Frame", 0, ["Stock", "Yellow"]), "default Stock")
        self.assertEqual(c.defaults()[7], 0)

    def test_71_stock_never_opens_for_write(self):
        c = Cam(cfg=self.STOCK)
        c.call("hud_life", 1)
        c.call("hud_cfg", 2)
        c.call("hud_life", 0)
        self.assertEqual((c.ffc_maps, c.ffc_code_maps), ([], []), "Stock: no map of either page")
        self.assertEqual(c.ffc_page(), FFC_PAGE0)
        self.assertFalse(any(x.startswith("hud_ffc") for x in c.log), c.log)

    def test_72_yellow_changes_only_the_28_grey_runs(self):
        c = Cam(cfg=self.YELLOW)
        c.call("hud_life", 1)
        self.assertEqual(self.diff(FFC_PAGE0, c.ffc_page()), FFC_GREY_OFFS, "only the grey colour halfwords")
        self.assertEqual(c.ffc_page(), self.yellow_page())
        self.assertEqual(c.ffc_maps, [(0x181002, 3, 4096)], "h13b: O_RDWR|O_SYNC|O_CLOEXEC, PROT_READ|WRITE, 1 page")
        self.assertIn("/sys/module/mmap/parameters/debug", c.opened, "Open Gate's mmap.debug gate, read first")
        self.assertEqual(c.ffc_code_maps, [(0x80000, 1, 4096)], "stubs: O_RDONLY, PROT_READ, 1 page")
        self.assertIn((FFC_VA, 4096), c.munmaps)
        self.assertIn((FFC_CODE_VA, 4096), c.munmaps)
        self.assertIn("hud_ffc_on 0000000a", c.log)
        self.assertEqual(c.bad_writes, [])
        c.call("hud_cfg", 2)                               # same value again: nothing new
        self.assertEqual(len(c.ffc_maps), 1)

    def test_73_stock_and_off_put_sony_grey_back(self):
        c = Cam(cfg=self.STOCK)
        c.call("hud_life", 1)
        c.set_cfg(self.YELLOW)
        c.call("hud_cfg", 2)
        self.assertEqual(c.ffc_page(), self.yellow_page())
        c.set_cfg(self.STOCK)
        c.call("hud_cfg", 2)
        self.assertEqual(c.ffc_page(), FFC_PAGE0, "Stock: Sony's page exactly as before")
        self.assertIn("hud_ffc_off 00000a05", c.log, "before: both yellow in memory; after: both stock")
        c.set_cfg(self.YELLOW)
        c.call("hud_cfg", 2)
        self.assertEqual(c.ffc_page(), self.yellow_page())
        c.call("hud_life", 0)
        self.assertEqual(c.ffc_page(), FFC_PAGE0, "Cinema HUD OFF puts Sony's grey back")
        c.call("hud_life", 1)
        self.assertEqual(c.ffc_page(), self.yellow_page(), "ON again with Yellow left in the menu")
        c.call("hud_life", 0)
        self.assertEqual(c.ffc_page(), FFC_PAGE0)
        for flags, prot, length in c.ffc_maps:
            self.assertEqual((flags, prot, length), (0x181002, 3, 4096))
        self.assertEqual(len(c.ffc_code_maps), len(c.ffc_maps), "the stubs are checked before every map")

    def test_74_anything_but_stock_writes_nothing(self):
        cases = {
            "outline run moved": (FFC_TAB_OFFS[0] + 2, b"\x01\x00"),
            "thin table end": (FFC_TAB_OFFS[1] + 46 * 8, b"\x00\x00"),
            "one grey run another colour": (FFC_GREY_OFFS[5], struct.pack("<H", 0x0d0f)),
            "one grey run already yellow": (FFC_GREY_OFFS[20], struct.pack("<H", FFC_YELLOW)),
        }
        for label, (off, data) in cases.items():
            c = Cam(cfg=self.YELLOW)
            c.ffc_put(off, data)
            before = c.ffc_page()
            c.call("hud_life", 1)
            self.assertEqual(c.ffc_page(), before, label)
            self.assertTrue(any(x.startswith("hud_ffc_bad ") for x in c.log), (label, c.log))
            c.set_cfg(self.STOCK)
            c.call("hud_cfg", 2)
            c.call("hud_life", 0)
            self.assertEqual(c.ffc_page(), before, label + ": Stock / OFF write nothing either")
            self.assertEqual(len(c.ffc_maps), 1, label)

    def test_75_someone_elses_yellow_is_left_alone(self):
        c = Cam(cfg=self.YELLOW)
        c.ffc_put(0, self.yellow_page())
        c.call("hud_life", 1)
        self.assertIn("hud_ffc_other 0000000a", c.log)
        c.set_cfg(self.STOCK)
        c.call("hud_cfg", 2)
        c.call("hud_life", 0)
        self.assertEqual(c.ffc_page(), self.yellow_page(), "not ours: never put back by this mod")

    def test_76_stubs_must_be_4_04(self):
        for off in (0xf5c, 0xf50 + 8, 0xf08 + 4, 0xee4 + 11):          # each of the four stubs
            c = Cam(cfg=self.YELLOW)
            c.ffc_code_put(off, bytes([FFC_CODE0[off] ^ 0x01]))
            c.call("hud_life", 1)
            self.assertEqual(c.ffc_maps, [], "the table page is never opened")
            self.assertEqual(c.ffc_page(), FFC_PAGE0)
            self.assertIn("hud_ffc_fw 00000000", c.log)

    def test_77_map_failures_write_nothing(self):
        c = Cam(cfg=self.YELLOW)
        c.ffc_code_fail = True
        c.call("hud_life", 1)
        self.assertIn("hud_ffc_fw 00000002", c.log)
        self.assertEqual((c.ffc_maps, c.ffc_page()), ([], FFC_PAGE0))
        c = Cam(cfg=self.YELLOW)
        c.ffc_fail = True
        c.call("hud_life", 1)
        self.assertIn("hud_ffc_map fffffff3", c.log)
        self.assertEqual(c.ffc_page(), FFC_PAGE0)
        self.assertNotIn((FFC_VA, 4096), c.munmaps, "nothing to unmap after a failed map")
        c.ffc_fail = False
        c.set_cfg(self.STOCK)
        c.call("hud_cfg", 2)
        c.set_cfg(self.YELLOW)
        c.call("hud_cfg", 2)
        self.assertEqual(c.ffc_page(), self.yellow_page(), "a later pick works")

    def test_78_readback_mismatch_rolls_back(self):
        c = Cam(cfg=self.STOCK)
        c.call("hud_life", 1)
        st = c.ffc_spoil_at_dmb(FFC_GREY_OFFS[0], FFC_GREY)     # thin table's first grey run did not stick
        c.set_cfg(self.YELLOW)
        c.call("hud_cfg", 2)
        self.assertTrue(st["done"])
        self.assertEqual(c.ffc_page(), FFC_PAGE0, "rolled back to Sony's grey")
        self.assertIn("hud_ffc_rollback 00000205", c.log, "after write: thick yellow (2), thin mixed; then both stock (5)")
        self.assertFalse(any(x.startswith("hud_ffc_on") for x in c.log))
        c.call("hud_life", 0)
        self.assertEqual(c.ffc_page(), FFC_PAGE0, "OFF: nothing of ours left")
        self.assertEqual(len(c.ffc_maps), 1)
        c.set_cfg(self.YELLOW)
        c.call("hud_life", 1)
        self.assertEqual(c.ffc_page(), self.yellow_page(), "the next try works")


    def test_79_mmap_debug_gate(self):
        """h13b: the O_SYNC route only when mmap.debug reads 0 (Open Gate's gate); otherwise /dev/mem is never opened."""
        for val, want in ((b"1\n", "hud_ffc_mmdbg 00000031"), (b"", "hud_ffc_mmdbg ffffffff"),
                          (None, "hud_ffc_mmdbg ffffffff"), (b"01", "hud_ffc_mmdbg 00000030")):
            c = Cam(cfg=self.YELLOW)
            c.mmdbg = val
            c.call("hud_life", 1)
            self.assertIn(want, c.log, (val, c.log))
            self.assertEqual(c.ffc_maps, [], val)
            self.assertEqual(c.ffc_page(), FFC_PAGE0, val)
            c.mmdbg = b"0"
            c.set_cfg(self.STOCK)
            c.call("hud_cfg", 2)
            c.set_cfg(self.YELLOW)
            c.call("hud_cfg", 2)
            self.assertEqual(c.ffc_page(), self.yellow_page(), (val, "a later pick with mmap.debug 0 works"))
            c.mmdbg = b"1\n"
            c.set_cfg(self.STOCK)
            c.call("hud_cfg", 2)
            self.assertEqual(c.ffc_page(), self.yellow_page(), (val, "no restore through a refused route"))
            c.mmdbg = b"0\n"
            c.call("hud_life", 0)
            self.assertEqual(c.ffc_page(), FFC_PAGE0, (val, "the next OFF restores"))



def am_col(i):
    return EX_RED if i >= 14 else EX_AMBER if i >= 12 else EX_WHITE


def am_rects(style, y0, lv, pk, see=True, n_cards=0):
    """h14: floating lower-left audio meter stacked above SD remaining (x=32, y=y0-44 / -62 / -78 for 0/1/2 cards).
    Clears Sony Bottom-Right Histogram (500..632, 348..420), TouchPosition, AF-C (Show), 1:1 Social Guide, Red Frame."""
    w = {1: 59, 2: 59, 3: 93}[style]
    base_y = y0 - 44
    rem_top = (base_y - 16) if n_cards == 2 else base_y
    x, y = 32, (rem_top - 18) if n_cards > 0 else base_y
    out = [("rect", EX_BLACK, (x - 1, y - 1 if style == 3 else y, w + 2, 12))] if see else []
    if style == 1:
        for c in (0, 1):
            for i in range(1, 16):
                lit = i <= lv[c] or i == pk[c]
                out.append(("rect", am_col(i) if lit else EX_DIM, (x + (i - 1) * 4, y + 1 + c * 6, 3, 4)))
    elif style == 2:
        L = 59
        for c in (0, 1):
            yy, wd = y + 2 + c * 6, lv[c] * L // 15
            out += [("rect", EX_DIM, (x, yy + 1, L, 1)), ("rect", EX_RED, (x + L - 8, yy + 1, 8, 1))]
            w1, w2 = min(wd, L - 16), min(wd, L - 8)
            if w1 > 0:
                out.append(("rect", EX_WHITE, (x, yy, w1, 2)))
            if w2 > L - 16:
                out.append(("rect", EX_AMBER, (x + L - 16, yy, w2 - (L - 16), 2)))
            if wd > L - 8:
                out.append(("rect", EX_RED, (x + L - 8, yy, wd - (L - 8), 2)))
            if pk[c]:
                out.append(("rect", am_col(pk[c]), (x + pk[c] * L // 15 - 1, yy - 1, 1, 4)))
    else:
        pitch, bw, cx = 3, 2, x + 46
        out.append(("rect", EX_GREY, (cx, y, 1, 10)))
        for i in range(1, 16):
            for c in (0, 1):
                lit = i <= lv[c] or i == pk[c]
                xx = cx - pitch * i - (bw - 1) if c == 0 else cx + pitch * i
                out.append(("rect", am_col(i) if lit else EX_DIM, (xx, y + 3, bw, 4)))
    return out


def am_xpp(py, pp="PP8", pct=72, slot=0):
    """Left edge of the PP label in design H's top bar (band: right margin 16; Open Gate Top row: 18)."""
    xr = 640 - 16 if py >= 26 else 640 - 18
    xb = xr - ex_w(f"{pct}%", 12) - 30
    xslot = xb - 35 if slot == 3 else xb - 21 if slot in (1, 2) else xb
    return xslot - (10 if slot else 22) - ex_w(pp, 12) if pp else xslot


def am_bounds(rects):
    xs = [r[2][0] for r in rects] + [r[2][0] + r[2][2] for r in rects]
    ys = [r[2][1] for r in rects] + [r[2][1] + r[2][3] for r in rects]
    return min(xs), min(ys), max(xs), max(ys)


SLOT_BK_IDS = {0x01070a45, 0x01070a03, 0x01070a4f, 0x01070a46}


class TestAudioMeter(unittest.TestCase):
    """h14: with Sony Info: Hide, Sony's own CH1 / CH2 meter is hidden; Cinema HUD draws its own in design H's top bar,
    from the same values Sony's meter widget reads (model/AUDIO_LEVEL_METER groups 2 and 3, ids 0x104 / 0x105, and the
    15 step thresholds from Bkup_Read), in standby too (owner, 2026-12-24)."""
    LINE = TestExposureInfo.LINE
    STEPS = [100 * (i + 1) for i in range(15)]
    RH_OFF = TestExposureInfo.RH_OFF

    def setUp(self):
        self.ex = TestExposureInfo("test_30_default_off_reads_nothing")   # its top-bar value helpers

    def on(self, sony=1, audio=True, expo=1, **kw):
        c = Cam(cfg=[0, 0, 0, 0, expo, sony], in_scene=0, audio=audio, **kw)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c)
        return c

    def draw(self, c, dt=200):
        c.now_ms += dt
        c.gfx_events.clear()
        c.post_render()
        return strip_events(c)

    def am_lines(self, c):
        return [x for x in c.log if x.startswith("hud_am")]

    def am_calls(self, c):
        return [g for g in c.gmi_calls if g[0] in ("model/AUDIO_LEVEL_METER", "model/MIC")]

    def test_90_hook_parts_are_sonys_4_04_bytes(self):
        """The three parts in the build are Sony's: the two names the meter widget queries (viewUnified2 +0x4a17b8,
        +0x4a1738) and the PLT stub of BackupManager::Bkup_Read(int, void *) it calls (+0x4a19ce, +0x4a18d8)."""
        vu = (LIB_DIR / "viewUnified2.so").read_bytes()
        from elftools.elf.elffile import ELFFile
        with (LIB_DIR / "viewUnified2.so").open("rb") as f:
            elf = ELFFile(f)
            rel = elf.get_section_by_name(".rel.plt")
            dsym = elf.get_section_by_name(".dynsym")
            got = {dsym.get_symbol(r["r_info_sym"]).name: r["r_offset"] for r in rel.iter_relocations()}
        self.assertEqual(vu[0x159c54:0x159c60], AM_PARTS["bk"][1])
        # add ip, pc, #0x700000; add ip, ip, #0x8a000; ldr pc, [ip, #0x688]!  ->  the GOT slot of Bkup_Read
        self.assertEqual(0x159c54 + 8 + 0x700000 + 0x8a000 + 0x688, got["_ZN13BackupManager9Bkup_ReadEiPv"])
        for at in (0x4a19ce, 0x4a18d8):                       # Sony's own calls go to this very stub (blx: ARM)
            h1, h2 = struct.unpack_from("<HH", vu, at)
            self.assertEqual(h1 >> 11, 0x1e)
            self.assertEqual(h2 >> 11, 0x1d, f"{at:#x}: blx (to ARM)")
        self.assertEqual(vu.find(b"model/AUDIO_LEVEL_METER\0"), 0x743a5e)
        self.assertEqual(vu[0x72619c:0x7261a6], b"model/MIC\0")
        ids = struct.unpack_from("<15I", vu, 0x758178)
        self.assertEqual(list(ids), AM_THR, "the widget's 15 threshold ids (+0x4a19a0 reads table +0x758178)")

    def test_91_segments_follow_sonys_steps(self):
        """Raw values become Sony's steps (+0x4a1738): the highest step whose threshold is below the value; the bar is
        the lower of the two ids' steps, the lit peak mark the higher. In standby, with Hide only."""
        c = self.on()
        c.audio(a=(350, 150), b=(1250, 650), thr=self.STEPS)
        ev = self.draw(c)
        base = expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, None))
        meter = am_rects(1, 420, (3, 1), (12, 6))
        self.assertEqual(ev, base + meter)
        x0, y0, x1, y1 = am_bounds(meter)
        self.assertGreaterEqual(x0, 31, "inset 24 px inside 8 px Red Rec border")
        self.assertLessEqual(x1, 126, "clears 1:1 Social Guide (140) & Sony Histogram (500..630)")
        self.assertGreaterEqual(y0, 72, "clears top bar")
        self.assertLessEqual(y1, 420 - 31, "32 px clear above bottom strip (y0=420)")
        self.assertIn("hud_am_fp 0000000f", c.log)
        self.assertEqual([i for i, _ in c.bk_calls if i not in SLOT_BK_IDS], AM_THR + [AM_SHOW],
                         "thresholds once, then Sony's show byte")
        thr = [x for x in self.am_lines(c) if x.startswith("hud_am_thr")]
        self.assertEqual(thr, [f"hud_am_thr {(i << 16) | t:08x}" for i, t in enumerate(self.STEPS)])
        for want in ("hud_am_rule 00010001", "hud_am_mic 00000006", "hud_am_s 015e0096", "hud_am_p 04e2028a",
                     "hud_am_e 00000000"):
            self.assertIn(want, c.log)
        self.assertEqual((c.pl_live, c.el_live), ([], set()), "every list destructed")
        for a, b, lv, pk, mic in (((1600, 0), (1600, 0), (15, 0), (15, 0), 6),     # step 15 only with mic type 6
                                  ((1600, 0), (1600, 0), (14, 0), (14, 0), 0),
                                  ((0, 1300), (50, 100), (0, 0), (0, 12), 6),       # 50 and 100 light nothing
                                  ((1500, 1500), (1501, 1501), (14, 14), (15, 15), 6)):
            with self.subTest(a=a, b=b, mic=mic):
                c = self.on()
                c.audio(a=a, b=b, mic=mic)
                self.assertEqual(self.draw(c), base + am_rects(1, 420, lv, pk))
        c = self.on()                                         # it moves: a later read redraws the new steps
        c.audio()
        self.assertEqual(self.draw(c), base + am_rects(1, 420, (0, 0), (0, 0)), "silence: all dim")
        c.audio(a=(1100, 450), b=(1100, 450))
        self.assertEqual(self.draw(c, 110), base + am_rects(1, 420, (10, 4), (10, 4)))
        self.assertEqual(sum(1 for i, _ in c.bk_calls if i in AM_THR), 15, "thresholds read once per ON")

    def test_91b_see_through_with_hide(self):
        """h18 (owner 2026-12-24: on the HDMI monitor, Both Screens, our black bars covered the picture; "transparent
        like the sony stock"): with Hide no black strip and no black band in any layout; every glyph, line and icon has
        its 1 px black edge drawn before it (and nothing else is black but the meter's backing). With Show both stay."""
        for style in (1, 2, 3):
            for name, dsq, top, y0, py in (("16:9", None, None, 420, 60), ("centred", DSQ_CTX_ON, None, 454, 26),
                                            ("LV Top", DSQ_CTX_ON, TOP_CTX_ON, 428, 0)):
                with self.subTest(style=style, layout=name):
                    c = Cam(cfg=[0, 0, 0, 0, 1, style], in_scene=0, audio=True)
                    if name != "16:9":
                        c.set_og(OG_R726)
                    if dsq:
                        c.set_dsq(dsq)
                    if top:
                        c.set_top(top)
                    c.call("hud_life", 1)
                    c.call("hud_step", 100)
                    self.ex.full(c)
                    c.audio(a=(1250, 650), b=(1450, 900))
                    ev = self.draw(c)
                    blacks = [e for e in ev if e[1] == EX_BLACK]
                    self.assertTrue(blacks)
                    self.assertFalse([e for e in blacks if e[2][3] > 20 or e[2][2] > 183 or e[2][2] * e[2][3] > 95 * 12],
                                     "only 1 px edges and the meter's backing: no strip, no band")
                    dark = set()                                  # every coloured rectangle sits on black drawn before
                    for e in ev:
                        x, y, w, h = e[2]
                        cells = {(i, j) for i in range(x - 1, x + w + 1) for j in range(y - 1, y + h + 1)}
                        if e[1] == EX_BLACK:
                            dark |= {(i, j) for i in range(x, x + w) for j in range(y, y + h)}
                        else:
                            self.assertFalse(cells - dark, f"{e}: its 1 px edge is drawn before it")
                    self.assertLess(len(ev), 1000, f"{len(ev)} rectangles")
        c = self.on(sony=0)                                   # Show: also transparent (zero black bars over HDMI Out)
        ev = self.draw(c)
        self.assertFalse([e for e in ev if e[1] == EX_BLACK and (e[2][2] >= 200 or e[2][3] > 20)],
                         "Sony Info Show must never draw black top/bottom bars")
        n_show, n_hide = len(ev), len(self.draw(self.on()))
        print(f"\n  h18 rectangles, 16:9 + top bar: Show (transparent) {n_show}, Hide (transparent + meter) {n_hide}")

    def test_92_three_styles_in_every_layout(self):
        """Hide: Segments / Lines / Butterfly in 16:9 video, Open Gate Centred (band above), squeezed, and Open Gate
        LV Top (the info row inside the strip, where Butterfly is compact): never over the picture, never over the
        timer, the amber EV value (at +2.0) or PP."""
        for style in (1, 2, 3):
            for name, dsq, top, y0, py in (("16:9", None, None, 420, 60), ("centred", DSQ_CTX_ON, None, 454, 26),
                                            ("LV Top", DSQ_CTX_ON, TOP_CTX_ON, 428, 0),
                                            ("squeezed", None, None, 420, 60)):
                with self.subTest(style=style, layout=name):
                    c = Cam(cfg=[0, 0, 0, 0, 1, style], in_scene=0, audio=True)
                    if name != "16:9":
                        c.set_og(OG_R726)
                    if dsq:
                        c.set_dsq(dsq)
                    if top:
                        c.set_top(top)
                    c.call("hud_life", 1)
                    c.call("hud_step", 100)
                    self.ex.full(c)
                    c.ex["ev"], c.ex["evs"] = 6, 3                    # +2.0: the EV value at its rightmost
                    c.audio(a=(1250, 650), b=(1450, 900))
                    ev = self.draw(c)
                    line = "1/50  *  F2.8  *  ISO 800  *  +2.0"
                    lbl = "HD 24P" if name == "16:9" else "OPENGATE HD 24P"
                    base = expo_rects(line, y0, wb="AWB", top=(lbl, "PP8", 72, None), py=py)
                    meter = am_rects(style, y0, (12, 6), (14, 8))
                    self.assertEqual(ev, base + meter)
                    x0, my0, x1, my1 = am_bounds(meter)
                    self.assertGreaterEqual(x0, 31, "clears 8 px Red Rec border with inset")
                    self.assertLessEqual(x1, 126, "clears 1:1 Social Guide (140) & Sony Histogram (500..630)")
                    self.assertGreaterEqual(my0, 250, "sits in lower-left wing below Sony AF-C (~160..235)")
                    self.assertLessEqual(my1, y0 - 31, "32 px clear above bottom strip")

    def test_93_show_off_and_bad_parts_read_nothing(self):
        """With Show (Sony's own meter), Exposure Info Off, or any part not Sony's 4.04 bytes: no meter, no Bkup_Read,
        no audio model query. Missing or broken values: the meter stays, silent."""
        c = self.on(sony=0)
        c.audio(a=(900, 900), b=(900, 900))
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72)))
        self.assertEqual(([i for i, _ in c.bk_calls if i not in SLOT_BK_IDS], self.am_calls(c)), ([], []))
        c = self.on(expo=0)
        c.audio(a=(900, 900), b=(900, 900))
        self.assertEqual(self.draw(c), [])
        self.assertEqual(([i for i, _ in c.bk_calls if i not in SLOT_BK_IDS], self.am_calls(c)), ([], []))
        base = expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, None))
        for bad, fp in (("alm", 0xe), ("mic", 0xd), ("bk", 0xb)):
            with self.subTest(bad=bad):
                c = self.on(am_bad=(bad,))
                c.audio(a=(900, 900), b=(900, 900))
                self.assertEqual(self.draw(c), base, "Exposure Info as before, no meter")
                self.assertIn(f"hud_am_fp {fp:08x}", c.log)
                self.assertEqual(([i for i, _ in c.bk_calls if i not in SLOT_BK_IDS], self.am_calls(c)), ([], []))
        c = self.on(audio=False)                              # the older harness: no parts at all
        self.assertIn("hud_am_fp 00000008", c.log)
        silent = base + am_rects(1, 420, (0, 0), (0, 0))
        c = self.on()                                         # Sony has no meter values (e.g. audio recording off)
        c.audio(a=None, b=None)
        self.assertEqual(self.draw(c), silent)
        c = self.on()                                         # thresholds unreadable: never lit
        c.audio(a=(0xffff, 0xffff), b=(0xffff, 0xffff), thr=[None] * 15)
        self.assertEqual(self.draw(c), silent)
        self.assertIn("hud_am_thr 000effff", c.log)
        c = self.on()                                         # a data pointer that is not one: not read
        c.audio()
        for grp, eid in ((2, 0x104), (3, 0x105)):
            c.model[("model/AUDIO_LEVEL_METER", grp)] = [(eid, 6, 0x1235)]
        self.assertEqual(self.draw(c), silent)
        c = self.on()                                         # the right id with another type: ParamList::get says no
        c.audio()
        c.model[("model/AUDIO_LEVEL_METER", 2)] = [(0x104, 1, 1200)]
        self.assertEqual(self.draw(c), silent)
        c = self.on()                                         # PP absent: still draws cleanly bottom-right
        c.audio(a=(500, 500), b=(500, 500))
        c.model.pop(("model/CAMERA", 0x4a))
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", None, 72, None)) +
                         am_rects(1, 420, (4, 4), (4, 4)))

    def rh(self, c):
        k = ("calls", "forced", "why", "sig", "sig_last", "want", "full_ms", "tvis", "live", "total", "full_now", "pre",
             "pre_hid", "mm", "am")
        return dict(zip(k, struct.unpack("<15I", c.uc.mem_read(c.bss + self.RH_OFF, 60))))

    def test_94_render_hook_beat_while_sound(self):
        """Sony's meter is hidden, so nothing makes Sony render when the sound changes: while our meter shows sound, the
        render hook asks for a repaint 150 ms after our last step (reason bit 4); in silence the 500 ms beat only."""
        def forced(c, t0, t1):
            out = []
            for t in range(t0, t1, 10):
                c.now_ms = t
                if c.render():
                    out.append(t)
            return out
        c = self.on()
        c.audio(a=(900, 900), b=(900, 900))
        c.now_ms = 200
        self.assertTrue(c.render(dirty=True))
        c.now_ms = 210
        self.assertTrue(c.render(), "a new drawing: the whole screen")
        ts = forced(c, 220, 2220)
        self.assertEqual(ts[0], 360, ts)
        self.assertTrue(all(b - a >= 150 for a, b in zip(ts, ts[1:])), ts)
        self.assertGreaterEqual(len(ts), 10, ts)
        self.assertTrue(self.rh(c)["why"] & 16, "reason bit 4: the audio meter")
        self.assertEqual(self.rh(c)["am"], 1)
        c = self.on()                                         # silence: the Hide heartbeat only
        c.audio()
        c.now_ms = 200
        c.render(dirty=True)
        c.now_ms = 210
        c.render()
        ts = forced(c, 220, 2220)
        self.assertEqual(ts[0], 700, ts)
        self.assertTrue(all(b - a >= 500 for a, b in zip(ts, ts[1:])), ts)
        self.assertEqual(self.rh(c)["am"], 0)
        c = self.on(sony=0)                                   # Show: Sony's own meter, no beat from us
        c.audio(a=(900, 900), b=(900, 900))
        c.now_ms = 200
        c.render(dirty=True)
        c.now_ms = 210
        c.render()
        self.assertEqual(forced(c, 220, 2220), [])

        # Fast 15 Hz (66 ms) audio reaction: changing level repaints on Frame 1 immediately (why bit 0)
        c = self.on()
        c.audio()
        c.now_ms = 200
        self.assertTrue(c.render(dirty=True))
        c.now_ms = 220
        self.assertTrue(c.render())
        c.audio(a=(1200, 300), b=(1300, 500))
        c.now_ms = 240                                        # < 50 ms / 66 ms after t=200: still waits
        c.render()
        c.now_ms = 270                                        # 70 ms >= 66 ms: Frame-1 repaint with new bars (even without dirty)
        c.gfx_events.clear()
        self.assertTrue(c.render())
        self.assertEqual(strip_events(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, None)) +
                         am_rects(1, 420, (11, 2), (12, 4)))

    def test_95_logs_capped_and_windowed(self):
        """Per ON: 15 threshold lines, a capped number of sample lines; every 10 s window: reads, highest raw values."""
        c = self.on()
        for k in range(400):
            c.audio(a=(100 + k, 200), b=(300 + k, 400))
            self.draw(c, 110)
        lines = self.am_lines(c)
        self.assertLessEqual(sum(1 for x in lines if x.startswith(("hud_am_s ", "hud_am_p ", "hud_am_rule", "hud_am_mic",
                                                                   "hud_am_e "))), 80)
        n = [x for x in lines if x.startswith("hud_am_n ")]
        self.assertGreaterEqual(len(n), 3, lines[-12:])
        r, d = int(n[0].split()[1], 16) >> 16, int(n[0].split()[1], 16) & 0xffff
        self.assertEqual(r, d, "every read found both blocks")
        self.assertGreaterEqual(r, 80, "about 9 reads a second")
        self.assertTrue(any(x.startswith("hud_am_mx ") for x in lines))
        self.assertTrue(any(x.startswith("hud_am_pmx ") for x in lines))


class TestSlotBadge(unittest.TestCase):
    """Solid SD slot badge ([1], [2], [1][2]) between PP and Battery in all modes and Show/Hide states."""
    LINE = TestExposureInfo.LINE

    def setUp(self):
        self.ex = TestExposureInfo("test_30_default_off_reads_nothing")

    def on(self, sony=1, **kw):
        c = Cam(cfg=[0, 0, 0, 0, 1, sony], in_scene=0, audio=True, **kw)
        return c

    def draw(self, c, dt=200):
        c.now_ms += dt
        c.gfx_events.clear()
        c.post_render()
        return strip_events(c)

    def test_hfr_recording_budget(self):
        for top in (False, True):
            c = self.on(sony=3)
            c.set_hd(HD_F120)
            c.set_dsq(DSQ_CTX_ON)
            if top:
                c.set_top(TOP_CTX_ON)
            c.set_p422([(0x2d1, bytes.fromhex("7a3302010006")), (0x2e4, bytes.fromhex("08af2f00"))])
            c.slots(prio=0, dual=1, rm=0, relay=0, exist=(1, 1),
                    rem_bytes=(3063 * 25000000, 5580 * 25000000))
            c.call("hud_life", 1)
            c.call("hud_step", 100)
            self.ex.full(c, a=0, f=4)
            c.audio(a=(900, 900), b=(900, 900))
            standby = self.draw(c, 300)
            c.rec = 1
            for _ in range(3):
                self.draw(c, 300)
            ev = self.draw(c, 1000)
            self.assertIn("hud_rec 00000001", c.log)
            self.assertIn(EX_RED, {e[1] for e in ev})
            self.assertTrue(all(0 <= x < x+w <= 640 and 0 <= y < y+h <= 480
                                for _, _, (x,y,w,h) in ev))
            print("HFR layout", "top" if top else "centred", "standby", len(standby), "recording", len(ev))
            before = dict(c.ex_calls)
            self.draw(c, 85)
            self.assertEqual(c.ex_calls[1]-before[1], 1)
            self.assertEqual(c.ex_calls[8]-before[8], 0, "no extra model query")
            self.assertLessEqual(len(ev), 440)
            c.now_ms += 200
            c.render(dirty=True)
            c.now_ms += 125
            c.ex["ssd"] = 125
            c.gfx_events.clear()
            self.assertTrue(c.render(), "dial change drives a repaint on this tick")
            self.assertNotEqual(strip_events(c), ev)
            draws = [c.now_ms]
            for _ in range(50):
                c.now_ms += 40
                if c.render():
                    draws.append(c.now_ms)
            self.assertLessEqual(max(b-a for a,b in zip(draws, draws[1:] + [c.now_ms])), 360)
            self.assertLessEqual(len(draws), 11, "avoid a full-screen repaint loop")
            c.ex["ssd"] = 50
            c.rec = 0
            for _ in range(3):
                after = self.draw(c, 300)
            self.assertEqual(after, standby)

    def test_hfr_stable_cache_logs_and_recovery(self):
        c = self.on(sony=3)
        c.set_hd(HD_F120)
        c.set_dsq(DSQ_CTX_ON)
        c.set_p422([(0x2d1, bytes.fromhex("7a3302010006")), (0x2e4, bytes.fromhex("08af2f00"))])
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c, a=0, f=4)
        c.audio(a=(900, 900), b=(900, 900))
        self.draw(c, 300)
        c.rec = 1
        c.avcam_fail = True
        self.draw(c, 400)
        c.avcam_fail = False
        self.draw(c, 1100)
        self.assertTrue(c.log[-1:] and any(x.startswith("hud_og 06") for x in c.log))
        c.opened.clear()
        repaints = c.full_repaints
        for _ in range(500):
            c.now_ms += 20
            c.render()
        self.assertNotIn("/dev/mem", c.opened)
        self.assertIn("/proc/self/maps", c.opened, "keep validating the live plane")
        self.assertNotIn("/tmp_bt/mods/cinema_hud.log", c.opened)
        self.assertLessEqual(c.full_repaints - repaints, 32)
        self.assertGreaterEqual(c.full_repaints - repaints, 25)
        c.rec = 0
        self.draw(c, 400)
        self.assertIn("/dev/mem", c.opened, "exit must invalidate the mode snapshot")
        lines = c.fs["/tmp_bt/mods/cinema_hud.log"].decode().splitlines()
        for tag in ("hud_pr_rec", "hud_gap_ms", "hud_post_ms", "hud_read_ms", "hud_step_ms"):
            self.assertEqual(sum(line.startswith(tag + " ") for line in lines), 1, tag)
        self.assertFalse(any(line.startswith("hud_log_drop") for line in lines))

    def test_96_m00a_constant_is_sonys_4_04_bytes(self):
        self.assertEqual(_lib_bytes("viewUnified2.so", 0x64029b, 6), b"@M00A\0")

    def test_97_slot_rules_and_presence_fallback(self):
        cases = [
            # prio, dual, rm, relay, exist, want_slot
            (0, 1, 0, 0, (1, 1), 1),   # Standard Slot 1
            (1, 1, 0, 0, (1, 1), 2),   # Standard Slot 2
            (0, 1, 2, 0, (1, 1), 2),   # Sort Stills/Movies -> opposite of Still prio 1 -> 2
            (1, 1, 2, 0, (1, 1), 1),   # Sort Stills/Movies -> opposite of Still prio 2 -> 1
            (0, 1, 4, 0, (1, 1), 3),   # Simultaneous Movie Rec (rm=4) -> [1][2]
            (1, 1, 5, 0, (1, 1), 3),   # Simultaneous Stills+Movie (rm=5) -> [1][2]
            (0, 1, 0, 1, (1, 1), 2),   # Auto-Switch Relay active (prio 1 -> 2)
            (1, 1, 0, 1, (1, 1), 1),   # Auto-Switch Relay active (prio 2 -> 1)
            (1, 0, 0, 0, (1, 1), 1),   # Dual slot disabled -> Slot 1
            (0, 1, 0, 0, (0, 1), 2),   # Target Slot 1 empty, only Slot 2 present -> [2]
            (0, 1, 4, 0, (1, 0), 1),   # Simultaneous requested, only Slot 1 present -> [1]
            (0, 1, 0, 0, (0, 0), 0),   # Both slots empty -> hidden
            (0, 1, 0, 0, (1, None), 0),  # "@M00A" error -> fail closed
        ]
        for prio, dual, rm, relay, exist, want_slot in cases:
            with self.subTest(prio=prio, dual=dual, rm=rm, relay=relay, exist=exist):
                c = self.on(sony=0)
                c.slots(prio=prio, dual=dual, rm=rm, relay=relay, exist=exist)
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.ex.full(c)
                self.assertEqual(
                    self.draw(c),
                    expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72), slot=want_slot),
                )

    def test_98_slot_badge_all_modes_and_butterfly_fit(self):
        """16:9, OPENGATE squeezed, OPENGATE centred (worst-case HD 120P S-I 422 300M + PP OFF + Butterfly),
        and OPENGATE LV Top (Hide & Show): zero collisions and every white pixel rests on EX_BLACK."""
        for name, og, dsq, top, sony, lbl, rec_af, patches, p4, pp_v, py, y0, slot in (
            ("16:9 Show [1]", False, None, None, 0, "HD 24P", (0, 3), [], "", 8, 60, 420, 1),
            ("OG Squeezed Hide [2]", True, None, None, 3, "OPENGATE HD 24P", (0, 3), [], "", 8, 60, 420, 2),
            ("OG Centred Worst Hide [2]", True, DSQ_CTX_ON, None, 3, "OPENGATE HD 120P", (0, 4),
             [(0x2c8, bytes.fromhex("010001000100")), (0x2d1, bytes.fromhex("7a3302010006")),
              (0x2e4, bytes.fromhex("8b864700"))], "S-I 422 300M", 0, 26, 454, 2),
            ("OG Centred Dual Hide [1][2]", True, DSQ_CTX_ON, None, 1, "OPENGATE 4K 24P", (4, 3),
             [(0x209, bytes.fromhex("7a3302010406")), (0x21c, bytes.fromhex("08af2f00"))],
             "422 200M", 8, 26, 454, 3),
            ("OG LV Top Hide [1]", True, DSQ_CTX_ON, TOP_CTX_ON, 3, "OPENGATE HD 24P", (0, 3),
             [(0x5f1, bytes.fromhex("7a2902010406")), (0x604, bytes.fromhex("68201700"))],
             "422 100M", 8, 0, 428, 1),
            ("OG LV Top Show [2]", True, DSQ_CTX_ON, TOP_CTX_ON, 0, "OPENGATE HD 24P", (0, 3),
             [(0x5f1, bytes.fromhex("7a2902010406")), (0x604, bytes.fromhex("68201700"))],
             "422 100M", 8, 0, 428, 2),
        ):
            with self.subTest(name=name):
                c = self.on(sony=sony)
                if og:
                    c.set_og(OG_R726)
                if dsq:
                    c.set_dsq(dsq)
                if top:
                    c.set_top(top)
                if patches:
                    c.set_p422(patches)
                rm = 4 if slot == 3 else 0
                prio = 1 if slot == 2 else 0
                c.slots(prio=prio, dual=1, rm=rm, relay=0, exist=(1, 1))
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.ex.full(c, a=rec_af[0], f=rec_af[1], pp=pp_v)
                c.audio(a=(900, 900), b=(900, 900))
                ev = self.draw(c)
                pp_s = "PP OFF" if pp_v == 0 else "PP8"
                top_arg = (lbl, pp_s, 72, None, p4) if sony else (f"{lbl} {p4}".strip(), pp_s, 72)
                want = expo_rects(self.LINE, y0, wb="AWB", top=top_arg, py=py, slot=slot)
                if sony:
                    meter = am_rects(sony, y0, (8, 8), (8, 8))
                    want += meter
                    mx0, _, mx1, my1 = am_bounds(meter)
                    self.assertGreaterEqual(mx0, 31, f"{name}: audio meter inset cleanly left")
                    self.assertLessEqual(mx1, 126, f"{name}: audio meter clears 1:1 guide & Sony Histogram")
                    self.assertLessEqual(my1, y0 - 31, f"{name}: audio meter clears bottom strip")
                self.assertEqual(ev, want)
                # Every white pixel in the Solid SD badge is surrounded by its 1 px EX_BLACK edge
                dark = set()
                for _, col, (rx, ry, rw, rh) in ev:
                    if col == EX_BLACK:
                        dark |= {(i, j) for i in range(rx, rx + rw) for j in range(ry, ry + rh)}
                    elif col == EX_WHITE:
                        cells = {(i, j) for i in range(rx - 1, rx + rw + 1) for j in range(ry - 1, ry + rh + 1)}
                        self.assertFalse(cells - dark, f"{name}: missing EX_BLACK edge behind white rect")

    def test_99_slot_badge_fail_closed_and_dynamic_update(self):
        c = self.on(sony=0, ex_bad=(22,))
        c.slots(prio=1)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c)
        self.assertTrue(any("hud_exp_fp 003ffffe" in x for x in c.log), c.log)
        self.assertFalse([g for g in c.gmi_calls if g[0] == "@M00A"])
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72), slot=0))

        c = self.on(sony=0, am_bad=("bk",))
        c.slots(prio=1)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c)
        self.assertEqual(c.bk_calls, [])
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72), slot=0))

        # Dynamic slot swap triggers render hook want=1 on Frame 1
        c = self.on(sony=0)
        c.slots(prio=0)
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72), slot=1))
        c.slots(prio=1)
        for _ in range(10):
            c.now_ms += 210
            c.render()
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72), slot=2))

    def test_100_remain_format_and_active_colors(self):
        """Per-slot remaining time bottom-left: <1h '51M 3S', >=1h '1H 33M', active EX_WHITE vs standby EX_GREY, >4GB 64-bit."""
        mbps_200 = 200 * 125000
        cases = [
            # prio, rm, exist, rem_bytes, want_slot, want_rem
            (0, 0, (1, 1), (3063 * mbps_200, 5580 * mbps_200), 1, (3063, 5580)),   # [1] 51M 3S (white), [2] 1H 33M (grey)
            (1, 0, (1, 1), (3063 * mbps_200, 5639 * mbps_200), 2, (3063, 5639)),   # [1] 51M 3S (grey), [2] 1H 33M (white)
            (0, 4, (1, 1), (45 * mbps_200, 0), 3, (45, 0)),                         # Dual [1][2]: both white, 0M 45S & 0M 0S
            (0, 0, (1, 0), (3063 * mbps_200, 5580 * mbps_200), 1, (3063, None)),   # Single card Slot 1 at y0 - 22
            (0, 0, (0, 1), (3063 * mbps_200, 5580 * mbps_200), 2, (None, 5580)),   # Single card Slot 2 at y0 - 22
        ]
        for prio, rm, exist, rb, want_slot, want_rem in cases:
            with self.subTest(prio=prio, rm=rm, exist=exist, want_rem=want_rem):
                c = self.on(sony=0)
                c.set_p422([(0x5f1, bytes.fromhex("7a2902010406")), (0x604, bytes.fromhex("08af2f00"))])  # HD 24P 422 200M
                c.slots(prio=prio, dual=1, rm=rm, relay=0, exist=exist, rem_bytes=rb)
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.ex.full(c)
                ev = self.draw(c)
                self.assertEqual(
                    ev,
                    expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P 422 200M", "PP8", 72),
                               slot=want_slot, rem=want_rem),
                )
                dark = set()
                for _, col, (rx, ry, rw, rh) in ev:
                    if col == EX_BLACK:
                        dark |= {(i, j) for i in range(rx, rx + rw) for j in range(ry, ry + rh)}
                    elif col in (EX_WHITE, EX_GREY):
                        cells = {(i, j) for i in range(rx - 1, rx + rw + 1) for j in range(ry - 1, ry + rh + 1)}
                        self.assertFalse(cells - dark, f"missing EX_BLACK outline behind {col} rect {(rx, ry, rw, rh)}")

    def test_101_remain_bitrates_and_all_framing_modes(self):
        """Verify stock + modded bitrates and zero overlap across 16:9, OG Squeezed, OG Centred, OG LV Top."""
        for name, og, dsq, top, sony, lbl, af, q, patches, p4, py, y0, mbps in (
            ("Stock HD 24P 50M", False, None, None, 0, "HD 24P", (0, 3), 0x0a, [], "", 60, 420, 50),
            ("Stock 4K 24P 60M", True, None, None, 1, "OPENGATE 4K 24P", (4, 3), 0x0a, [], "", 60, 420, 60),
            ("Stock 4K 24P 100M", False, None, None, 0, "4K 24P", (4, 3), 0x0e, [], "", 60, 420, 100),
            ("Mod OG Centred S-I 300M", True, DSQ_CTX_ON, None, 3, "OPENGATE HD 120P", (0, 4), 0x0e,
             [(0x2c8, bytes.fromhex("010001000100")), (0x2d1, bytes.fromhex("7a3302010006")),
              (0x2e4, bytes.fromhex("8b864700"))], "S-I 422 300M", 26, 454, 300),
            ("Mod OG LV Top Hide 150M", True, DSQ_CTX_ON, TOP_CTX_ON, 3, "OPENGATE HD 24P", (0, 3), 0x0a,
             [(0x5f1, bytes.fromhex("7a2902010406")), (0x604, bytes.fromhex("46c32300"))], "422 150M", 0, 428, 150),
            ("Mod OG LV Top Show 194M", True, DSQ_CTX_ON, TOP_CTX_ON, 0, "OPENGATE HD 24P", (0, 3), 0x0a,
             [(0x5f1, bytes.fromhex("7a2902010406")), (0x604, bytes.fromhex("d1402e00"))], "422 194M", 0, 428, 194),
        ):
            with self.subTest(name=name):
                c = self.on(sony=sony)
                if og:
                    c.set_og(OG_R726)
                if dsq:
                    c.set_dsq(dsq)
                if top:
                    c.set_top(top)
                if patches:
                    c.set_p422(patches)
                bps = mbps * 125000
                c.slots(prio=0, dual=1, rm=0, relay=0, exist=(1, 1), rem_bytes=(3063 * bps, 5580 * bps))
                c.call("hud_life", 1)
                c.call("hud_step", 100)
                self.ex.full(c, a=af[0], f=af[1])
                c.model[("@M0D4", 0x0a)] = [(0x200, 1, q), (0x206, 1, af[0]), (0x207, 1, af[1])]
                c.audio(a=(900, 900), b=(900, 900))
                ev = self.draw(c)
                top_arg = (lbl, "PP8", 72, None, p4) if sony else (f"{lbl} {p4}".strip(), "PP8", 72)
                want = expo_rects(self.LINE, y0, wb="AWB", top=top_arg, py=py, slot=1)
                rem_only = expo_rem(y0, (3063, 5580), 1)
                want += rem_only
                if sony:
                    meter = am_rects(sony, y0, (8, 8), (8, 8), n_cards=2)
                    want += meter
                    mx0, my0, mx1, my1 = am_bounds(meter)
                    self.assertLessEqual(my1, min(r[1] for _, _, r in rem_only) - 5,
                                         f"{name}: audio stacks cleanly above SD remaining")
                    self.assertGreaterEqual(mx0, 31, f"{name}: audio clears Red Rec border")
                    self.assertLessEqual(mx1, 126, f"{name}: audio clears 1:1 Social Guide")
                self.assertEqual(ev, want)
                xs = [r[0] for _, _, r in rem_only]
                ys = [r[1] + r[3] for _, _, r in rem_only]
                self.assertGreaterEqual(min(xs), 31, f"{name}: inset 24 px inside 8 px Red Rec border")
                self.assertLessEqual(max(ys), y0 - 31, f"{name}: sits 32 px clear above bottom strip")

        # 1-card Hide case: audio moves down cleanly to y0 - 62 above single SD row at y0 - 44
        c = self.on(sony=3)
        bps = 50 * 125000
        c.slots(prio=0, dual=1, rm=0, relay=0, exist=(1, 0), rem_bytes=(3063 * bps, 0))
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c)
        c.audio(a=(900, 900), b=(900, 900))
        ev1 = self.draw(c)
        rem1 = expo_rem(420, (3063, None), 1)
        m1 = am_rects(3, 420, (8, 8), (8, 8), n_cards=1)
        self.assertEqual(ev1, expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72, None), py=60, slot=1)
                         + rem1 + m1)
        self.assertLessEqual(am_bounds(m1)[3], min(r[1] for _, _, r in rem1) - 5)

    def test_102_remain_fail_closed_and_live_countdown(self):
        # Missing type-6 0x53 element or zero pointer -> draws nothing in bottom-left
        for bad in ([], [(0x53, 1, 123)], [(0x53, 6, 0)]):
            c = self.on(sony=0)
            c.slots(prio=0)
            c.model_req[("@M00A", 0x4f, 1)] = bad
            c.model_req[("@M00A", 0x4f, 2)] = bad
            c.call("hud_life", 1)
            c.call("hud_step", 100)
            self.ex.full(c)
            self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72), slot=1))

        # Live countdown ticks from 51M 3S -> 51M 2S and sets rh->want=1
        bps = 50 * 125000
        c = self.on(sony=0)
        c.slots(prio=0, rem_bytes=(3063 * bps, 5580 * bps))
        c.call("hud_life", 1)
        c.call("hud_step", 100)
        self.ex.full(c)
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72),
                                                   slot=1, rem=(3063, 5580)))
        c.slots(prio=0, rem_bytes=(3062 * bps, 5580 * bps))
        for _ in range(10):
            c.now_ms += 210
            c.render()
        self.assertEqual(self.draw(c), expo_rects(self.LINE, 420, wb="AWB", top=("HD 24P", "PP8", 72),
                                                   slot=1, rem=(3062, 5580)))


@unittest.skipUnless(DPROBE, "h15 display probe: CINEMA_HUD_BUILD=build_dprobe (test build only)")
class TestDisplayProbe(unittest.TestCase):
    """h15 (cinema_dprobe.inc.h): read-only. Sony's backup ids ObjDisplay's exclusion table uses, read with Sony's own
    size query + read, and "model/DISPLAY" values logged when new or changed."""

    def on(self, **kw):
        c = Cam(dprobe=True, **kw)
        c.call("hud_life", 1)
        return c

    def steps(self, c, n, dt=50):
        for _ in range(n):
            c.now_ms += dt
            c.call("hud_step", c.now_ms)

    def dp(self, c):
        return [x for x in c.log if x.startswith("hud_dp")]

    def vals(self, c, tag):
        return [int(x.split()[1], 16) for x in c.log if x.split()[0] == tag]

    def disp_calls(self, c):
        return [g for g in c.gmi_calls if g[0] == "model/DISPLAY"]

    def table(self, c):
        """A small exclusion table: flags 1 / none, power save 0, n = 3, the screen's and EVF's ids, types 2, 1, 0,
        entry 2's record too big for the 40-byte buffer."""
        c.dp_bk.update({0x2a0003: b"\x01", 0x2a0006: b"\x00", 0x2a0024: b"\x03", 0x5f0007: b"\x12",
                        0x5f0023: b"\x34", 0x600000: b"\x56", 0x60001c: b"\x78",
                        0x2a0023: bytes([2, 1, 0]) + b"\x00" * 11,
                        DP_CNT[0]: b"\x02", DP_REC[0]: bytes([0, 0x12, 0x34, 0x99, 0x98]),
                        DP_CNT[1]: b"\x01", DP_REC[1]: bytes([1, 0x56, 0x78]),
                        DP_CNT[2]: b"\x11", DP_REC[2]: bytes(range(41)),
                        DP_CNT[3]: b"\x01", DP_REC[3]: bytes([0, 1, 2])})      # entry 3: past n, never read

    def test_95_parts_are_sonys_4_04_bytes(self):
        """hud_dp_api points at Sony's own code and data: libObj's PLT stubs of Backup_get_datasize / Backup_read,
        ObjDisplay's id arrays and literals (GetResourceExclusion01 and the exclusion lookup), "model/DISPLAY"."""
        c = Cam(dprobe=True)
        base = MOD_BASE + SYMS["symbols"]["hud_dp_api"]
        words = struct.unpack("<11I", c.uc.mem_read(base, 44))
        self.assertEqual(list(words), [a for a, _, _, _ in DP_PARTS], "relocated to the live libraries")
        from elftools.elf.elffile import ELFFile
        with (LIB_DIR / "libObj.so").open("rb") as f:
            elf = ELFFile(f)
            rel, dsym = elf.get_section_by_name(".rel.plt"), elf.get_section_by_name(".dynsym")
            got = {dsym.get_symbol(r["r_info_sym"]).name: r["r_offset"] for r in rel.iter_relocations()}

        def rot(w):
            r, v = (w >> 8) & 0xf, w & 0xff
            return ((v >> (2 * r)) | (v << (32 - 2 * r))) & 0xffffffff
        for (a, _, va, _), b, name in zip(DP_PARTS[:2], DP_REAL[:2], ("Backup_get_datasize", "Backup_read")):
            w0, w1, w2 = struct.unpack("<3I", b)
            self.assertEqual((w0 & 0xfffff000, w1 & 0xfffff000, w2 & 0xfffff000), (0xe28fc000, 0xe28cc000, 0xe5bcf000))
            self.assertEqual(va + 8 + rot(w0) + rot(w1) + (w2 & 0xfff), got[name], f"{name}: its own GOT slot")
        self.assertEqual(list(struct.unpack("<14I", DP_REAL[2])), DP_CNT)
        self.assertEqual(list(struct.unpack("<14I", DP_REAL[3])), DP_REC)
        self.assertEqual(struct.unpack("<2I", DP_REAL[4]), (0x2a0003, 0x2a0040))
        self.assertEqual(struct.unpack("<2I", DP_REAL[5]), (0x2a0024, 0x2a0023))
        self.assertEqual(struct.unpack("<2I", DP_REAL[6]), (0x5f0007, 0x5f0023))
        self.assertEqual(DP_REAL[7], bytes.fromhex("4ff4c000"))           # mov.w r0, #0x600000
        self.assertEqual(struct.unpack("<I", DP_REAL[8])[0], 0x60001c)
        self.assertEqual(struct.unpack("<I", DP_REAL[9])[0], 0x2a0006)
        self.assertEqual(DP_REAL[10], b"model/DISPLAY\0")
        obj = (LIB_DIR / "libObj.so").read_bytes()
        for at in (0xcbb804, 0xcbb8bc, 0xcbbb2c, 0xcbbb78, 0xcf07e8):       # Sony's own Read1Byte calls (blx)
            h1, h2 = struct.unpack_from("<HH", obj, at)
            self.assertEqual((h1 >> 11, h2 & 0xd001), (0x1e, 0xc000), f"{at:#x}: blx (to ARM)")
            sg = (h1 >> 10) & 1
            i1, i2 = 1 - (((h2 >> 13) & 1) ^ sg), 1 - (((h2 >> 11) & 1) ^ sg)
            imm = (sg << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3ff) << 12) | ((h2 & 0x7ff) << 1)
            imm -= (1 << 25) if sg else 0
            self.assertEqual(((at + 4) & ~3) + imm, 0x106bd8, f"{at:#x}: AvbbcBackup::Read1Byte's PLT stub")

    def test_96_any_part_wrong_reads_nothing(self):
        for bad in range(11):
            c = self.on(dp_bad={bad})
            self.table(c)
            c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, 4)]
            self.steps(c, 20, dt=500)
            fp = self.vals(c, "hud_dp_fp")
            self.assertEqual(len(fp), 1)
            self.assertFalse(fp[0] & (1 << bad), f"part {bad} logged as wrong")
            self.assertEqual(c.dp_size_calls, [], f"part {bad}: no backup query")
            self.assertEqual(self.disp_calls(c), [], f"part {bad}: no model query")
        c = self.on()
        self.assertEqual(self.vals(c, "hud_dp_fp"), [0x87ff], "all 11 parts + the model reader")

    def test_97_waits_then_dumps_in_sonys_order(self):
        c = self.on()
        self.table(c)
        self.steps(c, 59)                                     # 2950 ms: nothing yet
        self.assertEqual(c.dp_size_calls, [])
        self.steps(c, 1)                                      # 3000 ms: the first 4 ids
        self.assertEqual(c.dp_size_calls, DP_HEAD[:4])
        self.steps(c, 4)
        order = DP_HEAD + [x for k in range(3) for x in (DP_CNT[k], DP_REC[k])]
        self.assertEqual(c.dp_size_calls, order, "head, then count + record of entries 0..n-1 only (n = 3)")
        self.assertEqual([r for r, _ in c.dp_read_calls], [i for i in order if i in c.dp_bk and len(c.dp_bk[i]) <= 40])
        self.assertEqual(self.vals(c, "hud_dp_bk_end"), [15])
        ids, szs = self.vals(c, "hud_dp_id"), self.vals(c, "hud_dp_sz")
        self.assertEqual(ids, order)
        want = {i: ((len(c.dp_bk[i]) << 16) | (len(c.dp_bk[i]) if len(c.dp_bk[i]) <= 40 else 0xffff))
                if i in c.dp_bk else 0xffffffff for i in order}
        self.assertEqual(szs, [want[i] for i in order])
        lines = self.dp(c)
        k = lines.index(f"hud_dp_id {DP_REC[0]:08x}")
        self.assertEqual(lines[k + 1:k + 4], ["hud_dp_sz 00050005", "hud_dp_d 00123499", "hud_dp_d 98000000"])
        k = lines.index("hud_dp_id 002a0023")
        self.assertEqual(lines[k + 1:k + 6], ["hud_dp_sz 000e000e", "hud_dp_d 02010000", "hud_dp_d 00000000",
                                              "hud_dp_d 00000000", "hud_dp_d 00000000"])
        k = lines.index(f"hud_dp_id {DP_REC[2]:08x}")
        self.assertEqual(lines[k + 1], "hud_dp_sz 0029ffff", "41 bytes: size logged, never read")
        self.assertEqual(lines[k + 2], "hud_dp_bk_end 0000000f", "the last id of the dump")
        self.steps(c, 20)
        self.assertEqual(len(c.dp_size_calls), 15, "once per ON")
        c.call("hud_life", 0)
        c.call("hud_life", 1)
        self.steps(c, 70)
        self.assertEqual(len(c.dp_size_calls), 30, "again after the next ON")

    def test_98_table_size_clamped_and_missing(self):
        c = self.on()
        c.dp_bk[0x2a0024] = b"\x30"                           # 48: Sony clamps to 14
        self.steps(c, 60 + 12)
        self.assertEqual(c.dp_size_calls, DP_HEAD + [x for k in range(14) for x in (DP_CNT[k], DP_REC[k])])
        c = self.on()                                          # no size at all: the head only
        self.steps(c, 60 + 3)
        self.assertEqual(c.dp_size_calls, DP_HEAD)
        self.assertEqual(self.vals(c, "hud_dp_bk_end"), [9])

    def model_round(self, c):
        self.steps(c, 40)                                      # 80 groups, 2 per step

    def test_99_model_values_new_changed_gone(self):
        c = self.on()
        c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, 4)]
        c.model[("model/DISPLAY", 3)] = [(0x12006010, 1, 0), (0x12006055, 5, 7)]
        c.model[("model/DISPLAY", 0)] = [(0x1200600b, 6, 0xdead0000)]   # a data block: never dereferenced
        self.steps(c, 62)                                     # wait + the head (no backup values)
        self.assertEqual(self.disp_calls(c), [])
        self.model_round(c)
        self.assertEqual(sorted({g for _, g in self.disp_calls(c)}), list(range(80)))
        self.assertEqual(len(self.disp_calls(c)), 80)
        self.assertEqual(set(self.vals(c, "hud_dp_g")), {(0 << 16) | 0x101, (3 << 16) | 0x102, (6 << 16) | 0x101})
        m, v = self.vals(c, "hud_dp_m"), self.vals(c, "hud_dp_v")
        self.assertEqual(sorted(zip(m, v)), sorted([((0 << 24) | (0x0b << 16) | 0x600, 0),
                                                    ((3 << 24) | (0x10 << 16) | 0x100, 0),
                                                    ((3 << 24) | (0x55 << 16) | 0x500, 7),
                                                    ((6 << 24) | (0x07 << 16) | 0x100, 4)]))
        n = len(c.log)
        self.model_round(c)
        self.assertEqual([x for x in c.log[n:] if not x.startswith("hud_dp_t ")], [], "nothing changed: no value lines")
        c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, 0)]                 # changed
        c.model[("model/DISPLAY", 3)] = [(0x12006055, 5, 7)]                 # 0x12006010 gone
        del c.model[("model/DISPLAY", 0)]                                    # group 0 stops answering
        c.model[("model/DISPLAY", 9)] = [(0x12006019, 1, 2)]                 # group 9 starts
        self.model_round(c)
        new = [x for x in c.log[n:]]
        self.assertIn("hud_dp_m 06070101", new)
        self.assertEqual(new[new.index("hud_dp_m 06070101") + 1], "hud_dp_v 00000000")
        self.assertIn("hud_dp_m 0310ff02", new)
        self.assertIn("hud_dp_g 00000000", new)
        self.assertIn("hud_dp_m 000bff02", new)
        self.assertIn("hud_dp_g 00090101", new)
        self.assertIn("hud_dp_m 09190100", new)
        self.assertTrue(new[0].startswith("hud_dp_t "), "a time stamp before the first line of a step")
        c.model[("model/DISPLAY", 0)] = [(0x1200600b, 6, 0xdead0000)]       # back after gone: logged as new
        n = len(c.log)
        self.model_round(c)
        self.assertIn("hud_dp_m 000b0600", c.log[n:])
        self.assertIn("hud_dp_g 00000101", c.log[n:])

    def test_100_log_capped(self):
        c = self.on()
        for g in range(20):
            c.model[("model/DISPLAY", g)] = [(0x12006000 + k, 1, g * 100 + k) for k in range(8)]
        self.steps(c, 62)
        for _ in range(4):
            self.model_round(c)
            for g in range(20):                                # every value changes every round
                c.model[("model/DISPLAY", g)] = [(i, t, v + 1) for i, t, v in c.model[("model/DISPLAY", g)]]
        dp = [x for x in self.dp(c) if not x.startswith(("hud_dp_fp", "hud_dp_full"))]
        self.assertEqual(len(dp), 900)
        self.assertEqual(len([x for x in c.log if x.startswith("hud_dp_full")]), 1)
        self.assertEqual(len([x for x in c.log if x.startswith("hud_dp_vfull")]), 1, "160 values > the 96 followed")

    def test_103_size_is_2a0024_types_2a0023(self):
        """h15b: Sony's lookup reads the size with Read1Byte from the first literal (+0xcbba10 = 0x2a0024) and the type
        bytes with ReadMultiByte from the second (+0xcbba14 = 0x2a0023); the camera: 0x2a0024 = 1 byte, 0x2a0023 = 14."""
        obj = (LIB_DIR / "libObj.so").read_bytes()
        for at, lit, stub in ((0xcbb800, 0x2a0024, 0x106bd8), (0xcbb824, 0x2a0023, 0x10615c)):
            hw = struct.unpack_from("<H", obj, at)[0]
            self.assertEqual(hw & 0xff00, 0x4800, f"{at:#x}: ldr r0, [pc, #imm]")
            self.assertEqual(struct.unpack_from("<I", obj, ((at + 4) & ~3) + (hw & 0xff) * 4)[0], lit)
            h1, h2 = struct.unpack_from("<HH", obj, at + 4 if at == 0xcbb800 else at + 2)
            sg = (h1 >> 10) & 1
            i1, i2 = 1 - (((h2 >> 13) & 1) ^ sg), 1 - (((h2 >> 11) & 1) ^ sg)
            imm = (sg << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3ff) << 12) | ((h2 & 0x7ff) << 1)
            imm -= (1 << 25) if sg else 0
            pc = at + 4 if at == 0xcbb800 else at + 2
            self.assertEqual(((pc + 4) & ~3) + imm, stub)
        c = self.on()
        c.dp_bk.update({0x2a0024: b"\x0e", 0x2a0023: bytes([1, 1, 2, 1, 1, 1, 1, 2, 1, 1, 1, 1, 1, 1])})
        self.steps(c, 60 + 20)
        self.assertEqual(c.dp_size_calls, DP_HEAD + [x for k in range(14) for x in (DP_CNT[k], DP_REC[k])],
                         "the camera's 14 entries, all dumped")
        self.assertEqual(self.vals(c, "hud_dp_bk_end"), [37])

    def test_104_time_stamp_every_2_s(self):
        c = self.on()
        self.steps(c, 60 + 3)
        t0 = len(c.log)
        self.steps(c, 200)                                    # 10 s, nothing changes
        ts = self.vals(c, "hud_dp_t")
        new = [int(x.split()[1], 16) for x in c.log[t0:] if x.startswith("hud_dp_t ")]
        self.assertGreaterEqual(len(new), 4)
        self.assertTrue(all(b - a <= 2050 for a, b in zip(new, new[1:])), new)
        self.assertEqual(ts, sorted(ts))

    def test_101_no_model_reader_no_model_reads(self):
        c = self.on(ex_bad={8})                               # getModelInfo not 4.04
        c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, 4)]
        self.steps(c, 63 + 40)
        self.assertEqual(self.vals(c, "hud_dp_fp"), [0x07ff])
        self.assertEqual(len(c.dp_size_calls), 9, "the backup dump still runs")
        self.assertEqual(self.disp_calls(c), [])

    def test_102_writes_only_its_log(self):
        c = self.on()
        self.table(c)
        c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, 4)]
        before = [bytes(c.uc.mem_read(pg, 0x1000)) for pg in DP_PAGES]
        self.steps(c, 63 + 80)
        self.assertEqual([bytes(c.uc.mem_read(pg, 0x1000)) for pg in DP_PAGES], before)
        self.assertEqual(set(c.fs), {"/tmp_bt/mods/cinema_hud.log", "/tmp_bt/mods/fn_tiles.log"} if FNTILES else {"/tmp_bt/mods/cinema_hud.log"})
        self.assertEqual(c.pl_live, [], "every list it opened is closed")


@unittest.skipUnless(DSCREEN and not HDINFO, "h16 Keep Screen: CINEMA_HUD_BUILD=build_dscreen (test build only)")
class TestKeepScreen(unittest.TestCase):
    """h16 (cinema_dscreen.inc.h): with HDMI connected and Info On, Sony's own "camera screen + HDMI" request (the one
    Sony sends for Info Off), once per event, judged, undone with Sony's own Info On request."""
    KEEP = [2, 0, 0, 0, 0, 0, 2, 0]   # Red Frame Medium, HDMI 4K Info+Face = Keep Screen

    def on(self, cfg=KEEP, **kw):
        kw.setdefault("dscreen", True)
        c = Cam(cfg=cfg, dprobe=True, audio=True, **kw)
        c.call("hud_life", 1)
        return c

    def steps(self, c, ms, dt=50):
        for _ in range(ms // dt):
            c.now_ms += dt
            c.call("hud_step", c.now_ms)

    @staticmethod
    def state(c, lot=4, info=1, b63=1, scr=0):
        c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, lot)]
        c.model[("model/DISPLAY", 0x20)] = [(0x1200600b, 1, scr)]
        c.bkup[0x01070a47] = bytes([info])
        c.bkup[0x01070b63] = bytes([b63])

    def ds(self, c):
        return [x for x in c.log if x.startswith("hud_ds") and not x.startswith("hud_ds_t ")]

    def test_105_parts_are_sonys_4_04_bytes(self):
        """hud_ds_api: Sony's two helpers (Thumb), each building {0x12006010: 0 / 1} and tail-calling the veneer to
        CmnViewModelIfWrapper::requestModelExecute with "model/DISPLAY" and group 0x13; the three literals."""
        c = Cam(dscreen=True)
        words = struct.unpack("<5I", c.uc.mem_read(MOD_BASE + SYMS["symbols"]["hud_ds_api"], 20))
        self.assertEqual(list(words), [DS_PARTS[0][0] | 1, DS_PARTS[1][0] | 1] + [a for a, _, _ in DS_PARTS[2:]])
        rel = {off: (lib, old) for off, lib, old in c.relocs}
        base = SYMS["symbols"]["hud_ds_api"]
        self.assertEqual([rel.get(base + 4 * i) for i in range(5)],
                         [("viewUnified2.so", (REF_VU + 0x2d1a0c) | 1), ("viewUnified2.so", (REF_VU + 0x2d196c) | 1),
                          ("viewUnified2.so", REF_VU + 0x2d1968), ("viewUnified2.so", REF_VU + 0x2d1938),
                          ("viewUnified2.so", REF_VU + 0x2d1280)])
        on, off = DS_REAL[0], DS_REAL[1]
        self.assertEqual([k for k in range(80) if on[k] != off[k]], [8, 16, 24, 26, 32, 33, 42, 43, 58, 64, 68, 76, 77],
                         "the same code: only the value (+0x1a), the branch offsets and the name offset differ")
        self.assertEqual((on[26], off[26]), (0, 1), "movs r1, #0 / #1: the value")

        def t32(va, b, k):
            """Target of the 32-bit Thumb BL / BLX / B.W at b[k:k+4] (helper at va)."""
            hw1, hw2 = struct.unpack_from("<2H", b, k)
            s_, j1, j2 = (hw1 >> 10) & 1, (hw2 >> 13) & 1, (hw2 >> 11) & 1
            imm = (s_ << 24) | ((1 - (j1 ^ s_)) << 23) | ((1 - (j2 ^ s_)) << 22) | ((hw1 & 0x3ff) << 12) | ((hw2 & 0x7ff) << 1)
            if s_: imm -= 1 << 25
            pc = va + k + 4
            return ((pc & ~3) if (hw2 & 0xd000) == 0xc000 else pc) + imm   # BLX: from Align(PC, 4)
        for k in (6, 14, 22, 30, 40, 56, 62, 66):
            self.assertEqual(t32(0x2d1a0c, on, k), t32(0x2d196c, off, k), f"+{k:#x}: the same callee")
        self.assertEqual(t32(0x2d1a0c, on, 56), 0x15aa54, "b.w: the veneer to requestModelExecute")
        for va, b in ((0x2d1a0c, on), (0x2d196c, off)):
            self.assertEqual(b[0x2e:0x30], bytes.fromhex("1321"), "movs r1, #0x13: the group")
            self.assertEqual(struct.unpack_from("<I", b, 0x48)[0], 0x12006010, "the value id")
            lit = struct.unpack_from("<I", b, 0x4c)[0]
            self.assertEqual(_lib_bytes("viewUnified2.so", va + 0x32 + 4 + lit, 14), b"model/DISPLAY\0")
        self.assertEqual(_lib_bytes("viewUnified2.so", 0x15aa54, 4), bytes.fromhex("7847c046"), "bx pc; mov r8, r8: the Thumb->ARM veneer")
        from elftools.elf.elffile import ELFFile
        with (LIB_DIR / "viewUnified2.so").open("rb") as f:
            elf = ELFFile(f)
            rel2, dsym = elf.get_section_by_name(".rel.plt"), elf.get_section_by_name(".dynsym")
            got = {dsym.get_symbol(r["r_info_sym"]).name: r["r_offset"] for r in rel2.iter_relocations()}

        def rot(w):
            r, v = (w >> 8) & 0xf, w & 0xff
            return ((v >> (2 * r)) | (v << (32 - 2 * r))) & 0xffffffff
        w0, w1, w2 = struct.unpack("<3I", _lib_bytes("viewUnified2.so", 0x15aa58, 12))
        self.assertEqual(0x15aa58 + 8 + rot(w0) + rot(w1) + (w2 & 0xfff),
                         got["_ZN21CmnViewModelIfWrapper19requestModelExecuteEPKcmP9ParamList"])
        self.assertEqual([struct.unpack("<I", b)[0] for b in DS_REAL[2:]], [0x01070a47, 0x01070b63, 0x12006007])

    def test_106_any_bad_part_never_requests(self):
        for bad in ({"ds_bad": (0,)}, {"ds_bad": (1,)}, {"ds_bad": (2,)}, {"ds_bad": (3,)}, {"ds_bad": (4,)},
                    {"dscreen": False}, {"dp_bad": (10,)}, {"am_bad": ("bk",)}, {"ex_bad": (8,)}):
            c = self.on(**bad)
            self.state(c)
            self.steps(c, 20000)
            self.assertEqual(c.ds_calls, [], bad)
            fp = [x for x in c.log if x.startswith("hud_ds_fp")]
            self.assertEqual(len(fp), 1, bad)
            self.assertNotEqual(int(fp[0].split()[1], 16) & 0x71f, 0x71f, bad)
        c = self.on()
        self.assertIn("hud_ds_fp 0000071f", c.log, "all parts: 0x71f")

    def test_107_one_request_after_settle_then_ok(self):
        c = self.on()
        self.state(c)
        self.steps(c, 2000)
        self.assertEqual(c.ds_calls, [], "Sony's screen-off must hold 2 s first")
        self.steps(c, 1000)
        self.assertEqual([k for k, _ in c.ds_calls], ["on"])
        self.steps(c, 30000)
        self.assertEqual([k for k, _ in c.ds_calls], ["on"], "the screen came on: nothing more")
        self.assertEqual(self.ds(c), ["hud_ds_fp 0000071f", "hud_ds_st 04000101", "hud_ds_send 00000001",
                                      "hud_ds_st 04010101", "hud_ds_ok 00000001"])
        self.assertEqual(c.pl_live, [], "every list it opened is closed")

    def test_108_no_effect_fails_once_no_blind_retry(self):
        c = self.on()
        c.ds_effect = False
        self.state(c)
        self.steps(c, 60000)
        self.assertEqual([k for k, _ in c.ds_calls], ["on"])
        self.assertIn("hud_ds_fail 00000000", c.log)
        self.state(c, info=0)                        # Info Off: Sony's own request rules, ours re-arms
        self.steps(c, 1000)
        self.state(c, info=1)
        self.steps(c, 4000)
        self.assertEqual([k for k, _ in c.ds_calls], ["on", "on"])

    def test_109_only_when_every_condition_holds(self):
        for cfg, st in (([2, 0, 0, 0, 0, 0, 0, 0], {}), ([2, 0, 0, 0, 0, 0, 1, 0], {}),
                        (self.KEEP, {"lot": 0}), (self.KEEP, {"lot": 5}), (self.KEEP, {"info": 0}),
                        (self.KEEP, {"info": 2}), (self.KEEP, {"b63": 0}), (self.KEEP, {"scr": 1})):
            c = self.on(cfg=cfg)
            self.state(c, **st)
            self.steps(c, 20000)
            self.assertEqual(c.ds_calls, [], (cfg[6], st))
        c = self.on()
        self.state(c)
        del c.model[("model/DISPLAY", 0x20)]         # screen value missing: never guessed
        self.steps(c, 20000)
        self.assertEqual(c.ds_calls, [])
        c = self.on()
        self.state(c)
        del c.bkup[0x01070a47]                       # Info not readable
        self.steps(c, 20000)
        self.assertEqual(c.ds_calls, [])

    def test_110_undo_only_after_ours(self):
        c = self.on()
        self.state(c)
        self.steps(c, 6000)
        self.assertEqual([k for k, _ in c.ds_calls], ["on"])
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.steps(c, 3000)
        self.assertEqual([k for k, _ in c.ds_calls], ["on", "off"], "Sony's Info On request, once")
        self.assertIn("hud_ds_undo 00000001", c.log)
        self.steps(c, 20000)
        self.assertEqual(len(c.ds_calls), 2)
        c = self.on(cfg=[2, 0, 0, 0, 0, 0, 0, 0])    # never Keep Screen: nothing to undo
        self.state(c)
        self.steps(c, 3000)
        c.call("hud_life", 0)
        self.assertEqual(c.ds_calls, [])
        c = self.on()                                # Cinema HUD OFF after ours: undone once
        self.state(c)
        self.steps(c, 6000)
        c.call("hud_life", 0)
        self.assertEqual([k for k, _ in c.ds_calls], ["on", "off"])
        c = self.on()                                # Info Off by the user after ours: Sony's, nothing to undo
        self.state(c)
        self.steps(c, 6000)
        self.state(c, info=0, scr=1)
        self.steps(c, 1000)
        c.call("hud_life", 0)
        self.assertEqual([k for k, _ in c.ds_calls], ["on"])

    def test_111_sony_turns_it_off_again_capped(self):
        c = self.on()
        self.state(c)
        for _ in range(14):                          # Sony switches the screen off again every 6 s
            self.steps(c, 6000)
            c.model[("model/DISPLAY", 0x20)] = [(0x1200600b, 1, 0)]
        times = [t for _, t in c.ds_calls]
        self.assertEqual(len(times), 10, "at most 10 requests per ON")
        self.assertTrue(all(b - a >= 3000 for a, b in zip(times, times[1:])), times)
        self.assertIn("hud_ds_max 0000000a", c.log)

    def test_112_no_files_no_mem_no_backup_writes(self):
        c = self.on()
        self.state(c)
        before = bytes(c.uc.mem_read(DS_PAGE, 0x1000))
        self.steps(c, 30000)
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.steps(c, 1000)
        self.assertEqual(bytes(c.uc.mem_read(DS_PAGE, 0x1000)), before)
        self.assertEqual(set(c.fs), {"/tmp_bt/mods/cinema_hud.log", "/tmp_bt/mods/fn_tiles.log"} if FNTILES else {"/tmp_bt/mods/cinema_hud.log"}, "no /dev/mem, no other file")
        self.assertEqual(c.ffc_maps + c.ffc_code_maps, [], "no Focus Frame write route")
        self.assertTrue(all(fl & 3 == 0 and prot == 1 for fl, prot, _ in c.avcam_maps),
                        "only Cinema HUD's existing read-only Open Gate reads")
        self.assertTrue(all(i in (0x01070a47, 0x01070b63) or 0x0107069f <= i <= 0x010706ad or i == 0x010703d0
                            for i, _ in c.bk_calls), "Bkup_Read only (no write stub exists here)")
        self.assertEqual(c.pl_live, [])


@unittest.skipUnless(HDINFO, "h17 Both Screens: normal build + build_hdinfo")
class TestBothScreens(unittest.TestCase):
    """h17 (cinema_hdinfo.inc.h): with HDMI connected and Info Off (Sony: camera screen + HDMI, info layer off), Sony's own
    info layer request {0x12006010: 1} (helper +0x2d196c, "off" in ds_calls), judged, sent again after Sony's own resets
    (h17b: DISP / menu = a change of Sony's screen), undone with Sony's own Info Off request {0x12006010: 0} (helper
    +0x2d1a0c, "on" in ds_calls)."""
    BOTH = [2, 0, 0, 0, 0, 0, 2, 0]   # Red Frame Medium, HDMI 4K Info+Face = Both Screens
    SEND, UNDO = "off", "on"

    def on(self, cfg=BOTH, **kw):
        kw.setdefault("dscreen", True)
        c = Cam(cfg=cfg, dprobe=DPROBE, audio=True, **kw)
        c.call("hud_life", 1)
        return c

    def steps(self, c, ms, dt=50):
        for _ in range(ms // dt):
            c.now_ms += dt
            c.call("hud_step", c.now_ms)

    @staticmethod
    def state(c, lot=4, info=0, b63=1, scr=1, ly=0, oss=0):
        c.model[("model/DISPLAY", 6)] = [(0x12006007, 1, lot)]
        c.model[("model/DISPLAY", 0x20)] = [(0x1200600b, 1, scr)]
        c.model[("model/DISPLAY", 0x0c)] = [(0x1200600b, 1, ly)]
        c.bkup[0x01070a47] = bytes([info])
        c.bkup[0x01070b63] = bytes([b63])
        c.bkup[0x01070ee6] = bytes([oss])

    def ds(self, c):
        return [x for x in c.log if x.startswith("hud_ds") and not x.startswith("hud_ds_t ")]

    def disp(self, c):
        """h17b: Sony's screen changes (a DISP press, a menu): it builds a new live-view item (Sony Info tracks it)."""
        self.wid = getattr(self, "wid", 0x5000) + 1
        w = c.widget(SI_VT[self.wid % 14], self.wid, 1)
        self.assertEqual(c.set_mode(w, 2), 2)

    def layer(self, c, v):
        c.model[("model/DISPLAY", 0x0c)] = [(0x1200600b, 1, v)]

    def kinds(self, c):
        return [k for k, _ in c.ds_calls]

    def test_113_parts_and_menu(self):
        c = Cam(dscreen=True)
        nwords = 8 if DPROBE else 9
        words = struct.unpack(f"<{nwords}I", c.uc.mem_read(MOD_BASE + SYMS["symbols"]["hud_ds_api"], nwords * 4))
        want = ([HD_PARTS[0][0] | 1, HD_PARTS[1][0] | 1] + [a for a, _, _ in HD_PARTS[2:5]]
                + [HD_PARTS[5][0] | 1, HD_PARTS[6][0] | 1, HD_PARTS[7][0]])
        if not DPROBE:
            want.append(LIVE_VU + DS_DISPLAY_OFF)
        self.assertEqual(list(words), want)
        self.assertEqual((DS_REAL[0][26], DS_REAL[1][26]), (0, 1), "+0x2d1a0c sends 0, +0x2d196c sends 1")
        self.assertEqual((HD_REAL[5][26], HD_REAL[6][26]), (7, 3), "+0x2d1a5c sends 7, +0x2d19bc sends 3")
        self.assertEqual(HD_REAL[7], DS_PATCH_STOCK, "4.04 stock enterConcurrentHdmiMode bytes match")
        self.assertEqual(c.submenu()[3][6], ("HDMI 4K Info+Face", 2, ["Off", "On", "Both Screens"]))
        c = self.on()
        self.assertIn("hud_ds_fp 0000077f", c.log)

    def test_114_any_bad_part_never_requests(self):
        bad_disp = {"dp_bad": (10,)} if DPROBE else {"ds_bad": (8,)}
        for bad in ({"ds_bad": (0,)}, {"ds_bad": (1,)}, {"ds_bad": (2,)}, {"ds_bad": (3,)}, {"ds_bad": (4,)},
                    {"ds_bad": (5,)}, {"ds_bad": (6,)},
                    {"dscreen": False}, bad_disp, {"am_bad": ("bk",)}, {"ex_bad": (8,)}):
            c = self.on(**bad)
            self.state(c)
            self.steps(c, 20000)
            self.assertEqual(c.ds_calls, [], bad)
            self.assertEqual(c.fb_calls, [], bad)
            self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_STOCK, bad)

    def test_115_one_request_after_settle_then_ok(self):
        c = self.on()
        self.state(c)
        self.steps(c, 500)
        self.assertEqual(c.ds_calls, [], "h17c: layer off 0.3 s, Sony's screen still 0.5 s (plug-in counts as a change)")
        self.steps(c, 300)
        self.assertEqual(self.kinds(c), [self.SEND])
        self.assertEqual(c.fb_calls, [(7, c.ds_calls[0][1])], "h17d: Face Box on HDMI requested alongside info layer")
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_TARGET)
        self.steps(c, 30000)
        self.assertEqual(self.kinds(c), [self.SEND], "the layer came on: nothing more")
        self.assertEqual(self.ds(c), ["hud_ds_fp 0000077f", "hud_dsp_on 00000002", "hud_ds_st 04010001",
                                      "hud_ds_ly 00000000", "hud_ds_send 00000001", "hud_ds_ly 00000100",
                                      "hud_ds_ok 00000001"])
        self.assertEqual(c.pl_live, [], "every list it opened is closed")

    def test_116_no_effect_pauses_then_stops_after_three(self):
        c = self.on()
        c.ds_effect = False
        self.state(c)
        self.steps(c, 10000)
        self.assertEqual(self.kinds(c), [self.SEND])
        self.assertIn("hud_ds_fail 00000001", c.log)
        self.steps(c, 20000)
        self.assertEqual(len(c.ds_calls), 1, "a fail pauses 30 s")
        self.steps(c, 80000)
        self.assertEqual(len(c.ds_calls), 3)
        self.assertIn("hud_ds_fail 00000002", c.log)
        self.assertIn("hud_ds_stop 00000003", c.log)
        self.disp(c)                                 # stopped: even Sony's screen changes don't re-arm it
        self.steps(c, 60000)
        self.assertEqual(len(c.ds_calls), 3)
        self.state(c, info=1, scr=0)                 # Info On: Sony's way; ours starts again
        self.steps(c, 1000)
        self.state(c)
        self.steps(c, 4000)
        self.assertEqual(len(c.ds_calls), 4)

    def test_116b_a_screen_change_ends_a_pause(self):
        c = self.on()
        c.ds_effect = False
        self.state(c)
        self.steps(c, 6000)
        self.assertIn("hud_ds_fail 00000001", c.log)
        self.disp(c)
        self.steps(c, 3000)
        self.assertEqual(len(c.ds_calls), 2, "Sony's screen changed: no 30 s wait")

    def test_117_only_when_every_condition_holds(self):
        for cfg, st in (([2, 0, 0, 0, 0, 0, 0, 0], {}), ([2, 0, 0, 0, 0, 0, 1, 0], {}),
                        (self.BOTH, {"lot": 0}), (self.BOTH, {"lot": 5}), (self.BOTH, {"info": 1}),
                        (self.BOTH, {"info": 2}), (self.BOTH, {"b63": 0}), (self.BOTH, {"scr": 0}),
                        (self.BOTH, {"oss": 1}), (self.BOTH, {"ly": 1})):
            c = self.on(cfg=cfg)
            self.state(c, **st)
            self.steps(c, 20000)
            self.assertEqual(c.ds_calls, [], (cfg[6], st))
        for gone in (("model", ("model/DISPLAY", 0x0c)), ("model", ("model/DISPLAY", 0x20)),
                     ("bkup", 0x01070a47), ("bkup", 0x01070ee6)):
            c = self.on()
            self.state(c)
            del getattr(c, gone[0])[gone[1]]         # a value not readable: never guessed
            self.steps(c, 20000)
            self.assertEqual(c.ds_calls, [], gone)
        c = self.on()
        self.state(c)
        c.rec = 1                                    # h17c: recording no longer waits (owner: info while recording)
        self.steps(c, 1000)
        self.assertEqual(self.kinds(c), [self.SEND], "while recording")
        self.assertIn("hud_rec 00000001", c.log)
        self.steps(c, 1500)
        self.layer(c, 0)                             # Sony turns it off ~1.3-2.7 s after REC starts (camera run)
        self.steps(c, 800)
        self.assertEqual(self.kinds(c), [self.SEND, self.SEND], "back within 0.8 s, still recording")
        self.assertNotIn("hud_ds_flap", " ".join(c.log), "REC start is a screen change: Sony's reset, not a flap")

    def test_118_undo_only_after_ours(self):
        c = self.on()
        self.state(c)
        self.steps(c, 6000)
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.steps(c, 3000)
        self.assertEqual(self.kinds(c), [self.SEND, self.UNDO], "Sony's Info Off request, once")
        self.assertEqual([v for v, _ in c.fb_calls], [7, 3], "Face Box 7 on send, restored to 3 on undo")
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_STOCK)
        self.assertIn("hud_ds_undo 00000001", c.log)
        self.steps(c, 20000)
        self.assertEqual(len(c.ds_calls), 2)
        c = self.on(cfg=[2, 0, 0, 0, 0, 0, 0, 0])    # never Both Screens: nothing to undo
        self.state(c)
        self.steps(c, 3000)
        c.call("hud_life", 0)
        self.assertEqual(c.ds_calls, [])
        self.assertEqual(c.fb_calls, [])
        c = self.on()                                # Cinema HUD OFF after ours: undone once
        self.state(c)
        self.steps(c, 6000)
        c.call("hud_life", 0)
        self.assertEqual(self.kinds(c), [self.SEND, self.UNDO])
        self.assertEqual([v for v, _ in c.fb_calls], [7, 3])
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_STOCK)
        c = self.on()                                # zero-dropout path raised ly=1 without resend: undo restores both
        self.state(c, ly=1)
        self.steps(c, 2000)
        self.assertEqual(c.ds_calls, [])
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.assertEqual(self.kinds(c), [self.UNDO])
        self.assertEqual([v for v, _ in c.fb_calls], [3])
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_STOCK)
        c = self.on()                                # Info On by the user after ours: Sony's, nothing to undo
        self.state(c)
        self.steps(c, 6000)
        self.state(c, info=1, scr=0, ly=1)
        self.steps(c, 1000)
        c.call("hud_life", 0)
        self.assertEqual(self.kinds(c), [self.SEND], "Sony's own Info On path: nothing of ours to undo")
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_STOCK)

    def test_119_sony_resets_after_menus_capped_per_connection(self):
        c = self.on()
        self.state(c)
        for _ in range(205):                         # a menu: Sony's screen changes, its enter resets the layer 5 s later
            self.disp(c)
            self.steps(c, 5000, dt=250)
            self.layer(c, 0)
            self.steps(c, 3000, dt=250)
        times = [t for _, t in c.ds_calls]
        self.assertEqual(len(times), 200, "at most 200 requests per HDMI connection")
        self.assertTrue(all(b - a >= 1000 for a, b in zip(times, times[1:])), times)
        self.assertIn("hud_ds_max 000000c8", c.log)
        self.assertNotIn("hud_ds_flap", " ".join(c.log), "resets after a screen change are Sony's")
        self.state(c, lot=0, ly=1)                   # unplugged: a new connection starts fresh
        self.steps(c, 1000)
        self.state(c)
        self.steps(c, 3000)
        self.assertEqual(len(c.ds_calls), 201)

    def test_120_no_files_no_mem_no_backup_writes(self):
        c = self.on()
        self.state(c)
        before = bytes(c.uc.mem_read(DS_PAGE, 0x1000))
        self.steps(c, 30000)
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.steps(c, 1000)
        self.assertEqual(bytes(c.uc.mem_read(DS_PAGE, 0x1000)), before)
        self.assertEqual(c.hdmi_pages(), [
            _lib_bytes(lib, off, 0x1000) for _, lib, off in HDMI_PAGES
        ], "enterConcurrentHdmiMode stock bytes fully restored")
        self.assertEqual(set(c.fs), {"/tmp_bt/mods/cinema_hud.log", "/tmp_bt/mods/fn_tiles.log"} if FNTILES else {"/tmp_bt/mods/cinema_hud.log"}, "no /dev/mem, no other file")
        self.assertEqual(c.ffc_maps + c.ffc_code_maps, [], "no Focus Frame write route")
        self.assertTrue(all(fl & 3 == 0 and prot == 1 for fl, prot, _ in c.avcam_maps),
                        "only Cinema HUD's existing read-only Open Gate reads")
        self.assertTrue(all(i in (0x01070a47, 0x01070b63, 0x01070ee6) or 0x0107069f <= i <= 0x010706ad or i == 0x010703d0
                            for i, _ in c.bk_calls), "Bkup_Read only (no write stub exists here)")
        self.assertEqual(c.pl_live, [])


    def test_121_disp_resets_info_comes_back(self):
        c = self.on()
        self.state(c)
        self.steps(c, 6000)
        self.assertEqual(len(c.ds_calls), 1)
        for n in range(2, 6):                        # each DISP press: Sony resets the layer ~1.5 s later
            self.disp(c)
            self.steps(c, 1500)
            self.layer(c, 0)
            t0 = c.now_ms
            self.steps(c, 3000)
            self.assertEqual(len(c.ds_calls), n, "info back after DISP")
            self.assertLessEqual(c.ds_calls[-1][1] - t0, 500, "h17c: within 0.5 s of Sony's reset (h17b: 4-5 s)")
            self.assertEqual(c.model[("model/DISPLAY", 0x0c)][0][2], 1)
        sends = [t for _, t in c.ds_calls]
        self.assertTrue(all(b - a >= 1000 for a, b in zip(sends, sends[1:])))
        # the camera run: a request lands, more DISP presses undo it before a poll sees it on
        c = self.on()
        c.ds_effect = False
        self.state(c)
        self.steps(c, 700)
        self.assertEqual(len(c.ds_calls), 1)
        c.ds_effect = True                           # Sony handles the next request
        self.disp(c)
        self.steps(c, 400)
        self.disp(c)
        self.steps(c, 3000)
        self.assertIn("hud_ds_skip 00000000", c.log)
        self.assertNotIn("hud_ds_fail", " ".join(c.log), "undone by Sony's screen change: not a fail")
        self.assertEqual(len(c.ds_calls), 2, "sent again after the last DISP press")
        self.assertEqual(c.model[("model/DISPLAY", 0x0c)][0][2], 1)
        # a burst of presses: one request, 2 s after the last one
        c = self.on()
        self.state(c)
        self.steps(c, 6000)
        self.layer(c, 0)
        for _ in range(6):
            self.disp(c)
            self.steps(c, 300)
        self.assertEqual(len(c.ds_calls), 1, "nothing while DISP is pressed faster than every 0.5 s")
        self.steps(c, 1000)
        self.assertEqual(len(c.ds_calls), 2)

    def test_122_resets_with_no_screen_change_pause_then_stop(self):
        c = self.on()
        self.state(c)
        self.steps(c, 9000)                          # plug-in was a screen change: 8 s window over
        for _ in range(3):                           # Sony turns it off again by itself, screen unchanged
            self.layer(c, 0)
            self.steps(c, 9000)
        self.assertIn("hud_ds_flap 00000001", c.log)
        n = len(c.ds_calls)
        self.layer(c, 0)
        self.steps(c, 20000)
        self.assertEqual(len(c.ds_calls), n, "paused 30 s")
        self.disp(c)                                 # a screen change ends the pause
        self.steps(c, 3000)
        self.assertEqual(len(c.ds_calls), n + 1)
        c = self.on()
        self.state(c)
        self.steps(c, 9000)
        for _ in range(40):
            self.layer(c, 0)
            self.steps(c, 9000)
        self.assertIn("hud_ds_stop 00000003", c.log)
        self.assertLessEqual(len(c.ds_calls), 10, "three pauses, then stopped")
        n = len(c.ds_calls)
        self.disp(c)
        self.layer(c, 0)
        self.steps(c, 20000)
        self.assertEqual(len(c.ds_calls), n, "stopped stays stopped")

    def test_123_quick_steps_while_waiting(self):
        """h17c: the HUD step runs only inside a render. While Both Screens waits to put the info back (layer off), the
        render hook asks for a repaint 150 ms after the last step (reason bit 5), so the request goes out within ~0.7 s
        instead of at Sony's next render; once the layer is on, no more repaints of ours (Show: no other beat)."""
        def forced(c, t0, t1):
            out = []
            for t in range(t0, t1, 10):
                c.now_ms = t
                if c.render():
                    out.append(t)
            return out
        def rh(c):
            return struct.unpack("<16I", c.uc.mem_read(c.bss + TestExposureInfo.RH_OFF, 64))
        c = self.on()
        self.state(c)
        c.now_ms = 100
        self.assertTrue(c.render(dirty=True))        # Sony renders once by itself: the step sees HDMI, layer off
        ts = forced(c, 110, 4000)
        self.assertTrue(ts and ts[0] <= 260, ts)
        self.assertEqual(len(c.ds_calls), 1, ts)
        sent = c.ds_calls[0][1]
        self.assertLessEqual(sent, 900, ts)
        self.assertTrue(all(b - a >= 150 for a, b in zip(ts, ts[1:])), ts)
        self.assertEqual([t for t in ts if t > sent + 200], [], f"layer on: no more repaints of ours {ts}")
        self.assertTrue(rh(c)[2] & 32, "reason bit 5")
        self.assertEqual(rh(c)[15], 0, "waiting flag off")
        self.layer(c, 0)                             # Sony's reset with no render of its own: we still notice
        c.now_ms = 4100
        c.render(dirty=True)
        ts = forced(c, 4110, 6000)
        self.assertEqual(len(c.ds_calls), 2, ts)
        self.assertLessEqual(c.ds_calls[1][1] - 4100, 700, ts)
        c = self.on(cfg=[2, 0, 0, 0, 0, 0, 1, 0])     # not Both Screens: never a beat of ours
        self.state(c)
        c.now_ms = 100
        c.render(dirty=True)
        self.assertEqual(forced(c, 110, 3000), [110], "only the first drawing's one repaint (every build)")
        self.assertFalse(rh(c)[2] & 32)

    def test_124_quick_disp_equal_trk_n_skips_not_fails(self):
        """h17d Fix 1: replacing widgets across DISP such that si->trk_n returns equal must still bump ds_sig."""
        for sony_info in (0, 1):
            c = self.on(cfg=[2, 0, 0, 0, 0, sony_info, 2, 0])
            self.wid = getattr(self, "wid", 0x6000) + 10
            w_old = c.widget(SI_VT[0], self.wid, 1)
            self.assertEqual(c.set_mode(w_old, 2), 2)
            c.ds_effect = False
            self.state(c)
            self.steps(c, 700)
            self.assertEqual(len(c.ds_calls), 1, sony_info)
            c.ds_effect = True
            # Equal-trk_n widget churn (-1 destroyed, +1 shown): trk_n ends back at 1
            c.destroy(w_old)
            w_new = c.widget(SI_VT[1], self.wid + 1, 1)
            self.assertEqual(c.set_mode(w_new, 2), 2)
            self.steps(c, 3000)
            self.assertIn("hud_ds_skip 00000000", c.log, sony_info)
            self.assertNotIn("hud_ds_fail", " ".join(c.log), sony_info)
            self.assertEqual(len(c.ds_calls), 2, sony_info)
            self.assertEqual(c.model[("model/DISPLAY", 0x0c)][0][2], 1, sony_info)

    def test_125_face_box_and_zero_dropout_patch_lifecycle(self):
        """h17d Fix 2 + Fix 3: 0 -> Both Screens patches +0x2d2b80 R-X, restores exact stock bytes on 2 -> 0 / OFF."""
        stock_pages = [_lib_bytes(lib, off, 0x1000) for _, lib, off in HDMI_PAGES]
        c = self.on(cfg=[2, 0, 0, 0, 0, 0, 0, 0])
        self.assertEqual(c.hdmi_pages(), stock_pages, "Off touches nothing")
        c.set_cfg(self.BOTH)
        c.call("hud_cfg", 2)
        self.assertIn("hud_dsp_on 00000002", c.log)
        vu_now, ob_now = c.hdmi_pages()
        self.assertEqual(ob_now, stock_pages[1], "libObj page untouched by Both Screens")
        diffs = [k for k, (a, b) in enumerate(zip(stock_pages[0], vu_now)) if a != b]
        patch_off = DS_PATCH_ADDR - HDMI_PAGES[0][0]
        self.assertTrue(diffs and all(patch_off <= k < patch_off + 18 for k in diffs), diffs)
        self.assertEqual(vu_now[patch_off:patch_off + 18], DS_PATCH_TARGET)
        self.assertEqual(c.mprots[-1], (HDMI_PAGES[0][0], 0x1000, 5), "restored R-X after patch")
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.assertIn("hud_dsp_off 00000001", c.log)
        self.assertEqual(c.hdmi_pages(), stock_pages, "exact stock bytes restored on 2 -> 0")
        self.assertEqual(c.mprots[-1], (HDMI_PAGES[0][0], 0x1000, 5), "restored R-X after unpatch")

    def test_126_zero_dropout_fault_injection_and_h12_mutual_exclusion(self):
        """h17d Fix 3: foreign/bad bytes, mprotect fail, rollback on spoil, and mutual exclusion h12 <-> Both Screens."""
        stock_pages = [_lib_bytes(lib, off, 0x1000) for _, lib, off in HDMI_PAGES]
        # 1. Foreign bytes already equal to target: never claim ownership, never overwrite on disable
        c = Cam(cfg=[2, 0, 0, 0, 0, 0, 0, 0], dprobe=True, dscreen=True, audio=True)
        c.uc.mem_protect(HDMI_PAGES[0][0], 0x1000, 7)
        c.uc.mem_write(DS_PATCH_ADDR, DS_PATCH_TARGET)
        c.uc.mem_protect(HDMI_PAGES[0][0], 0x1000, 5)
        c.set_cfg(self.BOTH)
        c.call("hud_life", 1)
        self.assertIn("hud_dsp_other 00000002", c.log)
        c.set_cfg([2, 0, 0, 0, 0, 0, 0, 0])
        c.call("hud_cfg", 2)
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_TARGET, "never overwrote foreign target")

        # 2. Bad / foreign bytes: fail closed without mprotect
        c = Cam(cfg=[2, 0, 0, 0, 0, 0, 0, 0], dprobe=True, dscreen=True, audio=True)
        c.uc.mem_protect(HDMI_PAGES[0][0], 0x1000, 7)
        c.uc.mem_write(DS_PATCH_ADDR, b"\x00\xbf" + DS_PATCH_STOCK[2:])
        c.uc.mem_protect(HDMI_PAGES[0][0], 0x1000, 5)
        c.set_cfg(self.BOTH)
        c.call("hud_life", 1)
        self.assertIn("hud_dsp_bad 00000000", c.log)
        self.assertEqual(c.mprots, [], "refused before mprotect")

        # 3. mprotect failure: fail closed, stock intact
        c = Cam(cfg=[2, 0, 0, 0, 0, 0, 0, 0], dprobe=True, dscreen=True, audio=True)
        c.mprot_fail = HDMI_PAGES[0][0]
        c.set_cfg(self.BOTH)
        c.call("hud_life", 1)
        self.assertIn("hud_dsp_mprot 00000000", c.log)
        self.assertEqual(c.hdmi_pages(), stock_pages)

        # 4. Readback spoil: rolls back to exact stock bytes and R-X
        c = Cam(cfg=[2, 0, 0, 0, 0, 0, 0, 0], dprobe=True, dscreen=True, audio=True)
        c.flush_spoil = (DS_PATCH_ADDR + 6, struct.unpack_from("<H", DS_PATCH_STOCK, 6)[0])
        c.set_cfg(self.BOTH)
        c.call("hud_life", 1)
        self.assertTrue(any(x.startswith("hud_dsp_rollback ") for x in c.log), c.log)
        self.assertEqual(c.hdmi_pages(), stock_pages, "rollback restored exact stock")
        self.assertEqual(c.mprots[-1], (HDMI_PAGES[0][0], 0x1000, 5))

        # 5. Direct switching 1 (h12) <-> 2 (Both Screens) <-> 1, then HUD OFF
        c = self.on(cfg=[2, 0, 0, 0, 0, 0, 1, 0])
        self.assertIn("hud_hdmi_on 0000002a", c.log)
        self.assertEqual(c.hdmi_read(), HDMI_TGT)
        c.set_cfg(self.BOTH)
        c.call("hud_cfg", 2)
        self.assertIn("hud_hdmi_off 00000015", c.log)
        self.assertIn("hud_dsp_on 00000002", c.log)
        self.assertEqual(bytes(c.uc.mem_read(DS_PATCH_ADDR, 18)), DS_PATCH_TARGET)
        self.assertEqual(c.hdmi_pages()[1], stock_pages[1])
        c.set_cfg([2, 0, 0, 0, 0, 0, 1, 0])
        c.call("hud_cfg", 2)
        self.assertIn("hud_dsp_off 00000001", c.log)
        self.assertEqual(c.hdmi_read(), HDMI_TGT)
        self.assertFalse(any("bad" in x or "rollback" in x or "busy" in x for x in c.log), c.log)
        c.call("hud_life", 0)
        self.assertEqual(c.hdmi_pages(), stock_pages, "HUD OFF restored stock pages")


class TestFocusFrameUI(unittest.TestCase):
    """h13c: Focus Frame Yellow on Sony's Linux GLES AF focus-frame widgets via Widget::setFilterColor + quad overdrive."""
    STOCK = [2, 0, 0, 0, 0, 0, 0, 0]
    YELLOW = [2, 0, 0, 0, 0, 0, 0, 1]
    YELLOW_BYTES = bytes([0xff, 0xee, 0x01, 0xff])

    def test_126_af_widgets_tinted_sony_info_show_and_stills(self):
        for movie_view in (1, 0):                            # both Movie and Stills (P/A/S/M) modes
            c = Cam(cfg=self.YELLOW)
            c.movie_view = movie_view
            root = c.widget(0x8dc570, 1, mode=1)
            af = [c.widget(vt, 100 + i, mode=1) for i, vt in enumerate(FFC_UI_CLASSES)]
            badge = c.widget(0x8bc9f0, 200, mode=1)          # ACT_IconAfArea status badge: must NEVER tint
            unrelated = c.widget(0x8c75d8, 201, mode=1)      # ACT_IconShutterSpeed
            c.tree(root, af + [badge, unrelated])
            c.call("hud_life", 1)
            c.set_mode(unrelated, 1)                         # gives tree walk root even with Sony Info: Show
            c.set_mode(af[0], 1)                             # direct setMode on PAS_AfWindow_C
            c.pend_writes.clear()
            c.call("hud_step", 100)
            for w in af:
                self.assertEqual(c.ffilter(w), self.YELLOW_BYTES, f"movie_view={movie_view} w={w:#x}")
            self.assertEqual(c.ffilter(badge), b"\xff\xff\xff\xff", "status badge untouched")
            self.assertEqual(c.ffilter(unrelated), b"\xff\xff\xff\xff")
            self.assertIn("hud_fu_on 00000009", c.log)
            self.assertTrue(c.pend_writes, "Filter change triggers Sony screen redraw")

    def test_127_alpha_preserving_and_stock_restore(self):
        c = Cam(cfg=self.YELLOW)
        af0 = c.widget(FFC_UI_CLASSES[0], 301, mode=1)
        af_dim = c.widget(FFC_UI_CLASSES[1], 302, mode=1)
        c.uc.mem_write(af_dim + 0x6c, bytes([0xff, 0xff, 0xff, 0x80]))
        c.call("hud_life", 1)
        c.set_mode(af0, 1)
        c.set_mode(af_dim, 1)
        c.call("hud_step", 100)
        self.assertEqual(c.ffilter(af0), self.YELLOW_BYTES)
        self.assertEqual(c.ffilter(af_dim), bytes([0xff, 0xee, 0x01, 0x80]))
        c.set_cfg(self.STOCK)
        c.call("hud_cfg", 2)
        self.assertEqual(c.ffilter(af0), b"\xff\xff\xff\xff")
        self.assertEqual(c.ffilter(af_dim), bytes([0xff, 0xff, 0xff, 0x80]))
        self.assertIn("hud_fu_off 00000002", c.log)
        # Re-enable Yellow, then Cinema HUD OFF must also restore original filterColor
        c.set_cfg(self.YELLOW)
        c.call("hud_cfg", 2)
        self.assertEqual(c.ffilter(af0), self.YELLOW_BYTES)
        self.assertEqual(c.ffilter(af_dim), bytes([0xff, 0xee, 0x01, 0x80]))
        c.call("hud_life", 0)
        self.assertEqual(c.ffilter(af0), b"\xff\xff\xff\xff")
        self.assertEqual(c.ffilter(af_dim), bytes([0xff, 0xff, 0xff, 0x80]))

    def test_128_fingerprint_fail_closed_and_playback(self):
        for bad in ("ffc_set", "ffc_ra"):
            c = Cam(cfg=self.YELLOW, si_bad=(bad,))
            af = c.widget(FFC_UI_CLASSES[0], 401, mode=1)
            c.call("hud_life", 1)
            c.set_mode(af, 1)
            c.call("hud_step", 100)
            self.assertEqual(c.ffc_ui_calls, [], bad)
            self.assertEqual(c.ffilter(af), b"\xff\xff\xff\xff", bad)
            self.assertTrue(any(x.startswith("hud_fu_fp ") and not x.endswith("00000003") for x in c.log), (bad, c.log))
        # Playback entry restores stock, leaving Playback re-applies
        c = Cam(cfg=self.YELLOW)
        af = c.widget(FFC_UI_CLASSES[0], 402, mode=1)
        c.call("hud_life", 1)
        c.set_mode(af, 1)
        c.call("hud_step", 100)
        self.assertEqual(c.ffilter(af), self.YELLOW_BYTES)
        c.pb_base = 1
        c.call("hud_step", 300)
        self.assertEqual(c.ffilter(af), b"\xff\xff\xff\xff")
        c.pb_base = 0
        c.call("hud_step", 500)
        self.assertEqual(c.ffilter(af), self.YELLOW_BYTES)

    def test_129_wdtor_and_foreign_safety(self):
        c = Cam(cfg=self.YELLOW)
        af_dead = c.widget(FFC_UI_CLASSES[0], 501, mode=1)
        af_foreign = c.widget(FFC_UI_CLASSES[2], 502, mode=1)
        c.uc.mem_write(af_foreign + 0x6c, self.YELLOW_BYTES)
        c.call("hud_life", 1)
        c.set_mode(af_dead, 1)
        c.set_mode(af_foreign, 1)
        c.call("hud_step", 100)
        self.assertEqual(c.ffilter(af_dead), self.YELLOW_BYTES)
        c.destroy(af_dead)
        calls_before = len(c.ffc_ui_calls)
        c.call("hud_life", 0)
        self.assertEqual(len(c.ffc_ui_calls), calls_before, "destroyed and foreign widgets never touched on OFF")
        self.assertEqual(c.ffilter(af_foreign), self.YELLOW_BYTES)

    def test_130_real_libobj_and_render_pre_hook(self):
        real_obj = _lib_bytes("libObj.so", 0x5e2524, 16)
        real_ra = _lib_bytes("libObj.so", 0x5f6bf4, 16)
        self.assertEqual(real_obj, FFC_SETFILTER_FP)
        self.assertEqual(real_ra, FFC_RA_SETFILTER_FP)
        # Render pre-hook (si_pre) applies yellow immediately BEFORE Sony draws
        c = Cam(cfg=self.YELLOW)
        af = c.widget(FFC_UI_CLASSES[0], 601, mode=1)
        c.call("hud_life", 1)
        c.set_mode(af, 1)
        c.call("hud_render_hook")
        self.assertEqual(c.ffilter(af), self.YELLOW_BYTES)

    def test_131_flexible_spot_and_over_48_widgets(self):
        c = Cam(cfg=self.YELLOW)
        root = c.widget(0x8ae510, 1, mode=1)                 # ACT_IconAfWindow_C
        static_af = [c.widget(0x8dc020, 100 + i, mode=1) for i in range(48)]
        flex_container = c.widget(0x8d8600, 200, mode=1)     # PAS_AfWindowFlex_C: must NOT tint itself
        flex_spot = c.widget(0x8dc020, 201, mode=1)          # dynamically spawned PAS_AfWindow_C inside Flex
        assist = c.widget(0x8d9fa8, 202, mode=1)             # PAS_AssistFrame_C
        c.tree(root, static_af + [flex_container, assist])
        c.tree(flex_container, [flex_spot])
        c.call("hud_life", 1)
        for w in static_af:
            c.set_mode(w, 1)
        c.call("hud_step", 100)                              # si_walk finds flex_spot & assist beyond slot 48
        self.assertFalse(any(x.startswith("hud_fu_full") for x in c.log), c.log)
        self.assertEqual(c.ffilter(flex_container), b"\xff\xff\xff\xff", "container never double-multiplies child")
        self.assertEqual(c.ffilter(flex_spot), self.YELLOW_BYTES, "Flexible Spot child tinted cleanly with B=1")
        self.assertEqual(c.ffilter(assist), self.YELLOW_BYTES)
        self.assertIn("hud_fu_on 00000032", c.log)           # 48 + flex_spot + assist = 50 (0x32)

    def test_132_quad_overdrive_fast_and_sentinel_paths(self):
        self.assertEqual(_lib_bytes("libObj.so", 0x80aa40, 12), QUAD_FP)
        self.assertEqual(_lib_bytes("libObj.so", 0x80a758, 12), QUADUV_FP)
        c = Cam(cfg=self.YELLOW)
        c.call("hud_life", 1)
        batcher = c._alloc(0x80)
        vbuf = c._alloc(0x400)
        c_white = c._alloc(4)
        c_sent = c._alloc(4)
        c.uc.mem_write(c_white, bytes([0xff, 0xff, 0xff, 0x80]))
        c.uc.mem_write(c_sent, bytes([0xff, 0xee, 0x01, 0x80]))
        for fn in (OBJ_QUAD, OBJ_QUADUV):
            # 1) Fast path: normal color passes straight through without boost
            c._wr32(batcher + 0x50, vbuf)
            r = c.call_quad(fn, batcher, 0x1111, 0x2222, c_white, 0xaaaa0001, 0xbbbb0002)
            self.assertEqual(r, 1)
            self.assertEqual(c.quad_seen[-1], (fn, batcher, 0x1111, 0x2222, c_white, 0xaaaa0001, 0xbbbb0002))
            self.assertEqual(c._rd32(batcher + 0x50), vbuf + 0x100)
            for i in range(4):
                rgba_f = struct.unpack("<ffff", c.uc.mem_read(vbuf + i * 0x40 + 0x0c, 16))
                self.assertAlmostEqual(rgba_f[0], 1.0, places=5)
                self.assertAlmostEqual(rgba_f[3], 0x80 / 255.0, places=5)
            # 2) Sentinel path: stack args preserved, RGB boosted to (2.75f, 2.55f, 0.0f), alpha untouched
            c._wr32(batcher + 0x50, vbuf + 0x100)
            r = c.call_quad(fn, batcher, 0x3333, 0x4444, c_sent, 0xcccc0003, 0xdddd0004)
            self.assertEqual(r, 1)
            self.assertEqual(c.quad_seen[-1], (fn, batcher, 0x3333, 0x4444, c_sent, 0xcccc0003, 0xdddd0004))
            for i in range(4):
                rgba_f = struct.unpack("<ffff", c.uc.mem_read(vbuf + 0x100 + i * 0x40 + 0x0c, 16))
                self.assertAlmostEqual(rgba_f[0], 2.75, places=5)
                self.assertAlmostEqual(rgba_f[1], 2.55, places=5)
                self.assertAlmostEqual(rgba_f[2], 0.0, places=5)
                self.assertAlmostEqual(rgba_f[3], 0x80 / 255.0, places=5)
            # 3) Batch flush (ret == 0): must NOT touch vertices
            c._wr32(batcher + 0x50, vbuf + 0x200)
            c.uc.mem_write(vbuf + 0x100 + 0x0c, struct.pack("<ffff", 9.0, 9.0, 9.0, 9.0))
            c.quad_ret = 0
            r = c.call_quad(fn, batcher, 1, 2, c_sent, 3, 4)
            c.quad_ret = 1
            self.assertEqual(r, 0)
            self.assertEqual(struct.unpack("<ffff", c.uc.mem_read(vbuf + 0x100 + 0x0c, 16)), (9.0, 9.0, 9.0, 9.0))
        # 4) Stock / OFF never overdrives even if sentinel pointer passed
        c.set_cfg(self.STOCK)
        c.call("hud_cfg", 2)
        c._wr32(batcher + 0x50, vbuf)
        c.call_quad(OBJ_QUAD, batcher, 1, 2, c_sent, 3, 4)
        rgba_f = struct.unpack("<ffff", c.uc.mem_read(vbuf + 0x0c, 16))
        self.assertAlmostEqual(rgba_f[0], 1.0, places=5)


@unittest.skipUnless(FNTILES, "merged FnTiles inside CinemaHUD.mod")
class TestFnTilesMerged(unittest.TestCase):
    """Verify FnTiles merged into CinemaHUD.mod: hud_life(1/0) lifecycle, 4.04 libObj/CC/vu4 hooks,
    movie/photo Fn list swapping, tile text/icons, Guides & Grid mailbox integration, and clean OFF restore."""

    def test_133_merged_fntiles_lifecycle_hooks_and_restore(self):
        from elftools.elf.elffile import ELFFile
        VU4 = 0x30000000
        FAKE = 0x5C000000
        ANON = 0x52000000
        REF_CC, REF_VU4 = 0x14DFA000, VU4
        CC_VT, CC_INIT = 0x15712EC0, 0x1547C869
        VT_DRIVE, VT_FLASH = 0x1574C538, 0x1572AD28
        PROPS_DRIVE, PROPS_FLASH, PROPS_WFL = 0x157E6CA8, 0x15863D98, 0x157D2F50
        ITEM_DRIVE, ITEM_FLASH, ITEM_WFL = 0x1586C440, 0x1586DCF4, 0x1586CFA8
        MGR, MGR_VT = 0x14DCDC18, 0x14BEB718
        ROOT, LIST = VU4 + 0x2A73C0, VU4 + 0x2A05EC
        MGR4, GUARD4 = VU4 + 0x2A4E58, VU4 + 0x2A4E54
        GOT_VIEW, GOT_MGR4, GOT_GUARD4 = VU4 + 0x29E370, VU4 + 0x29D074, VU4 + 0x29E778
        F_MGR = [FAKE + 0x100 + 0x10 * i for i in range(5)]
        OTHER_NODES, CLONES, DB = FAKE + 0x1000, FAKE + 0x4000, FAKE + 0x8000
        GETINST, ISMOVIE, TEXTDIRECT = REF_OBJ + 0x5e1078, REF_VU + 0x2eec14, REF_OBJ + 0x10d26a
        DLOPEN, DLSYM = REF_OBJ + 0x105a04, REF_OBJ + 0x104ae4
        IDX, TBASE = REF_OBJ + 0x8159fe, REF_OBJ + 0x8159e8
        SETTEXT, SETTEXT_RESUME = REF_OBJ + 0x10dcc4, REF_OBJ + 0x10dcd0
        ICONFN, REDRAW_REQ = REF_OBJ + 0x815a7c, REF_OBJ + 0x5e1320
        AM_BK_REF, GMI_REF = REF_VU + 0x159c54, REF_VU + 0x2db39a
        PL_CTOR_REF, PL_DTOR_REF = REF_OBJ + 0x863aaa, REF_OBJ + 0x862e4c
        VIEW_VPTR, PRESS_RET, REDRAW = VU4 + 0x292190, VU4 + 0x19AFCF, VU4 + 0x199E34

        def segs_of(name):
            raw_so = (LIB_DIR / name).read_bytes()
            with (LIB_DIR / name).open("rb") as f:
                return [(s["p_vaddr"], s["p_filesz"], s["p_memsz"], raw_so[s["p_offset"]:s["p_offset"] + s["p_filesz"]])
                        for s in ELFFile(f).iter_segments() if s["p_type"] == "PT_LOAD"]

        bases = {"libObj.so": REF_OBJ, "viewUnified2.so": REF_VU, "CautionConfig.so": REF_CC, "viewUnified4.so": REF_VU4}
        all_segs = {n: segs_of(n) for n in bases}
        ranges = sorted(((bases[n] + va) & ~0xfff, (bases[n] + va + msz + 0xfff) & ~0xfff)
                        for n, sgs in all_segs.items() for va, _, msz, _ in sgs)
        merged = []
        for lo, hi in ranges:
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])

        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        for lo, hi in merged:
            uc.mem_map(lo, hi - lo, UC_PROT_ALL)
        for n, sgs in all_segs.items():
            for va, _, _, data in sgs:
                uc.mem_write(bases[n] + va, data)
        for b, sz in ((MOD_BASE, 0x100000), (STACK_TOP - 0x40000, 0x40000), (ANON, 0x100000),
                      (GFXENG_VA, 0x1000), (CANVAS_VA, 0x1000), (FAKE, 0x10000)):
            uc.mem_map(b, sz, UC_PROT_ALL)

        raw = MOD.read_bytes()
        magic, ver, flags, nm, csz, fnv, bss_sz, on_off, off_off, nh = struct.unpack_from("<III32s6I", raw, 0)
        code = bytearray(raw[68 + 40 * nh: 68 + 40 * nh + csz])
        uc.mem_write(MOD_BASE, bytes(code))
        for i in range(nh):
            t, ln, fix, orig, tmpl = struct.unpack_from("<IBB2x16s16s", raw, 68 + i * 40)
            p = bytearray(tmpl[:ln])
            if fix != 0xff:
                struct.pack_into("<I", p, fix, MOD_BASE + struct.unpack_from("<I", p, fix)[0])
            uc.mem_write(t, bytes(p))

        w32 = lambda a, v: uc.mem_write(a, struct.pack("<I", v & 0xffffffff))
        r32 = lambda a: struct.unpack("<I", uc.mem_read(a, 4))[0]
        uc.mem_write(GFXENG_VA + 0x22c, struct.pack("<I", 0))
        uc.mem_write(CANVAS_VA + 0x404, b"\x00")
        for i in range(0x10C // 4):
            w32(CC_VT + 4 * i, 0x7E000001 + 4 * i)
        w32(CC_VT + 0x10, CC_INIT)
        for vt, tag in ((VT_DRIVE, 0x7C000001), (VT_FLASH, 0x7B000001)):
            for i in range(0x10C // 4):
                w32(vt + 4 * i, r32(CC_VT + 4 * i))
            for off in (8, 12, 8 + 0xE4):
                w32(vt + off, tag + off)
        for i in range(0x70 // 4):
            w32(MGR_VT + 4 * i, 0x7D000001 + 4 * i)
        for slot, f in zip((0x0C, 0x24, 0x2C, 0x44, 0x58), F_MGR):
            w32(MGR_VT + 8 + slot, f | 1)
        w32(MGR, MGR_VT + 8)
        for item, props, vt in ((ITEM_DRIVE, PROPS_DRIVE, VT_DRIVE), (ITEM_FLASH, PROPS_FLASH, VT_FLASH),
                                (ITEM_WFL, PROPS_WFL, CC_VT)):
            uc.mem_write(item, bytes(40))
            w32(item, vt + 8)
            w32(item + 0x0C, props)
        w32(ROOT, CC_VT + 8)
        w32(ROOT + 4, LIST)
        w32(ROOT + 8, 82)
        for i in range(82):
            node = OTHER_NODES + 40 * i
            uc.mem_write(node, bytes(40))
            w32(node, CC_VT + 8)
            w32(node + 0x0C, 0x15800000 + 16 * i)
            w32(LIST + 4 * i, node)
        w32(LIST + 0, ITEM_DRIVE)
        w32(LIST + 4 * 18, ITEM_FLASH)
        w32(LIST + 4 * 65, ITEM_WFL)
        w32(DB, 0x00660000)
        w32(GOT_VIEW, VIEW_VPTR - 8)
        w32(GOT_MGR4, MGR4)
        w32(GOT_GUARD4, GUARD4)
        w32(MGR4, MGR_VT + 8)
        w32(GUARD4, 1)

        state = {"anon": ANON, "movie": 1, "fs": {}, "files": {}, "fd": 10, "texts": [], "redraws": 0, "clones": CLONES}

        def svc(u, intno, ud):
            r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5)]
            nr, ret = u.reg_read(UC_ARM_REG_R7), 0
            if nr == 5:
                p = bytes(u.mem_read(r[0], 64)).split(b"\0")[0].decode()
                fd = state["fd"]; state["fd"] += 1
                state["files"][fd] = p
                ret = fd if p != "/sys/module/mmap/parameters/debug" else 0xfffffffe
            elif nr == 4:
                p = state["files"][r[0]]
                state["fs"][p] = state["fs"].get(p, b"") + bytes(u.mem_read(r[1], r[2]))
                ret = r[2]
            elif nr == 192 and (r[3] & 0x20):
                ret = state["anon"]
                state["anon"] += (r[1] + 0xfff) & ~0xfff
            elif nr == 263:
                u.mem_write(r[1], b"\0" * 8)
            u.reg_write(UC_ARM_REG_R0, ret)

        def fw(u, addr, sz, ud):
            r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
            ret = None
            if addr == GETINST:
                ret = GFXENG_VA
            elif addr == DLOPEN:
                ret = 0x7777
            elif addr == DLSYM:
                ret = VU4 + 0x197AD5
            elif addr == ISMOVIE:
                ret = state["movie"]
            elif addr == TEXTDIRECT:
                state["texts"].append((r[0], bytes(u.mem_read(r[1], 48)).split(b"\0")[0].decode()))
            elif addr == IDX:
                ret = 0x40
            elif addr == TBASE:
                ret = 0x06f00000
            elif addr == (CC_INIT & ~1):
                for idx in (0, 18, 65):
                    nd = r32(LIST + 4 * idx)
                    if r32(nd + 0x10) == 0:
                        w32(nd + 0x10, nd)
            elif addr == REDRAW_REQ:
                state["redraws"] += 1
            elif addr == SETTEXT_RESUME:
                state["texts"].append(("sony", r[1]))
            elif addr == AM_BK_REF:
                ret = 0xffffffff
            elif addr == GMI_REF:
                ret = 0
            elif addr == PL_CTOR_REF:
                w32(r[0], FAKE + 0x400)
                w32(FAKE + 0x400, FAKE + 0x500)
                w32(FAKE + 0x404, FAKE + 0x500)
                ret = r[0]
            elif addr == PL_DTOR_REF:
                ret = r[0]
            elif addr == REDRAW:
                state["redraws"] += 1
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
            if ret is not None:
                u.reg_write(UC_ARM_REG_R0, ret & 0xffffffff)

        uc.hook_add(UC_HOOK_INTR, svc)
        for a in (GETINST, DLOPEN, DLSYM, ISMOVIE, TEXTDIRECT, IDX, TBASE, CC_INIT & ~1,
                  SETTEXT_RESUME, REDRAW_REQ, AM_BK_REF, GMI_REF, PL_CTOR_REF, PL_DTOR_REF, REDRAW, *F_MGR):
            uc.hook_add(UC_HOOK_CODE, fw, begin=a, end=a + 1)

        def call(addr, *args):
            for reg, val in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
                uc.reg_write(reg, val & 0xffffffff)
            uc.reg_write(UC_ARM_REG_SP, STACK_TOP - 64)
            uc.reg_write(UC_ARM_REG_LR, LR_SENT | 1)
            uc.emu_start(addr | 1, LR_SENT, count=1000000)
            return uc.reg_read(UC_ARM_REG_R0)

        bss = MOD_BASE + SYMS["symbols"]["__smod_bss"]
        uc.mem_write(bss, bytes([0, 0, 2, 0, 0, 0, 2, 0]))
        call(MOD_BASE + SYMS["symbols"]["hud_life"], 1)
        flog = state["fs"].get("/tmp_bt/mods/fn_tiles.log", b"").decode()
        self.assertIn("fnt_on ", flog)
        self.assertNotIn("fnt_fail", flog)
        self.assertEqual(r32(MGR), r32(MGR4))
        self.assertNotEqual(r32(ROOT), CC_VT + 8)

        # Open Fn root in movie mode -> slots 0, 18, 65 replaced by False Color, Guides, Grid
        call(r32(r32(ROOT) + 8), ROOT, 0, 0)
        ours_drive, ours_flash, ours_wfl = r32(LIST + 0), r32(LIST + 4 * 18), r32(LIST + 4 * 65)
        self.assertNotIn(ours_drive, (ITEM_DRIVE,))
        self.assertNotIn(ours_flash, (ITEM_FLASH,))
        self.assertNotIn(ours_wfl, (ITEM_WFL,))

        # Text & icon hooks work from the merged mod
        r = call(SETTEXT, FAKE + 0x200, 0x02fe0001)   # Guides title
        self.assertEqual(state["texts"][-1], (FAKE + 0x200, "Guides"))
        rec_p = call(ICONFN, DB, 0x46)                  # Guides icon
        self.assertGreater(rec_p, ANON)

        # Guides / Grid Fn tile setters update Cinema HUD and call full redraw
        mgr_vt, out_p = r32(MGR), FAKE + 0x300
        self.assertEqual(call(r32(mgr_vt + 0x44), MGR, 0x7f1, 3), 1)
        w32(out_p, 0xff)
        self.assertEqual(call(r32(mgr_vt + 0x0c), MGR, 0x7f1, out_p), 1)
        self.assertEqual(r32(out_p), 3)
        self.assertEqual(call(r32(mgr_vt + 0x44), MGR, 0x7f2, 1), 0, "0x7f2 Desqueeze owned by OpenGate7M3")
        w32(out_p, 0xff)
        self.assertEqual(call(r32(mgr_vt + 0x0c), MGR, 0x7f2, out_p), 1)
        self.assertEqual(r32(out_p), 0)
        self.assertGreaterEqual(state["redraws"], 1)

        # Switch to photo mode -> Sony items back
        state["movie"] = 0
        call(r32(r32(ROOT) + 8), ROOT, 0, 0)
        self.assertEqual((r32(LIST + 0), r32(LIST + 4 * 18), r32(LIST + 4 * 65)), (ITEM_DRIVE, ITEM_FLASH, ITEM_WFL))

        # Movie again, then hud_life(0) -> restores both Cinema HUD and FnTiles completely
        state["movie"] = 1
        call(r32(r32(ROOT) + 8), ROOT, 0, 0)
        call(MOD_BASE + SYMS["symbols"]["hud_life"], 0)
        flog2 = state["fs"].get("/tmp_bt/mods/fn_tiles.log", b"").decode()
        self.assertIn("fnt_off 0003", flog2)
        self.assertEqual((r32(ROOT), r32(MGR), r32(MGR4)), (CC_VT + 8, MGR_VT + 8, MGR_VT + 8))
        self.assertEqual((r32(LIST + 0), r32(LIST + 4 * 18), r32(LIST + 4 * 65)), (ITEM_DRIVE, ITEM_FLASH, ITEM_WFL))


if __name__ == "__main__":
    unittest.main(verbosity=2)
