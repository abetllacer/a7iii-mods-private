#!/usr/bin/env python3
"""Build updated ILCE-7M3 core.bin (with MlModsApi) and ModsControl.mod (SMOD v2 + ACTION + RLC1)."""
import os
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
from elftools.elf.elffile import ELFFile

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "build"
RE_PYTHON = os.environ.get("RE_PYTHON", sys.executable)
BIONZ_ROOT = pathlib.Path(
    str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "mlv2_build")
)
MOD_LD = BIONZ_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
CORE_LD = HERE / "mlv2_core/core.ld"
REF_LAYOUT = BIONZ_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BAD_RELOCS = {2, 21, 22, 24, 25, 26, 27, 38, 43, 44, 47, 48, 96}
BSS = 512

HOOK = "0x06b23fb8:b8f1010f04d122682946e368:mc_ev_hook_entry"
HOOK_WS = "0x06ac5842:b0b582b000af04463946:mc_ws_hook_entry"
DATA_SYMS = ["mc_glyph_rects", "mc_glyph_meta", "mc_text_pool", "mc_about_lines", "mc_about_pages", "mc_guide_pages"]
EXPORT_SYMS = [
    "mc_life", "mc_ev_hook_entry", "mc_ws_hook_entry", "mc_ev_push",
    "mc_post_render_cb", "mc_api", "__smod_bss",
]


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


def build_core(cc):
    obj = OUT_DIR / "core.o"
    elf = OUT_DIR / "core.elf"
    out = OUT_DIR / "core.bin"
    run(cc + [
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-Wno-unused-parameter",
        "-DMLV2_TARGET_ILCE7M3=1", "-c", str(HERE / "mlv2_core/core.c"), "-o", str(obj),
    ])
    check_relocs(obj)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(CORE_LD), str(obj), "-o", str(elf)])
    code = f"""
import sys, struct, hashlib
sys.path.insert(0, {str(BIONZ_ROOT)!r})
from tools.research.pack_mod import extract_elf_text, fnv1a_32
_, core, syms = extract_elf_text(open({str(elf)!r}, 'rb').read(), expected_code_addr=0)
assert syms['core_init'] == 1, syms
assert len(core) <= 64 * 1024, len(core)
blob = struct.pack('<5I', 0x52434C4D, 2, len(core), fnv1a_32(core), 1) + core
open({str(out)!r}, 'wb').write(blob)
print('Built core.bin:', len(blob), 'B sha256=' + hashlib.sha256(blob).hexdigest())
"""
    print(run([RE_PYTHON, "-c", code]).strip())


def main():
    run([sys.executable, str(HERE / "gen_mc_data.py")])
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)

    cc = [
        RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
        "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
        "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
        "-fvisibility=hidden",
    ]
    build_core(cc)

    obj_c = OUT_DIR / "mods_control.o"
    obj_s = OUT_DIR / "mc_trampoline.o"
    elf = OUT_DIR / "mods_control.elf"
    mod = OUT_DIR / "ModsControl.mod"

    run(cc + ["-c", str(HERE / "mods_control.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "mc_trampoline.S"), "-o", str(obj_s)])
    check_relocs(obj_c)
    check_relocs(obj_s)

    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD),
         str(obj_s), str(obj_c), "-o", str(elf)])

    cmd = [
        RE_PYTHON, "-m", "tools.research.pack_mod_v2",
        "--elf", str(elf),
        "--name", "  MODS Control",
        "--on", "mc_life",
        "--action",
        "--bss", str(BSS),
        "--reloc-layout", str(REF_LAYOUT),
        "--hook", HOOK,
        "--hook", HOOK_WS,
        "--out", str(mod),
    ]
    for ds in DATA_SYMS:
        cmd += ["--data-symbol", ds]

    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    assert meta.get("hooks", 0) == 2, meta
    assert len(meta.get("reloc_words", [])) == 16, meta  # 10 mc_api + 4 ev_hook + 2 ws_hook

    syms = {}
    with elf.open("rb") as f:
        ef = ELFFile(f)
        base = ef.get_section_by_name(".text")["sh_addr"]
        symtab = ef.get_section_by_name(".symtab")
        for sym in symtab.iter_symbols():
            if sym.name in EXPORT_SYMS:
                syms[sym.name] = sym["st_value"] - base
    (OUT_DIR / "symbols.json").write_text(json.dumps(syms, indent=2) + "\n")

    raw = mod.read_bytes()
    print("Meta:", json.dumps(meta, indent=2))
    print(f"Built {mod} ({len(raw)} bytes) sha256={hashlib.sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
