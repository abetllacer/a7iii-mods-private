#!/usr/bin/env python3
"""Decode LCD Check logs (lcd_check1..6.log from a --fetch-logs folder) on the Mac.

Prints each snapshot (time, recording, movie OSD plane present) with the registers that changed, by address, and
marks values whose 16-bit halves look like LCD geometry (0..800 with a known screen number such as 60, 360, 480,
640, 26..28, 426..428). Usage: decode_lcd_check.py <camera_logs/<time> folder> [--all]
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
REGS = [int(r, 16) for r in json.loads((HERE / "lcd_regs.json").read_text())["regs"]]
GEOM = {26, 27, 28, 52, 54, 60, 120, 180, 240, 320, 360, 426, 427, 428, 480, 640, 720}


def halves(v):
    return (v >> 16) & 0xffff, v & 0xffff


def geom_note(v):
    hi, lo = halves(v)
    hits = [str(x) for x in (hi, lo) if x in GEOM]
    return ("  <- " + "/".join(hits)) if hits else ""


def parse(folder):
    lines = []
    for k in range(1, 7):
        p = folder / f"lcd_check{k}.log"
        if p.exists():
            lines += p.read_text(errors="replace").splitlines()
    snaps, cur = [], None
    for l in lines:
        if l[:2] in ("F ", "S "):
            f = l.split()
            cur = {"kind": f[0], "n": int(f[1], 16), "t": int(f[3], 16), "rec": f[5], "plane": f[7],
                   "vol": int(f[11], 16), "volidx": [], "d": {}}
            snaps.append(cur)
        elif cur is None:
            continue
        elif l.startswith("V"):
            cur["volidx"] += [int(x, 16) for x in l.split()[1:]]
        elif l.startswith("D "):
            for kv in l.split()[1:]:
                i, v = kv.split("=")
                cur["d"][int(i, 16)] = int(v, 16)
        elif re.match(r"^[0-9a-f]{3} ", l):
            f = l.split()
            for j, v in enumerate(f[1:]):
                cur["d"][int(f[0], 16) + j] = int(v, 16)
    return snaps


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    folder = pathlib.Path(sys.argv[1])
    show_all = "--all" in sys.argv
    snaps = parse(folder)
    if not snaps:
        raise SystemExit(f"no lcd_check*.log snapshots in {folder}")
    state, vol = {}, set()
    for s in snaps:
        vol |= set(s["volidx"])
        movie = "movie LV" if s["plane"] != "00000000" else "no movie plane"
        print(f"\n== {s['kind']}{s['n']:02d}  t={s['t'] / 1000:.1f}s  rec={s['rec']}  {movie}  "
              f"changed={len(s['d'])}  volatile={s['vol']}")
        if s["volidx"]:
            print("   newly volatile:", " ".join(f"{REGS[i]:#010x}" for i in s["volidx"]))
        for i in sorted(s["d"]):
            v = s["d"][i]
            if s["kind"] == "F" and not show_all and not geom_note(v):
                state[i] = v
                continue
            old = state.get(i)
            was = f"  (was {old:08x})" if old is not None and s["kind"] == "S" else ""
            print(f"   {REGS[i]:#010x} = {v:08x}{was}{geom_note(v)}")
            state[i] = v
    print(f"\n{len(snaps)} snapshots; volatile registers: {len(vol)}")


if __name__ == "__main__":
    main()
