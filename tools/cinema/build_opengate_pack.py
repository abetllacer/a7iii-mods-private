#!/usr/bin/env python3
"""Build the EXPERIMENTAL Open Gate pack into experimental/opengate_update/.

Contents: the exact entries of the stable Cinema Update pack (experimental/cinema_update/MLV2.TAR, sha-pinned:
loader core + 10 mods, byte for byte) plus OpenGate7M3.mod ("Open Gate 3:2" a5: R726 + LV Desqueeze + 3/2 File
Tag, 4 hooks, src/opengate_7m3/build/, sha-pinned) and
FalseColor.mod ("False Color" v2.10: colour order fixed, smooth legend, src/false_color/build/, sha-pinned).
ArriCurves.mod is replaced in place (same name, same position) by Arri Curves v2 (Curve: ARRI Classic |
S-Cinetone, src/arri_curves/build/, sha-pinned); its ARRI Classic table is byte-identical to the shipped mod's.
Nothing else is rebuilt. The production root pack and experimental/cinema_update/ are checked unchanged before
and after. Outputs: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py (Cinema runner copy with these pins
and the Open Gate log), BUILD_INFO.txt, SHA256SUMS.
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

FINAL = "--final" in sys.argv[1:]  # same contents, written to experimental/final_update/ with the final label
OUT = ROOT / "experimental" / ("final_update" if FINAL else "opengate_update")
VERSION = "final-update-20261220" if FINAL else "opengate-r726-fc-ac-test-a12"
CINEMA = ROOT / "experimental" / "cinema_update"
CINEMA_TAR_SHA = "c9dd80f09f233771001836853f17599b2ddcb67ab868d62f5a3e9d29b0d64d7d"
OG_MOD = ROOT / "src" / "opengate_7m3" / "build" / "OpenGate7M3.mod"
OG_NAME = "OpenGate7M3.mod"
OG_SHA = "7429210bf237daa7ce37c2c3a1c814c41609d899850284f8fc91928af2ec3499"   # a5: desqueeze on column 2 (movie)
FC_MOD = ROOT / "src" / "false_color" / "build" / "FalseColor.mod"
FC_NAME = "FalseColor.mod"
FC_SHA = "ea183ac6eb88986db5a1c085eb0e3999ab2fe068232cdfc82ae57fc0b5226f8d"   # v2.10 (Legend Test option removed)
AC_MOD = ROOT / "src" / "arri_curves" / "build" / "ArriCurves.mod"
AC_NAME = "ArriCurves.mod"
AC_SHA = "9996a4d1d4e4f00d047a7cc7b683f706eba5dd85844f61536dcef7fd8ab048d9"   # v2: ARRI Classic | S-Cinetone (measured, 2026-12-21)
AC_SHIPPED_SHA = "24e9c3d38b42989a313b55ef023e4a7a45727e8574c36246d3604439c3b76440"   # the stable pack's copy
FC_LOG = "/tmp_bt/mods/false_color.log"
V2_MAX_MODS = 12                   # mlv2 core.c V2_MAX_MODS (the tighter of the two loader limits)
PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]
OG_LOG = "/tmp_bt/mods/opengate_7m3.log"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def hooks(raw):
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<I", raw, 68 + i * 40)[0] for i in range(n)]


def hook_ranges(raw):
    """(target, size) of every hook: all v2 mods here use reference-layout targets, so ranges compare directly."""
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<IB", raw, 68 + i * 40) for i in range(n)]


def snapshot():
    s = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    s.update({"cinema/" + p.name: sha(p.read_bytes()) for p in sorted(CINEMA.glob("*")) if p.is_file()})
    return s


def main():
    before = snapshot()
    ctar = (CINEMA / "MLV2.TAR").read_bytes()
    if sha(ctar) != CINEMA_TAR_SHA:
        raise SystemExit(f"stable Cinema Update MLV2.TAR is not the pinned one ({sha(ctar)[:16]})")
    entries = []
    with tarfile.open(fileobj=io.BytesIO(ctar), mode="r:") as t:
        for m in t.getmembers():
            if not m.isfile():
                raise SystemExit(f"unexpected tar member {m.name}")
            entries.append((m.name, t.extractfile(m).read(), m.mode))
    if sha(bcp.pack_ustar(entries)) != CINEMA_TAR_SHA:
        raise SystemExit("repacking the Cinema entries does not reproduce the pinned TAR")
    core_names = [n for n, _ in bcp.CORE_ORDER]
    assert [e[0] for e in entries[:len(core_names)]] == core_names, [e[0] for e in entries]
    mods = entries[len(core_names):]
    if any(n == OG_NAME for n, _, _ in mods):
        raise SystemExit("Open Gate already in the Cinema pack?")
    if not OG_MOD.is_file():
        raise SystemExit(f"missing {OG_MOD} (run src/opengate_7m3/build_opengate_7m3.py)")
    og_raw = OG_MOD.read_bytes()
    if sha(og_raw) != OG_SHA:
        raise SystemExit(f"OpenGate7M3.mod {sha(og_raw)} is not the pinned a5 build {OG_SHA}")
    entries.append((OG_NAME, og_raw, 0o644))
    if not FC_MOD.is_file():
        raise SystemExit(f"missing {FC_MOD} (run src/false_color/build_false_color.py)")
    fc_raw = FC_MOD.read_bytes()
    if sha(fc_raw) != FC_SHA:
        raise SystemExit(f"FalseColor.mod {sha(fc_raw)} is not the pinned v2.10 build {FC_SHA}")
    entries.append((FC_NAME, fc_raw, 0o644))
    if not AC_MOD.is_file():
        raise SystemExit(f"missing {AC_MOD} (run src/arri_curves/build_arri_curves.py)")
    ac_raw = AC_MOD.read_bytes()
    if sha(ac_raw) != AC_SHA:
        raise SystemExit(f"ArriCurves.mod {sha(ac_raw)} is not the pinned v2 build {AC_SHA}")
    ac_idx = [i for i, e in enumerate(entries) if e[0] == AC_NAME]
    if len(ac_idx) != 1 or sha(entries[ac_idx[0]][1]) != AC_SHIPPED_SHA:
        raise SystemExit("the stable pack's ArriCurves.mod is missing or not the shipped build")
    entries[ac_idx[0]] = (AC_NAME, ac_raw, entries[ac_idx[0]][2])
    n_mods = len(entries) - len(core_names)
    if n_mods > V2_MAX_MODS:
        raise SystemExit(f"{n_mods} mods > loader limit {V2_MAX_MODS}")

    infos, seen, spans = [], {}, []
    tmp = OUT / ".verify"
    tmp.mkdir(parents=True, exist_ok=True)
    for name, raw, _ in entries[len(core_names):]:
        p = tmp / name
        p.write_bytes(raw)
        info = bcp.verify_smod_v2(p)
        for h in hooks(raw):
            if h in seen:
                raise SystemExit(f"hook conflict at {h:#x}: {seen[h]} and {name}")
            seen[h] = name
        for t, n in hook_ranges(raw):              # no two hooks may share a byte (any mod, any library)
            for t2, n2, who in spans:
                if t < t2 + n2 and t2 < t + n:
                    raise SystemExit(f"hook overlap: {name} {t:#x}+{n} and {who} {t2:#x}+{n2}")
            spans.append((t, n, name))
        info["hook_addrs"] = [f"0x{h:08x}" for h in hooks(raw)]
        infos.append(info)
        p.unlink()
    tmp.rmdir()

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
        "target": "ILCE-7M3", "firmware": "4.04", "version": VERSION,
        "stable": False, "base": f"cinema_update MLV2.TAR {CINEMA_TAR_SHA}", "files": files}, indent=2) + "\n")
    runner = (CINEMA / "run_a7m3_ram_test.py").read_text()
    pin = ("PINNED_FILES = {\n" f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
           f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n' "}")
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/sixk_2430.log",\n'
    assert runner.count(anchor) == 1
    for lg in (FC_LOG, OG_LOG):
        if lg not in runner:
            runner = runner.replace(anchor, anchor + f'    "{lg}",\n')
    (OUT / "run_a7m3_ram_test.py").write_text(runner)
    title = ("Final build 2026-12-20 (Cinema Update + Open Gate 3:2 + False Color + Arri Curves v2)." if FINAL else
             "EXPERIMENTAL Open Gate 3:2 test pack (Cinema Update + OpenGate7M3 + FalseColor + ArriCurves v2). Not a release.")
    status = ["camera-verified: Open Gate 3:2 R726 + 3/2 File Tag (a5), False Color v2.10 (LCD), Cinema Update mods",
              "not camera-tested: Arri Curves v2 S-Cinetone curve (ARRI Classic curve unchanged)",
              "known: LV Desqueeze has no visible effect (left on by default, harmless)"] if FINAL else []
    lines = [title, *status,
             f"base: experimental/cinema_update/MLV2.TAR {CINEMA_TAR_SHA}",
             f"MLV2.TAR  {len(tar)} B  {tsha}", f"libJit.so {len(lj)} B  {sha(lj)}", f"mods: {n_mods}"]
    lines += [f"  {i['file']:22s} {i['display_name']:22s} {i['bytes']:7d} B  {i['sha256'][:16]}  hooks "
              f"{i['hook_addrs']}" for i in infos]
    (OUT / "BUILD_INFO.txt").write_text("\n".join(lines) + "\n")
    sums = [f"{sha((OUT / f).read_bytes())}  {f}" for f in
            ("MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py", "BUILD_INFO.txt")]
    (OUT / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    assert snapshot() == before, "production or cinema_update files changed!"
    print((OUT / "BUILD_INFO.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
