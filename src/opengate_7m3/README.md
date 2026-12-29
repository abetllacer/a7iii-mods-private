# Open Gate 3:2 (OpenGate7M3.mod) — A7 III MODS adaptation, EXPERIMENTAL

Status (2026-12-20): **R726 camera-confirmed** (Camera results below: P → Movie route, Playback route, with Pro 422
Advanced 4K24 200M). **a4 added LV Desqueeze and the 3/2 File Tag**: on the camera the tag fired, the desqueeze did
not (wrong layout column). **a5 (pack a9) on the camera: the desqueeze now rewrites the movie live view, the tag
is confirmed in the clips, OFF restores cleanly**, but the screen stayed squashed. **a6 (2026-12-22, pack a13,
not camera-tested): LV Desqueeze rebuilt as one av-cam display branch** (section "a6" below). **a7 (2026-12-22,
pack a14, not camera-tested): power-on repair** for the black bottom bar after a power switch OFF/ON (section "a7"
below). **a8 (2026-12-22, pack a17, not camera-tested): LV Desqueeze moved to the LCD's own bar chooser**
(section "a8" below; the a6 site was the HDMI path). Branch `experimental/opengate-r726`.

What it does: RAM-only port of upstream **OpenGate7M3 v27** (AlexAzarcoya97, prism-mods `baf5237`, research
bionz-x-research `d4d4581`, MIT). R726 reads the full 3:2 sensor area at 4K 23.976p and squeezes it into the stock
3840×2160 file. It is **not** native 3840×2560 and not 6K. To restore the shape in your editor, scale Y to 118.5185 %
(3840×2560) or scale X to 84.375 % (3240×2160). The sensor/ISP path stays 8-bit.

## a12: 1080p 24p through the 6K path (2026-12-22, test pack `experimental/opengate_fhd`, camera-tested)

Camera 2026-12-22 (clips C0047–C0049, logs 20261222_215946): applied 209/209, smooth (no repeated frames), no
green rows, no "Lost CAMOUT_V" in Sony's log, vertical squeeze 0.845 (fan rim 1.18 vs stock 1.00), clips tagged
1920 × 1280. OFF restored 209/209.


6K 24p/30p (camera-verified kit hd_6k_native_v3) changes the XAVC S HD 24p mode id 0x63937d84 from 0x07 to 0x1f,
so HD 24p reads the sensor through the 4K 24p drive and VFX scales it to 1080p. R726 changes that drive (reglist
column 14, FE records 10 and 25, DFE descriptor, timing row 28 and its T14 copy). a12: Open Gate ON with XAVC S HD 24p
requires 6K ON (signature 0x63957624 = 01 20 70 47 **and** mode id = 1f 20, both read only) and applies R726
unchanged; the tag hook tags 1920 × 1080 → 1920 × 1280 (proxy 1280 × 853.33); 4K 24p still requires 6K OFF. The
Playback-entry check reads both 6K blocks while this path is held: 6K seen OFF stops the HD tag and refuses repairs.
No R726 unit, segment or code range overlaps a 6K block (test). FHD24 (a11) stays in the table, developer menu
only. The camera-log copy now runs while any 3:2 mode is held; its status line is the first line of
`og_camlog.txt` (the main log stays quiet at a clean Playback entry).

## a11: FHD24, 1080p 24p 3:2 (2026-12-22, test pack `experimental/opengate_fhd`)

**Camera a11 (clip C0043):** applies cleanly and records 1920 × 1080 tagged 1920 × 1280, but every second frame is
a repeat (~12 new pictures/s, shutter 1/125, so not Auto Slow Shutter) and the last 2 rows are green. Same family as
our December 4K full-gate `Lost CAMOUT_V` stutter (this body keeps bit 0x40, so a lost sync stutters). **a11b**
(diagnostic) copies the camera's own log area (PA 0x031a20e4, 8 KiB, header-checked, read-only, the area the K2
dump kit read in December) to `/tmp_bt/mods/og_camlog.txt` at up to 8 Playback entries per ON, FHD24 only.


Open Gate ON now picks the mode from the Record Setting: XAVC S 4K 24p → R726 (as a10), XAVC S HD 24p → **FHD24**,
anything else → refused. FHD24 is the R726 recipe moved to the HD 24p path (drive 0x07):

- Sensor: 208 more rows (the 1080p window bytes in reglist column 17: start 371 → 59, end 569 → 673; registers
  0x0012 22 → 26, 0x002C 4 → 0, 0x002E 17 → 21). Binning stays as stock HD.
- Front end: record `0x63E0E218` V step 4096 → 4846 (= 4096 × 1362 / 1154); the output size 2016 × 1136 is kept, so
  every later stage keeps its stock size (as R726 keeps 2388).
- DFE lists, ports and dfe_drv: lines +208 (the same unit families as R726, derived by `tools/opengate/gen_og_fhd.py`
  from the upstream table and av-cam.bin).
- Timing: ROM row 19 V2 1154 → 1362 and its boot-made T14 copy (slot 19, PA 0x04200954; the mod checks it reads
  (910, 1154) before writing). Transfer period stays 910 (about 83 % busy).
- The CalcRC 3:2 byte (shared with R726), the LV Desqueeze sites and the power-on repair work as for R726. The 3:2 file
  tag rewrites 1920 × 1080 → 1920 × 1280 (only while FHD24 is held).

Guesses, not checked: the front-end origin register `0xFC0A1D14` (start row 0; 2 is the other candidate), and the
T14 slot 19 values (no QEMU dump of stock HD 24p was made; the emulator tests fill it as a copy of ROM row 19, like the
rows upstream saw in QEMU). While FHD24 is ON, HD 30p/60p/120p are not safe (shared descriptor, front end and
sensor column): the owner must stay in HD 24p and turn OFF before changing the Record Setting. Cinema HUD's Guide Area
"Auto" does not recognise FHD24 yet (set it to "Open Gate 3:2"). Emulator: 80 tests OK, 10 of them for FHD24.

## Editing in Premiere Pro

- Unsqueeze: 3840 × 2560 sequence (square pixels, 23.976), clip Scale Height 118.52, Width 100 (Uniform Scale off).
- **Turn off hardware decoding** (Settings → Media → untick "Enable hardware accelerated decoding", restart).
  Owner's M1 Pro, Premiere 2026, 2026-12-20: with it on, Premiere showed "Error retrieving frame … substituting" /
  "inserting black" on several clips; with it off they play properly. The files are valid: FFmpeg decodes every
  frame of all nine test clips with strict error checks, and the structure matches stock. Apple's hardware decoder
  (tested through FFmpeg VideoToolbox) rejects the same frames every time in C0004 / C0006 / C0007 / C0010, and in
  a 2026-12-09 clip recorded before this Open Gate mod existed, so Open Gate is not the trigger. The exact
  bitstream feature it refuses is not identified.

## Movie LCD bars: what is ruled out (offline, 2026-12-22)

Goal: show the Open Gate picture taller on the LCD in movie mode (no 16:9 bars), like photo mode. This is the same job
as LV Desqueeze. Not solved; nothing in pack a15 changes it.

- **Sony's layout messages do not drive the movie LCD picture.** Every movie-mode layout message logged in a4/a5
  (`opengate_update/camera_logs/20261220_195213`, `_200919`) says aspect 0 (4:3, i.e. no bars from that path), with an
  empty manual window: `sel/lay/asp=010100 / 020100 / 040100 / 070100 in=0,0,640,480 out=0,0,0,0`. a5 rewrote them to a
  manual 3:2 window (`MAN 0,27,640,426`, 8 rewrites logged) and a6 changed the aspect branch at `0x63D7B33C`: the LCD
  did not change in either test. So the 16:9 window is set somewhere else.
- **`VDF::set_vph_input_info_qfhd` (`0x6373f228`) is the HDMI path**, not the LCD: its size table at `0x646e70c4`
  (via `[0x647538b4 + 0x42fc]`) holds 3840x2160, 1920x1080 and 1280x720 entries (20 bytes each: w, h, w, h, flag).
- **The live picture buffer is compressed** (LV probe run 2: VPH ch0, 64-byte blocks), so the earlier snapshots
  cannot show whether the bars are inside the picture Sony sends to the screen.
- Still open: the bars are either inside the source picture (made upstream, by the resize step that feeds the
  screen) or set by VPH registers that no layout message touches. The quickest way to tell is a read-only
  register snapshot of the screen-output page in photo mode and in movie mode, then a search of av-cam for the
  code that writes the registers that differ (the movie window is 640x360 at row 60; photo is about 640x427 at row 26).
- **That snapshot is LCD Check** (`src/lcd_check/`, pack a16, read-only, not camera-tested yet): 388 display
  registers that av-cam's own driver reads and writes back (input pages and the LCD panel page; not the viewfinder
  page), logged whenever they settle on new values. Camera steps in `src/lcd_check/README.md`.

### LCD Check result (camera, 2026-12-22 16:58, log `experimental/fntiles_update/camera_logs/20261222_165836`)

Run: Open Gate ON in photo mode, then photo live view → movie live view (one clip) → menu. 5 snapshots, no errors.
The LCD picture window is set by these registers (photo → movie):

| Register | Photo | Movie | Meaning |
|---|---|---|---|
| `0xF3445008` | `00000034` | `003c003c` | margins, top << 16 \| bottom: photo 0 / 52, movie 60 / 60 |
| `0xF3445014` | `00260026` | `00620062` | first picture row (38 + top margin) |
| `0xF3445018` | `01d201d2` | `01ca01ca` | last row (518 − bottom margin): photo 428 rows, movie 360 rows |
| `0xF3445040/44` | `01d20027` | `01ca0063` | the same window again (last, first + 1) |
| `0xF3440430` | `01ac0280` | `01680140` | scaler output height: photo 428, movie 360 |
| `0xF3440420`, AIF ch0 `+0x2c` | 570 lines | 540 lines | live picture coming in: photo 3:2, movie 16:9 |
| `0xF3445168/70` | `000101ac` | `003d01a4` | an overlay area in panel rows: photo 1..428, movie 61..420 |

- The photo picture sits at the **top** of the LCD (rows 0..427) with Sony's 52-row info strip below it, not at
  row 26 as the HUD geometry assumed. Movie is centred: rows 60..419.
- The movie live picture is 16:9 (540 lines) and is scaled into 360 rows. A desqueezed Open Gate view needs Sony
  to program a 428-row window (margins 26 / 26) and scaler height 428 for movie. These are hardware registers:
  they are not written directly (rule). The way in is the value Sony starts from.
- Writers (offline): `0x63d7ebd6` writes `0x5008/0x5014/0x5018` from a struct (`+0xc/+0xe` margins,
  `+0x10..+0x16` rows); it is filled by `0x63a741a0` (first row = margin + base, base table copied by
  `0x63a7a8b0`), called from `0x63d7cb46` ← `0x63d7ce9c` (layout top level), whose margin struct (`sp+0x10c`)
  is filled by the layout routine `0x635da380`. `0x63a4d258` writes `0xF3440430` (caller `0x63d7d9e8`). Where the
  movie margin of 60 is chosen: see the next section.

### Where Sony picks the movie LCD window (offline trace, 2026-12-22, av-cam 4.04)

- The layout routine `0x635DA380` has two outputs. **Output 0 is HDMI**: it searches the 26-entry HDMI timing table
  at `0x63DD5D58` (27 / 74.25 / 148.5 MHz) and calls the bar chooser `0x63D7B354` with flag 0, which goes to
  `0x63D7B338`, **the site a6 patched**. The other output (LCD/EVF; it goes on to `0x63D7CB46` → `0x63A741A0`, which
  writes the `0xF3445xxx` window registers) calls `0x63D7B354` with flag 1, which goes to **`0x63D7B202`**. So a6
  changed the HDMI bars, and that is why the LCD never moved. (The earlier note "HDMI goes to `0x63D7B202`" was
  wrong.)
- `0x63D7B202` picks the bars from three inputs: a display-type global (getter `0x63A5E2D4`; 0 on this LCD), the
  picture aspect code at info +4 (layout context +0x34, from `VDF::set_vph_aspect_info`: 0 = 4:3, 1 = 16:9,
  2 = 3:2) and a placement global (getter `0x63A5E2C8`; 1 = centred, 9 = top with info strip). For display type 0:
  - 16:9 → `0x63A6E8E4`: centred = H / 8 top and bottom = **60 / 60** on the 480-row raster (movie, as measured).
  - 3:2 → `0x63A6E918`: centred = H / 18 = **26 / 26**; top = 0 / 52 for 640 × 480 (photo, exactly as measured;
    the a6 path has no 0 / 52 case).
- The rest follows the margins by itself: `0x63D7B16E` sets the window height to 480 − top − bottom, `0x63A73D54`
  writes that height to the scaler output `0xF3440430`, and `0x63D7BDD4` computes the scale ratio by division
  (input × 4096 / output), not from a per-mode table.
- The layout records are filled at run time (all zero in the binary), so a data patch would have to follow every
  rebuild. A code patch is steadier.
- **Proposed site (not built yet):** VA `0x63D7B22E` (PA `0x03D7B22E`), Thumb `beq` `03 d0` → `05 d0`: a 16:9
  picture on display type 0 takes the 3:2 case. 12-byte context at `0x63D7B22A`: `43 68 01 2b 03 d0 06 d3 02 2b 0e
  d1` (only one match in av-cam). Expected in movie: margins 26 / 26 (`0x5008` = `001a001a`, `0x5014` =
  `00400040`, `0x5018` = `01ec01ec`), window and scaler 428 rows. The
  540-line picture is scaled into 428 rows instead of 360, a ×1.189 stretch; R726 squeezes by ×1.185.
- Same scope as a6, now on the LCD: while held, **every 16:9 picture on the LCD** uses the 3:2 window (16:9 photo
  aspect, 16:9 playback, other Record Settings). HDMI is untouched. The EVF probably follows too (same chooser, same
  display-type global; its registers were not read). `0x63D79D00` → `0x63D7B3A4` uses the same chooser with a
  640 × 480 raster (probably on-screen coordinate mapping), so it sees the same window as the picture.
- To build: move the desqueeze site in `opengate_7m3.c` (`OG_DSQ_*`) and in Cinema HUD's `dsq_read` (`DSQ_*`) to
  the new address and bytes, and check HUD's desqueezed geometry against rows 26..453 of the 480-row raster.

## a8: LV Desqueeze on the LCD bar chooser (2026-12-22, pack a17, not camera-tested)

- Site moved from `0x63D7B33C` (HDMI path) to **`0x63D7B22E`**, the LCD's bar chooser (see "Where Sony picks the
  movie LCD window"): `03 d0` → `05 d0`, so a 16:9 picture on the LCD gets Sony's 3:2 centred bars. Expected in movie
  with Open Gate ON and LV Desqueeze = 1.185x: bars 26 rows top and bottom instead of 60, the picture taller and no
  longer squashed. Same checks as a6: the 12 bytes around it must be Sony's, read back after the write, put back at
  every Open Gate OFF, refused if anything else is there. Build `a7mods-a8`, `OpenGate7M3.mod` `bdebbac6…`.
- Cinema HUD (`22992ebf…`) reads the new site; its desqueezed guide geometry (row 26, 428 rows) already matches.
- New Unicorn test `TestSonyBars` runs av-cam's own bar code (4.04 binary) with the stock and the patched byte:
  16:9 centred 640 × 480 → 60 / 60 stock, 26 / 26 patched (640 × 428); 3:2 top → 0 / 52 either way (photo, as LCD
  Check measured); 4:3 unchanged; display types 1 and 2 never reach the byte. Open Gate 56 / 56, Cinema HUD 23 / 23.
- Still true: while Open Gate is ON, **every 16:9 picture on the LCD** uses the taller window (16:9 photo aspect,
  16:9 playback, other Record Settings). HDMI is untouched.

**Camera a17 (2026-12-22 17:22, log `experimental/fntiles_update/camera_logs/20261222_172237`): the bars got
thinner, then the camera restarted.** LCD Check: movie stock `0xF3445008 = 003c003c` (60/60) → after Open Gate ON
`001a001a` (26/26), rows `0x40..0x1ec`, scaler `01ac0140` (428 rows), exactly as predicted. It held after the power
switch OFF/ON and the Playback repair (`OG_FIX … repair stored=7 final_rb=ok`). After the fetch, the camera
**restarted by itself while the owner pressed the Guides tile** in the Fn menu (movie mode, Open Gate ON, desqueeze
on); the MODS tab was gone afterwards (full restart), so no log of the moment exists. This was the first run ever
of "Open Gate desqueeze on" together with "Guides tile picks": a15 used the guides with Open Gate off (`hud_og`
class 1), a16 had Open Gate on but never opened the Fn menu. Offline: every guide rectangle stays inside the
640 × 480 screen with the desqueezed geometry, and the tile code is unchanged since a15. The taller window also
reaches Sony's own OSD drawing in av-cam (`VDF::VdfSrvcDrawOsdUtility`, through `0x63D79D00` → `0x63D7B3A4`), so a
Sony-side cause is possible too. **Not found yet.** Isolation test: see the a17b steps below.

**Camera test a17b (isolation, same pack, LCD only):**
1. Battery out and in. Camera on, XAVC S 4K 24p, dial on **Movie**. Load the pack, press MENU once and close it.
2. MENU → MODS → **Cinema HUD → Guide Area → 16:9 video**. Close MENU.
3. Playback → MODS → **Open Gate 3:2 → ON** (LV Desqueeze 1.185x). Leave Playback: thin bars.
4. Fn → Guides tile: press through all choices, then Grid on/off. **If it restarts here**, the cause is not the HUD's
   desqueezed drawing (this setting uses the old, tested drawing).
5. No restart: fetch the logs. Then MENU → MODS → Cinema HUD → Guide Area → **Auto**, close MENU, and press the
   Guides tile again. **A restart only here** points at the HUD's desqueezed drawing.

**Camera a17b (2026-12-22, log `camera_logs/20261222_174225`): no restart.** Guide Area was set to 16:9 video
(`hud_cfg 00021200`) and never back to Auto, so the HUD drew the old 640 × 360 geometry (rows 60..420) over the
taller picture (rows 26..454); the photos measure exactly that. All 14 Guides choices and the Grid tile were pressed
twice through, plus a recording, with desqueeze on. So desqueeze + Sony's Fn menu + tile presses did not restart the
camera; step 5 (Auto) was not run. The grid **blinked**: the HUD drew on every Sony frame (`hud_pr` e.g. `00da00da` =
218 calls / 218 drawn in 10 s), so the lines were never switched off. The grid was the only see-through drawing
(alpha 0xcc); Sony's offscreen buffer is not cleared every frame, so a see-through line is blended onto itself and
changes after each Sony repaint. **a18:** solid white thirds, and Guides / Grid tile presses no longer read /dev/mem
inside Sony's Fn menu (in Auto they did, twice per press; a17's restart was in Auto).

**Camera test a18** (pack `fntiles-test-a18`, LCD only): as a17 steps 1–5 with Cinema HUD → Guide Area → **Auto**;
then Fn → Guides and Grid tiles, all choices. Check: the grid reaches the top and bottom of the taller picture and
does not blink; no restart. Fetch the logs.

**Camera a18 (2026-12-22 17:49, log `camera_logs/20261222_174952`): no restart, no errors.** Guide Area Auto: after
Open Gate ON the HUD switched to the desqueezed geometry (`hud_og 02d20c60`, `hud_area 00000002`). Grid on, all 14
Guides choices back and forth, Grid on/off, two recordings (3 files tagged 3:2 by tkhd). The HUD drew on every Sony
frame (`hud_pr 00f200f2` = 242 / 242 in 10 s). So the a17 restart did not come back with the same Auto + desqueeze +
tile presses; the only code change on that path was dropping the two /dev/mem reads from each tile press. Owner
confirmed on the LCD: the grid fills the taller picture and no longer blinks.

### Picture at the top, like photo mode (a9, pack a19, not camera-tested)

Sony's 3:2 bar function `0x63A6E918` (LCD, display type 0) reads the placement at info +8: 9 = top (photo mode:
bottom = 2 × H/18 = 52 on 640 × 480, top 0), 1 = centred (top = bottom = H/18 = 26), 0xa = a special 800 × 600 case,
anything else = no bars. Movie mode is placement 1, so with the a8 site it gets 26/26. A second 4-byte change makes
placement 1 take the placement-9 path:

    0x63A6E92A  3b d1  bne 0x63A6E9A4   ->  12 d0  beq 0x63A6E952   (centred -> the top code)
    0x63A6E92C  40 8a  ldrh r0,[r0,#0x12] -> 3a e0  b   0x63A6E9A4   (other placements still leave with no bars)

8-byte context `012b3bd1408a1221` from 0x63A6E928 is unique in av-cam. Either half written alone is valid code (only
margins differ), so the write order cannot leave a broken instruction. Unicorn on the real 4.04 code, every display
type 0–2 × aspect 0–3 × placement 0–11 × 4 rasters: the change touches **only display type 0, placement 1**:
16:9 with a8 → 0/52, 428 rows (was 26/26); a 3:2 centred picture → 0/52 too (stock 26/26). Photo mode (placement 9),
4:3, the other display types and placement 0xa are unchanged. Cinema HUD would need a top variant of the desqueezed
geometry (picture rows 0..427).

**a9 (build `a7mods-a9`):** option **LV Desqueeze: Top (default) | Centred | Off**. At ON (Playback or a photo mode)
both sites are checked first (12-byte contexts; anything that is not Sony's or ours = refused, nothing written), then
written halfword by halfword (ON: branch, then top site; OFF: top site, then branch), read back, and put back at OFF.
The power-on repair brings both back to the chosen layout. The tests also caught a bug before any camera run: Open Gate
maps one /dev/mem page at a time, so the writer fetches the page again for every store. Cinema HUD (pack a19) reads
the top site only while the branch is patched and then draws over rows 0..427 (`hud_area ...03`). Emulator: Open Gate
62 tests (Sony's real bar code for every display type × aspect × placement × raster), Cinema HUD 24 tests.

**Camera test a19** (pack `fntiles-test-a19`, LCD only):
1. Battery out and in. Camera on, XAVC S 4K 24p, dial on **Movie**. Load the pack; press MENU once and close it.
2. MENU → MODS → Cinema HUD → Guide Area → **Auto**.
3. Playback → MENU → MODS → Open Gate 3:2: check **LV Desqueeze = Top**, turn Open Gate **ON**. Leave Playback.
4. Movie live view: no black bar above the picture; Sony's shutter / aperture / ISO in the black strip below.
   Fn → Grid on and a few Guides: they start at the very top of the picture.
5. Record about 5 seconds. Playback → Open Gate **OFF** → leave Playback: normal 16:9 bars back. Fetch the logs.

**a10 (a7mods-a10, test pack fntiles-test-a20, 2026-12-22): LV Desqueeze changes from the menu.** Owner: "Centered
is not changing when selected". Log `camera_logs/20261222_183908`: each pick logged `OG_CFG ... nothing_written` — up to
a9 a menu press only stored the choice until Open Gate OFF/ON. Now a pick of Top / Centred / Off moves the two layout
sites at once when MENU is open in a photo mode or in Playback (same gate as ON/OFF, repair lock, av-cam identity,
context bytes, read-back; a mismatch puts the previous layout back). Picked in movie mode, it is kept and written at
the next Playback entry (the power-on check). Log line `OG_DSQ change=top->centred ... dsq=written(centred)` or
`dsq=deferred`. 70 Unicorn tests (8 new).
**Camera a20 (2026-12-22 18:47, log `camera_logs/20261222_184735`): owner confirmed.** Picks in a photo mode /
Playback written at once (`centred`, `stock`, `top`), a movie-mode pick `deferred` and written by the next Playback
check (`OG_FIX … dsq=written(centred)`). Cosmetic: a full `hooks(cfg)` line (200-byte buffer) loses its newline, so
`OG_DSQ change=…` is glued to it in the log.

**Camera result a19 (2026-12-22, log `camera_logs/20261222_180608`):** owner: "looks good". `dsq=top:written(top)`,
`final_rb=ok st=ok`, Cinema HUD `hud_area 00000003` (top geometry), no errors in any log, no restart. Clips C0038 /
C0039: H.264 3840×2160 23.976p, tkhd 3840×2560 (3:2), full frame. Open Gate was not turned OFF in this run.

**Removing the bottom strip too:** the LCD is 4:3 (640×480) and the picture is 3:2, so a correct 3:2 picture at full
width is 427 rows and 53 rows are left over; Sony's photo mode has the same strip for the same reason. Sony's layout
code only describes black bars above and below (emulator, every placement): with no bars the picture is scaled into
the whole 640×480 screen, which is 12.5% too tall. Filling the screen without distortion would mean showing a 720×480
picture with 40 px cut off each side, which needs a crop in the display scaler; no such crop is known in this code.

**Camera test a17** (test pack `experimental/fntiles_update`, LCD only):
1. Battery out and in. Camera on, Record Setting XAVC S 4K 24p, dial on **Movie**.
2. Load the pack, then press **MENU** once and close it.
3. Press **Playback**. MENU → MODS → **Open Gate 3:2 → ON**; check LV Desqueeze reads 1.185x. Close MENU.
4. Leave Playback (half-press the shutter). Look at the movie live view: thinner bars top and bottom, the picture
   taller than before?
5. If nothing changed: power switch OFF, wait 5 s, ON, press Playback once, leave it, and look again.
6. Record about 5 s. Then Playback → Open Gate **OFF** → leave Playback: the normal 16:9 bars should be back.
7. Fetch the logs (LCD Check records the new window values on its own).

## a7: power-on repair (2026-12-22, pack a14, camera-confirmed)

**Camera run a14 (2026-12-22 16:11, log `camera_logs/20261222_161118`, clips C0028–C0031): works.** ON from
Playback, `final_rb=ok units=209`, `repair_tick=on`. After the power switch OFF/ON the first Playback entry logged
`OG_FIX playback_check=1 units target=202 stock=7 foreign=0` and named the 7 units: exactly the sensor
register-list words `0x046F04E0 / 0660 / 0678 / 13C8 / 13E0 / 13F8 / 1410`, all at Sony's value. `repair stored=7
final_rb=ok st=ok`. Clips: C0029 (before the power cycle) and C0031 (after Playback) have the same full frame;
C0030 (after the power cycle, before Playback) has a black band of about 324 of 2160 rows at the bottom and
different framing. The desqueeze branch was still patched after the power cycle (`dsq=patched`).

**Camera run a13 (2026-12-22, logs `20261222_154528` and `20261222_154748`):** after a power switch OFF/ON with
Open Gate ON, the live view had a black bar at the bottom, and it was in the clips too. Open Gate OFF and ON in
Playback fixed it. The OFF log shows why: `units restored=202 stock=7`. 7 of the 209 R726 values were back at
Sony's values before the OFF, so the camera ran a half-applied mode. The log doesn't name the 7. Most likely they
are the 7 sensor register-list words `0x046F04E0`–`0x046F1410`: the only block of exactly 7, and the only R726
block in av-cam's writable data, which the camera core sets up again when it restarts. The desqueeze branch kept
its value (`dsq=written(stock)` at OFF). The desqueeze has nothing to do with the bar: the bar is in the file, and
the desqueeze only changes the screen bars.

**a7:** while R726 is held, Open Gate gets slot 6 in the shared screen-callback hub (the same hub as Cinema HUD /
False Color; slots 0–5 are theirs). About 5 times a second it asks Sony whether Playback is open (one flag read).
**At each Playback entry**, if not recording:
1. It reads all 209 units through read-only mappings. All Open Gate values: nothing more, nothing logged.
2. Some at Sony's value and none different from both: it checks av-cam's identity, the TV system and the 6K /
   Face Track 120p / G+0x3c lockouts again, then writes the Open Gate value **only into those units**, reads each
   back, then reads all 209 back through fresh mappings. The desqueeze branch is put back the same way if this ON
   set it.
3. Any unit with a third value: nothing is written (`st=refused`; Open Gate OFF/ON or a battery pull).
4. A failed write or readback: the units this repair wrote get Sony's value back, and repairs stop until the next
   ON (no retry after a failed store).

Leaving Playback then starts 4K with the full table, as after Open Gate OFF/ON. Never in movie shooting, never while
recording. A menu ON/OFF waits for a running check (lock) and clears the slot first (20 ms drain). OFF clears the
slot; the hub itself stays installed (never NULL).

- Log: `OG_FIX playback_check=N mode=R726 units target=… stock=… foreign=…`, one `at_stock pa=… cur=… stock=… og=…`
  line per unit found at Sony's value (up to 12), then `repair stored=N final_rb=ok st=ok`. ON logs
  `repair_tick=on (slot 6 …)`; the `hooks(…)` line adds `ticks=` and `repair checks/stored=`.
- Bug caught in Unicorn before any camera run: the first build exported the tick function, so its address went
  through an unrelocated GOT word and slot 6 held the function's first instruction word (the camera would have
  jumped to garbage). The tick is now hidden like False Color's, and the build refuses GOT relocations (type 96).
- Offline: Unicorn 50 tests (36 earlier + 14 repair: slot 6 published; the 7 units repaired at a Playback entry,
  writes only inside R726 bytes; the two 1-byte units too; a clean entry maps read-only and logs nothing; 200 ms
  throttle; a foreign unit refuses and goes quiet after 3 reports; recording / movie / unknown isPlaybackOpen never
  check; the desqueeze branch is put back only when this ON set it; OFF clears the slot and the tick goes quiet;
  lock held → the tick waits and a menu OFF reports busy after 0.5 s; a unit changing during the repair rolls back
  and stops repairs; 6K lockout rechecked before any store). Host simulator builds with and without the developer
  menu.

## a6: LV Desqueeze as one av-cam branch (2026-12-22, pack a13; camera: no visible change)

**Camera a14 (2026-12-22):** the branch was written (`dsq=on:written(patched)`) and Cinema HUD saw it
(`hud_area 2`), but the movie live view on the LCD never changed, before or after a power switch OFF/ON. The power
cycle restarts the camera core, so this is not stale I-cache. **Later trace (2026-12-22): `0x63D7B338` is the HDMI
path; the LCD uses `0x63D7B202`. See "Where Sony picks the movie LCD window".** Offline after the run: the branch's only caller
(`0x63D7B354`) takes the aspect route only when the layout's manual window (info+0x14 / +0x18, copied from the
layout context +0x58..+0x5E) is zero; otherwise it goes to `0x63D7B12E`, and HDMI goes to `0x63D7B202`. a5 forced
the manual window and a6 changed the aspect route: neither moved the picture, so the movie live view on the LCD is
probably placed by another stage. **Until that is found, set LV Desqueeze to Off**: Cinema HUD draws its guides for
the desqueezed window whenever the branch is patched, so with it on the guides sit in the wrong place.

**Offline trace after a14 (2026-12-22, static, av-cam 4.04):**
- `0x6373D884` (`VDF::set_vph_aspect_info`) turns the picture's aspect byte (pin info +0x2E) into the screen
  hardware's aspect code: 0 → 0 (4:3), 1 → 2 (3:2), 2/3/4 → 1 (16:9); switch table bytes `03 05 1f 1f 1f` at
  `0x6373D8C8`. `VDF::set_vph_input_info_common` stores it at +0x34 of the `VPH_CMD_UPDATE_YUV` it builds, with the
  panel layout at +0x50 (manual window +0x58..+0x5E) and the EVF layout at +0x60.
- The layout function `0x635DA380` (4 callers) takes that same struct: +0x34 goes to the bar step, the manual
  window decides the route, and the bar result moves the window's y / height (+0x08 / +0x0C).
- a5's log shows Sony's movie layout messages are AUTO with an empty manual window, so the movie LCD should take the
  aspect route that a6 changes. It didn't change the picture, so the visible movie window is most likely set at
  another stage: the screen hardware sizing it from the aspect code itself, or a movie picture with its bars built in.
  Not settled offline.

**Why a4/a5 did nothing on screen:** they rewrote im.elf's live-view layout message to av-cam as a manual box
(upstream's method). av-cam queues that message and applies a manual box only past several state gates; the screen
never changed. Upstream never ran that method on a camera either.

**a6:** the LCD/EVF black bars come from av-cam's aspect-bar calculator (VA `0x63D7B338`, used for the panel and
EVF; HDMI has its own path). It picks the bars from the picture aspect (4:3 / 16:9 / 3:2) and the panel type. a6
changes one Thumb branch there, `0x63D7B33C`: `03 d0` → `07 d0`, so a 16:9 picture gets the bars Sony uses for a
3:2 still. In Unicorn (stock av-cam code): 16:9 on the 4:3 LCD is 640 × 360 (60-row bars) stock, 640 × 428
(26-row bars) patched; EVF 1024 × 576 → 1024 × 684. 4:3 and 3:2 pictures and HDMI are unchanged. This is the same
idea as upstream's a6400 desqueeze spec (also not camera-tested there).

- Written only with R726 and LV Desqueeze = 1.185x, from a photo mode or Playback, through the same `/dev/mem`
  route and checks as the R726 bytes: the 12 bytes around it must be Sony's, read back after the write. Anything
  else (another value, an unmappable page) is never written and is logged `dsq=…refused(foreign)`.
- Put back at every Open Gate OFF (photo mode or Playback). Decided from the bytes in memory, so a branch left
  from an earlier ON is found and put back too. A failed apply puts it back as well.
- Takes effect at the next live-view layout: leave Playback to movie, or switch photo ↔ movie.
- **While Open Gate is ON, every 16:9 picture on the LCD/EVF uses the 3:2 window**, not only R726: a 30p or HD
  Record Setting, a 16:9 photo aspect, and maybe 16:9 playback would look stretched. Turn Open Gate OFF before
  using those. Sony's focus frames and icons are placed for the 16:9 picture and may sit slightly off.
- The 3:2 File Tag is unchanged. Its "4K 24p" check is still refreshed at every live-view layout by the libObj
  layout dispatcher hook, kept as a pass-through (it reads the setting, rewrites nothing); the two layout-message
  hooks are gone (2 hooks now, was 4).
- Cinema HUD (pack a13) reads the branch read-only and draws the guides in the 3:2 window when it is on. It also
  uses the measured 4:3 screen now (16:9 picture 640 × 360 from row 60; before: 640 × 405 from row 37).
- Log: the apply line ends `dsq=on:written(patched)`; OFF shows `dsq=written(stock)`; `hooks(...) layouts=N`.
- Offline: build checks the 12 context bytes are unique in av-cam; Unicorn 36 tests (apply / OFF / adopt / option
  Off / foreign value / movie and REC refusals / OFF in movie keeps it / layout hook replay and flag refresh / tag);
  upstream writer tests 68 run, 14 skipped, all OK.

## a4 / a5: LV Desqueeze and 3/2 File Tag (2026-12-20, replaced by a6)

**Camera run a4 (2026-12-20 19:52, pack a8, log `camera_logs/20261220_195213`):** applied from Playback (R726,
`final_rb=ok`), `hooks(on) dsq=1.185x tag=3:2 s4k24=1`.
- 3/2 File Tag: fired. Every 4K video track header went `w=0f000000 h=08700000 -> h=0a000000 r=00000000`
  (3840 × 2160 → 3840 × 2560, serializer returned 0); audio tracks (w = h = 0) unchanged. Three video headers in the
  log (the camera writes the header more than once per clip, or several clips; the log keeps the first 8 calls).
  The 30p switch was seen (`s4k24=0` in one layout line, then 1 again). Clips not yet checked on the Mac.
- LV Desqueeze: **did nothing.** All 12 logged layout messages had OBJRENDERER column **2** and aspect 0, and a4
  only rewrote column 1 (upstream's static guess "aspect 2 → column 1 = 16:9"; upstream never ran it on a camera).
- No OFF in the log (Open Gate was still ON when the logs were fetched).

**Camera run a5 (2026-12-20 20:09, pack a9, log `camera_logs/20261220_200919`, clip C0007):** applied from
Playback, `final_rb=ok`. Desqueeze: 10 layout messages, 8 rewritten to `MAN 0,27,640,426` (panel, EVF, and the
panel/EVF part of 4 all-output messages), 2 HDMI-only messages left stock; all had column 2. Tag: 3 video track
headers per clip, all → 2560. OFF from Playback: `restore ... restored=209 err=0`, `st=off`.
- `rerr=4` is not an error: `ObjAvbbcCmn::OsalSndMsg` (libBizFw +0x304EC) returns nothing (void; r0 is left over),
  and Sony's caller at libObj +0x254108 never reads it. The counter is only meaningful on the libBizFw path.
- Clips, checked on the Mac (tkhd parsed, ffprobe, full decode of C0007: 264 frames, no errors):

  | Clip | Run | Rate | tkhd display | ffprobe |
  |---|---|---|---|---|
  | C0004 | a4 | 23.976 | 3840 × 2560 | SAR 27:32, DAR 3:2 |
  | C0005 | a4 | 29.97 | 3840 × 2160 (stock) | SAR 1:1, DAR 16:9 |
  | C0006 | a4 | 23.976 | 3840 × 2560 | SAR 27:32, DAR 3:2 |
  | C0007 | a5 | 23.976 | 3840 × 2560 | SAR 27:32, DAR 3:2 |

  The 30p clip stayed 16:9, so the cached 4K 24p flag followed the setting change. Encoded size is 3840 × 2160 in
  every clip; only the display tag differs.

**a5 (pack a9):** the desqueeze rewrites column 2, the movie live view column seen on our camera, and nothing
else (photo columns stay stock). What column 2 means in other modes is not traced: upstream labels aspect 0 as 4:3,
so a photo Aspect Ratio of 4:3 *might* also be stretched while Open Gate is ON. The log now keeps the first 12
layout lines and then every change of column or decision (up to 32), so a photo ↔ movie switch shows which column
each mode uses.

MENU → MODS → **Open Gate 3:2 >** now opens a submenu: Mod Status, **LV Desqueeze** (1.185x 3:2 / Off) and
**3/2 File Tag** (On / Off). Both options default to on. Both act **only while R726 is applied and the Record
Setting reads XAVC S 4K 24p**; otherwise they do nothing. Neither writes camera memory or settings: they are four
code hooks in im.elf libraries, written by the loader at Mod Status ON and removed at OFF.

- **LV Desqueeze** (port of upstream LiveView Desqueeze 7M3, AlexAzarcoya97 prism-mods `baf5237`, 1.185x option
  only): the LCD and EVF show the live picture at 3:2 (taller, letterboxed left/right less) instead of squashed.
  Live-view layout messages for the panel / EVF with the 16:9 pin are sent as a copy with a 3:2 window
  (0, 27, 640, 426 in the 640×480 raster). HDMI keeps Sony's layout. Recordings are not changed (display path).
  - Takes effect at the next live-view layout, e.g. when you leave Playback or the menu. Changing the option
    while ON applies at the next layout too.
  - Upstream never ran it on a camera or in QEMU; our emulator tests cover the message rewrite only. a4 on our
    camera proved the hooks run and see every layout message, but rewrote none (column 1 vs 2, above).
  - After Open Gate OFF the screen returns to normal at the next layout (photo ↔ movie switch). If the EVF stays
    stretched, switch modes once or power-cycle.
  - Photo live view in 3:2 (the default) is not affected. Other photo aspect ratios are untested (see a5 above).
  - Cinema HUD guides and the False Color legend are drawn on the OSD and don't move with the taller picture.
- **3/2 File Tag** (port of the a6400 OpenGate v3 tkhd hook, AlphaPrism-dev prism-research `mods/opengate_v3`):
  the clip's track header says 3840 × 2560 display size (proxy 1280 × 720 → 1280 × 853.33), so players that read
  it show 3:2 without manual scaling. The encoded picture stays 3840 × 2160; only the display tag changes.
  - Same libmpr function as the a6400 (4.04: `+0x817914`, one caller, identical 12-byte prologue; width / height
    at desc+0x5C / +0x60, checked in the disassembly). The value is changed for one serializer call and put back.
  - The tag hook runs in the recorder's thread and calls nothing but the original function. It relies on a cached
    "4K 24p" flag, refreshed at Mod Status ON and at every live-view layout. Changing to 30p while ON should
    refresh it through the next layout, but that is not proven: check that a 30p clip keeps 16:9.
  - Premiere may ignore the tag; then keep using Scale Height 118.52.
- Not possible: true 3840 × 2560 encoding (over the encoder level's frame-size limit; upstream's attempt hung on
  "Recovering data") or 3240 × 2160 (less detail than now, and both processors' frame sizes would have to change).
- Offline: hook sites checked unique in the 4.04 libBizFw / libObj / libmpr (sha 5ae5eaf8 / 1117453a / 16b0260a);
  no load-time relocation touches a hook window; the pack builder rejects any byte overlap between hooks of all
  12 mods. Unicorn: 31 tests (20 earlier + 11 hook tests: prologue replays, register / stack balance, rewrite and
  pass-through cases, HDMI split, main / proxy tag, desc restored, OFF and cfg). Upstream writer tests: 68 run,
  14 skipped, all OK.
- Log (`/tmp_bt/mods/opengate_7m3.log`): `hooks(on|off|cfg)` lines with counters, the first 12 layout messages
  (`DSQ biz|obj ... -> MAN 0,27,640,426` or `-> stock`), the first 8 tkhd calls (`TKHD ... -> h=0a000000`).

## Menu

MENU → MODS → **Open Gate 3:2**: a plain ON/OFF switch (a3, 2026-12-20; a4 adds the submenu above). It always applies **R726 Full 3:2**
(99.9 % × 99.8 % of the 3:2 photo in upstream's test). The owner asked to drop the other upstream options, so
R731 / R739 / A3rL17 / Probe and the Sensor Mode item are gone from the public build (a2 and earlier had them).
- Turn it ON and OFF only from **Playback** (or a photo mode), never from the movie shooting screen: there it is
  refused, nothing is written, and an applied R726 stays on although the menu shows OFF (camera log 2026-12-20
  15:34). To remove it then: Playback → MENU → Open Gate ON (writes nothing) → OFF, or pull the battery.
- Guard 0x40, DFE log, PAL B and RC fit are fixed to safe values: Guard Off (the byte is only read and logged), DFE
  log Off, PAL refused, RC fit Auto. A developer build (`build_opengate_7m3.py --dev`) has the five upstream items.
  It is never packaged.

## What we changed from upstream

Every write, check, readback, rollback and restore rule is upstream's. Only these four things are new:
1. **Menu**: the one public item above (all settings are read through `og_cfgv()`).
2. **Gate before any write** (apply or restore):
   - Photo mode: im.elf holds its `/dev/stream` views of the photo screen layers. Camera log 2026-12-08: they
     are gone in movie mode.
   - **or Playback** (build a2): Sony's own `WrapperSettingUtil::isPlaybackOpen()` (viewUnified2, fingerprint-checked)
     says a playback view is open. This lets the dial stay on Movie. Not yet confirmed on the camera: that the
     movie view is stopped in Playback, and that returning to shooting reloads the patched settings.
   - Not recording: `isMovieRecording`, fingerprint-checked. If that check fails, it counts as recording.
   - For apply only: Record Setting must be XAVC S 4K at 24p, read through libbackup.
   - If any check fails, nothing is written.
3. **Lockouts**: if 6K 24p/30p or Face Track 120p is ON, or G+0x3c is not 0, apply is refused. These checks only
   read memory.
4. **Pro 422 Advanced coordination**:
   - Upstream refuses to write while any check area of another mode has changed. Two of those areas belong to
     upstream Mode B (not selectable here). They contain the 4K 24p and 4K 30p encoder rows that Pro 422 Advanced
     rewrites.
   - In those areas only, the 36 bytes in `og_coord.h` are compared as their stock value. Pro 422 Advanced owns and
     checks those bytes. Every other byte must still be stock.
   - Open Gate never writes those 36 bytes. `tools/opengate/gen_og_coord.py` generates the list and checks it
     against the 4.04 av-cam.bin.

## Offline checks (2026-12-20)

- Upstream generator, run on our 4.04 av-cam.bin, reproduces `og_avcam_sites.h` / `og_libmpr_sites.h` byte for
  byte (digest `95c68890281ff8ac`). All 1268 stock values match our firmware.
- Upstream source built with our toolchain gives exactly the published `OpenGate7M3.mod` (sha256 `2ce1ae47…`).
  Upstream's 68 mod tests (54 pass, 14 skipped as release-only) and 40 generator tests pass on it.
- **Our adapted source**, developer build: all 68 upstream tests pass (54 run, 14 ARM-release-only skipped).
- **Our ARM public build** (a2): 21/21 Unicorn tests pass (`test_opengate_7m3_unicorn.py`):
  - R726 / R731 / R739 / A3rL17 apply byte-exact and restore to stock; the guard byte is never written.
  - Refusals with nothing written: movie mode, recording, unknown `isMovieRecording`, wrong Record Setting,
    libbackup missing, 6K, Face Track 120p, G+0x3c.
  - With Pro 422 Advanced 4K rows changed: apply and restore work and leave those rows alone; a foreign byte next
    to them still refuses.
  - OFF in movie mode keeps the mode held; ON then OFF in photo mode removes it.
  - Playback (a2): apply and restore in Playback; refused in Playback while recording, when the playback function
    is not the 4.04 one, and in movie shooting.
  - a3: no submenu; any value in the old menu byte (including the old Probe index) applies R726; `og_cfg`
    writes nothing. 20 tests. (Probe is only in the developer build now; the a2 tests for it were removed.)
- Overlap report: `tools/opengate/og_footprints.py`. No byte written by two mods. No forbidden address in any
  table.

Not done yet: LiveView Desqueeze, the full compatibility docs, an Android APK. The 6K mod does not yet refuse ON
while Open Gate is ON, so **don't turn 6K on while Open Gate is on.**

## Rules while Open Gate is ON

- Apply and remove **only in a photo mode** (P/A/S/M) **or in Playback**. The mod refuses otherwise and logs why.
- Record **only XAVC S 4K 24p**. Don't switch to HD, 30p or 120p while it is ON. Don't turn on 6K 24p/30p or Face
  Track 120p.
- Pulling the battery always returns the camera to stock.
- After a power switch OFF/ON (a7, pack a14): press Playback once, then go back to movie, before recording. The mod
  puts back the values the power cycle reset (log `OG_FIX`). Older packs: Open Gate OFF and ON in Playback.

## Camera test 1 (Open Gate only; the owner runs every step)

(Tests 1 and 2 were run with the a2 menu: Sensor Mode and Probe no longer exist in a3.)

1. Pull the battery for 10 s. Power on.
2. Set NTSC, **Bluetooth Off**, **USB Mass Storage**.
3. In the movie settings, set File Format **XAVC S 4K** and Record Setting **24p 100M**.
4. **Baseline:** on a tripod, record 10 s stock 4K 24p in movie mode. Then take one 3:2 photo of the same scene in
   photo mode.
5. Plug in USB, unmount only Sony DSC Media (`diskutil list external`, `diskutil unmountDisk /dev/diskN`), then
   run:
   `cd ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom_opengate/experimental/opengate_update && sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom`
6. Unplug USB. Turn the mode dial to **P**. MENU → MODS → Open Gate 3:2 → Sensor Mode **Probe read-only** → ON,
   then OFF. Probe writes nothing.
7. Still in P: Sensor Mode **R726 Full 3:2** → ON.
8. Turn the dial to movie. The live view should show a taller, vertically squeezed picture. Record 10 s, then 1
   minute.
9. Turn the dial back to **P**. Open Gate → OFF.
10. Plug in USB, unmount as in step 5, then fetch the logs with the same command, using `--fetch-logs` instead of
    `--run`.
11. Pull the battery for 10 s.

Stop and pull the battery if the camera freezes, restarts, shows a recording or card error, or gets hot.

Credits: AlexAzarcoya97 (OpenGate7M3, R726), ivica00 / AlphaPrism contributors (bionz-x-research, prism-mods,
MLV2), ArcaneLantern (A7 III open-gate kit research). Upstream licences: `LICENSE-UPSTREAM-*.txt` (MIT).

## Camera test 2 (Playback route, dial stays on Movie; the owner runs every step)

1. Pull the battery for 10 s. Power on with the dial on **Movie**. NTSC, **Bluetooth Off**, **USB Mass Storage**,
   File Format **XAVC S 4K**, Record Setting **24p 100M**.
2. Plug in USB, unmount only Sony DSC Media, then run the `--run` command from camera test 1.
3. Unplug USB. Record a 10 s **stock** clip of a scene with straight lines or something round.
4. Press **Playback**, then **MENU** → MODS → Open Gate 3:2 → Sensor Mode **Probe read-only** → ON, then OFF.
5. Still in that menu: press Sensor Mode once (it moves to **R726 Full 3:2**) → ON. Leave the menu.
6. Press **Playback** again (or half-press the shutter) to go back to shooting. Record 10 s of the same scene.
7. **Playback** → **MENU** → MODS → Open Gate 3:2 → **OFF**.
8. Plug in USB, unmount, then run the `--fetch-logs` command. Leave the card mounted.
9. Pull the battery for 10 s.

## Camera results

**Test 1a (2026-12-20, log 20261220_145259):**
- R726 applied in P: 209 units / 409 bytes, readback OK, `guard_ro=40`.
- OFF in P restored all 209 units.
- Every later ON was Probe, which wrote nothing. No clip was recorded with R726 on.

**Test 1b (2026-12-20, log 20261220_145720):**
- R726 applied in P (same result).
- Clips C0011 (28 s) and C0012 (5.5 s): 3840×2160, 23.976p, about 100 Mb/s, 8-bit 4:2:0. Frame counts match the
  durations, so no frames were dropped. No wrap or line artifacts in the blurred bottom area (row-mean variation
  under 0.05 levels).
- Squeeze **not confirmed**: there is no stock clip of the same scene to compare, and nothing round is in shot.
- OFF was refused with `gate stills_views=0` (photo-mode views not found), so R726 stayed held until the battery
  pull. It is not known whether the dial was on P at that moment.

**Test 2, Playback route (2026-12-20, build a2, log 20261220_151510):** the dial stayed on Movie throughout.
- R726 ON from the Playback menu: applied, 209 units / 409 bytes, readback OK. OFF from Playback restored all
  209. Probe from Playback wrote nothing. A second R726 ON applied the same way.
- In Playback with MENU open, the gate read `stills_views=3 playback=open rec=no`: the photo screen layers also
  exist in Playback, and Sony's playback check agrees.
- Clips: C0014 stock, C0015 R726. Both are 4K 23.976p with no dropped frames; the scene was not moved between
  them. Against C0014, C0015 measures **0.845× vertically** (R726's expected squeeze is 0.84375) and 1.00×
  horizontally, centred within 2 px at 540-line scale. So R726 took effect after returning from Playback.
- The log ends with R726 still applied (no final OFF); a battery pull returns everything to stock.

**Test 3, Open Gate + Pro 422 Advanced (2026-12-20, log 20261220_151859):** no battery pull after test 2.
- R726 was still held from test 2; there were no new Open Gate writes. Pro 422 Advanced was turned ON after it
  with the default options (`p4a_opts 00232233`): 4K 24p **422 200M**, and HD 60p 194M+v7h, which logs
  `p4a_cycle 1`.
- Clip C0016: **High 4:2:2, yuv422p10le, 3840×2160, 23.976p, 200.4 Mb/s**, 28.5 s, 684 frames with even timing
  (no drops), PCM audio over the full length. No wrap or line artifacts at the bottom.
- The scene differs from the stock clip, so there is no A/B scale measurement. A faceted round ceiling lamp
  measures about 0.87 high-to-wide, close to R726's 0.84 squeeze (a round object would be about 1.0 in stock).
  Consistent with open gate, but not a strict proof.
- The log ends with both mods still on.
