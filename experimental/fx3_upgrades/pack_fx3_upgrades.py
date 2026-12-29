#!/usr/bin/env python3
"""Build an isolated FX3 Upgrades test pack into experimental/fx3_upgrades/.

Base: experimental/final_update_v7/MLV2.TAR (12 mods + guard, mlv2.req, core.bin).
Adds (up to 14/16 MAX_MODS slots):
  - XavcSI.mod      ("XAVC S-I")
  - CineCleanNR.mod ("Cine Clean NR")

Protects root production files, experimental/cinema_update/, and experimental/final_update_v7/
with a before/after SHA-256 snapshot. Does NOT execute USB writes.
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

OUT = Path(__file__).resolve().parent
BASE = ROOT / "experimental" / "final_update_v7"
BASE_TAR_SHA = "f58a18864c76dddefc2feef2120014af55b9c7daab2243ee79709c005638b35f"
VERSION = "fx3-final-v8-0.9.7"

XAVC_SI_MOD = ROOT / "src" / "xavc_si" / "build" / "XavcSI.mod"
CINE_CLEAN_NR_MOD = ROOT / "src" / "cine_clean_nr" / "build" / "CineCleanNR.mod"
MODS_CONTROL_MOD = ROOT / "src" / "mods_control" / "build" / "ModsControl.mod"
CORE_BIN = ROOT / "src" / "mods_control" / "build" / "core.bin"
REPLACEMENTS = {
    "FalseColor.mod": ROOT / "src" / "false_color" / "build" / "FalseColor.mod",
    "core.bin": CORE_BIN,
    "Sixk2430.mod": ROOT / "src" / "sixk_2430" / "build" / "Sixk2430.mod",
    "Pro422Advanced.mod": ROOT / "src" / "pro_422_advanced" / "build" / "Pro422Advanced.mod",
    "CinemaHUD.mod": ROOT / "src" / "cinema_hud" / "build" / "CinemaHUD.mod",
    "Face120p.mod": ROOT / "src" / "face_120p" / "build" / "Face120p.mod",
    "AboutCredits.mod": ROOT / "src" / "about_credits" / "build" / "AboutCredits.mod",
    "MenuTouchFull.mod": ROOT / "src" / "menu_touch_full" / "build" / "MenuTouchFull.mod",
    "FalseColor.mod": ROOT / "src" / "false_color" / "build" / "FalseColor.mod",
    "OpenGate7M3.mod": ROOT / "src" / "opengate_7m3" / "build" / "OpenGate7M3.mod",
    "ArriCurves.mod": ROOT / "src" / "arri_curves" / "build" / "ArriCurves.mod",
}

PROD = ["MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py"]
KEEP = ["cinema_update", "final_update_v7"]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def hook_ranges(raw: bytes):
    n = struct.unpack_from("<I", raw, 64)[0]
    return [struct.unpack_from("<IB", raw, 68 + i * 40) for i in range(n)]


def parse_blk_header(path: Path, pat: str):
    """Parse `{ 0xva, off, len, nvar, ... }` rows from a generated *_table.h."""
    out = []
    for m in re.finditer(pat, path.read_text()):
        va = int(m.group(1), 16)
        ln = int(m.group(2))
        extra = m.group(3) if m.lastindex and m.lastindex >= 3 else ""
        label = m.group(4) if m.lastindex and m.lastindex >= 4 else ""
        out.append((va, va + ln, extra, label))
    return out


def audit_mem_conflicts():
    """Verify static /dev/mem patch boundaries between Pro422Advanced, Sixk2430, XavcSI, and CineCleanNR."""
    p4a = parse_blk_header(
        ROOT / "src" / "pro_422_advanced" / "p422a_table.h",
        r"\{\s*(0x[0-9a-fA-F]+)u,\s*\d+u,\s*(\d+)u,\s*(\d+)u\s*\},\s*/\*\s*(.*?)\s*\*/",
    )
    sixk = parse_blk_header(
        ROOT / "src" / "sixk_2430" / "sixk_blocks.h",
        r"\{\s*(0x[0-9a-fA-F]+)u,\s*\d+u,\s*(\d+)u,\s*(\d+)u\s*\},\s*/\*\s*(.*?)\s*\*/",
    )
    xsi = parse_blk_header(
        ROOT / "src" / "xavc_si" / "xavc_si_table.h",
        r"\{\s*(0x[0-9a-fA-F]+)u,\s*\d+u,\s*(\d+)u,\s*\d+u,\s*(\d+)u\s*\},\s*/\*\s*(.*?)\s*\*/",
    )
    ccnr_txt = (ROOT / "src" / "cine_clean_nr" / "ccnr_table.h").read_text()
    ccnr = [
        (int(m.group(1), 16), int(m.group(1), 16) + 4, "got", m.group(2))
        for m in re.finditer(r"\{\s*(0x[0-9a-fA-F]+)u,\s*0x[0-9a-fA-F]+u,\s*0x[0-9a-fA-F]+u\s*\},\s*/\*\s*(got_\w+)\s*\*/", ccnr_txt)
    ]
    assert len(p4a) == 198, len(p4a)
    assert len(sixk) == 41, len(sixk)
    assert len(xsi) == 36, len(xsi)
    assert len(ccnr) == 41, len(ccnr)
    ccnr.append((0x64340d14, 0x64340d15, "dfenr", "dfenr_0d14"))

    def overlaps(a_list, b_list):
        hits = []
        for a0, a1, ae, al in a_list:
            for b0, b1, be, bl in b_list:
                if a0 < b1 and b0 < a1:
                    hits.append((al, a0, a1, ae, bl, b0, b1, be))
        return hits

    assert not overlaps(ccnr, p4a), "CineCleanNR overlaps Pro422Advanced!"
    assert not overlaps(ccnr, sixk), "CineCleanNR overlaps Sixk2430!"
    assert not overlaps(ccnr, xsi), "CineCleanNR overlaps XavcSI!"
    xsi_gop = [r for r in xsi if r[2] == "0"]
    xsi_r1 = [r for r in xsi if r[2] == "1"]
    xsi_r2 = [r for r in xsi if r[2] == "2"]
    assert not overlaps(xsi_gop, p4a), "XavcSI GOP overlaps Pro422Advanced!"
    assert not overlaps(xsi_gop, sixk), "XavcSI GOP overlaps Sixk2430!"
    assert not overlaps(xsi_r1, sixk), "XavcSI non-6K role1 overlaps Sixk2430!"
    # XavcSI role1+role2 vs Pro422Advanced: mutual exclusion at runtime (0x63e34200 / avc signature).
    p4a_hits = overlaps(xsi_r1 + xsi_r2, p4a)
    assert len({h[0] for h in p4a_hits}) == 30
    # XavcSI role2 vs Sixk2430: exactly the 15 HD 24/30/60p 4:2:2+rate blocks (bidirectional 4-order handoff).
    sixk_hits = overlaps(xsi_r2, sixk)
    assert {h[0] for h in sixk_hits} == {r[3] for r in xsi_r2}
    return {
        "ccnr_vs_p4a": 0,
        "ccnr_vs_sixk": 0,
        "ccnr_vs_xsi": 0,
        "xsi_gop_vs_p4a": 0,
        "xsi_gop_vs_sixk": 0,
        "xsi_role1_vs_sixk": 0,
        "xsi_422_rate_vs_p4a_mutually_excluded": sorted({h[0] for h in p4a_hits}),
        "xsi_hd_shared_vs_sixk_coordinated": sorted({h[0] for h in sixk_hits}),
    }


def snapshot():
    s = {f: sha((ROOT / f).read_bytes()) for f in PROD}
    for k in KEEP:
        d = ROOT / "experimental" / k
        s.update({f"{k}/{p.name}": sha(p.read_bytes()) for p in sorted(d.glob("*")) if p.is_file()})
    return s


def main() -> int:
    before = snapshot()
    btar = (BASE / "MLV2.TAR").read_bytes()
    if sha(btar) != BASE_TAR_SHA:
        raise SystemExit(f"base MLV2.TAR sha mismatch: {sha(btar)}")

    entries = []
    with tarfile.open(fileobj=io.BytesIO(btar), mode="r:") as t:
        for m in t.getmembers():
            if not m.isfile():
                raise SystemExit(f"unexpected tar member {m.name}")
            entries.append((m.name, t.extractfile(m).read(), m.mode))
    if sha(bcp.pack_ustar(entries)) != BASE_TAR_SHA:
        raise SystemExit("repacking base TAR entries did not reproduce pinned SHA-256")

    core_names = [n for n, _ in bcp.CORE_ORDER]
    assert [e[0] for e in entries[:len(core_names)]] == core_names

    for i, (name, _raw, mode) in enumerate(entries):
        if name in REPLACEMENTS:
            path = REPLACEMENTS[name]
            if not path.is_file():
                raise SystemExit(f"missing built module: {path}")
            entries[i] = (name, path.read_bytes(), mode)

    for path in (XAVC_SI_MOD, CINE_CLEAN_NR_MOD, MODS_CONTROL_MOD):
        if not path.is_file():
            raise SystemExit(f"missing built module: {path}")
        if any(e[0] == path.name for e in entries):
            raise SystemExit(f"{path.name} already in base pack")
        entries.append((path.name, path.read_bytes(), 0o644))

    mod_entries = entries[len(core_names):]
    if len(mod_entries) > 16:
        raise SystemExit(f"exceeds MAX_MODS=16 ({len(mod_entries)})")

    infos, spans = [], []
    tmp = OUT / ".verify"
    tmp.mkdir(parents=True, exist_ok=True)
    for name, raw, _ in mod_entries:
        p = tmp / name
        p.write_bytes(raw)
        info = bcp.verify_smod_v2(p)
        for t, n in hook_ranges(raw):
            for t2, n2, who in spans:
                if t < t2 + n2 and t2 < t + n:
                    raise SystemExit(f"hook overlap: {name} {t:#x}+{n} and {who} {t2:#x}+{n2}")
            spans.append((t, n, name))
        info["hook_addrs"] = [f"0x{t:08x}" for t, _ in hook_ranges(raw)]
        infos.append(info)
        p.unlink()
    tmp.rmdir()

    conflicts = audit_mem_conflicts()

    tar = bcp.pack_ustar(entries)
    tsha = sha(tar)
    tpl = (ROOT / "components" / "template_libJit.so").read_bytes()
    old = bcp.ORIG_TAR_SHA256.encode()
    assert tpl.count(old) == 1
    lj = tpl.replace(old, tsha.encode(), 1)
    assert len(lj) == len(tpl)

    (OUT / "MLV2.TAR").write_bytes(tar)
    (OUT / "libJit.so").write_bytes(lj)

    files = {"MLV2.TAR": {"bytes": len(tar), "sha256": tsha}, "libJit.so": {"bytes": len(lj), "sha256": sha(lj)}}
    for i in infos:
        files[i["file"]] = {"display_name": i["display_name"], "bytes": i["bytes"], "sha256": i["sha256"]}
    (OUT / "manifest.json").write_text(json.dumps({
        "target": "ILCE-7M3",
        "firmware": "4.04",
        "version": VERSION,
        "stable": False,
        "base": f"{BASE.name} MLV2.TAR {BASE_TAR_SHA}",
        "mem_conflict_audit": conflicts,
        "files": files,
    }, indent=2) + "\n")

    runner = (BASE / "run_a7m3_ram_test.py").read_text()
    pin = (
        "PINNED_FILES = {\n"
        f'    "MLV2.TAR": (\n        {len(tar)},\n        "{tsha}",\n    ),\n'
        f'    "libJit.so": (\n        {len(lj)},\n        "{sha(lj)}",\n    ),\n'
        "}"
    )
    runner, n = re.subn(r"PINNED_FILES = \{.*?\n\}", pin, runner, count=1, flags=re.S)
    assert n == 1
    anchor = '    "/tmp_bt/mods/pro_422_advanced.log",\n'
    assert runner.count(anchor) == 1
    extra_logs = (
        '    "/tmp_bt/mods/xavc_si.log",\n'
        '    "/tmp_bt/mods/cine_clean_nr.log",\n'
        '    "/tmp_bt/mods/mods_control.log",\n'
    )
    runner = runner.replace(anchor, anchor + extra_logs, 1)
    (OUT / "run_a7m3_ram_test.py").write_text(runner)

    info_lines = [
        f"FX3 Upgrades Experimental Test Pack ({VERSION}, {len(infos)}/16 mods) = final_update_v7 (with updated Sixk2430/Pro422Advanced/CinemaHUD + MlModsApi core.bin) + XavcSI.mod + CineCleanNR.mod + ModsControl.mod",
        "XavcSI.mod (XAVC S-I, 0 hooks): Self-contained preset (36 blocks) with auto High 4:2:2; Mode (All-I | Short GOP), Bitrate (4K300M / HD200M | 200M (Safe) | 300M (All V90)). Mutually excluded with Pro422Advanced; 4-order coexistence with Sixk2430.",
        "CinemaHUD.mod (Cine View): Detects XAVC S-I All-I ('S-I') and 300M ('422 300M' / 'S-I 422 300M') without overlapping STBY.",
        "CineCleanNR.mod (Cine Clean NR, 0 hooks): Data-RAM GOT + LIRO tail-RAM (41 GOT slots + 4 KiB shadow at PA 0x04833000 + DFENR byte). Zero .text writes; Clean Level (Light | Clean | Max), Shadow Detail (Smooth | Sharp).",
        "ModsControl.mod (  MODS Control, 2 hooks + PRH1 slot 7): Full-screen 640x480 custom Cinema MODS UI (Option 1 workflow tabs: REC/MON/COL/SYS + live option inspector + built-in About & Credits), backed by core.bin MlModsApi.",
        f"Conflict audit: {json.dumps(conflicts)}",
        f"base: experimental/{BASE.name}/MLV2.TAR {BASE_TAR_SHA}",
        f"MLV2.TAR  {len(tar)} B  {tsha}",
        f"libJit.so {len(lj)} B  {sha(lj)}",
        f"mods: {len(infos)}",
    ] + [
        f"  {i['file']:22s} {i['display_name']:22s} {i['bytes']:7d} B  {i['sha256'][:16]}  hooks {i['hook_addrs']}"
        for i in infos
    ]
    (OUT / "BUILD_INFO.txt").write_text("\n".join(info_lines) + "\n")

    sums = [
        f"{sha((OUT / f).read_bytes())}  {f}"
        for f in ("MLV2.TAR", "libJit.so", "manifest.json", "run_a7m3_ram_test.py", "BUILD_INFO.txt")
    ]
    (OUT / "SHA256SUMS").write_text("\n".join(sums) + "\n")

    assert snapshot() == before, "protected pack modified!"
    print((OUT / "BUILD_INFO.txt").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
