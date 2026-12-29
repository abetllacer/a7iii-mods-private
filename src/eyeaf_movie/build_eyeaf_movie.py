#!/usr/bin/env python3
"""Build EyeAFMovie.mod ("Eye AF Movie test", SMOD v2, 0 hooks, EXPERIMENTAL) for Sony A7 III (ILCE-7M3 FW 4.04)."""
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
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38}
BSS = 16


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
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true")
    a = ap.parse_args()
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
          "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
          "-fvisibility=hidden"]
    obj_c = OUT_DIR / "eyeaf_movie.o"
    obj_s = OUT_DIR / "ea_trampoline.o"
    elf_out = OUT_DIR / "eyeaf_movie.elf"
    mod_out = OUT_DIR / "EyeAFMovie.mod"
    run(cc + ["-c", str(HERE / "eyeaf_movie.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "ea_trampoline.S"), "-o", str(obj_s)])
    check_relocs(obj_c)
    check_relocs(obj_s)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD), str(obj_s), str(obj_c), "-o", str(elf_out)])
    meta = json.loads(run([
        RE_PYTHON, "-m", "tools.research.pack_mod_v2",
        "--elf", str(elf_out), "--name", "Eye AF Movie test",
        "--on", "ea_life", "--off", "ea_life", "--bss", str(BSS),
        "--reloc-layout", str(REF_LAYOUT),
        "--data-symbol", "EA_SITE",
        "--out", str(mod_out),
    ], cwd=BIONZ_ROOT))
    print(json.dumps({k: meta[k] for k in ("name", "size", "sha256", "hooks")}, indent=2))
    if a.install:
        EXP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mod_out, EXP_DIR / "EyeAFMovie.mod")
        print("installed", EXP_DIR / "EyeAFMovie.mod")


if __name__ == "__main__":
    main()
