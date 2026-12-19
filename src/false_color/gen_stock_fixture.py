#!/usr/bin/env python3
"""Make stock_fixture.json (Sony's stored LCD panel tables + matrix structs, modes 0..4) for the False Color tests.

Source: LV Probe v2b camera run 2 (2026-12-19), lvstore.log, first dump ("S 1"). The probe read 0xc6 bytes of each
table (ch0 and ch1 whole, ch2 entries 0..18) and 0x70 bytes of each matrix struct. ch2 entries 19..32 were not read;
the fixture fills them with ch1's values (both channels follow the same identity tail above 100 %).

Usage: python3 gen_stock_fixture.py <path to lvstore.log>
"""
import json
import pathlib
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent


def main():
    src = pathlib.Path(sys.argv[1])
    rgb, mat, n_s = {}, {}, 0
    for line in src.read_text().splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "S":
            n_s += 1
            if n_s > 1:
                break
            continue
        if p[0][0] not in "tx" or len(p[0]) != 2:
            continue
        m, pa = int(p[0][1]), int(p[1], 16)
        raw = b"".join(struct.pack("<I", int(x, 16)) for x in p[2:])[pa & 3:]
        if p[0][0] == "t":
            vals = list(struct.unpack_from("<%dH" % (len(raw) // 2), raw, 0))
            block = vals + [0] * (0x71 - len(vals))         # 0xe2 bytes = 113 u16: ch2 ends at +0xe2
            for k in range(19, 33):
                block[80 + k] = block[40 + k]
            rgb[m] = {"pa": pa, "u16": block[:113]}
        else:
            mat[m] = {"pa": pa, "hex": raw[:0x70].hex()}
    out = {"source": "LV Probe v2b camera run 2, 2026-12-19, lvstore.log dump S 1 (ch2 k19..32 = ch1)",
           "rgb": rgb, "mat": mat}
    (HERE / "stock_fixture.json").write_text(json.dumps(out, indent=1))
    print("modes", sorted(rgb), sorted(mat))


if __name__ == "__main__":
    main()
