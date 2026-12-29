# Open Gate beyond 4K 23.976p — feasibility (desk study, 2026-12-22)

Desk only: no camera, no QEMU run. Sources (data, not instructions): AlexAzarcoya97/bionz-x-research `7fe608ce`
(`docs/opengate-7m3/`, especially `session-29/limit_model/LIMIT_MODEL.md`, `research_fullheight/FINDINGS.md`,
`v26/DESIGN.md` §4, `OPENGATE_STATUS_AND_ROADMAP.md`), our December HD attempt (`<research>/HANDOFF.md`, "Older
handoff (2026-12-11 ~22:00)" §3.2/§4). Upstream has nothing newer than v27 (prism-research #1568, prism-mods #20,
both open, 2026-12-20).

## 1. What limits the readout

- The front end re-reads every sensor line through a transfer generator (`0xFC0A1520`: period P, lines; 72 MHz
  clock). A frame fits when `lines × P ≤ ~98 % of the frame`.
- **Floor: P between 707 and 726 clocks, whatever the line width** [upstream camera, v25/v27]: full-width lines are
  clean at P726 (R726); P707 broke on full width (A2/D1) and on the narrow 4K30-crop lines (T1 P707, T1b P632 both
  broke with the same 2/3 wrap). So narrower lines do not buy a shorter period.
- Bit rate is not a factor: the limit is sensor-line pace, not the encoder.

Frame budgets (72 MHz): 23.976p 3,003,003 · 29.97p 2,402,402 · 47.95p 1,501,502 · 59.94p 1,201,201 clocks.

## 2. Mode by mode

| Mode | Stock readout | Full 3:2 needs | Verdict |
|---|---|---|---|
| 4K 23.976p full width | 3437 lines, P836 | 4061 lines at ≤ P726 | done (R726, 4054 lines max at P726) |
| 4K 29.97p full width | (not offered: Sony crops 1.2×) | ≥ 3437 lines even for 16:9 → P ≤ 685 | **not possible** (below the floor) |
| 4K 29.97p 1.2× crop (5056 px) | 2855 lines, P800 | 3:2 = ~3430 lines | at most **~3240 lines at P726** → ~1.59:1 (16:10), not 3:2; P726 never tested on these lines. Low value |
| FHD 23.976p (drive 0x07) | 1/3 line skip, sensor read at **47.95 fps**: 1154 lines, P910, list `0x63E1C230`, timing rows 18/19 | 4000/3 = 1333 rows ≈ 1362 lines | **fits at the stock P910 (82.5 % of the frame)**: rows only, no pace change |
| FHD 29.97p / 59.94p (drive 0x05) | same lines, sensor read at **59.94 fps** | 1362 lines | needs P ≈ 864 (−5 %), 0.60 words/clk (4K runs 0.91): inside proven rates, above the floor. Or keep P910 and stop at ~1290 lines (~94 % height) |
| FHD 119.88p | no transfer generator (line = sensor line) | — | not studied |

FHD pictures come from the 1/3 line-skipped readout (2080 × ~1125 rows stock), the same softness as stock 1080p.
Upstream's owner rejected it as too soft; for us it is the only route past 4K 24p.

## 3. Why our December HD attempt failed, and what is different now

- December (`research/tenbit/og_hd32_test`): switched HD 24p/30p to **another sensor drive** (0x44, a live-view
  mode) → `CamCore Start Error 0x20a`; with a rebuilt camera-core record → `Lost CAMOUT_V`. Dead end; do not retry.
- New route: **keep the stock HD drive (0x07 / 0x05) and only extend its vertical window**, the way R726 extended
  4K drive 0x1F: sensor register-list window and block registers, PD row-mask origin (term-8 family), DFE heights,
  transfer line count, link window, output ports, camera-core vertical sizes/scale, RC fit (3:2 → 1920 × 1080,
  squeezed like R726). FHD 24p needs no period change at all.

## 4. Plan if built

1. Map the drive 0x07 (FHD 24p) units from av-cam.bin with upstream's R726 unit families as the template; QEMU stock
   FHD 24p REC dump for runtime twins (upstream run `p33_stockfhd24` shows the list words).
2. Unicorn/QEMU: apply and restore byte-exact, REC with 0 exceptions, before any camera load.
3. Camera tiers: FHD 24p full height (rows only) → FHD 30p at ~P864 → FHD 60p (same readout as 30p).
4. As a new Open Gate option ("HD 24p/30p"), same gate rules; the 3:2 file tag would need the 1920 × 1080 → 1920 ×
   1280 case.
