#!/usr/bin/env python3
"""Build the EXPERIMENTAL False Color test pack into experimental/false_color/ (production, the Cinema Update
experimental pack and the LV Probe pack are never written).

Mods: FalseColor.mod (LCD false colour through Sony's stored panel tables, RAM data only) and LvProbe.mod (read-only,
records the live panel registers so the logs show whether the tables reached the display hardware). Reuses
build_custom_pack.py's validation and USTAR writer, checks every .mod and that the production files,
experimental/cinema_update/ and experimental/lv_probe/ are unchanged before and after.
Outputs: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py (copy with these pins), BUILD_INFO.txt.
"""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build_custom_pack as bcp  # noqa: E402

OUT = ROOT / "experimental" / "false_color"
CINEMA = ROOT / "experimental" / "cinema_update"
LVP = ROOT / "experimental" / "lv_probe"
EXP = ROOT / "components" / "experimental"
MAX_MODS = 16
ORDER = ["FalseColor.mod", "LvProbe.mod"]
PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def hooks(raw):
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<I", raw, 68 + i * 40)[0] for i in range(n)]


def main():
    before = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    before.update({"cinema/" + p.name: sha(p.read_bytes()) for p in sorted(CINEMA.glob("*")) if p.is_file()})
    before.update({"lvp/" + p.name: sha(p.read_bytes()) for p in sorted(LVP.glob("*")) if p.is_file()})
    paths = []
    for name in ORDER:
        p = EXP / name
        if not p.is_file():
            raise SystemExit(f"missing {name}")
        paths.append(p)
    names = [p.name for p in paths]
    assert names == ORDER, names

    entries = [(n, (ROOT / "components" / n).read_bytes(), m) for n, m in bcp.CORE_ORDER]
    infos, seen = [], {}
    for p in paths:
        info = bcp.verify_smod_v2(p)
        raw = p.read_bytes()
        for h in hooks(raw):
            if h in seen:
                raise SystemExit(f"hook conflict at {h:#x}: {seen[h]} and {p.name}")
            seen[h] = p.name
        info["hook_addrs"] = [f"0x{h:08x}" for h in hooks(raw)]
        infos.append(info)
        entries.append((p.name, raw, 0o644))
    tar = bcp.pack_ustar(entries)
    tsha = sha(tar)
    tpl = (ROOT / "components" / "template_libJit.so").read_bytes()
    old = bcp.ORIG_TAR_SHA256.encode()
    assert tpl.count(old) == 1
    lj = tpl.replace(old, tsha.encode(), 1)
    diffs = [i for i in range(len(tpl)) if tpl[i] != lj[i]]
    assert len(lj) == len(tpl) and len(diffs) <= 64 and max(diffs) - min(diffs) < 64

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "MLV2.TAR").write_bytes(tar)
    (OUT / "libJit.so").write_bytes(lj)
    files = {"MLV2.TAR": {"bytes": len(tar), "sha256": tsha}, "libJit.so": {"bytes": len(lj), "sha256": sha(lj)}}
    for i in infos:
        files[i["file"]] = {"display_name": i["display_name"], "bytes": i["bytes"], "sha256": i["sha256"]}
    (OUT / "manifest.json").write_text(json.dumps({
        "target": "ILCE-7M3", "firmware": "4.04", "version": "false-color-test",
        "stable": False, "files": files}, indent=2) + "\n")
    runner = (ROOT / "run_a7m3_ram_test.py").read_text()
    pin = ("PINNED_FILES = {\n" f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
           f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n' "}")
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/sixk_2430.log",\n'
    assert runner.count(anchor) == 1
    runner = runner.replace(anchor, anchor + '    "/tmp_bt/mods/false_color.log",\n'
                                              '    "/tmp_bt/mods/lv_probe.log",\n'
                                              '    "/tmp_bt/mods/lv_probe2.log",\n'
                                              '    "/tmp_bt/mods/lv_probe3.log",\n'
                                              '    "/tmp_bt/mods/lvpanel.log",\n'
                                              '    "/tmp_bt/mods/lvstore.log",\n'
                                              + "".join(f'    "/tmp_bt/mods/lvt{k}{p}.bin",\n'
                                                        for k in range(3) for p in range(4)))
    (OUT / "run_a7m3_ram_test.py").write_text(runner)
    (OUT / "BUILD_INFO.txt").write_text(
        "EXPERIMENTAL False Color test pack (False Color + read-only LV Probe). Not a release.\n"
        f"MLV2.TAR  {len(tar)} B  {tsha}\nlibJit.so {len(lj)} B  {sha(lj)}\n"
        + "".join(f"  {i['file']:22s} {i['display_name']:20s} {i['bytes']:6d} B  hooks {i['hook_addrs']}\n"
                  for i in infos))
    after = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    after.update({"cinema/" + p.name: sha(p.read_bytes()) for p in sorted(CINEMA.glob("*")) if p.is_file()})
    after.update({"lvp/" + p.name: sha(p.read_bytes()) for p in sorted(LVP.glob("*")) if p.is_file()})
    assert before == after, "production, cinema_update or lv_probe files changed!"
    print((OUT / "BUILD_INFO.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
