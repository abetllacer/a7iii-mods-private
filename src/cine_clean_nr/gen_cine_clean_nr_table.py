#!/usr/bin/env python3
"""Generate ccnr_table.h for Data-RAM GOT + LIRO Tail-RAM CineCleanNR.mod (ILCE-7M3 FW 4.04).

Zero .text writes (completely immune to RTOS L1 I-cache) and leaves Sony's live IQ .bss
structs A (0x6433f8e0, 0x2318 B) & B (0x64341bf8, 0x3100 B) active in GOT so movie YNR,
CnrTap, GnrTap, and gnr_knot/cnr_knot remain 100% populated during Movie transitions:
  - Stages a 4 KiB shadow window at PA 0x04833000..0x04834000 (verified 0xAAAAAAAA
    free LIRO tail RAM, well below FilmSims3D's 0x04860000 + 64 KiB guard):
      +0x0000..0x0B37 : T' relocated copy of .data pointer table (0x6470f934..0x6471046b)
      +0x0C00..0x0D4F : 14 x 12-knot u16 ISO curve pool (gnr0..3,9,26 & cnr0..7 for active preset)
      +0x0F00..0x0FFF : "CCNR" metadata header (+ saved DFENR byte)
  - Atomically redirects the 41 NR table .got slots in av-cam .got, toggles DFENR override
    byte (0x64340d14: 0x20 Smooth / 0x10 Sharp), and restores all 41 .got slots + DFENR verbatim on OFF.
"""
import os
import pathlib
import struct

HERE = pathlib.Path(__file__).resolve().parent
AVCAM = pathlib.Path(os.environ.get("A7M3_AVCAM", "emulator/a7m3_inputs/av-cam.bin"))
BASE = 0x635c6000
GOT_BASE = 0x647538b4

SHM_VA = 0x64833000
SHM_SIZE = 0x1000
A_VA = 0x6433f8e0
A_SIZE = 0x2318
B_VA = 0x64341bf8
B_SIZE = 0x3100
POOL_VA = SHM_VA + 0x0C00
T_SRC_VA = 0x6470f934
T_SRC_END = 0x6471046c  # inclusive through 0x64710468
T_SIZE = T_SRC_END - T_SRC_VA
T_VA = SHM_VA

assert T_VA + T_SIZE <= POOL_VA

# 4-knot ISO curve presets matching Sony's B+0x1c gain knots [768, 1536, 2048, 2560]:
#   (role_name, pool_off_idx, 6 x (k0, k1, k2, k3))
# Preset order: (light_sm, light_sh, clean_sm, clean_sh, max_sm, max_sh)
# HW register widths (verified in av-cam.bin FW 4.04):
#   gnr0, gnr1, gnr9: 12-bit (0..4095, stock cap = 2047; NEVER 0 or GNR clamps off!)
#   gnr2, gnr3, gnr26: 12-bit (0..4095, stock B[2] max = 192 / 128)
#   cnr0, cnr6, cnr7: stock 2047 / 1023
#   cnr1: 8-bit uxtb in HW setter (STRICTLY <= 255!)
#   cnr2..cnr5: 7-bit in HW (STRICTLY <= 127!)
_K2047 = (2047, 2047, 2047, 2047)
_K1023 = (1023, 1023, 1023, 1023)
ROLES = [
    ("gnr0",  0,  (_K2047, _K2047, _K2047, _K2047, _K2047, _K2047)),
    ("gnr1",  1,  (_K2047, _K2047, _K2047, _K2047, _K2047, _K2047)),
    ("gnr2",  2,  ((0, 48, 160, 320), (0, 32, 112, 240), (8, 128, 320, 640), (0, 80, 224, 480), (16, 256, 640, 1024), (8, 160, 448, 768))),
    ("gnr3",  3,  ((0, 48, 160, 320), (0, 32, 112, 240), (8, 128, 320, 640), (0, 80, 224, 480), (16, 256, 640, 1024), (8, 160, 448, 768))),
    ("gnr9",  4,  (_K2047, _K2047, _K2047, _K2047, _K2047, _K2047)),
    ("gnr26", 5,  ((0, 32, 128, 256), (0, 16,  96, 192), (0,  96, 256, 512), (0, 64, 192, 384), (8,  192, 512,  896), (0, 128, 384, 640))),
    ("cnr0",  6,  (_K2047, _K2047, _K2047, _K2047, _K2047, _K2047)),
    ("cnr1",  7,  ((0, 48, 128, 224), (0, 40, 112, 208), (8,  96, 192, 240), (4, 80, 176, 232), (16, 160, 240,  255), (8, 128, 224, 248))),
    ("cnr2",  8,  ((2, 24,  48,  80), (2, 20,  40,  72), (4,  48,  80, 108), (4, 40,  72,  96), (8,  80, 112,  124), (6,  64,  96, 116))),
    ("cnr3",  9,  ((2, 24,  48,  80), (2, 20,  40,  72), (4,  48,  80, 108), (4, 40,  72,  96), (8,  80, 112,  124), (6,  64,  96, 116))),
    ("cnr4",  10, ((2, 24,  48,  80), (2, 20,  40,  72), (4,  48,  80, 108), (4, 40,  72,  96), (8,  80, 112,  124), (6,  64,  96, 116))),
    ("cnr5",  11, ((2, 24,  48,  80), (2, 20,  40,  72), (4,  48,  80, 108), (4, 40,  72,  96), (8,  80, 112,  124), (6,  64,  96, 116))),
    ("cnr6",  12, (_K1023, _K1023, _K1023, _K1023, _K1023, _K1023)),
    ("cnr7",  13, (_K1023, _K1023, _K1023, _K1023, _K1023, _K1023)),
]
assert POOL_VA + len(ROLES) * 24 <= SHM_VA + 0x0F00
# 14 roles x 24 B = 336 B at 0x64833C00..0x64833D4F (before 0x64833F00 header)

ROLE_IDX = {name: i for i, (name, _, _) in enumerate(ROLES)}

# GOT table base VAs (inside 0x6470f934..0x64710468) -> role override for cases 0, 1, 2, 3, 4, 7
TBL_ROLE = {
    0x6470fe68: "gnr0", 0x647101d4: "gnr0",
    0x6470f934: "gnr1", 0x6470fa14: "gnr1",
    0x6470fc94: "gnr2", 0x64710180: "gnr2",
    0x6470ff88: "gnr3", 0x64710268: "gnr3",
    0x6470fafc: "gnr9", 0x6470fbec: "gnr9",
    0x6470fb98: "gnr26", 0x6470fabc: "gnr26",
    0x6470f9c8: "cnr0",
    0x64710420: "cnr1",
    0x6470fb7c: "cnr2", 0x6470ff3c: "cnr2",
    0x64710164: "cnr3", 0x6470fcd4: "cnr3",
    0x64710348: "cnr4", 0x647100b0: "cnr4",
    0x647100fc: "cnr5", 0x64710118: "cnr5",
    0x6470fe1c: "cnr6",
    0x647103d4: "cnr7",
}

def u32(av: bytes, va: int) -> int:
    return struct.unpack_from("<I", av, va - BASE)[0]


def main():
    av = AVCAM.read_bytes()

    # Discover all 41 NR pointer-table GOT slots from av-cam .got.
    # Leave GOT_A (0x6475a59c) and GOT_B (0x647581cc) untouched on Sony's live .bss.
    got_slots = []
    for slot_va in range(GOT_BASE, BASE + len(av), 4):
        val = u32(av, slot_va)
        if T_SRC_VA <= val < T_SRC_END:
            t_off = val - T_SRC_VA
            got_slots.append((slot_va, val, T_VA + t_off, f"got_tbl_{t_off:03x}"))
    assert len(got_slots) == 41, f"expected 41 table GOT slots, got {len(got_slots)}"

    # Build relocated T' shadow table (T_SIZE / 4 uint32 words) and identify role-overridden entries
    t_words = []
    for off in range(0, T_SIZE, 4):
        t_words.append(u32(av, T_SRC_VA + off))

    # Map each subtable base -> sorted list of table bases so we know exact length of each subtable
    tbl_starts = sorted({v for _, v, _, _ in got_slots})
    assert tbl_starts[0] == T_SRC_VA
    t_override_word = [0xff] * len(t_words)
    for i, base_va in enumerate(tbl_starts):
        role = TBL_ROLE.get(base_va)
        if role is None:
            continue
        end_va = tbl_starts[i + 1] if i + 1 < len(tbl_starts) else T_SRC_END
        for va in range(base_va, end_va, 4):
            idx = (va - T_SRC_VA) // 4
            val = t_words[idx]
            # Only override pointers targeting NR struct A, B, or the 0x64628dc6..0x64628e20 NR gain stubs
            if (A_VA <= val < A_VA + A_SIZE) or (B_VA <= val < B_VA + B_SIZE) or (0x64628dc0 <= val <= 0x64628e20):
                t_override_word[idx] = ROLE_IDX[role]

    lines = [
        "/* AUTO-GENERATED by gen_cine_clean_nr_table.py — DO NOT EDIT */",
        "#ifndef CCNR_TABLE_H",
        "#define CCNR_TABLE_H",
        "#include <stdint.h>",
        "",
        f"#define CCNR_SHM_PA       0x{SHM_VA - 0x60000000:08x}u",
        f"#define CCNR_SHM_VA       0x{SHM_VA:08x}u",
        f"#define CCNR_SHM_SIZE     0x{SHM_SIZE:08x}u",
        f"#define CCNR_A_VA         0x{A_VA:08x}u",
        f"#define CCNR_B_VA         0x{B_VA:08x}u",
        f"#define CCNR_T_SRC_VA     0x{T_SRC_VA:08x}u",
        f"#define CCNR_T_VA         0x{T_VA:08x}u",
        f"#define CCNR_T_WORDS      {len(t_words)}u",
        f"#define CCNR_POOL_VA      0x{POOL_VA:08x}u",
        "#define CCNR_HDR_OFF      0x0f00u",
        "#define CCNR_MAGIC        0x524e4343u /* CCNR */",
        f"#define CCNR_N_GOT        {len(got_slots)}u",
        f"#define CCNR_N_ROLES      {len(ROLES)}u",
        "#define CCNR_N_KNOTS      4u",
        "#define CCNR_N_STR_MENU   3u",
        "#define CCNR_DFLT_STR     1u",
        "#define CCNR_N_DFE_MENU   2u",
        "#define CCNR_DFLT_DFE     0u",
        "#define CCNR_N_PRESETS    (CCNR_N_STR_MENU * CCNR_N_DFE_MENU)",
        "#define CCNR_DFENR_VA     0x64340d14u /* A+0x1434 DFENR override byte */",
        "",
        "typedef struct {",
        "    uint32_t got_va;",
        "    uint32_t stock_va;",
        "    uint32_t shm_va;",
        "} ccnr_got_t;",
        "",
        "static const uint16_t CCNR_ROLE_VAL[CCNR_N_ROLES][CCNR_N_PRESETS][CCNR_N_KNOTS] = {",
    ]
    for name, _idx, presets in ROLES:
        lines.append(f"    {{ /* {name} */")
        for p_idx, curve in enumerate(presets):
            v_str = ", ".join(f"{v:4d}u" for v in curve)
            lines.append(f"        {{ {v_str} }}, /* preset {p_idx} */")
        lines.append("    },")
    lines += ["};", "", "static const ccnr_got_t CCNR_GOT[CCNR_N_GOT] = {"]
    for got_va, stock_va, shm_va, lbl in got_slots:
        lines.append(f"    {{ 0x{got_va:08x}u, 0x{stock_va:08x}u, 0x{shm_va:08x}u }}, /* {lbl} */")
    lines += ["};", "", "static const uint8_t CCNR_T_ROLE[CCNR_T_WORDS] = {"]
    for i in range(0, len(t_override_word), 16):
        chunk = ", ".join(f"{x:3d}u" for x in t_override_word[i : i + 16])
        lines.append(f"    {chunk},")
    lines += ["};", "", "#endif", ""]

    out = HERE / "ccnr_table.h"
    out.write_text("\n".join(lines))
    n_ov = sum(1 for x in t_override_word if x != 0xff)
    print(f"Wrote {out}: {len(got_slots)} GOT slots, {n_ov}/{len(t_override_word)} T' role words")


if __name__ == "__main__":
    main()
