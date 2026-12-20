#!/usr/bin/env python3
"""Build OpenGate7M3.mod ("Open Gate 3:2", SMOD v2 + RLC1 + SMNU, 0 hooks) for Sony A7 III (ILCE-7M3 FW 4.04).

EXPERIMENTAL (experimental/opengate-r726). Adapted from upstream OpenGate7M3 v27 (see opengate_7m3.c header).
  public build (default, a3): no submenu, plain ON/OFF, always R726 Full 3:2; Guard/DFE log/PAL B/RC fit locked
  (og_cfgv()).
  --dev: the five upstream items (-DOG_DEV_MENU=1); never packaged.
Output: build/OpenGate7M3.mod (or build_dev/) + symbols.json. Never touches components/ or any pack.
"""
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
RE_PYTHON = "/Users/lovewaveph/Movies/Sony-A7III-10bit-Research/research/tools/re_venv/bin/python"
BIONZ_ROOT = pathlib.Path(
    "/Users/lovewaveph/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c/scratch/bionz-x-research"
)
MOD_LD = BIONZ_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
REF_LAYOUT = BIONZ_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BAD_RELOCS = {2, 24, 25, 26, 27, 21, 22, 38}
BSS = 256                      # struct og_state (upstream size); cfg[] at +4
NAME = "Open Gate 3:2"
PUBLIC_MENU = []               # a3: R726 only, no submenu (the user asked to drop the other modes)
DEV_MENU = ["Mode:0:OpenGate R726 3:2|R731 3:2|R739 3:2|A3rL17 17:10|Probe read-only",
            "Guard 0x40:0:On|Off", "DFE log:0:Off|Every start|Mode change", "PAL B:0:Refuse|Allow exp.",
            "RC fit:0:Auto|Stock 16:9"]
EXPORTS = ["og_on", "og_off", "og_cfg", "og_vu_api", "__smod_bss"]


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
    ap.add_argument("--dev", action="store_true", help="developer build: the five upstream menu items")
    a = ap.parse_args()
    subprocess.run([sys.executable, str(CUSTOM_ROOT / "tools" / "opengate" / "gen_og_coord.py"), "--check"],
                   check=True)
    out_dir = HERE / ("build_dev" if a.dev else "build")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    cc = [RE_PYTHON, "-m", "ziglang", "cc", "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
          "-mfloat-abi=softfp", "-mfpu=vfpv4-d16", "-mno-unaligned-access", "-Os", "-ffreestanding", "-fno-builtin",
          "-nostdlib", "-fno-stack-protector", "-fomit-frame-pointer", "-fno-unwind-tables",
          "-fno-asynchronous-unwind-tables", "-Wall", "-Wextra", "-Werror", "-fpie", "-fvisibility=hidden",
          "-DTARGET_ILCE7M3=1", f"-DOG_DEV_MENU={1 if a.dev else 0}", f"-I{HERE}"]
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
    items = DEV_MENU if a.dev else PUBLIC_MENU
    if items:
        cmd += ["--submenu-bss-off", "4", "--submenu-cfg", "og_cfg"]
    for item in items:
        cmd += ["--submenu-item", item]
    meta = json.loads(run(cmd, cwd=BIONZ_ROOT))
    relocs = meta.get("reloc_words", [])
    assert len(relocs) == 2, f"expected exactly 2 relocated words (isMovieRecording, isPlaybackOpen), got {relocs}"
    syms = symbols(elf_out)
    missing = [e for e in EXPORTS if e not in syms]
    assert not missing, f"symbols missing: {missing}"
    blob = mod_out.read_bytes()
    assert b"og_test_build" not in blob, "host-sim tag in an ARM build"
    (out_dir / "symbols.json").write_text(json.dumps({"symbols": syms, "bss": BSS, "dev": a.dev, "meta": meta},
                                                     indent=2))
    print(json.dumps({"name": meta.get("name"), "size": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
                      "submenu_items": meta.get("submenu_items"), "dev": a.dev}, indent=2))


if __name__ == "__main__":
    main()
