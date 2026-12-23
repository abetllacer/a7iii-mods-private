#!/usr/bin/env python3
"""Build LcdCheck.mod (SMOD v2 + RLC1 toggle, 0 hooks, read-only LCD register check) for Sony A7 III (ILCE-7M3 FW 4.04).

EXPERIMENTAL. Output: build/LcdCheck.mod + build/symbols.json (offsets for the Unicorn test).
--install copies it to components/experimental/ only (packed only into the Fn Tiles test pack by tools/cinema/build_fntiles_pack.py).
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
BSS = 4096       # struct lcd_state (LCD_BSS in lcd_check.c)

EXPORTS = ["lcd_life", "lcd_step", "lcd_snapshot", "lcd_post_render_cb", "lcd_vu_api", "lcd_obj_api",
           "__smod_bss"]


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
        text = elf.get_section_by_name(".text")
        base = text["sh_addr"]
        out = {}
        for sec in elf.iter_sections():
            if sec.name == ".symtab":
                for s in sec.iter_symbols():
                    if s.name in EXPORTS:
                        out[s.name] = s["st_value"] - base
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true", help="copy to components/experimental/")
    a = ap.parse_args()
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
          "-fno-stack-protector", "-fomit-frame-pointer", "-Wall", "-Wextra", "-Werror", "-fpie",
          "-fvisibility=hidden", f"-I{HERE}"]
    obj_c, obj_s = OUT_DIR / "lcd_check.o", OUT_DIR / "lcd_check_tramp.o"
    obj_d = OUT_DIR / "cinema_aeabi.o"
    elf_out, mod_out = OUT_DIR / "lcd_check.elf", OUT_DIR / "LcdCheck.mod"
    run(cc + ["-c", str(HERE / "lcd_check.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "lcd_check_trampoline.S"), "-o", str(obj_s)])
    run(cc + ["-c", str(HERE.parent / "cinema_common" / "cinema_aeabi.S"), "-o", str(obj_d)])
    check_relocs(obj_c)
    check_relocs(obj_s)
    check_relocs(obj_d)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD), str(obj_c), str(obj_s),
         str(obj_d), "-o", str(elf_out)])
    cmd = [RE_PYTHON, "-m", "tools.research.pack_mod_v2", "--elf", str(elf_out), "--name", "LCD Check",
           "--on", "lcd_life", "--off", "lcd_life", "--bss", str(BSS), "--auto-on",
           "--reloc-layout", str(REF_LAYOUT), "--out", str(mod_out)]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    relocs = meta.get("reloc_words", [])
    assert len(relocs) == 3, f"expected 3 relocated words (1 viewUnified2 + 2 libObj), got {relocs}"
    syms = symbols(elf_out)
    missing = [e for e in EXPORTS if e not in syms]
    assert not missing, f"symbols missing: {missing}"
    (OUT_DIR / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": BSS, "meta": meta}, indent=2))
    print(json.dumps({k: meta[k] for k in ("name", "size", "sha256")}, indent=2))
    if a.install:
        EXP_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mod_out, EXP_DIR / "LcdCheck.mod")
        print("installed", EXP_DIR / "LcdCheck.mod")


if __name__ == "__main__":
    main()
