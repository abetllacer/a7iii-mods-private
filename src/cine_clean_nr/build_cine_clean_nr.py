#!/usr/bin/env python3
"""Build CineCleanNR.mod (SMOD v2 + RLC1 + SMNU submenu, 0 hooks) for Sony A7 III FW 4.04."""
import os
import argparse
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
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38}
BSS = 4  # [0..1] submenu opts, [2..3] pad (stateless .text table restore)
EXPORTS = ["ccnr_life", "ccnr_cfg", "ccnr_vu_api", "__smod_bss"]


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", type=pathlib.Path, default=None)
    args = ap.parse_args()

    avcam = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
    if avcam.is_file() or not (HERE / "ccnr_table.h").is_file():
        subprocess.run([sys.executable, str(HERE / "gen_cine_clean_nr_table.py")], check=True)
    else:
        print("[skip] A7M3_AVCAM not present; using checked-in ccnr_table.h")
    submenu = json.loads((HERE / "ccnr_submenu.json").read_text())

    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)

    cc = [
        RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi",
        "-mthumb", "-mcpu=cortex_a5", "-mfloat-abi=softfp", "-mfpu=vfpv4-d16",
        "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
        "-fno-stack-protector", "-fomit-frame-pointer",
        "-Wall", "-Wextra", "-Werror", "-fpie", "-fvisibility=hidden", f"-I{HERE}",
    ]
    obj_c, obj_s = OUT_DIR / "cine_clean_nr.o", OUT_DIR / "ccnr_tramp.o"
    elf_out, mod_out = OUT_DIR / "cine_clean_nr.elf", OUT_DIR / "CineCleanNR.mod"
    run(cc + ["-c", str(HERE / "cine_clean_nr.c"), "-o", str(obj_c)])
    run(cc + ["-c", str(HERE / "ccnr_trampoline.S"), "-o", str(obj_s)])
    check_relocs(obj_c)
    check_relocs(obj_s)

    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD), str(obj_c), str(obj_s), "-o", str(elf_out)])

    cmd = [
        RE_PYTHON, "-m", "tools.research.pack_mod_v2",
        "--elf", str(elf_out), "--name", "Cine Clean NR",
        "--on", "ccnr_life", "--off", "ccnr_life", "--bss", str(BSS),
        "--submenu-bss-off", "0", "--submenu-cfg", "ccnr_cfg",
        "--reloc-layout", str(REF_LAYOUT), "--out", str(mod_out),
    ]
    for item in submenu:
        cmd += ["--submenu-item", item]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    assert len(meta.get("reloc_words", [])) == 1, meta
    syms = symbols(elf_out)
    assert all(e in syms for e in EXPORTS), syms
    (OUT_DIR / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": BSS, "meta": meta}, indent=2) + "\n")
    if args.out_dir:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mod_out, args.out_dir / mod_out.name)
    print(f"Built {mod_out} ({mod_out.stat().st_size} B)")


if __name__ == "__main__":
    main()
