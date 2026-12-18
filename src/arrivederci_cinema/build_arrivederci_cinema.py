#!/usr/bin/env python3
"""Deterministic builder for ArrivederciCinema.mod (Sony A7 III FW 4.04, SMOD v2 ACTION).

Upstream attribution:
  - SMOD v2 linker/packer: AlphaPrism-dev/prism-research (ivica00, MIT License).
  - Arrivederci Live architecture & MIT presets: AlphaPrism-dev/prism-mods (ivica00, MIT License).
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SCRATCH_ROOT = Path("/Users/lovewaveph/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c/scratch/bionz-x-research")
MLV2_LD = SCRATCH_ROOT / "tools/native_camera/mlv2/mod_v2.ld"
RELOC_LAYOUT = SCRATCH_ROOT / "tools/native_camera/mlv2/reference_layout_ilce7m3.txt"
BUILD = HERE / "build"

CFLAGS = [
    "-target", "thumb-linux-gnueabi", "-mthumb", "-mcpu=cortex_a5",
    "-mfloat-abi=softfp", "-mfpu=vfpv4-d16",
    "-Os", "-ffreestanding", "-fno-builtin", "-nostdlib",
    "-fno-stack-protector", "-fomit-frame-pointer",
    "-Wall", "-Wextra", "-Werror", "-fpie", "-fvisibility=hidden",
]


def run(cmd: list[str], env=None) -> None:
    print("+", " ".join(str(x) for x in cmd))
    subprocess.run(cmd, check=True, env=env)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phantom-dir", type=Path, default=None)
    ap.add_argument("--install-experimental", action="store_true")
    args = ap.parse_args()

    BUILD.mkdir(parents=True, exist_ok=True)
    # 1. Generate deterministic preset header via system python3 (has numpy)
    fit_cmd = ["python3", str(HERE / "fit_cube_a7m3.py"), "--out-dir", str(BUILD)]
    if args.phantom_dir:
        fit_cmd += ["--phantom-dir", str(args.phantom_dir)]
    run(fit_cmd)

    # 2. Ensure A7 III LIRO color hook blob header exists
    blob_h = REPO_ROOT / "src/film_sims_3d/a7m3_color_blob.h"
    if not blob_h.is_file():
        run([sys.executable, str(REPO_ROOT / "src/film_sims_3d/build_liro_hook.py")])

    # 3. Compile C + ASM trampoline -> ELF -> SMOD v2 ACTION
    obj_c = BUILD / "arrivederci_cinema.o"
    obj_s = BUILD / "arrivederci_cinema_tramp.o"
    elf = BUILD / "arrivederci_cinema.elf"
    mod = BUILD / "ArrivederciCinema.mod"

    run([sys.executable, "-m", "ziglang", "cc", *CFLAGS, f"-I{HERE}", "-c", str(HERE / "arrivederci_cinema.c"), "-o", str(obj_c)])
    run([sys.executable, "-m", "ziglang", "cc", *CFLAGS, "-c", str(HERE / "arrivederci_cinema_trampoline.S"), "-o", str(obj_s)])
    run([sys.executable, "-m", "ziglang", "ld.lld", "--build-id=none", "-T", str(MLV2_LD), str(obj_c), str(obj_s), "-o", str(elf)])

    env = dict(__import__("os").environ)
    env["PYTHONPATH"] = str(SCRATCH_ROOT) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    run([
        sys.executable, "-m", "tools.research.pack_mod_v2",
        "--elf", str(elf),
        "--name", "Arrivederci Cinema",
        "--on", "ac_life",
        "--off", "ac_life",
        "--bss", "768",
        "--action",
        "--hook", "0x06b23f9c:0128804601d0032836d12046:ac_hook_entry",
        "--reloc-layout", str(RELOC_LAYOUT),
        "--data-symbol", "A7M3_COLOR_BLOB",
        "--data-symbol", "AC_PRESETS",
        "--out", str(mod),
    ], env=env)

    sha = hashlib.sha256(mod.read_bytes()).hexdigest()
    print(f"BUILT {mod} ({mod.stat().st_size} B, sha256={sha})")
    if args.install_experimental:
        dst = REPO_ROOT / "components/experimental/ArrivederciCinema.mod"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(mod.read_bytes())
        print(f"INSTALLED {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
