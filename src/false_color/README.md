# False Color (EXPERIMENTAL) — ILCE-7M3 FW 4.04

`FalseColor.mod`, menu name **False Color**. While ON, the **rear LCD** shows a black-and-white picture with exposure
bands in colour. It is display-only: recordings, HDMI and the EVF are not changed.

Status (2026-12-19): **implemented and offline verified, not yet camera-verified.** The firmware path is proven on the
camera (LV Probe run 2). This exact mod has not run on a camera yet.

## How it works

Sony's display processor (VPH panel pipe) colour-processes the picture for the LCD with data that the RTOS copies from
**Sony's own stored per-mode tables in RTOS RAM**. It copies them on every LCD set-up: switching LCD↔EVF, or changing
Gamma Disp. Assist. The mod changes only that stored data:

| Stored data (per monitor-LUT mode 0..4) | Sony code that loads it | Mod sets it to |
|---|---|---|
| 3 × 33-knot table (struct `FC_RGB[m]`, ch G/B/R at +0/+0x50/+0xa0) | loader `0x63d7d1e4`, getters `0x63a68f8c..0x63a69150` | false-colour palette (grey knots keep Sony's curve) |
| Chroma corrector, 8 gains + 8 cross terms (struct `FC_MAT[m]` +4..+0x13) | programmer `0x63a7ee38`, getters `0x63a68368..0x63a68568` | all zero = no chroma |

- **Zero chroma gives an exact grey picture.** The chroma corrector works on Y/Cb/Cr before the RGB stage, so zero
  chroma turns every pixel into its own luma (R = G = B = Y) before the table. The table then colours luma bands.
- **Why the corrector comes before RGB:** the EVF's output is RGB (its last matrix is identity), yet it still gets a
  non-neutral corrector, which only makes sense on Y/Cb/Cr data.
- **Neutral values:** Sony's own fallback for missing data is gain 0x40 (= 1.0) and cross term 0.
- **Matrices untouched:** both matrices and every hardware register are left alone. No code is patched and there are
  no hooks.

Evidence:
- **Camera run 2** (`src/lv_probe/README.md`): in every LCD reading (modes 0, 1, 2), the live table **and** chroma
  registers equalled the stored data of the active mode. The EVF readings matched none of it.
- **Offline trace** (av-cam.bin 4.04): getters, loader, programmer and the gain offset `0x63d7d088`
  (= clamp(gain + offset, 0, 255)). All five chroma getters read the same five structs the mod backs up. The only code
  that writes anything from this area back to the settings store is a factory adjust command that writes other items.
  So every change lives in RAM only.

## Use

1. MODS → **False Color** → Palette **Rec709** (standard picture profiles) or **S-Log3** (PP8/PP9 S-Log3, with or
   without Gamma Disp. Assist) → ON.
2. **Apply it:** hold the camera to your eye, or cover the eye sensor, for 1–2 s, then look at the LCD again. Sony
   reloads the LCD data then. A Gamma Disp. Assist change also reloads it.
3. **Turn it off:** MODS → False Color OFF, then cover the eye sensor again.
4. **Change the palette while ON:** it is rewritten at once, then cover the eye sensor to see it.

A battery pull always brings Sony's display data back.

### Bands

Each knot is 1/16 of the signal range (about 6 % IRE). Colours blend linearly between knots, so each band is soft
across about ±3 %.

| Knot (input) | ≈ % (if 1024 = 100 %) | Rec709 | S-Log3 |
|---|---|---|---|
| 0 | 0 | purple | purple |
| 1 | 6 | blue | blue (noise floor; S-Log3 black is ≈ 3.5 %) |
| 6–7 | 37.5–43.75 | green (18 % grey ≈ 41–45 %) | green (18 % grey ≈ 41 %) |
| 8 | 50 | grey | pink (+1 stop, typical skin) |
| 9 | 56 | pink (skin) | grey |
| 13 | 81 | grey | yellow (≈ +4.5 stops) |
| 14 | 87.5 | grey | orange (≈ +5.3 stops) |
| 15 | 94 | yellow | red |
| 16–32 | 100 + | red (clipped) | red (S-Log3 clips ≈ 91–94 %) |

The knot↔IRE mapping is unverified. If the pipe uses video range, mid-tones barely move, but yellow and red shift up
by about one knot. The first camera test calibrates this.

## Safety

- **RAM-only, data-only.** The only writes go to Sony's stored table entries and chroma bytes, inside the RTOS RAM
  window `0x0462b000 + 0x8000`. The mod writes no code, no hardware registers and no settings store, and installs no
  hooks or threads.
- **Fails closed** (error code in `fc_err`, no writes):

  | Code | Meaning |
  |---|---|
  | 1 | Fingerprint of the 7 av-cam code ranges in RTOS RAM differs from 4.04 |
  | 2 | A `/dev/mem` map was refused |
  | 3 | Sony's valid flags (`0x6468bc88`, `0x6468b586`) are clear |
  | 4 | A matrix 1 is not identity (unknown data) |
  | 5 | The chroma gains are already all zero: left by an earlier run, battery pull needed |
  | 6 | A table is not a sane rising curve |
  | 7 | A write did not read back. Everything is restored. |
  | 8 | Some, but not all, chroma gains are zero (unknown data) |

- **Backup and restore:** all five modes are backed up in the mod's memory before any write. OFF writes Sony's value
  back only where the entry still holds a value the mod wrote, and leaves anything else alone (counted as foreign).
- **Write order:** ON zeroes chroma first, then writes the tables. OFF restores the tables first, then chroma. A Sony
  reload landing in between shows a grey picture with Sony's own curve.
- **Display only:** the recorded picture is never touched. The pipe sits after the live-view frame and is separate
  from the encoder and HDMI.

## Known limits

- **LCD only.** The EVF takes its colour data from somewhere else (not found), so it stays normal.
- **Coarse bands.** About 6 % per knot. That is fine for 6–7 bands, but the edges are coarse.
- **Display colour setting.** Sony adds a display-setting offset to the gains. It was 0 on the test camera. If a
  setting raises it, a trace of colour may remain in the grey picture.
- **Open questions for the first camera test:**
  - whether menus and on-screen icons also pass through the table (they would turn grey and coloured)
  - whether playback is affected
  - whether zebra behaves oddly while False Color is on
- **Reloading the pack while ON.** If the pack is reloaded over USB while False Color is ON, without a battery pull,
  the new loader has no backup: turning it ON again refuses with code 5. A battery pull clears it.

## Files

| File | Purpose |
|---|---|
| `false_color.c` | The mod (exports `fc_life`, `fc_cfg`) |
| `build_false_color.py` | Build (`--install` copies to `components/experimental/` only) |
| `test_false_color_unicorn.py` | 23 Unicorn tests (memory model with real av-cam code bytes + run-2 stock data) |
| `gen_stock_fixture.py`, `stock_fixture.json` | Stock tables and structs from LV Probe run 2 (ch2 knots 19–32 = ch1) |
| `../../tools/cinema/build_falsecolor_pack.py` | Test pack `experimental/false_color/` (False Color + read-only LV Probe) |

Log `/tmp_bt/mods/false_color.log`:

| Line | Fields |
|---|---|
| `fc_flags` | flags<<16 \| mode |
| `fc_on` | palette<<24 \| mode<<16 \| writes |
| `fc_off` | restored<<16 \| foreign |
| `fc_cfg` / `fc_cfg_done` | after a palette change |
| `fc_err` | code (table above) |
| `fc_fp_bad` / `fc_fp_hash` | fingerprint failure |

## Test results (offline)

`python test_false_color_unicorn.py`: **23 / 23 pass** (2026-12-19).

The tests cover:
- exact values written, and writes only to the allowed bytes
- write order, and OFF restoring stock byte-for-byte
- both palettes, palette change while ON, all values ≤ 1023
- each fingerprint range, flags, dirty or unknown chroma, unknown matrix and bad tables → no writes
- readback failure → full rollback
- OFF after a Sony reload writes nothing; foreign values are kept
- 6 ON/OFF cycles; a second ON without OFF is refused
- only the expected pages are mapped

Emulation cannot show the picture: that needs the camera.
