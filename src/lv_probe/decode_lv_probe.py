#!/usr/bin/env python3
"""Decode LV Probe v2 dumps from a fetched log folder (no dependencies; writes PGM/PPM images).

usage: python3 decode_lv_probe.py <camera_logs/YYYYMMDD_HHMMSS>

1. Frame snapshots lvtKP.bin (K = 0 first pass, 1 first recording pass, 2 after a geometry change; P = 0..2 thumbnail
   rows, 3 = three full lines). Writes one image per candidate pixel format into <dir>/decoded/ so the right format is
   the one that looks like the scene, and prints per-byte-lane statistics of the full lines.
2. lvpanel.log / lvstore.log: unpacks the live panel colour tables (VPH 0xF3445400/5450/54A0, 11-bit pairs) and Mat1/
   Mat2, and compares the live R/G/B tables with Sony's stored per-mode tables in RTOS RAM.
"""
import struct
import sys
from pathlib import Path


def snap_parts(d):
    out = {}
    for f in sorted(d.glob("lvt*.bin")):
        b = f.read_bytes()
        if len(b) < 64 or b[:4] != b"LVT2":
            print(f"{f.name}: bad header")
            continue
        h = struct.unpack_from("<16I", b, 0)
        out.setdefault(h[1], {})[h[2]] = (h, b[64:])
    return out


def write_pgm(path, w, h, px):
    path.write_bytes(b"P5\n%d %d\n255\n" % (w, h) + bytes(px))


def write_ppm(path, w, h, rgb):
    path.write_bytes(b"P6\n%d %d\n255\n" % (w, h) + bytes(rgb))


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def decode_snap(k, parts, outdir):
    rows = []
    hdr = None
    for p in (0, 1, 2):
        if p not in parts:
            print(f"snapshot {k}: part {p} missing")
            return
        hdr, data = parts[p]
        cols, nrows, grp = hdr[12], hdr[13], hdr[14]
        for r in range(nrows):
            rows.append(data[r * cols * grp:(r + 1) * cols * grp])
    base, lb, skip, lines, ch6, geo, t, rec, stride = hdr[3], hdr[4], hdr[5], hdr[6], hdr[7], hdr[8], hdr[9], hdr[10], hdr[11]
    print(f"snapshot {k}: base {base:#010x} line {lb:#x}+{skip:#x} stride {stride} lines {lines} ch6 {ch6:#010x} "
          f"geo {geo:#010x} t {t} ms rec {rec}")
    w8 = len(rows[0])
    hgt = len(rows)
    # A: every byte is luma (8-bit Y plane)
    write_pgm(outdir / f"snap{k}_A_luma8.pgm", w8, hgt, b"".join(rows))
    # B: UYVY (Y = odd bytes)  C: YUYV (Y = even bytes)
    write_pgm(outdir / f"snap{k}_B_uyvy_Y.pgm", w8 // 2, hgt, b"".join(r[1::2] for r in rows))
    write_pgm(outdir / f"snap{k}_C_yuyv_Y.pgm", w8 // 2, hgt, b"".join(r[0::2] for r in rows))
    # D: UYVY colour, E: YUYV colour (BT.709, full range)
    for tag, order in (("D_uyvy_rgb", (1, 0, 3, 2)), ("E_yuyv_rgb", (0, 1, 2, 3))):
        rgb = bytearray()
        for r in rows:
            for i in range(0, len(r) - 3, 4):
                y0, u, y1, v = r[i + order[0]], r[i + order[1]], r[i + order[2]], r[i + order[3]]
                for y in (y0, y1):
                    cb, cr = u - 128, v - 128
                    rgb += bytes((clamp(y + 1.5748 * cr), clamp(y - 0.1873 * cb - 0.4681 * cr), clamp(y + 1.8556 * cb)))
        write_ppm(outdir / f"snap{k}_{tag}.ppm", w8 // 2, hgt, rgb)
    if 3 in parts:
        h3, lines3 = parts[3]
        ll = h3[12]
        for n in range(h3[13]):
            ln = lines3[n * ll:(n + 1) * ll]
            stats = []
            for lane in range(4):
                v = ln[lane::4]
                m = sum(v) / len(v)
                sd = (sum((x - m) ** 2 for x in v) / len(v)) ** 0.5
                stats.append(f"lane{lane} mean {m:5.1f} sd {sd:5.1f}")
            # neighbour difference: a luma plane is smooth byte-to-byte, packed YUV is smooth only every 2nd byte
            d1 = sum(abs(ln[i + 1] - ln[i]) for i in range(len(ln) - 1)) / (len(ln) - 1)
            d2 = sum(abs(ln[i + 2] - ln[i]) for i in range(len(ln) - 2)) / (len(ln) - 2)
            print(f"  line {n}: " + "; ".join(stats) + f"; |d1| {d1:.1f} |d2| {d2:.1f}")


def unpack11(words):
    out = []
    for w in words:
        out += [w & 0x7ff, (w >> 16) & 0x7ff]
    return out


def s11(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


def panel(d):
    f = d / "lvpanel.log"
    if not f.exists():
        print("no lvpanel.log")
        return []
    dumps, cur = [], None
    for line in f.read_text().splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "P":
            cur = {"head": line}
            dumps.append(cur)
        elif cur is not None and p[0] in ("y", "m", "r", "g", "b"):
            cur[p[0]] = [int(x, 16) for x in p[1:]]
    for dm in dumps:
        print(dm["head"])
        m = dm.get("m", [])
        if len(m) >= 11:
            m1 = [s11(x, 11) / 512 for w in m[:5] for x in (w & 0x7ff, (w >> 16) & 0x7ff)][:9]
            m2 = [s11(x, 10) / 256 for w in m[5:10] for x in (w & 0x3ff, (w >> 16) & 0x3ff)][:9]
            print("  Mat1 (Q2.9) " + " ".join(f"{x:+.3f}" for x in m1))
            print("  Mat2 (Q2.8) " + " ".join(f"{x:+.3f}" for x in m2) + f"  offs {m[10]:#010x}")
        for c in "rgb":
            if c in dm:
                t = unpack11(dm[c])[:33]
                dm[c + "33"] = t
                ident = all(t[i] == min(64 * i, 2047) for i in range(33))
                print(f"  {c.upper()} {'identity' if ident else ''} {t}")
    return dumps


def store(d):
    f = d / "lvstore.log"
    if not f.exists():
        print("no lvstore.log")
        return []
    dumps, cur = [], None
    for line in f.read_text().splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "S":
            cur = {"head": line, "t": {}}
            dumps.append(cur)
            print(line)
        elif cur is not None and p[0][0] == "t":
            pa = int(p[1], 16)
            raw = b"".join(struct.pack("<I", int(x, 16)) for x in p[2:])
            raw = raw[pa & 3:]
            n = len(raw) // 2
            vals = [v & 0x7ff for v in struct.unpack_from("<%dH" % n, raw, 0)]   # hardware keeps 11 bits
            # getter 0x63a68f8c layout: R at +0, G at +0x50, B at +0xa0 (33 x u16 each)
            cur["t"][int(p[0][1:])] = (vals[0:33], vals[40:73], vals[80:113])
    return dumps


def main():
    d = Path(sys.argv[1])
    outdir = d / "decoded"
    outdir.mkdir(exist_ok=True)
    for k, parts in sorted(snap_parts(d).items()):
        decode_snap(k, parts, outdir)
    pdumps = panel(d)
    sdumps = store(d)
    if pdumps and sdumps:
        print("live table vs stored per-mode tables (exact match = that stored table is on screen):")
        for dm in pdumps:
            live = tuple(dm.get(c + "33") for c in "rgb")
            hits = [m for sd in sdumps for m, t in sd["t"].items()
                    if live[0] and t[0] == live[0] and t[1] == live[1] and t[2] == live[2][:len(t[2])]]
            print(f"  {dm['head'][:40]} -> {sorted(set(hits)) or 'no stored table matches'}")
    print(f"images in {outdir}")


if __name__ == "__main__":
    main()
