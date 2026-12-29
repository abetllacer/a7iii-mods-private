#!/usr/bin/env python3
"""Build OpenGate7M3.mod ("Open Gate 3:2", SMOD v2 + RLC1 + SMNU, 2 hooks) for Sony A7 III (ILCE-7M3 FW 4.04).

EXPERIMENTAL (experimental/opengate-r726). Adapted from upstream OpenGate7M3 v27 (see opengate_7m3.c header).
  public build (default, a4): always R726 Full 3:2; Guard/DFE log/PAL B/RC fit locked (og_cfgv()). Submenu:
  LV Desqueeze (1.185x / Off) and 3:2 File Tag (On / Off), both acting only while R726 is applied.
  --dev: the five upstream items plus the two (-DOG_DEV_MENU=1); never packaged.
Hooks (reference layout, originals re-checked in the extracted 4.04 libraries on every build): libObj +0x2A2DA4
(layout dispatcher, pass-through: refreshes the tag's 4K 24p flag), libmpr +0x817914 (tkhd 3:2 tag). a6: LV desqueeze is one av-cam branch written by the mod itself (dsq_put), not a hook; the build checks its
12 stock context bytes in av-cam.bin.
Output: build/OpenGate7M3.mod (or build_dev/) + symbols.json. Never touches components/ or any pack.
"""
import os
import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
from elftools.elf.elffile import ELFFile

HERE = pathlib.Path(__file__).resolve().parent
CUSTOM_ROOT = HERE.parents[1]
RE_PYTHON = os.environ.get("RE_PYTHON", sys.executable)
BIONZ_ROOT = pathlib.Path(
    str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "mlv2_build")
)
MOD_LD = BIONZ_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
REF_LAYOUT = BIONZ_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38, 96}   # a7: + R_ARM_GOT_PREL (GOT words are never relocated)
BSS = 256                      # struct og_state (upstream size); cfg[] at +4
NAME = "Open Gate 3:2"
OG_ITEMS = ["LV Desqueeze:0:Top|Centred|Off", "3/2 File Tag:0:On|Off",
            "Anamorphic:0:1.0x|1.33x|1.5x|1.8x|2.0x"]   # cfg[0] top/centred/off, cfg[1] tag, cfg[2] anamorphic
ROWTEST_MENU = OG_ITEMS + ["HD Test:0:+16 fixed|Full fixed|FE stock"]  # a12u front-end test: cfg[CFG_ROWS] = 2
ROWTEST_VARIANTS = "0x400:16df:HD16f,0x40:208f:HD208f,0x1000:16ds:FEstk"  # FE before-scaler fields only; FE stock
HD60_MENU = OG_ITEMS + ["HD60 Test:0:+128 rows|Full P860|Full P800"]   # a13t HD 60p test: cfg[CFG_ROWS] = 2
HD60_VARIANTS = "0x400:128dfp910:60p128,0x40:208fp860:60F860,0x1000:208fp800:60F800"   # FE fix recipe + 60p pace
HD120_MENU = OG_ITEMS + ["HD120 Test:0:LV +180 rows|LV +72 rows|462 +32 rows"]   # a14y HD 120p test: cfg[CFG_ROWS] = 2
HD120_VARIANTS = "0x400:180qslh420v1430:LV180,0x40:72qswlh420v1430:LV72,0x1000:32qswh462v1300:H462"  # a14y: live-view readout
# (a14x "0x400:64qswh420v1430:S420,0x40:64qswh429v1400:S429,0x1000:72qsw:W72", commit 240bbc2: S420 / S429 black
#  (CamCore Start Error 0x820a, S-Ele Refresh: the HD readout can't run a shorter line), W72 clean)
# (a14w "0x400:64qsw:W64,0x40:72qsw:W72,0x1000:64qs:F455", commit b97e4fe: W64 and W72 clean, 15:9 keeps the width)
# (a14v "0x400:64qs:F455,0x40:100qsh420v1430:F420,0x1000:204qsh390v1540:F390", commit aa68fc4: F455 clean but 3:2
#  crop cut the width to 0.891; F420 / F390 AIF5 busy)
# (failed on the camera: a14t "0x400:64q:A64,0x40:148qh429v1400:L429,0x1000:180qh420v1430:N420", commit 6a2b6f4;
#  a14u "0x400:72qh429v1400:P429,0x40:100qh420v1430:P420,0x1000:204qh390v1540:P390", commit cb4df82)
# a12t (pack opengate_hdmargin, commit 991028d): "HD Test:0:+4|+12|+16 spare", "0x400:4d:HD4,0x40:12d:HD12,0x1000:16dv48:HD16v".
# a12s (pack opengate_hdbisect, commit 6ff87c6): "HD Test:0:+0|+16 D14|3:2 only", "0x400:0:HD0,0x40:16d:HD16s,0x1000:tbb:RC32".
# a12r (pack opengate_rowtest, commit d1a435f) used "HD Rows:0:+16|+64|+128" and "0x400:16,0x1000:64,0x40:128".
PUBLIC_MENU = OG_ITEMS         # R726 only (the user asked to drop the other modes); the two a4 options
DEV_MENU = ["Mode:0:OpenGate R726 3:2|R731 3:2|R739 3:2|A3rL17 17:10|Probe read-only|FHD24 3:2",
            "Guard 0x40:0:On|Off", "DFE log:0:Off|Every start|Mode change", "PAL B:0:Refuse|Allow exp.",
            "RC fit:0:Auto|Stock 16:9"] + OG_ITEMS
# target (reference layout) : original bytes : entry symbol. Reference bases: libBizFw 0x05596000, libObj 0x062C0000,
# libmpr 0x075EF000.
HOOKS = [
    ("libObj.so", 0x06562DA4, "2de9f04784b004af054688463c6a", "og_ds_col_hook"),     # live layout dispatcher
    ("libmpr.so", 0x07E06914, "2de9f04fb7b004af4ff00008", "og_tkhd_c"),              # tkhd payload serializer
    ("libmpr.so", 0x07DFC270, "2de9f04fabb006af90460023", "og_avc1_c"),              # avc1 serializer (+pasp 27:32)
]
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
AVCAM_BASE = 0x635C6000
DSQ_CTX = (0x63D7B22A, "4368012b03d006d3022b0ed1")   # a8 LCD desqueeze branch at +4 (03d0 -> 05d0), must match av-cam
TOP_CTX = (0x63A6E928, "012b3bd1408a122171f706f3")   # a9 top site at +2 (3bd1 408a -> 12d0 3ae0), must match av-cam
FW_LIB = pathlib.Path(os.environ.get("A7M3_FW_LIB", "emulator/a7m3_extracted_404/usr/lib"))
FW_LIB_SHA = {"libObj.so": "1117453a", "libmpr.so": "16b0260a"}
N_RELOC_WORDS = 9              # isMovieRecording, isPlaybackOpen, 2 x libObj API, 2 x libmpr API, 1 x libObj, 2 x libmpr
EXPORTS = ["og_on", "og_off", "og_cfg", "og_vu_api", "og_obj_api", "og_mpr_api", "og_tick_cb", "__smod_bss",
           "og_ds_col_hook", "og_tkhd_c", "og_avc1_c"]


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


def symbols(elf_path):
    with elf_path.open("rb") as f:
        elf = ELFFile(f)
        base = elf.get_section_by_name(".text")["sh_addr"]
        out = {}
        for sec in elf.iter_sections():
            if sec.name == ".symtab":
                for s in sec.iter_symbols():
                    if s.name in EXPORTS:
                        out[s.name] = s["st_value"] - base
        return out


def check_hook_sites():
    """Each hook's original bytes must sit at its offset in the extracted 4.04 library and occur only there."""
    if not FW_LIB.is_dir() or not AVCAM.is_file():
        print("[skip] A7M3_FW_LIB / A7M3_AVCAM not present; skipping optional firmware hook-site byte verification")
        return
    from tools.research.pack_mod_v2 import read_layout   # noqa: E402 (BIONZ_ROOT on sys.path)
    layout = read_layout(REF_LAYOUT)
    for lib, target, orig_hex, sym in HOOKS:
        lo, hi = layout[lib]
        assert lo <= target < hi, f"{sym}: {target:#x} outside {lib} {lo:#x}-{hi:#x}"
        data = (FW_LIB / lib).read_bytes()
        assert hashlib.sha256(data).hexdigest().startswith(FW_LIB_SHA[lib]), f"{lib} is not the 4.04 library"
        orig, off = bytes.fromhex(orig_hex), target - lo
        assert data[off:off + len(orig)] == orig, f"{sym}: {lib}+{off:#x} holds {data[off:off + len(orig)].hex()}"
        assert data.count(orig) == 1, f"{sym}: original bytes not unique in {lib}"
        print(f"hook site ok: {sym} {lib}+{off:#x} ({len(orig)} B, unique)")
    va, ctx_hex = DSQ_CTX
    av, ctx = AVCAM.read_bytes(), bytes.fromhex(ctx_hex)
    off = va - AVCAM_BASE
    assert av[off:off + len(ctx)] == ctx, f"desqueeze context: av-cam {va:#x} holds {av[off:off + len(ctx)].hex()}"
    assert av.count(ctx) == 1, "desqueeze context not unique in av-cam"
    src = (HERE / "opengate_7m3.c").read_text()
    assert ", ".join(f"0x{b:02x}" for b in ctx) in src, "OG_DSQ_CTX in opengate_7m3.c differs from DSQ_CTX"
    print(f"desqueeze site ok: av-cam {va + 4:#x} 03d0 (12 B context, unique)")
    va, ctx_hex = TOP_CTX
    ctx = bytes.fromhex(ctx_hex)
    off = va - AVCAM_BASE
    assert av[off:off + len(ctx)] == ctx, f"top context: av-cam {va:#x} holds {av[off:off + len(ctx)].hex()}"
    assert av.count(ctx) == 1, "top context not unique in av-cam"
    assert ", ".join(f"0x{b:02x}" for b in ctx) in src, "OG_TOP_CTX in opengate_7m3.c differs from TOP_CTX"
    print(f"top site ok: av-cam {va + 2:#x} 3bd1 408a (12 B context, unique)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", action="store_true", help="developer build: the five upstream menu items")
    ap.add_argument("--rowtest", action="store_true",
                    help="HD 24p test build (a12u front-end test: +16 fixed / full fixed / FE stock); never the final pack")
    ap.add_argument("--hd60", action="store_true",
                    help="HD 60p test build (a13t: +128 at stock pace / full at pace 860 / full at pace 800); never the final pack")
    ap.add_argument("--hd120", action="store_true",
                    help="HD 120p test build (a14y: live-view readout (sensor column 5 copy in column 19) at 420x1430 +180 (3:2 byte) / +72 (15:9 byte), HD readout at 462x1300 +32 (15:9 byte)); never the final pack")
    a = ap.parse_args()
    assert sum((a.dev, a.rowtest, a.hd60, a.hd120)) <= 1
    subprocess.run([sys.executable, str(CUSTOM_ROOT / "tools" / "opengate" / "gen_og_fhd.py"), "--check"],
                   check=True)   # a11: og_avcam_sites.h = upstream tables + FHD24
    if a.rowtest:
        subprocess.run([sys.executable, str(CUSTOM_ROOT / "tools" / "opengate" / "gen_og_fhd.py"), "--check",
                        "--variants", ROWTEST_VARIANTS, "--out", "og_avcam_sites_rowtest.h"], check=True)
    if a.hd60:
        subprocess.run([sys.executable, str(CUSTOM_ROOT / "tools" / "opengate" / "gen_og_fhd.py"), "--check",
                        "--variants", HD60_VARIANTS, "--out", "og_avcam_sites_hd60.h"], check=True)
    if a.hd120:
        subprocess.run([sys.executable, str(CUSTOM_ROOT / "tools" / "opengate" / "gen_og_fhd.py"), "--check",
                        "--variants", HD120_VARIANTS, "--out", "og_avcam_sites_hd120.h"], check=True)
    subprocess.run([sys.executable, str(CUSTOM_ROOT / "tools" / "opengate" / "gen_og_coord.py"), "--check"],
                   check=True)
    sys.path.insert(0, str(BIONZ_ROOT))
    check_hook_sites()
    out_dir = HERE / ("build_dev" if a.dev else "build_rowtest" if a.rowtest else "build_hd60" if a.hd60
                      else "build_hd120" if a.hd120 else "build")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-mno-unaligned-access", "-Os", "-ffreestanding", "-fno-builtin",
          "-nostdlib", "-fno-stack-protector", "-fomit-frame-pointer", "-fno-unwind-tables",
          "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-Werror", "-fpie", "-fvisibility=hidden",
          "-DTARGET_ILCE7M3=1", f"-DOG_DEV_MENU={1 if a.dev else 0}", f"-DOG_ROWTEST={1 if a.rowtest or a.hd60 or a.hd120 else 0}",
          f"-DOG_HD60={1 if a.hd60 else 0}", f"-DOG_HD120={1 if a.hd120 else 0}",
          f"-I{HERE}"]
    obj_c, obj_s = out_dir / "opengate_7m3.o", out_dir / "og_tramp.o"
    elf_out, mod_out = out_dir / "opengate_7m3.elf", out_dir / "OpenGate7M3.mod"
    run(cc + ["-c", str(HERE / "opengate_7m3.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "og_trampoline.S"), "-o", str(obj_s)])
    check_relocs(obj_c)
    check_relocs(obj_s)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD), str(obj_c), str(obj_s),
         "-o", str(elf_out)])
    cmd = [RE_PYTHON, "-m", "tools.research.pack_mod_v2", "--elf", str(elf_out), "--name", NAME,
           "--on", "og_on", "--off", "og_off", "--bss", str(BSS),
           "--reloc-layout", str(REF_LAYOUT), "--out", str(mod_out)]
    for _lib, target, orig_hex, sym in HOOKS:
        cmd += ["--hook", f"{target:#010x}:{orig_hex}:{sym}"]
    items = (DEV_MENU if a.dev else ROWTEST_MENU if a.rowtest else HD60_MENU if a.hd60 else HD120_MENU if a.hd120
             else PUBLIC_MENU)
    if items:
        cmd += ["--submenu-bss-off", "4", "--submenu-cfg", "og_cfg"]
    for item in items:
        cmd += ["--submenu-item", item]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    relocs = meta.get("reloc_words", [])
    assert len(relocs) == N_RELOC_WORDS, f"expected exactly {N_RELOC_WORDS} relocated words, got {relocs}"
    syms = symbols(elf_out)
    missing = [e for e in EXPORTS if e not in syms]
    assert not missing, f"symbols missing: {missing}"
    blob = mod_out.read_bytes()
    assert b"og_test_build" not in blob, "host-sim tag in an ARM build"
    (out_dir / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": BSS, "dev": a.dev, "meta": meta},
                                                     indent=2))
    print(json.dumps({"name": meta.get("name"), "size": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
                      "submenu_items": meta.get("submenu_items"), "dev": a.dev, "rowtest": a.rowtest, "hd60": a.hd60,
                      "hd120": a.hd120}, indent=2))


if __name__ == "__main__":
    main()
