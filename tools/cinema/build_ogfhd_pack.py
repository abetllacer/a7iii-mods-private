#!/usr/bin/env python3
"""Build the Open Gate 1080p TEST pack (a12) into experimental/opengate_fhd/.

Base: the final pack 2026-12-22b (experimental/final_update_v2/MLV2.TAR, sha-pinned: loader core + 12 mods).
One change: OpenGate7M3.mod a10 -> a7mods-a12 (public menu). a12: with XAVC S HD 24p and 6K 24p/30p ON, Open Gate
ON applies R726 (camera-tested 4K 3:2) to the 4K 24p drive 0x1f that 6K uses for HD 24p (oversampled 1080p from
the full 3:2 sensor, 3:2 file tag 1920 x 1280); HD 24p with 6K OFF refuses; 4K 24p (6K OFF) is R726 as a10.
a11's own HD tables (FHD24: every second frame repeated on the camera) are only in the developer menu. a12 keeps
a11b's read-only camera-log copy (/tmp_bt/mods/og_camlog.txt) at each Playback entry while a mode is held.
The combination 6K + R726 is NOT camera-tested. Every other entry is the final pack's own bytes. The production root pack and the
experimental cinema_update, final_update, final_update_v2 and fntiles_update folders are checked unchanged.
Outputs: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py, BUILD_INFO.txt, SHA256SUMS.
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

OUT = ROOT / "experimental" / "opengate_fhd"
VERSION = "opengate-1080p-6k-a12-test"
BASE = ROOT / "experimental" / "final_update_v2"
BASE_TAR_SHA = "86d2715f3efd6ccf465101c3d7dd47c860bbeb8d3ae8a3a7dc9e8297dec99e14"
NAME = "OpenGate7M3.mod"
NEW = ROOT / "src" / "opengate_7m3" / "build" / NAME
NEW_SHA = "43d8063bccf2d04efc30e4f727cdbe3515ed707b528585f34ffe0dc499a5840b"     # a7mods-a12 public (HD 24p via 6K + camera-log copy)
SHIPPED_SHA = "3ad4f7f128dc65e651a19aa40f9cd800d4b272d31df607016d7de36a330a0ddb"  # a10 in the final pack
PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]
KEEP = ["cinema_update", "final_update", "final_update_v2", "fntiles_update"]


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
        raise SystemExit(f"{NAME} {sha(raw)} is not the pinned a11 build {NEW_SHA}")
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
    lines = ["Open Gate 1080p TEST pack (a12) = final pack 2026-12-22b with OpenGate7M3.mod a10 -> a12.",
             "a11/a11b camera runs 2026-12-22: FHD24 (own HD tables) repeats every second frame; Sony's log shows Lost"
             " CAMOUT_V + S-Ele Refresh every 8 frames. a12 drops FHD24 from the public menu.",
             "a12: XAVC S HD 24p + 6K 24p/30p ON -> Open Gate ON applies R726 to the 4K 24p drive 0x1f that 6K uses for"
             " HD 24p (oversampled 1080p 3:2, tag 1920x1280). HD 24p with 6K OFF refuses. 4K 24p (6K OFF) = R726 as"
             " a10. Camera-log copy at each Playback entry while held (/tmp_bt/mods/og_camlog.txt).",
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
