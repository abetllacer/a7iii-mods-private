#!/usr/bin/env python3
"""Build the Open Gate HD 24p MARGIN test pack (a12t) into experimental/opengate_hdmargin/.

Base: the final pack 2026-12-22b (experimental/final_update_v2/MLV2.TAR, sha-pinned: loader core + 12 mods).
One change: OpenGate7M3.mod a10 -> a7mods-a12t, the HD test build (build_opengate_7m3.py --rowtest): a third menu
item "HD Test" (+4 | +12 | +16 spare). With XAVC S HD 24p at ON (6K 24p/30p OFF) Open Gate applies one variant:
+4 rows, +12 rows, or +16 rows with 48 spare core lines (timing row 19 V2 and the DFE transfer pair), all with the
defect-mask origin at stock. The a12s bisect (opengate_hdbisect) showed +0 and the CalcRC 3:2 byte smooth but +16
repeating frames; this finds whether fewer rows or more core lines fix it. XAVC S 4K 24p is R726 as in a10.
NOT camera-tested. Every other entry is the final pack's own bytes. The production root pack and the experimental
cinema_update, final_update, final_update_v2, fntiles_update, opengate_fhd, opengate_rowtest and opengate_hdbisect
folders are checked unchanged.
Outputs: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py, BUILD_INFO.txt, SHA256SUMS.
(Earlier packs built by this script: a12r row test at commit d1a435f, a12s bisect at commit 6ff87c6.)
"""
import hashlib
import io
import json
import re
import struct
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build_custom_pack as bcp  # noqa: E402

OUT = ROOT / "experimental" / "opengate_hdmargin"
VERSION = "opengate-hd24-margin-a12t"
BASE = ROOT / "experimental" / "final_update_v2"
BASE_TAR_SHA = "86d2715f3efd6ccf465101c3d7dd47c860bbeb8d3ae8a3a7dc9e8297dec99e14"
NAME = "OpenGate7M3.mod"
NEW = ROOT / "src" / "opengate_7m3" / "build_rowtest" / NAME
NEW_SHA = "76466874702169601657d07f2dddfae114680932cc804e00c5d299a6ea60cea2"     # a7mods-a12t HD margin test
SHIPPED_SHA = "3ad4f7f128dc65e651a19aa40f9cd800d4b272d31df607016d7de36a330a0ddb"  # a10 in the final pack
PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]
KEEP = ["cinema_update", "final_update", "final_update_v2", "fntiles_update", "opengate_fhd", "opengate_rowtest",
        "opengate_hdbisect"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def hook_ranges(raw):
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<IB", raw, 68 + i * 40) for i in range(n)]


def snapshot():
    s = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    for k in KEEP:
        d = ROOT / "experimental" / k
        s.update({f"{k}/{p.name}": sha(p.read_bytes()) for p in sorted(d.glob("*")) if p.is_file()})
    return s


def main():
    before = snapshot()
    btar = (BASE / "MLV2.TAR").read_bytes()
    if sha(btar) != BASE_TAR_SHA:
        raise SystemExit(f"final pack MLV2.TAR is not the pinned one ({sha(btar)[:16]})")
    entries = []
    with tarfile.open(fileobj=io.BytesIO(btar), mode="r:") as t:
        for m in t.getmembers():
            if not m.isfile():
                raise SystemExit(f"unexpected tar member {m.name}")
            entries.append((m.name, t.extractfile(m).read(), m.mode))
    if sha(bcp.pack_ustar(entries)) != BASE_TAR_SHA:
        raise SystemExit("repacking the final pack's entries does not reproduce the pinned TAR")
    core_names = [n for n, _ in bcp.CORE_ORDER]
    assert [e[0] for e in entries[:len(core_names)]] == core_names

    idx = [i for i, e in enumerate(entries) if e[0] == NAME]
    if len(idx) != 1 or sha(entries[idx[0]][1]) != SHIPPED_SHA:
        raise SystemExit(f"the final pack's {NAME} is missing or not a10")
    raw = NEW.read_bytes()
    if sha(raw) != NEW_SHA:
        raise SystemExit(f"{NAME} {sha(raw)} is not the pinned a12t build {NEW_SHA}")
    entries[idx[0]] = (NAME, raw, entries[idx[0]][2])

    infos, spans = [], []
    tmp = OUT / ".verify"
    tmp.mkdir(parents=True, exist_ok=True)
    for name, r, _ in entries[len(core_names):]:
        p = tmp / name
        p.write_bytes(r)
        info = bcp.verify_smod_v2(p)
        for t, n in hook_ranges(r):
            for t2, n2, who in spans:
                if t < t2 + n2 and t2 < t + n:
                    raise SystemExit(f"hook overlap: {name} {t:#x}+{n} and {who} {t2:#x}+{n2}")
            spans.append((t, n, name))
        info["hook_addrs"] = [f"0x{t:08x}" for t, _ in hook_ranges(r)]
        infos.append(info)
        p.unlink()
    tmp.rmdir()

    tar = bcp.pack_ustar(entries)
    tsha = sha(tar)
    tpl = (ROOT / "components" / "template_libJit.so").read_bytes()
    old = bcp.ORIG_TAR_SHA256.encode()
    assert tpl.count(old) == 1
    lj = tpl.replace(old, tsha.encode(), 1)
    assert len(lj) == len(tpl)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "MLV2.TAR").write_bytes(tar)
    (OUT / "libJit.so").write_bytes(lj)
    files = {"MLV2.TAR": {"bytes": len(tar), "sha256": tsha}, "libJit.so": {"bytes": len(lj), "sha256": sha(lj)}}
    for i in infos:
        files[i["file"]] = {"display_name": i["display_name"], "bytes": i["bytes"], "sha256": i["sha256"]}
    (OUT / "manifest.json").write_text(json.dumps({
        "target": "ILCE-7M3", "firmware": "4.04", "version": VERSION,
        "stable": False, "base": f"final_update_v2 MLV2.TAR {BASE_TAR_SHA}", "files": files}, indent=2) + "\n")
    runner = (BASE / "run_a7m3_ram_test.py").read_text()
    pin = ("PINNED_FILES = {\n" f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
           f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n' "}")
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/opengate_7m3.log",\n'
    assert runner.count(anchor) == 1
    if '"/tmp_bt/mods/og_camlog.txt"' not in runner:          # a11b/a12: the camera-log copy (diagnostic)
        runner = runner.replace(anchor, anchor + '    "/tmp_bt/mods/og_camlog.txt",\n')
    (OUT / "run_a7m3_ram_test.py").write_text(runner)
    lines = ["Open Gate HD 24p MARGIN test pack (a12t) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a12t.",
             "Menu: Open Gate 3:2 -> HD Test +4 | +12 | +16 spare. XAVC S HD 24p at ON (6K OFF): +4 rows; +12 rows;"
             " +16 rows with 48 spare core lines. Defect-mask origin at stock in all. 4K 24p = R726.",
             "a12s bisect on the camera: +0 and CalcRC 3:2 byte only smooth; +16 rows repeat every second frame.",
             f"base: experimental/final_update_v2/MLV2.TAR {BASE_TAR_SHA}",
             f"MLV2.TAR  {len(tar)} B  {tsha}", f"libJit.so {len(lj)} B  {sha(lj)}", f"mods: {len(infos)}"]
    lines += [f"  {i['file']:22s} {i['display_name']:22s} {i['bytes']:7d} B  {i['sha256'][:16]}  hooks "
              f"{i['hook_addrs']}" for i in infos]
    (OUT / "BUILD_INFO.txt").write_text("\n".join(lines) + "\n")
    sums = [f"{sha((OUT / f).read_bytes())}  {f}" for f in
            ("MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py", "BUILD_INFO.txt")]
    (OUT / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    assert snapshot() == before, "a protected pack changed!"
    print((OUT / "BUILD_INFO.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
