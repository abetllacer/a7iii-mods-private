#!/usr/bin/env python3
"""Build CinemaHUD.mod (SMOD v2 + RLC1 + SMNU submenu, 3 hooks: Sony Info on Widget::setMode and ~Widget, h8 render) for Sony A7 III (ILCE-7M3 FW 4.04).

EXPERIMENTAL (cinema-update). Output: build/CinemaHUD.mod + build/symbols.json (offsets for the Unicorn test).
--install also copies it to components/experimental/ (never to components/ used by the production pack).
--dprobe (h15, TEST BUILD ONLY): adds the read-only display probe (cinema_dprobe.inc.h) and writes to build_dprobe/;
the normal build is unchanged byte for byte.
"""
import argparse
import json
import pathlib
import shutil
import subprocess
import sys
from elftools.elf.elffile import ELFFile

HERE = pathlib.Path(__file__).resolve().parent
CUSTOM_ROOT = HERE.parents[1]
OUT_DIR = HERE / "build"
EXP_DIR = CUSTOM_ROOT / "components" / "experimental"
RE_PYTHON = "/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/research/tools/re_venv/bin/python"
BIONZ_ROOT = pathlib.Path(
    "/Users/lovewaveph/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c/scratch/bionz-x-research"
)
MOD_LD = BIONZ_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
REF_LAYOUT = BIONZ_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38, 96}   # 96 R_ARM_GOT_PREL: an address through an unrelocated GOT word
BSS = 16 + 256 + 2304 + 3264 + 64 + 64 + 96  # 8 option bytes (+pad), struct hud_state, Sony Info event log
                                        # (SI_BYTES), h4 tree walk state (ST_BYTES), h7 rec timer (TM_BYTES), h8 render
                                        # hook state (RH_BYTES), h14 audio meter (AM_BYTES). h10: the Exposure Info
                                        # scan state (1120) is gone.
DP_BYTES = 832                          # h15 display probe state (cinema_dprobe.inc.h), --dprobe builds only
DP_RELOCS = 11                          # hud_dp_api: 10 libObj words + 1 viewUnified2 word
DS_BYTES = 64                           # h16 Keep Screen test state (cinema_dscreen.inc.h), --dscreen builds only
DS_RELOCS = 5                           # hud_ds_api: 5 viewUnified2 words
DS_ITEM = "HDMI 4K Info+Face:0:Off|On|Keep Screen"   # --dscreen: the 7th item gets a third value (test build only)
HD_ITEM = "HDMI 4K Info+Face:0:Off|On|Both Screens"  # --hdinfo: h17 Both Screens (test build only)

SUBMENU = [
    "Red Frame:2:Off|Thin|Medium|Thick",
    "Frame Blink:0:Off|On",
    "Social Guide:0:Off|1:1|4:5|9:16",          # the loader allows 6 options: combos are on the Fn tile only
    "Guide Area:0:Auto|16:9 video|Open Gate 3:2",
    "Exposure Info:0:Off|On",
    "Sony Info:0:Show|Hide: Segments|Hide: Lines|Hide: Butterfly",   # h8 hide; h14 our audio meter (cinema_audio.inc.h)
    "HDMI 4K Info+Face:0:Off|On",                # h12: klauckter's issue #13 patches (cinema_hdmi.inc.h)
    "Focus Frame:0:Stock|Yellow",                # h13: Sony's idle AF frame colour (cinema_ffc.inc.h); 8 = the loader's max
]
# ux::wgtsys::Widget::setMode(WidgetMode), libObj.so 4.04 +0x5e255c (ref base 0x062c0000): the loader checks these 12
# stock bytes (push {r4,r5,r7,lr}; uxtb r1,r1; ldrb.w r3,[r0,#0x21]; add r7,sp,#0; mov r4,r0) before it writes the jump.
# ux::wgtsys::Widget::~Widget() D2, libObj.so 4.04 +0x5e25f8: push {r3,r4,r7,lr}; mov r4,r0; ldr r3,[pc,#0x24];
# add r7,sp,#0; ldr r2,[pc,#0x24]; add r3,pc (hud_wdtor_entry replays them with the two loads resolved).
# h8: ux::gfxeng GraphicsEngine render, libObj.so 4.04 +0x5e8490 (every UI frame tick): push {r4,r5,r7,lr}; mov r4,r0;
# sub sp,#8; add r7,sp,#0; bl +0x60de5c (hud_render_entry replays them, the call with its absolute address).
HOOKS = ["0x068a255c:b0b5c9b290f8213000af0446:hud_setmode_entry",
         "0x068a25f8:98b50446094b00af094a7b44:hud_wdtor_entry",
         "0x068a8490:b0b5044682b000af25f0e0fc:hud_render_entry"]
EXPORTS = ["hud_life", "hud_cfg", "hud_tile_get", "hud_tile_set", "hud_grid_get", "hud_grid_set", "hud_step", "hud_post_render_cb", "hud_vu_api", "hud_obj_api", "__smod_bss",
           "hud_setmode", "hud_setmode_entry", "hud_setmode_orig", "hud_si_api", "hud_si_vt", "hud_wdtor", "hud_wdtor_entry",
           "hud_render_hook", "hud_render_entry", "hud_hdmi_api"]


def run(cmd, cwd=None):
    print("+", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        sys.exit(r.returncode)
    return r.stdout


def check_relocs(obj):
    with obj.open("rb") as f:
        for sec in ELFFile(f).iter_sections():
            if sec["sh_type"] == "SHT_REL":
                for rel in sec.iter_relocations():
                    if rel["r_info_type"] in BAD_RELOCS:
                        raise SystemExit(f"FAIL: forbidden relocation type {rel['r_info_type']} in {obj.name}")


def symbols(elf_path, exports):
    with elf_path.open("rb") as f:
        elf = ELFFile(f)
        text = elf.get_section_by_name(".text")
        base = text["sh_addr"]
        out = {}
        for sec in elf.iter_sections():
            if sec.name == ".symtab":
                for s in sec.iter_symbols():
                    if s.name in exports:
                        out[s.name] = s["st_value"] - base
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true", help="copy to components/experimental/")
    ap.add_argument("--dprobe", action="store_true", help="h15 test build: read-only display probe, into build_dprobe/")
    ap.add_argument("--dscreen", action="store_true",
                    help="h16 test build: the h15b probe + Keep Screen (Sony's own display request), into build_dscreen/")
    ap.add_argument("--hdinfo", action="store_true",
                    help="h17 test build: the h15b probe + Both Screens (Info Off + Sony's info layer request), into build_hdinfo/")
    a = ap.parse_args()
    global OUT_DIR
    if sum((a.dprobe, a.dscreen, a.hdinfo)) > 1:
        raise SystemExit("--dprobe, --dscreen and --hdinfo are separate test builds (both latter include the probe)")
    if a.dprobe or a.dscreen or a.hdinfo:
        if a.install:
            raise SystemExit("--dprobe / --dscreen / --hdinfo are test builds: never installed")
        OUT_DIR = HERE / ("build_hdinfo" if a.hdinfo else "build_dscreen" if a.dscreen else "build_dprobe")
    probe = a.dprobe or a.dscreen or a.hdinfo
    ds = a.dscreen or a.hdinfo
    bss = BSS + (DP_BYTES if probe else 0) + (DS_BYTES if ds else 0)
    exports = EXPORTS + (["hud_dp_api"] if probe else []) + (["hud_ds_api"] if ds else [])
    item = HD_ITEM if a.hdinfo else DS_ITEM
    submenu = [item if (ds and it.startswith("HDMI 4K Info+Face:")) else it for it in SUBMENU]
    assert not ds or item in submenu
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
          "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
          "-fvisibility=hidden", f"-I{HERE}", f"-DHUD_DPROBE={1 if probe else 0}",
          f"-DHUD_DSCREEN={1 if ds else 0}", f"-DHUD_HDINFO={1 if a.hdinfo else 0}"]
    obj_c, obj_s = OUT_DIR / "cinema_hud.o", OUT_DIR / "cinema_hud_tramp.o"
    obj_d = OUT_DIR / "cinema_aeabi.o"
    elf_out, mod_out = OUT_DIR / "cinema_hud.elf", OUT_DIR / "CinemaHUD.mod"
    run(cc + ["-c", str(HERE / "cinema_hud.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "cinema_hud_trampoline.S"), "-o", str(obj_s)])
    run(cc + ["-c", str(HERE.parent / "cinema_common" / "cinema_aeabi.S"), "-o", str(obj_d)])
    check_relocs(obj_c)
    check_relocs(obj_s)
    check_relocs(obj_d)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD), str(obj_c), str(obj_s),
         str(obj_d), "-o", str(elf_out)])
    cmd = [RE_PYTHON, "-m", "tools.research.pack_mod_v2", "--elf", str(elf_out), "--name", "Cinema HUD",
           "--on", "hud_life", "--off", "hud_life", "--bss", str(bss), "--auto-on",
           "--submenu-bss-off", "0", "--submenu-cfg", "hud_cfg",
           "--reloc-layout", str(REF_LAYOUT), "--out", str(mod_out)]
    for item in submenu:
        cmd += ["--submenu-item", item]
    for h in HOOKS:
        cmd += ["--hook", h]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    assert meta.get("hooks") == 3, meta
    relocs = meta.get("reloc_words", [])
    assert len(relocs) == 124 + (DP_RELOCS if probe else 0) + (DS_RELOCS if ds else 0), (f"expected 124 relocated words (95 viewUnified2: 18 + 3 audio meter + 2 Sony Info "
                               f"getters + 70 class vtables + 2 HDMI sites; 29 libObj: 8 tree walk +: 13 + getParent + its helper + setMode "
                               f"return + ~Widget GOT and return + render's call and return + 1 HDMI site), got {relocs}")
    syms = symbols(elf_out, exports)
    missing = [e for e in exports if e not in syms]
    assert not missing, f"symbols missing: {missing}"
    (OUT_DIR / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": bss, "meta": meta}, indent=2))
    print(json.dumps({k: meta[k] for k in ("name", "size", "sha256", "submenu_items")}, indent=2))
    if a.install:
        EXP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mod_out, EXP_DIR / "CinemaHUD.mod")
        print("installed", EXP_DIR / "CinemaHUD.mod")


if __name__ == "__main__":
    main()
