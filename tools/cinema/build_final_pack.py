#!/usr/bin/env python3
"""Build the new FINAL pack (2026-12-22) into experimental/final_update_v2/.

Base: the 2026-12-20 final build (experimental/final_update/MLV2.TAR, sha-pinned: loader core + 12 mods, byte for byte).
Changes, all sha-pinned to builds that ran on the owner's camera:
  - FalseColor.mod  -> v2.12 (Off option, ON at pack load, Fn tile picks re-armed every render until shown)
  - CinemaHUD.mod   -> a19 (Fn tile mailbox: 14 Guides + Grid; 4:3 screen geometry; Open Gate squeezed /
                       desqueezed centred / desqueezed top geometry; solid thirds; ON at pack load)
  - OpenGate7M3.mod -> a7mods-a10 (power-on repair at each Playback entry; LV Desqueeze Top | Centred | Off on the LCD,
    a pick applies at once in Playback / a photo mode, else at the next Playback entry; camera a20 2026-12-22)
  - ArriCurves.mod  -> S-Cinetone from Sony's published graphs (camera run 2026-12-21; ARRI Classic unchanged)
  - FnTiles.mod added at the end (Drive Mode -> False Color, Flash Mode -> Guides, Wireless Flash -> Grid, movie only)
  - NoTvNag.mod ("Remove NTSC/PAL Banner") removed: the owner sees no banner after the pack loads even with it OFF, and
    the cold-boot banner shows before any mod can load. Its slot goes to Fn Tiles (loader limit 12 mods).
Every other entry (Pro 422 Advanced, Face Track 120p, Film Sims 3D, Recipe Lab, Full Touch Menu, 6K 24p/30p, Mods Tab
Look and the loader core) is the 2026-12-20 final build's own bytes. The production root pack, experimental/
cinema_update/, experimental/final_update/ and experimental/fntiles_update/ are checked unchanged before and after.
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

OUT = ROOT / "experimental" / "final_update_v2"
VERSION = "final-update-20261222b"
FNT_TEST = ROOT / "experimental" / "fntiles_update"
BASE = ROOT / "experimental" / "final_update"
BASE_TAR_SHA = "eab022e2c911c4cfce109585407108c1d3bc2b2e14a6b7c5fec1350bbc1f5cdc"
CINEMA = ROOT / "experimental" / "cinema_update"
REPLACE = {   # name: (build output, pinned sha, sha of the final build's copy)
    "FalseColor.mod": (ROOT / "src" / "false_color" / "build" / "FalseColor.mod",
                       "00bf3ad32ca0aa9fd1996db5a0b240bdcbeb020c9aa93a8ab374ae2d26bd83b9",   # v2.12: re-armed every render
                       "ea183ac6eb88986db5a1c085eb0e3999ab2fe068232cdfc82ae57fc0b5226f8d"),
    "CinemaHUD.mod": (ROOT / "src" / "cinema_hud" / "build" / "CinemaHUD.mod",
                      "e21eaffef816f8240c438773ad45e4eba7be1e77772610d7940c2812adf92074",    # a19: top layout geometry (og 3)
                      "31c671641382f3a27820bce6b88467cdf9a0801a09c01c5fbb6a1e0cbe2a642b"),
    "OpenGate7M3.mod": (ROOT / "src" / "opengate_7m3" / "build" / "OpenGate7M3.mod",
                        "3ad4f7f128dc65e651a19aa40f9cd800d4b272d31df607016d7de36a330a0ddb",  # a7mods-a10: LV Desqueeze pick applies at once
                        "7429210bf237daa7ce37c2c3a1c814c41609d899850284f8fc91928af2ec3499"),
    "ArriCurves.mod": (ROOT / "src" / "arri_curves" / "build" / "ArriCurves.mod",
                       "9996a4d1d4e4f00d047a7cc7b683f706eba5dd85844f61536dcef7fd8ab048d9",   # S-Cinetone measured (a12)
                       "d3382cd1c978c03edd277424b6ef71b16146ed2e92eac5fd2ead5aa967dd623f"),
}
ADD = [   # (name, build output, pinned sha), appended in this order
    ("FnTiles.mod", ROOT / "src" / "fn_tiles" / "build" / "FnTiles.mod",
     "3b665e15b9b68531e8033c913588fd0978e4fbc1519c28c551947bb101ac3020"),   # a15: 14 Guides + Grid tile (Wireless Flash)
]
DROP = ["NoTvNag.mod"]
V2_MAX_MODS = 12                   # mlv2 core.c V2_MAX_MODS
PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]
FNT_LOG = "/tmp_bt/mods/fn_tiles.log"
EXTRA_LOGS = [FNT_LOG]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def hook_ranges(raw):
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<IB", raw, 68 + i * 40) for i in range(n)]


def snapshot():
    s = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    for d in (CINEMA, BASE, FNT_TEST):
        s.update({f"{d.name}/{p.name}": sha(p.read_bytes()) for p in sorted(d.glob("*")) if p.is_file()})
    return s


def main():
    before = snapshot()
    btar = (BASE / "MLV2.TAR").read_bytes()
    if sha(btar) != BASE_TAR_SHA:
        raise SystemExit(f"final build MLV2.TAR is not the pinned one ({sha(btar)[:16]})")
    entries = []
    with tarfile.open(fileobj=io.BytesIO(btar), mode="r:") as t:
        for m in t.getmembers():
            if not m.isfile():
                raise SystemExit(f"unexpected tar member {m.name}")
            entries.append((m.name, t.extractfile(m).read(), m.mode))
    if sha(bcp.pack_ustar(entries)) != BASE_TAR_SHA:
        raise SystemExit("repacking the final build's entries does not reproduce the pinned TAR")
    core_names = [n for n, _ in bcp.CORE_ORDER]
    assert [e[0] for e in entries[:len(core_names)]] == core_names, [e[0] for e in entries]

    for name, (path, want, shipped) in REPLACE.items():
        idx = [i for i, e in enumerate(entries) if e[0] == name]
        if len(idx) != 1 or sha(entries[idx[0]][1]) != shipped:
            raise SystemExit(f"the final build's {name} is missing or not the shipped build")
        raw = path.read_bytes()
        if sha(raw) != want:
            raise SystemExit(f"{name} {sha(raw)} is not the pinned camera-tested build {want}")
        entries[idx[0]] = (name, raw, entries[idx[0]][2])
    for dname in DROP:
        drop = [i for i, e in enumerate(entries) if e[0] == dname]
        if len(drop) != 1:
            raise SystemExit(f"{dname} not in the final build")
        del entries[drop[0]]
    for name, path, want in ADD:
        if any(e[0] == name for e in entries):
            raise SystemExit(f"{name} already in the pack?")
        raw = path.read_bytes()
        if sha(raw) != want:
            raise SystemExit(f"{name} {sha(raw)} is not the pinned build {want}")
        entries.append((name, raw, 0o644))
    n_mods = len(entries) - len(core_names)
    if n_mods > V2_MAX_MODS:
        raise SystemExit(f"{n_mods} mods > loader limit {V2_MAX_MODS}")

    infos, spans = [], []
    tmp = OUT / ".verify"
    tmp.mkdir(parents=True, exist_ok=True)
    for name, raw, _ in entries[len(core_names):]:
        p = tmp / name
        p.write_bytes(raw)
        info = bcp.verify_smod_v2(p)
        for t, n in hook_ranges(raw):              # no two hooks may share a byte (any mod, any library)
            for t2, n2, who in spans:
                if t < t2 + n2 and t2 < t + n:
                    raise SystemExit(f"hook overlap: {name} {t:#x}+{n} and {who} {t2:#x}+{n2}")
            spans.append((t, n, name))
        info["hook_addrs"] = [f"0x{t:08x}" for t, _ in hook_ranges(raw)]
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
        "stable": False, "base": f"final_update MLV2.TAR {BASE_TAR_SHA}", "files": files}, indent=2) + "\n")
    runner = (BASE / "run_a7m3_ram_test.py").read_text()
    pin = ("PINNED_FILES = {\n" f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
           f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n' "}")
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/sixk_2430.log",\n'
    assert runner.count(anchor) == 1
    extra = "".join(f'    "{lg}",\n' for lg in EXTRA_LOGS if f'"{lg}"' not in runner)
    runner = runner.replace(anchor, anchor + extra)
    (OUT / "run_a7m3_ram_test.py").write_text(runner)
    lines = ["Final build 2026-12-22 (all 12 mods; Fn Tiles added, Remove NTSC/PAL Banner removed). See README.md.",
             "camera-verified: Fn Tiles (a11 icons, picks; a19), Cinema HUD a19 (14 Guides, Grid, Open Gate geometry),"
             " False Color v2.12 (a6), Open Gate a9 (R726, 3:2 tag, power-on repair a14, LV Desqueeze Top a19),"
             " Arri Curves S-Cinetone (a12), the rest as in the 2026-12-20 final build",
             "not seen on camera: Open Gate OFF with LV Desqueeze Top (the a19 run left it ON)",
             f"removed: {', '.join(DROP)} (loader limit {V2_MAX_MODS} mods)",
             f"base: experimental/final_update/MLV2.TAR {BASE_TAR_SHA}",
             f"MLV2.TAR  {len(tar)} B  {tsha}", f"libJit.so {len(lj)} B  {sha(lj)}", f"mods: {n_mods}"]
    lines += [f"  {i['file']:22s} {i['display_name']:22s} {i['bytes']:7d} B  {i['sha256'][:16]}  hooks "
              f"{i['hook_addrs']}" for i in infos]
    (OUT / "BUILD_INFO.txt").write_text("\n".join(lines) + "\n")
    sums = [f"{sha((OUT / f).read_bytes())}  {f}" for f in
            ("MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py", "BUILD_INFO.txt")]
    (OUT / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    assert snapshot() == before, "production, cinema_update, final_update or fntiles_update files changed!"
    print((OUT / "BUILD_INFO.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
