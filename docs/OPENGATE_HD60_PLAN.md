# Open Gate 1080p 60p — test plan (2026-12-22; built 2026-12-23 as test pack `experimental/opengate_hd60`, a13t)

## Camera result (2026-12-23)

All three variants work at XAVC S HD 59.94p:
- clean live view;
- 0 repeated frames, real 60p cadence;
- clean bottom rows;
- restore err=0;
- no Lost CAMOUT_V.

The predicted boot values were confirmed. Details: `experimental/opengate_hd60/README.md`. Tripod pair (C0006 stock / C0007
Full P800): vertical squeeze 1.182 (expected 1.183), horizontal 1.000.

## Starting point

- 1080p 24p Open Gate works on Sony's HD 24p drive 0x07 (test a12u "Full fixed", tripod-verified 2026-12-22:
  vertical squeeze 1.184, 0 repeated frames, clean bottom rows). Recipe: R726 families moved to the HD path,
  +208 output rows, front-end record 12 before-scaler fields only, V step 4846.
- HD 60p / 30p use drive 0x05. It shares **everything** with drive 0x07 at our level: DFE descriptor
  `0x646EF960` (transfer list `0x63E1C230`, referenced once), front-end record 12, HD driver record, sensor
  register column 17, sensor window 371/569/3. Only the timing row differs:
  row 18 {455, **2640**, 0, 910, 1154} (59.94 Hz) vs row 19 {455, 3300, 0, 910, 1154} (47.952 Hz).

## The one problem: the 60p frame is short

Frame at 59.94 Hz = 455 x 2640 = 1,201,200 clocks. The transfer feeds the front end one 520-word line per
period P (stock 910), for 1154 + X lines.

| Variant | Extra rows | Period (lead kept 709) | Busy | Rate (words/clk) | Picture |
|---|---|---|---|---|---|
| stock | 0 | 910 | 87.4 % | 0.571 | 16:9 |
| A | +128 | 910 (stock pace) | 97.1 % | 0.571 | about 1.58:1 |
| B | +208 | 860 | 97.5 % | 0.605 | full 3:2 |
| C | +208 | 800 | 90.7 % | 0.650 | full 3:2 |
| (24p, works) | +208 | 910 | 82.5 % of 47.952 Hz | 0.571 | full 3:2 |
| (R726 4K, works) | +624 | 726 | 98.2 % | 1.047 | full 3:2 |

Full height at the stock pace would need 103.2 %: it cannot fit. So a full-height 60p needs a faster pace.
Period 800 is a stock value (4K 30p crop runs it) and the HD rate at 800 (0.65 words/clk) stays far below the
rate R726 runs on the camera (1.047). Upstream found no firmware floor on the period.

## What the faster pace changes (R726 template)

R726 changed exactly these timing words for its pace (H2 836 -> 726, transfer hi 835 -> 725). It kept the lead
word 0xFC0A1524 at its stock 635; only the older modes A2/D1/A3p moved it to P - 201. The HD build follows R726,
so the lead stays 709. The HD equivalents:

| Site | Address | Stock | Notes |
|---|---|---|---|
| transfer word (P-1, lines-1) | VA `0x63E1C24C` | `0x038D0481` | lines already +X in the 24p recipe |
| lead | VA `0x63E1C254` | `0x2C5` (709) | **kept** (R726 kept its lead) |
| ROM row 18 H2 / V2 | VA `0x63E21114` / `0x63E21118` | 910 / 1154 | |
| ROM row 19 H2 / V2 | VA `0x63E2112C` / `0x63E21130` | 910 / 1154 | the list is shared: both rows move |
| boot-built T14 row 18 H2 / V2 | PA `0x042008D8` / `0x042008DC` | 910 / 1154 | stride 0x78 (row 19 at 0x04200950/54 is camera-proven) |
| boot-built T14 row 19 H2 / V2 | PA `0x04200950` / `0x04200954` | 910 / 1154 | |
| derived byte rows 18 / 19 | PA `0x0420198C` / `0x042019BC` | 0x30 = round(24 x 910 / 455) | row 28 at 0x04201B6C, 0x30 per row (QEMU-read by upstream); new value round(24 x P / 455) |

All boot-built sites are checked against their stock values on the camera before the first store; any mismatch
refuses with nothing written (as for row 19 today).

## Test build (when approved)

- Generator `gen_og_fhd.py`: HD 60p variants = the a12u "fix" recipe + rows 18/19 + the pace words above;
  budget assert P x (1154 + X) <= 98 % of 455 x 2640.
- Module: the 60p variants apply only when the Record Setting reads XAVC S HD at 60p (frame-rate code 0); 6K and
  Face Track 120p must be OFF (existing lockouts). Public build unchanged.
- Test pack `opengate_hd60` with one Playback menu item "HD60 Test: +128 | Full P860 | Full P800".
- Emulator (Unicorn) tests for every new unit and restore err=0.

## Camera test (when built)

Tripod, XAVC S HD 60p 50M. One stock clip (Open Gate OFF), then A, B, C, each about 10 s with a hand moving in
part of the frame. Fetch logs. Checks: repeated frames, bottom rows, Sony's log for Lost CAMOUT_V, vertical scale
against the stock clip (A should be 1.113, B and C 1.184).

Expected failure signatures: repeated frames or Lost CAMOUT_V (too busy, likely B), the upstream "2/3 picture /
wrap" (pace too fast for the read side, C). Every variant restores err=0; a battery pull returns to stock.

## a13u (2026-12-23): one HD mode in the public build

- The public `og_avcam_sites.h` now holds the a13t "Full P800" table (generator `--spec fp800`, default): 92 units.
- At ON: XAVC S HD 24p / 30p / 60p with 6K OFF = FHD; HD 24p with 6K ON = R726 via 6K (a12); 4K 24p = R726.
- 6K turned ON while FHD is held: tag stops at the next Playback entry, nothing written (`6k=on_while_held`).
- Test pack `experimental/opengate_hd/` (a13u, `d99df769…`). HD 24p and 30p at pace 800 still need the camera test.
- 2026-12-23: owner tested a13u on the camera, "all working". Same bytes compiled as final build v3
  (`experimental/final_update_v3/`, MLV2.TAR `a7eae8b6…`).
