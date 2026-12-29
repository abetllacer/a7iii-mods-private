#!/usr/bin/env python3
"""Build CinemaHUD.mod (SMOD v2 + RLC1 + SMNU submenu, 3 hooks: Sony Info on Widget::setMode and ~Widget, h8 render) for Sony A7 III (ILCE-7M3 FW 4.04).

EXPERIMENTAL (cinema-update). Output: build/CinemaHUD.mod + build/symbols.json (offsets for the Unicorn test).
--install also copies it to components/experimental/ (never to components/ used by the production pack).
--dprobe (h15, TEST BUILD ONLY): adds the read-only display probe (cinema_dprobe.inc.h) and writes to build_dprobe/;
the normal build is unchanged byte for byte.
"""
import os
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
RE_PYTHON = os.environ.get("RE_PYTHON", sys.executable)
BIONZ_ROOT = pathlib.Path(
    str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "mlv2_build")
)
MOD_LD = BIONZ_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
REF_LAYOUT = BIONZ_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38, 96}   # 96 R_ARM_GOT_PREL: an address through an unrelocated GOT word
BSS = 16 + 256 + 2304 + 3264 + 64 + 64 + 96 + 5248  # 8 option bytes (+pad), struct hud_state, Sony Info event log
                                        # (SI_BYTES), h4 tree walk state (ST_BYTES), h7 rec timer (TM_BYTES), h8 render
                                        # hook state (RH_BYTES), h14 audio meter (AM_BYTES). h10: the Exposure Info
                                        # scan state (1120) is gone.
DP_BYTES = 832                          # h15 display probe state (cinema_dprobe.inc.h), --dprobe builds only
DP_RELOCS = 11                          # hud_dp_api: 10 libObj words + 1 viewUnified2 word
DS_BYTES = 64                           # h16/h17 Both Screens / Keep Screen state
DS_RELOCS = 5                           # hud_ds_api: 5 viewUnified2 words (--dscreen)
HD_RELOCS = 8                           # hud_ds_api: 8 viewUnified2 words (--hdinfo with probe)
HD_CLEAN_RELOCS = 9                     # hud_ds_api: 8 + "model/DISPLAY" in normal build (no probe)
FNT_BYTES = 32                          # merged FnTiles struct fnt_bss (fn_tiles.c)
FNT_RELOCS = 23                         # 22 words in fnt_api + 1 return word in fnt_settext_orig
DS_ITEM = "HDMI 4K Info+Face:0:Off|On|Keep Screen"   # --dscreen: the 7th item gets a third value (test build only)
HD_ITEM = "HDMI 4K Info+Face:2:Off|On|Both Screens"  # Both Screens (default 2, clean build + --hdinfo)
FNT_DIR = HERE.parent / "fn_tiles"
FNT_BLOB_ENTRIES = ["fnt_e_root_init", "fnt_e_get", "fnt_e_gray", "fnt_e_vgray", "fnt_e_set", "fnt_e_press"]

SUBMENU = [
    "Cine View:1:Off|On",
    "Sony Info:1:Show|Hide: Segments|Hide: Lines|Hide: Butterfly",   # h8 hide; h14 our audio meter (cinema_audio.inc.h)
    "Red Frame:2:Off|Thin|Medium|Thick",
    "Frame Blink:0:Off|On",
    "Social Guide:0:Off|1:1|4:5|9:16",          # the loader allows 6 options: combos are on the Fn tile only
    "Guide Area:0:Auto|16:9 video|Open Gate 3:2",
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
         "0x068a8490:b0b5044682b000af25f0e0fc:hud_render_entry",
         "0x06acaa40:2de9f04f2ded068b87b09846:hud_quad_entry",
         "0x06aca758:2de9f04f2ded068b87b09946:hud_quaduv_entry",
         "0x063cdcc4:d0f8dc322de9f0418b4200af:fnt_settext_entry",
         "0x06ad5a7c:b0b500af0446fff7bcffb0f1:fnt_icon_entry"]
EXPORTS = ["hud_life", "hud_cfg", "hud_tile_get", "hud_tile_set", "hud_grid_get", "hud_grid_set", "hud_step", "hud_post_render_cb", "hud_vu_api", "hud_obj_api", "__smod_bss",
           "hud_setmode", "hud_setmode_entry", "hud_setmode_orig", "hud_si_api", "hud_si_vt", "hud_ffc_vt", "hud_wdtor", "hud_wdtor_entry",
           "hud_render_hook", "hud_render_entry", "hud_quad_entry", "hud_quad_orig", "hud_quaduv_entry", "hud_quaduv_orig", "hud_hdmi_api",
           "fnt_life", "fnt_settext", "fnt_settext_entry", "fnt_icon_entry", "fnt_api"]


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


def build_fnt_blob(out_dir):
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
          "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
          "-fvisibility=hidden"]
    oc, os_, elf = out_dir / "fnt_blob_c.o", out_dir / "fnt_blob_s.o", out_dir / "fnt_blob.elf"
    run(cc + ["-fno-jump-tables", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-c",
              str(FNT_DIR / "fnt_blob.c"), "-o", str(oc)])
    run(cc + ["-c", str(FNT_DIR / "fnt_blob.S"), "-o", str(os_)])
    for o in (oc, os_):
        with o.open("rb") as f:
            e = ELFFile(f)
            for sec in e.iter_sections():
                if sec["sh_flags"] & 2 and sec.name not in (".text",) and not sec.name.startswith(".text") \
                        and sec["sh_size"] and not sec.name.startswith(".ARM"):
                    raise SystemExit(f"FAIL: blob object {o.name} has data section {sec.name}")
                if sec["sh_type"] in ("SHT_REL", "SHT_RELA") and not sec.name.startswith(".rel.ARM."):
                    for rel in sec.iter_relocations():
                        if rel["r_info_type"] not in (0, 10, 30, 29):
                            raise SystemExit(f"FAIL: blob relocation type {rel['r_info_type']} in {o.name}")
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(FNT_DIR / "fnt_blob.ld"),
         str(os_), str(oc), "-o", str(elf)])
    with elf.open("rb") as f:
        e = ELFFile(f)
        alloc = [s for s in e.iter_sections() if s["sh_flags"] & 2 and s["sh_size"]]
        if [s.name for s in alloc] != [".text"] or alloc[0]["sh_addr"] != 0x40:
            raise SystemExit(f"FAIL: unexpected blob layout {[s.name for s in alloc]}")
        data = alloc[0].data()
        syms = {s.name: s["st_value"] for s in e.get_section_by_name(".symtab").iter_symbols()}
    if len(data) > 0x5C0:
        raise SystemExit(f"FAIL: blob is {len(data)} bytes, max 0x5c0")
    lines = ["/* fnt_blob.h - generated by build_cinema_hud.py from fnt_blob.c/.S (do not edit). */",
             "#ifndef FNT_BLOB_H", "#define FNT_BLOB_H", "#include <stdint.h>",
             f"#define FNT_BLOB_LEN {len(data)}u"]
    for name in FNT_BLOB_ENTRIES:
        lines.append(f"#define FNT_E_{name[6:].upper()} 0x{syms[name] & ~1:x}u   /* page offset, Thumb */")
    lines.append("static const uint8_t FNT_BLOB_BIN[FNT_BLOB_LEN] __attribute__((aligned(4))) = {")
    for i in range(0, len(data), 16):
        lines.append("    " + ", ".join(f"0x{b:02x}" for b in data[i:i + 16]) + ",")
    lines += ["};", "#endif", ""]
    (out_dir / "fnt_blob.h").write_text("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true", help="copy to components/experimental/")
    ap.add_argument("--dprobe", action="store_true", help="h15 test build: read-only display probe, into build_dprobe/")
    ap.add_argument("--dscreen", action="store_true",
                    help="h16 test build: the h15b probe + Keep Screen (Sony's own display request), into build_dscreen/")
    ap.add_argument("--hdinfo", action="store_true",
                    help="h17 test build: the h15b probe + Both Screens, into build_hdinfo/")
    a = ap.parse_args()
    global OUT_DIR
    if sum((a.dprobe, a.dscreen, a.hdinfo)) > 1:
        raise SystemExit("--dprobe, --dscreen and --hdinfo are separate test builds (both latter include the probe)")
    if a.dprobe or a.dscreen or a.hdinfo:
        if a.install:
            raise SystemExit("--dprobe / --dscreen / --hdinfo are test builds: never installed")
        OUT_DIR = HERE / ("build_hdinfo" if a.hdinfo else "build_dscreen" if a.dscreen else "build_dprobe")
    probe = a.dprobe or a.dscreen or a.hdinfo
    hdinfo = a.hdinfo or (not probe)          # normal build includes Both Screens without probe
    ds = a.dscreen or hdinfo
    fntiles = True
    fnt_off = BSS + (DP_BYTES if probe else 0) + (DS_BYTES if ds else 0)
    bss = fnt_off + (FNT_BYTES if fntiles else 0)
    perf_off = bss
    bss += 4096  # bounded per-take diagnostics after all existing module state
    exports = EXPORTS + (["hud_dp_api"] if probe else []) + (["hud_ds_api"] if ds else [])
    item = HD_ITEM if hdinfo else DS_ITEM
    submenu = [item if (ds and it.startswith("HDMI 4K Info+Face:")) else it for it in SUBMENU]
    assert not ds or item in submenu
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    if fntiles:
        build_fnt_blob(OUT_DIR)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
          "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
          "-fvisibility=hidden", f"-I{HERE}", f"-DHUD_DPROBE={1 if probe else 0}",
          f"-DHUD_DSCREEN={1 if ds else 0}", f"-DHUD_HDINFO={1 if hdinfo else 0}",
          f"-DHUD_FNTILES={1 if fntiles else 0}", f"-DHUD_PERF_OFF={perf_off}u"]
    obj_c, obj_s = OUT_DIR / "cinema_hud.o", OUT_DIR / "cinema_hud_tramp.o"
    obj_d = OUT_DIR / "cinema_aeabi.o"
    objs = [obj_c, obj_s, obj_d]
    elf_out, mod_out = OUT_DIR / "cinema_hud.elf", OUT_DIR / "CinemaHUD.mod"
    run(cc + ["-c", str(HERE / "cinema_hud.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "cinema_hud_trampoline.S"), "-o", str(obj_s)])
    run(cc + ["-c", str(HERE.parent / "cinema_common" / "cinema_aeabi.S"), "-o", str(obj_d)])
    if fntiles:
        obj_fnt, obj_fnt_s = OUT_DIR / "fn_tiles.o", OUT_DIR / "fnt_api.o"
        run(cc + [f"-I{OUT_DIR}", f"-I{FNT_DIR}", f"-DFNT_BSS_OFF={fnt_off}u",
                  "-c", str(FNT_DIR / "fn_tiles.c"), "-o", str(obj_fnt)])
        run(cc + ["-c", str(FNT_DIR / "fnt_api.S"), "-o", str(obj_fnt_s)])
        objs += [obj_fnt, obj_fnt_s]
    for o in objs:
        check_relocs(o)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD)] +
        [str(o) for o in objs] + ["-o", str(elf_out)])
    cmd = [RE_PYTHON, "-m", "tools.research.pack_mod_v2", "--elf", str(elf_out), "--name", "Cinema HUD",
           "--on", "hud_life", "--off", "hud_life", "--bss", str(bss), "--auto-on",
           "--submenu-bss-off", "0", "--submenu-cfg", "hud_cfg",
           "--reloc-layout", str(REF_LAYOUT), "--out", str(mod_out)]
    if fntiles:
        cmd += ["--data-symbol", "FNT_BLOB_BIN", "--data-symbol", "fnt_icon_rle"]
    for it in submenu:
        cmd += ["--submenu-item", it]
    for h in HOOKS:
        cmd += ["--hook", h]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    assert meta.get("hooks") == 7, meta
    relocs = meta.get("reloc_words", [])
    want_ds_relocs = (HD_RELOCS if (hdinfo and probe) else HD_CLEAN_RELOCS if hdinfo else DS_RELOCS if ds else 0)
    want_relocs = 138 + (DP_RELOCS if probe else 0) + want_ds_relocs + (FNT_RELOCS if fntiles else 0)
    assert len(relocs) == want_relocs, f"expected {want_relocs} relocated words, got {len(relocs)}: {relocs}"
    syms = symbols(elf_out, exports)
    missing = [e for e in exports if e not in syms]
    assert not missing, f"symbols missing: {missing}"
    (OUT_DIR / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": bss, "fnt_off": fnt_off, "meta": meta}, indent=2))
    print(json.dumps({k: meta[k] for k in ("name", "size", "sha256", "submenu_items")}, indent=2))
    if a.install:
        EXP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mod_out, EXP_DIR / "CinemaHUD.mod")
        print("installed", EXP_DIR / "CinemaHUD.mod")


if __name__ == "__main__":
    main()
