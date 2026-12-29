#!/usr/bin/env python3
"""Build single-file Windows x64 installer A7III-Cinema-Mods-v0.9.7-Windows.exe from macOS."""
import os
import hashlib
import pathlib
import struct
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
PACK = (ROOT / "pack") if (ROOT / "pack").is_dir() else ROOT
RE_PYTHON = os.environ.get("RE_PYTHON", sys.executable)
OUT_EXE = (ROOT / "downloads" / "A7III-Cinema-Mods-v0.9.7-Windows.exe") if (ROOT / "downloads").is_dir() else (ROOT / "A7III-Cinema-Mods-v0.9.7-Windows.exe")


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        sys.exit(r.returncode)
    return r.stdout


def make_ico_from_icns(icns_path: pathlib.Path, ico_path: pathlib.Path):
    png_256 = HERE / "_icon_256.png"
    run(["sips", "-s", "format", "png", "-z", "256", "256", str(icns_path), "--out", str(png_256)])
    png_data = png_256.read_bytes()
    png_256.unlink()
    # Modern PNG-compressed ICO (supported since Windows Vista)
    hdr = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png_data), 6 + 16)
    ico_path.write_bytes(hdr + entry + png_data)


def emit_c_array(name: str, data: bytes) -> str:
    lines = [f"static const uint32_t {name}_LEN = {len(data)}u;", f"static const uint8_t {name}[] = {{"]
    for i in range(0, len(data), 16):
        chunk = ", ".join(f"0x{b:02x}" for b in data[i:i + 16])
        lines.append(f"    {chunk},")
    lines.append("};")
    return "\n".join(lines)


def main():
    tar_bytes = (PACK / "MLV2.TAR").read_bytes()
    jit_bytes = (PACK / "libJit.so").read_bytes()

    embed_h = HERE / "pack_embed.h"
    embed_h.write_text(
        "/* Auto-generated from pack/MLV2.TAR and pack/libJit.so */\n"
        "#ifndef PACK_EMBED_H\n#define PACK_EMBED_H\n#include <stdint.h>\n\n"
        + emit_c_array("EMBED_MLV2_TAR", tar_bytes) + "\n\n"
        + emit_c_array("EMBED_LIBJIT_SO", jit_bytes) + "\n\n#endif\n"
    )

    ico_path = HERE / "AppIcon.ico"
    make_ico_from_icns(ROOT / "macos" / "AppIcon.icns", ico_path)

    rc_path = HERE / "app.rc"
    rc_path.write_text('1 ICON "AppIcon.ico"\n')

    # Compile .rc -> .res using zig's llvm-rc / zig rc, or fallback without .rc if unavailable
    res_obj = HERE / "app_res.o"
    has_res = False
    try:
        subprocess.run([RE_PYTHON, "-m", "ziglang", "rc", str(rc_path), str(res_obj)], check=True, capture_output=True)
        has_res = True
    except Exception:
        has_res = False

    cmd = [
        RE_PYTHON, "-m", "ziglang", "cc",
        "-target", "x86_64-windows-gnu",
        "-O2", "-Wall", "-Wextra", "-Werror", "-Wl,--subsystem,windows",
        str(HERE / "A7IIICinemaModsWin.c"),
    ]
    if has_res:
        cmd.append(str(res_obj))
    cmd += [
        "-luser32", "-lgdi32", "-lcomctl32", "-lshell32",
        "-lsetupapi", "-lwinusb", "-lbcrypt", "-lwinhttp",
        "-o", str(OUT_EXE),
    ]
    run(cmd)

    sha = hashlib.sha256(OUT_EXE.read_bytes()).hexdigest()
    print(f"Built: {OUT_EXE} ({OUT_EXE.stat().st_size} B)")
    print(f"SHA-256: {sha}")


if __name__ == "__main__":
    main()
