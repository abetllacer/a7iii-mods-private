#!/usr/bin/env python3
"""Build AboutCredits.mod (SMOD v2 + ACTION + RLC1 Privacy-Notice full-screen modal, 1 hook, 0 syscalls)."""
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
REF_LAYOUT = BIONZ_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38, 96}
BSS = 320

HOOK = "0x06b23fac:2268a368294652f828009847:about_ev_hook_entry"
DATA_SYMS = ["about_glyph_rects", "about_glyph_meta", "about_text_pool", "about_lines", "about_pages"]
EXPORT_SYMS = [
    "about_life", "about_ev_hook_entry", "about_ev_push",
    "about_post_render_cb", "about_obj_api", "__smod_bss",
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


def main():
    run([sys.executable, str(HERE / "gen_about_data.py")])
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)

    obj_c = OUT_DIR / "about_credits.o"
    obj_s = OUT_DIR / "about_trampoline.o"
    elf = OUT_DIR / "about_credits.elf"
    mod = OUT_DIR / "AboutCredits.mod"

    cc = [
        RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
        "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
        "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
        "-fvisibility=hidden",
    ]
    run(cc + ["-c", str(HERE / "about_credits.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "about_trampoline.S"), "-o", str(obj_s)])
    check_relocs(obj_c)
    check_relocs(obj_s)

    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD),
         str(obj_s), str(obj_c), "-o", str(elf)])

    cmd = [
        RE_PYTHON, "-m", "tools.research.pack_mod_v2",
        "--elf", str(elf),
        "--name", "About & Credits",
        "--on", "about_life",
        "--action",
        "--bss", str(BSS),
        "--reloc-layout", str(REF_LAYOUT),
        "--hook", HOOK,
        "--out", str(mod),
    ]
    for ds in DATA_SYMS:
        cmd += ["--data-symbol", ds]

    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    assert meta.get("hooks", 0) == 1, meta
    assert len(meta.get("reloc_words", [])) == 11, meta  # 9 about_obj_api + 2 (.Lev_resume, .Lev_swallow)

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
