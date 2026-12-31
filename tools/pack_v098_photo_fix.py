#!/usr/bin/env python3
"""Build the v0.9.8 root bundle: v0.9.7 with Cine Clean NR removed and Photo Color Fix added.

Starts from the v0.9.7 release files in git (tag v0.9.7), swaps CineCleanNR.mod for
src/photo_color_fix/build/PhotoColorFix.mod in the same slot, re-patches libJit.so from
components/template_libJit.so (only the 64-char MLV2.TAR digest changes), and updates
run_a7m3_ram_test.py pins + log list, manifest.json and SHA256SUMS in the repo root.
Every other member of MLV2.TAR stays byte-identical to v0.9.7.

    python3 src/photo_color_fix/build_photo_color_fix.py
    python3 tools/pack_v098_photo_fix.py
"""
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE_TAG = "v0.9.7"
VERSION = "v0.9.8"
sys.path.insert(0, str(ROOT))
import build_custom_pack as bcp  # noqa: E402


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_show(path: str) -> bytes:
    return subprocess.run(["git", "show", f"{BASE_TAG}:{path}"], cwd=ROOT,
                          capture_output=True, check=True).stdout


pcf_path = ROOT / "src/photo_color_fix/build/PhotoColorFix.mod"
pcf = pcf_path.read_bytes()
bcp.verify_smod_v2(pcf_path)

src = tarfile.open(fileobj=io.BytesIO(git_show("MLV2.TAR")))
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tf:
    for m in src.getmembers():
        name, data = m.name, src.extractfile(m).read()
        if name == "CineCleanNR.mod":
            name, data = "PhotoColorFix.mod", pcf
        ti = tarfile.TarInfo(name)
        for k in ("mode", "mtime", "uid", "gid", "uname", "gname", "type"):
            setattr(ti, k, getattr(m, k))
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
tar = buf.getvalue()
ts = sha(tar)
names = tarfile.open(fileobj=io.BytesIO(tar)).getnames()
assert "CineCleanNR.mod" not in names and names.count("PhotoColorFix.mod") == 1

tpl = (ROOT / "components/template_libJit.so").read_bytes()
assert tpl.count(bcp.ORIG_TAR_SHA256.encode()) == 1
lj = tpl.replace(bcp.ORIG_TAR_SHA256.encode(), ts.encode(), 1)
assert len(lj) == len(tpl) and sum(a != b for a, b in zip(lj, tpl)) <= 64

runner = git_show("run_a7m3_ram_test.py").decode()
block = ('PINNED_FILES = {\n    "MLV2.TAR": (\n        %d,\n        "%s",\n    ),\n    "libJit.so": (\n'
         '        %d,\n        "%s",\n    ),\n}' % (len(tar), ts, len(lj), sha(lj)))
runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", block, runner, count=1, flags=re.S)
assert n == 1
old_log = '    "/tmp_bt/mods/cine_clean_nr.log",\n'
assert runner.count(old_log) == 1
runner = runner.replace(old_log, old_log + '    "/tmp_bt/mods/photo_color_fix.log",\n')

man = json.loads(git_show("manifest.json"))
man["version"] = VERSION
man["files"]["MLV2.TAR"] = {"bytes": len(tar), "sha256": ts}
man["files"]["libJit.so"] = {"bytes": len(lj), "sha256": sha(lj)}
man["files"].pop("CineCleanNR.mod")
man["files"]["PhotoColorFix.mod"] = {
    "display_name": "Photo Color Fix",
    "description": "Repairs pink photos left by Cine Clean NR (runs once, automatically)",
    "category": "sys",
    "bytes": len(pcf),
    "sha256": sha(pcf),
}
for k in [k for k in man.get("mem_conflict_audit", {}) if k.startswith("ccnr_")]:
    man["mem_conflict_audit"].pop(k)
man["changelog"] = [
    "Cine Clean NR removed: its Shadow Detail byte (0x64340d14) is part of a saved camera setting and "
    "could leave every photo pink/magenta, even after a battery pull",
    "New Photo Color Fix (auto-on, runs once at the first MENU open): resets that byte to stock "
    "if it is 0x10/0x20, so affected cameras are repaired automatically",
] + man.get("changelog", [])

(ROOT / "MLV2.TAR").write_bytes(tar)
(ROOT / "libJit.so").write_bytes(lj)
(ROOT / "run_a7m3_ram_test.py").write_text(runner)
(ROOT / "manifest.json").write_text(json.dumps(man, indent=2) + "\n")
(ROOT / "SHA256SUMS").write_text("".join(
    f"{sha((ROOT / f).read_bytes())}  {f}\n" for f in ("MLV2.TAR", "libJit.so", "manifest.json")))
print("MLV2.TAR ", len(tar), ts)
print("libJit.so", len(lj), sha(lj))
print("mods:", ", ".join(n for n in names if n.endswith(".mod")))
