# Arri Curves v2: ARRI Classic | S-Cinetone (A7 III FW 4.04, EXPERIMENTAL)

MENU → MODS → **Arri Curves >**: Mod Status OFF/ON, **Curve: ARRI Classic | S-Cinetone** (default ARRI Classic).

Not camera-tested yet. It replaces the shipped `ArriCurves.mod` only in the Open Gate test pack
(`experimental/opengate_update/`, pack a12). The stable Cinema pack and the root production pack are unchanged.

## What it does

The A7 III S-Log3 movie gamma is EC record 31: 96 knots (10-bit code << 6) at PA `0x03E7D90C` in av-cam's
loaded image (E0868). Like the shipped Arri Curves (ivica00 / bionz-x-research "Arrivederci", gamma-only A7 III
build), this mod maps that one `/dev/mem` page and swaps the 96 words. RAM only, no hooks, no threads; a
battery pull returns the camera to stock.

- **ARRI Classic** is byte-identical to the table the shipped mod writes.
- **S-Cinetone** is new (see below).
- Guards: it writes only over a table it recognises (stock, ARRI Classic, the older ARRI table the shipped mod
  also recognised, S-Cinetone). Every write is read back; on a mismatch the previous table is put back.
  OFF writes stock only over one of these tables.
- Changing **Curve** while ON swaps straight to the other curve.

Because it changes the S-Log3 gamma, it only acts on a Picture Profile whose **Gamma is S-Log3**.

## The S-Cinetone curve

The A7 III firmware has no S-Cinetone, so the curve is taken from **Sony's own tone-curve graphs** in the
S-Cinetone Whitepaper v1 (page 4). The three graph images were traced by pixel colour and calibrated on their
tick marks; the measured points are in [research/s_cinetone_sony_measured.csv](research/s_cinetone_sony_measured.csv)
(method in its header). Check: the Rec.709 line in the same graph reaches 100 % at input ~100, so the input axis
is scene level with 100 = white and 18 = grey, the same scale as the S-Log3 knots.

| Scene level | S-Cinetone (Sony graph) | table |
|---|---|---|
| 0 (black) | 1.5 % | 1.5 % |
| 18 % grey | 40.5 % | 40.5 % |
| 90 % white | 84 % | 84 % |
| 200 % | 99 % | 99 % |
| 460 % (end, Sony's 460 % range) | 109 % | 109 % (code 1019), flat above |

`gen_curves.py` interpolates the measured points (monotone cubic on a log axis); the table is within 0.15 % of
the measured curve at every knot. The first version (a11) used guessed anchors: about 4 % too bright in the
shadows and mids and up to 9 % too dark in the highlights (it stopped at 100 %).

Unverified on the camera: whether levels above 100 % (up to 109 %) reach the file. ARRI Classic already goes to
105.7 %.

Upstream prism-research also has an analytical "S-Cinetone" (`fit_presets.py` `AnalyticalSCinetoneCube`),
but its tone curve puts black near 23 % and grey near 70 %, so it is not used.

Only the tone curve changes. Colour comes from the Picture Profile's **Color Mode** (S-Cinetone's own colour
science is not in the A7 III): **Pro** or **Movie** gives a direct Rec.709 look in-camera, while
**S-Gamut3.Cine** gives wide colour gamut flexibility for grading in post.

Source: [Sony S-Cinetone Whitepaper v1 (PDF)](https://pro.sony/s3/2020/03/24095333/S-Cinetone-whitepaper_v2.pdf),
page 4 (tone curves: full range, middle range, low-light) and page 5 (black level 1.5 %, roll-off from 70 %).

## Files

- `gen_curves.py`: writes `arri_curves_tables.h`; checks the stock table against av-cam.bin (unique match),
  the ARRI tables against the sha-pinned shipped mod, and builds S-Cinetone from the measured CSV.
- `arri_curves.c`, `build_arri_curves.py`: the mod (1972 B, sha `9996a4d1d4e4f00d…`).
- `test_arri_curves_unicorn.py`: 14 emulator tests running the real mod code on a copy of the av-cam page:
  menu, table proofs, curve shape, ON/OFF/switch for every case, only 192 bytes ever change, unknown content
  never written, read-back failure rolls back, open/map failures, fds closed and page unmapped.

## Log

`/tmp_bt/mods/arrivederci.log`, one line per call: `ac_on|ac_off|ac_cfg 00WWPPRR`.
WW = table wanted, PP = table found (1 stock, 2 ARRI Classic, 3 old ARRI, 4 S-Cinetone, 0 unknown),
RR = result (`77` w written, `61` a already, `78` x unknown content, `72` r rolled back, `52` R rollback failed,
`6f` open failed, `6d` map failed).

## Camera test (pack a12)

1. Pull the battery for 10 s, power on. Movie mode, XAVC S 4K 24p (or any movie format).
2. Pick a Picture Profile and set **Gamma S-Log3** and **Color Mode Pro** (or **Movie** for Rec.709, or **S-Gamut3.Cine** for grading flexibility). Turn **Gamma Disp. Assist OFF**.
   Record a 5 s stock clip.
3. Load the pack, then unplug USB.
4. MENU → MODS → **Arri Curves >** → Curve **S-Cinetone** → Mod Status **ON**.
5. The live view should now look contrasty like normal video. If it doesn't change, re-select the Picture
   Profile (or switch the dial away from Movie and back): when the camera reloads record 31 is not proven yet.
   Expose normally (not +2 like S-Log3).
6. Record a 10 s clip. Then switch Curve to **ARRI Classic**, re-select the PP, record 5 s.
7. Mod Status **OFF**, re-select the PP: live view should be flat S-Log3 again.
8. Fetch the logs.

## Camera result (pack a12, 2026-12-21)

- Log: `ac_on 00020177` (stock → ARRI Classic written), `ac_cfg 00040277` (ARRI Classic → S-Cinetone written);
  both read back OK. No OFF in that log.
- Clip C0138 (XAVC S HD 1080p 59.94, 8-bit 4:2:0, S-Cinetone on): normal-contrast picture, clearly not S-Log3.
  Luma reaches 8-bit 236–245 on tens of thousands of pixels per frame (100–105 % in Sony's 16–255 coding) with a
  smooth fall-off and no pile-up, so levels above 100 % do reach the file. Nothing in the scene was bright enough to
  reach the 105–109 % top, so the full 109 % is still unconfirmed.
- Not measured: black level, 18 % grey (no grey card), and no stock clip of the same scene was recorded.

Use only one of Arri Curves, Film Sims 3D and Recipe Lab at a time.
