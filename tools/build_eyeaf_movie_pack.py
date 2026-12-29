#!/usr/bin/env python3
"""Build the Eye AF Movie test pack (EXPERIMENTAL) into experimental/eyeaf_movie_d/ (test d; packs a, b and c are kept as built).

Contents: the MODS loader core (guard, mlv2.req, core.bin) + EyeAFMovie.mod only (the v6 pack already has 12 mods, the
loader limit). Reuses the pack tools and the v6 launcher read-only and
checks that no MODS file changes. Outputs: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py (v6 launcher with
these pins and the Eye AF log), BUILD_INFO.txt, SHA256SUMS.
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

MODS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MODS))
import build_custom_pack as bcp  # noqa: E402

OUT = MODS / "experimental" / "eyeaf_movie_d"
MOD = MODS / "src" / "eyeaf_movie" / "build" / "EyeAFMovie.mod"
V6_LAUNCHER = MODS / "experimental" / "final_update_v6" / "run_a7m3_ram_test.py"
WATCH = [MODS / "components" / n for n, _ in bcp.CORE_ORDER] + [MODS / "components" / "template_libJit.so", V6_LAUNCHER]
LOGS = ["/tmp_bt/mods/eyeaf_movie.log"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    before = {str(p): sha(p.read_bytes()) for p in WATCH}
    raw = MOD.read_bytes()
    info = bcp.verify_smod_v2(MOD)
    nh = struct.unpack_from("<I", raw, 64)[0]
    assert nh == 0, "Eye AF Movie must have no hooks"
    entries = [(n, (MODS / "components" / n).read_bytes(), m) for n, m in bcp.CORE_ORDER]
    entries.append(("EyeAFMovie.mod", raw, 0o644))
    tar = bcp.pack_ustar(entries)
    tsha = sha(tar)
    tpl = (MODS / "components" / "template_libJit.so").read_bytes()
    old = bcp.ORIG_TAR_SHA256.encode()
    assert tpl.count(old) == 1
    lj = tpl.replace(old, tsha.encode(), 1)
    diffs = [i for i in range(len(tpl)) if tpl[i] != lj[i]]
    assert len(lj) == len(tpl) and len(diffs) <= 64 and max(diffs) - min(diffs) < 64

    runner = V6_LAUNCHER.read_text()
    pin = ("PINNED_FILES = {\n" f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
           f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n' "}")
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/sixk_2430.log",\n'
    assert runner.count(anchor) == 1
    runner = runner.replace(anchor, anchor + "".join(f'    "{p}",\n' for p in LOGS))
    assert "probe_old_receipt" in runner, "v6 launcher must keep the old-pack check"

    OUT.mkdir(parents=True, exist_ok=True)
    files = {"MLV2.TAR": tar, "libJit.so": lj, "run_a7m3_ram_test.py": runner.encode()}
    manifest = {"target": "ILCE-7M3", "firmware": "4.04", "version": "eyeaf-movie-test-d", "stable": False,
                "files": {"MLV2.TAR": {"bytes": len(tar), "sha256": tsha},
                          "libJit.so": {"bytes": len(lj), "sha256": sha(lj)},
                          info["file"]: {"display_name": info["display_name"], "bytes": info["bytes"],
                                         "sha256": info["sha256"]}}}
    files["manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    files["BUILD_INFO.txt"] = (
        "Eye AF Movie test d (EXPERIMENTAL, private). Not a release. Battery pull before loading.\n"
        f"MLV2.TAR  {len(tar)} B  {tsha}\nlibJit.so {len(lj)} B  {sha(lj)}\n"
        f"  EyeAFMovie.mod  {info['display_name']}  {info['bytes']} B  {info['sha256']}  hooks 0\n"
        "  core: " + ", ".join(n for n, _ in bcp.CORE_ORDER) + " (from the MODS loader, unchanged)\n").encode()
    for name, data in files.items():
        (OUT / name).write_bytes(data)
    (OUT / "SHA256SUMS").write_text("".join(f"{sha(files[n])}  {n}\n" for n in sorted(files)))
    after = {str(p): sha(p.read_bytes()) for p in WATCH}
    assert before == after, "a MODS file changed!"
    print(files["BUILD_INFO.txt"].decode())


if __name__ == "__main__":
    raise SystemExit(main())
