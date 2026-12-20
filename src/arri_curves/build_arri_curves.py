"""Build ArriCurves.mod v2 ("Arri Curves": ARRI Classic | S-Cinetone) for Sony A7 III (ILCE-7M3 FW 4.04).

EXPERIMENTAL. SMOD v2 + SMNU submenu, 0 hooks, 0 relocations. Regenerates arri_curves_tables.h first.
Output: build/ArriCurves.mod + build/symbols.json (offsets for the Unicorn test).
It is packed only by tools/cinema/build_opengate_pack.py (in place of the shipped ArriCurves.mod).
"""
import json
import pathlib
import shutil
import subprocess
import sys
from elftools.elf.elffile import ELFFile

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "build"
RE_PYTHON = "/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/research/tools/re_venv/bin/python"
BIONZ_ROOT = pathlib.Path(
    "/Users/lovewaveph/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c/scratch/bionz-x-research"
)
MOD_LD = BIONZ_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38}
BSS = 8          # submenu option byte 0 (+pad); the mod keeps no other state
SUBMENU = ["Curve:0:ARRI Classic|S-Cinetone"]
EXPORTS = ["ac_life", "ac_cfg", "__smod_bss"]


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
    run(["/usr/bin/python3", "-I", str(HERE / "gen_curves.py")])
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
          "-fno-stack-protector", "-fomit-frame-pointer", "-fno-jump-tables", "-Wall", "-Wextra", "-Werror",
          "-fpie", "-fvisibility=hidden", f"-I{HERE}"]
    obj = OUT_DIR / "arri_curves.o"
    elf_out, mod_out = OUT_DIR / "arri_curves.elf", OUT_DIR / "ArriCurves.mod"
    run(cc + ["-c", str(HERE / "arri_curves.c"), "-o", str(obj)])
    check_relocs(obj)
    run([RE_PYTHON, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MOD_LD), str(obj), "-o", str(elf_out)])
    cmd = [RE_PYTHON, "-m", "tools.research.pack_mod_v2", "--elf", str(elf_out), "--name", "Arri Curves",
           "--on", "ac_life", "--off", "ac_life", "--bss", str(BSS),
           "--submenu-bss-off", "0", "--submenu-cfg", "ac_cfg", "--out", str(mod_out)]
    for item in SUBMENU:
        cmd += ["--submenu-item", item]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    assert not meta.get("reloc_words"), f"expected no relocated words, got {meta.get('reloc_words')}"
    assert not meta.get("hooks"), f"expected no hooks, got {meta.get('hooks')}"
    syms = symbols(elf_out)
    missing = [e for e in EXPORTS if e not in syms]
    assert not missing, f"symbols missing: {missing}"
    (OUT_DIR / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": BSS, "meta": meta}, indent=2))
    print(json.dumps({k: meta.get(k) for k in ("name", "size", "sha256", "submenu_items")}, indent=2))


if __name__ == "__main__":
    main()
