# Own shutter / ISO / aperture readout: research notes (2026-12-23)

Goal: draw our own exposure readout on the LCD (for example `1/50  F2.8  ISO 800`, or a shutter angle like `180°`),
in our own style and place. Status: **offline research only.** Nothing is built.

## 1. Drawing: what we already have

- Cinema HUD and the False Color legend draw through Sony's GPU renderer:
  - They run inside `GraphicsEngine::postRender` (PRH1 hub), using `GraphicsContext3DOGL::fillRect`.
  - This is steady on the camera and never blinks when drawn in solid colours.
  - The legend draws 137–161 `fillRect` calls per frame on the camera without trouble.
- `src/cinema_common/cinema_draw.h` already holds a 5×7 font: A–Z, 0–9, `: - . /`.
  - Drawn at 2× (10×14 px) or 3× (15×21 px).
  - Each glyph row is merged into runs, so a line of about 18 characters costs about 150–250 rectangles.
  - Needed glyphs not there yet: `°` and a small `F`/`ISO` style if wanted.
- Leftover pixels: Sony does not clear its offscreen buffer every frame. That is the red-frame problem. Drawing the
  text on a **solid dark box** overwrites the old digits every time we draw, so no full-screen repaint is needed for
  value changes. Turning the readout off still needs the clean-up (`hud_pendfix` method or the 4-render repaint).

## 2. Reading the values: Sony's own getters (`viewUnified2.so`, FW 4.04)

The menu library reads camera settings through `CmnViewModelIfWrapper::getModelInfo("@M00B", <group>, ParamList*, 0)`,
then picks one value by ID. Several exported getters wrap exactly that. They take no arguments, read only, and run on
Sony's UI thread, the same thread as `postRender`.

| Value | Getter (exported) | Group / ID | Notes |
|---|---|---|---|
| Shutter numerator | `CmnViewModelWrpCameraShutter::getShutterSpeed()` @0x2e603d | 0x35 / 0x1b8 | e.g. 1 for 1/50 |
| Shutter denominator | `CmnViewModelWrpCameraShutter::getShutterSpeedDenom()` @0x2e608d | 0x35 / 0x1b9 | e.g. 50 |
| ISO setting (code) | local function @0x2dc27c (used by `CmnViewIsoUtil`) | 0x48 / 0x1f4 | 0/1 and 0x3a look like the AUTO codes |
| ISO code → number | `CmnViewIsoUtil::getISOtoInt(int)` @0x2dc429 | table in the library | mapping to confirm |
| ISO menu range | `CmnViewIsoUtil::getIsoMin()` / `getIsoMax()` @0x2dc325 / 0x2dc2d1 | 0x48 / 0x1f5, 0x1f6 | |
| Exposure comp. | `CmnViewModelWrpCameraExposureBias::getExposureBias()` @0x2ccf9d | 0x33 / 0x1ae | step: 0x1b1 |
| Exposure mode | `CmnViewModelWrpCameraExposureMode::getExposureModeActVal()` @0x3af961 | 0x0f / 0x12c | |
| Aperture | `CmnFnWrapper::GetApertureValue(ViewBaseProduct*)` @0x2d3ac9 reads data **0x15c** | product data call | value in 1/100 F (180 = F1.8); needs a `ViewBaseProduct*`, path not found yet |

Still open:
- **Auto ISO:** which value holds the ISO the camera actually chose. `WrapperIso::getIso` @0x394015 also reads IDs
  0x1f2 and 0x1f3.
- **Aperture:** a getter that needs no product pointer, or a safe way to get the pointer.
- **ISO numbers:** the exact code → ISO table.

The frame rate for a shutter angle comes from the Record Setting, which Open Gate already reads.

## 3. Things only the camera can answer

1. **Redraw rate:** our callback runs only when Sony redraws. That is 1.6–4.5 times a second while recording, and
   rarely on a still standby screen. Turning a dial makes Sony redraw its own readout, so ours should follow, but
   this needs checking.
2. **DISP "No Display Info":** does `postRender` still run? If yes, our readout can replace Sony's on a clean
   screen.
3. That the getters return the expected numbers when called from our callback.

## 4. Suggested plan

- Put it **inside Cinema HUD** as a submenu item, e.g. "Exposure Info: Off / Bottom / Top". No new mod slot is
  needed (12-mod limit); Cinema HUD has 4 of 8 items.
- Step 1: a test build that only **logs** the values from these getters about 4 times a second while you change
  shutter, ISO and aperture. No drawing. This settles units, the ISO table, auto ISO and the aperture path.
- Step 2: the drawing build.
  - Solid box plus 2× or 3× text, refreshed about 4 times a second, and always redrawn when Sony renders.
  - Options: shutter as speed or angle, and position.
- Step 3: camera test in Standard, S-Log3, Open Gate and with DISP "No Display Info".

## 5. Design drafts (2026-12-23)

`tools/cinema/gen_expo_design.py` draws previews at the LCD's 640x480 pixels. It uses our own stroke font
(no third-party font data) and counts the rectangles each design needs. Input: a raw 640x428 RGB frame.

The strip covers the bottom 52 rows, where Sony's exposure line sits. In Open Gate "LV Top" those rows are below
the picture; in normal 16:9 video they are inside the bottom black bar.

| Design | Look | Rectangles per draw |
|---|---|---|
| A cine bar | 4 labelled columns: SHUTTER / IRIS / ISO / EV | 775 |
| B clean line | big values only; auto ISO in amber | 680 |
| C inline | small labels before values; shutter as angle | 720 |
| D micro line | small values centred, dot separators | 389 |
| E split corners | shutter + iris left, ISO + EV right | 381 |
| F tiny units | right-aligned values, small grey ISO/EV units, shutter as angle | 386 |

Cost: the False Color legend's 137-161 rectangles per frame are the most tested on the camera. These smooth
round letters need about 5x that, which is untested. A font made only of straight strokes would need about
250. To confirm on the camera: Sony's line sits inside those 52 rows, and the drawing cost is acceptable.

## Built: design D in Cinema HUD (2026-12-23, not camera-tested)

Owner picked D. It is now Cinema HUD → Exposure Info (Off | On), in `src/cinema_hud/cinema_expo.inc.h`, with the
font table `src/cinema_hud/expo_font.h` (generated by `tools/cinema/gen_expo_font.py`). Merging each glyph's pixel
runs into rectangles brings the sample line down from 389 to 177 rectangles per draw. The seven getters above are in
the HUD's RLC1 table `hud_vu_api[1..7]`, each used only after its fingerprint matches. Raw values are logged when they
change, so the units can be confirmed on camera. Test pack: `experimental/expo_info/` (steps in its README).

## Layout H (2026-12-23, not camera-tested)

Owner picked layout H ("EV scale") from three original layouts G/H/I (no FX3-style tile grid). Built in
`cinema_expo.inc.h`: shutter + iris left, ISO right (16 px font, `EXF16_*`), a -3..+3 EV scale with an amber marker
and value (14 px). Short strips (Open Gate centred, 26 rows) fall back to the micro line. 223 rectangles in 16:9.

Not drawn yet: WB and the top bar (format, picture profile, battery). Candidate getters found by scanning every
`getModelInfo` call in viewUnified2.so 4.04 for its group and data IDs, then keeping the small no-argument getters
of the shutter getter's shape. The test pack logs them as probes (`hud_vu_api[8..14]`):

| Getter | Group / ID | Hint |
|---|---|---|
| +0x2b1db1 | 0x30 / 0x1bd | read by `ACT_PictureProfile` |
| +0x2b1d61 | 0x30 / 0x1bc | same group |
| +0x2b1905 | 0x16 / 0x158 | read by `ACT_IconFrameRate`; returns 3 if missing |
| +0x2b1811, +0x2b1863 | 0x16 / 0x154, 0x155 | same group |
| +0x2ae389 | 0x6f / 0x2fd | `ACT_IconBattery` reads 0x6f / 0x2a2 (a 0/1/2 state, not a level) |
| +0x2c86ad | 0x13 / 0x141 | `WrapperWhiteBalance::getWhiteBalance` reads 0x13 / 0x138 and 0x141 |

Left out: +0x436a01 (0x13 / 0x534) calls another Sony function when the value is 0 or 4, so it is not a pure getter.
`WrapperWhiteBalance::getWhiteBalance` itself needs a `ViewBaseProduct*`, so it can't be called from the HUD.

## Camera test a of layout H (2026-12-23 18:58) and build b

Owner-run, logs kept local (`experimental/expo_info/camera_logs/20261223_185802/`, git-ignored).

- All 14 getter fingerprints matched (`hud_exp_fp 00007ffe`).
- Shutter, ISO and ISO AUTO read correctly (numbers above in the pack README). Aperture `0x1b5` = 280 = F2.8 the
  whole test (owner left the lens there). `0x1b6`/`0x1b7` = 280/2200 are the lens range: Sony's movie code at
  viewUnified2 `+0x613980` reads them as a pair and `0x1b5` alone at `+0x613a64`.
- Exposure comp.: 1/3 EV steps, step value 2. The owner set the dial to ±3 and the strip showed ±2.0. This matches
  Sony's movie code at `+0x5ed688`, which stops the value at ±6 when the step mode is 2 (±4 when it is 3), so movie
  mode is limited to ±2.0 EV. `convertBiasValue` (`+0x2cd1e1`) converts stored values between ±15 thirds and ±10
  halves when the EV step setting changes.
- Probes: no usable data. Each change logged all five values, so the 400-line cap was reached during the exposure
  step.

Build b (`5bb5f06d…`): scale −2..+2 (owner's choice), one log line per changed value (compared with the previous
read; probes by a 16-bit fingerprint, since the state block had 4 bytes free). 42 emulator tests OK.

## Camera test b (2026-12-23 19:13)

Owner-run, logs local (`experimental/expo_info/camera_logs/20261223_191322/`). One line per changed value worked:
78 lines in all, nothing lost.

- Aperture `0x1b5` follows the lens: 280, 320, 350, 400, 450, 560, 630, 800, 900, 1000, 1100 (F2.8 … F11). Units
  F × 100 confirmed.
- Exposure comp.: −6 … +6 at the dial's ends; ±2.0 movie limit confirmed.
- WB probe `0x13/0x141` went 0x20 → 0x29 → 0x31 → 0x39. `WrapperWhiteBalance::getWhiteBalance` (`+0x406149`) shows
  what it is: the C.Temp setting in 100 K steps (it multiplies it by 100 for C.Temp mode). The WB **mode** is
  `0x13/0x138`; the same function maps it to Sony's 15-entry WB list: raw 1→1, 2→2, 4→3, 3→4, 9→5, 8→6, 5→7, 6→8,
  7→9, 0xa→10, 0x12→11, 0xe→12 (C.Temp, uses 0x141), 0xb/0xc/0xd→13/14/15 (Custom 1–3, temperature from
  `0x15/0x150`). That the 1–15 order is the menu order (AWB, Daylight, Shade, Cloudy, Incandescent, 4 × Fluor., Flash,
  Underwater, C.Temp, Custom 1–3) is an inference to confirm on the camera. Every reader of `0x138` in viewUnified2
  is a larger function that needs a Sony object, so there is no simple getter for it.
- Picture profile (`0x30/0x1bd`, `0x1bc`), frame rate (`0x16/0x158`), record setting (`0x16/0x154`, `0x155`) and
  `0x6f/0x2fd` stayed 0 although the owner changed Picture Profile and Record Setting: wrong IDs for this purpose.
- The getters all make the same calls: a `ParamList` constructor (PLT `0x15d230`), `CmnViewModelIfWrapper::
  getModelInfo(name, group, &list, 0)` (PLT `0x15dff0`), a find-by-ID (`+0x161815`) and a value read (`+0x16180d`,
  `node[0x10]`), then the destructor (PLT `0x15cb30`). A mod-side reader making these calls could read `0x138` and
  search the groups for the IDs that follow Picture Profile and Record Setting.

## Test c: model reader, WB label, settings scan (2026-12-23, not camera-tested)

Pack `experimental/expo_info/` (MLV2.TAR `0da51d76…`, CinemaHUD `5875fae7…`, 21664 B). Offline findings it relies on
(libObj ref base 0x062c0000, viewUnified2 ref base 0x1436c000, FW 4.04):

- **The settings query.** `CmnViewModelIfWrapper::getModelInfo(model, group, ParamList *, request)` at
  viewUnified2 +0x2db39b calls `CmnMRUtil::getInstance` and fills the list. It returns 0/1, and every Sony call site
  passes request = NULL. Model names: the string literals `"@M00B"` (camera settings: shutter, EV, aperture, ISO, WB),
  `"@M007"` (power state), `"model/POWER"`, `"model/CAMERA"`, plus two runtime names from
  `CmnModelAndTreeId::getInstance()` (+0x3de0d1): `getCurrentMovieModelId` (+0x3de2c9) and
  `getCurrentStillRecModelId` (+0x3de329).
- **libObj `ParamList`.** The ctor (+0x863aab) makes 5 words; word 0 → {begin, end, cap} of element pointers.
  `get(id, type)` (+0x863895) scans from the end, or uses lower_bound when the sorted byte (word 4 → byte) is set.
  Element: vtable, type +4, id +8, 0, value +0x10. Type 1 = int, 5 = byte, 6 = word. The dtor is +0x862e4d.
- **White balance.** `WrapperWhiteBalance::getWhiteBalance` reads `"@M00B"` group 0x13: id 0x138 = mode, id 0x141 =
  temperature / 100 K. It maps raw codes 1, 2, 4, 3, 9, 8, 5, 6, 7, 0x0a, 0x12 to its values 1–11, 0x0e to C.Temp.
  and 0x0b–0x0d to Custom 1–3. The labels assume its value order is the menu order; test c checks that.
- **Scan list.** 217 (model, group) pairs that viewUnified2 itself reads with request = NULL
  (`src/cinema_hud/expo_scan_slots.h`).
- **What test b's probes really read.** `WrapperImageSize` reads the still model's group 0x16, ids 0x151–0x158.
  So test b's "frame rate / record setting" probes were image size.

Safety design:
- All 18 parts are fingerprinted (`hud_exp_fp 0007fffe`).
- Every list is constructed and destructed by the mod.
- Elements are walked only after the camera confirms Sony's own `get()` returns an element of the walked array.
- No scan while recording.
- At most 12 writes per group per ON. Groups that change on 3 passes in a row are muted.
- The files are 16 × ~15 kB in `/tmp_bt/mods/`.

## Camera test c (2026-12-23 20:03)

Logs: `experimental/expo_info/camera_logs/20261223_200310/` (git-ignored).

- **All 18 parts match** (`hud_exp_fp 0007fffe`). The layout check passed (`hud_sc_walk 00010010`). The movie model is
  `@M0C7` and the still model is `@M00F`. The scan wrote 18 passes into 4 files (46 kB) and freed every list.
- **White balance works.** The owner saw the labels on the strip. Scrolling the WB menu logged raw codes 0x0b 0x0c
  0x0d 1 2 4 3 9 8 5 6 7 0x12 0x0e. That is Custom 1–3, then Auto, Daylight, Shade, Cloudy, Incandescent, Fluor.
  −1/0/+1/+2, Underwater, C.Temp., so Sony's value order is the menu order and the labels are right. Flash (0x0a)
  never appears in movie mode. C.Temp. 5700 K → 4500 K logged as 0x39 → 0x2d.
- **Picture profile = `"model/CAMERA"` group 0x4a, id 0x275.** It logged 0x0a → 0 → 8 → 0x0a during the owner's
  PP steps (PP10 → Off → PP8 → PP10). Group 0x49 holds the profile's settings as pairs, and they change with it.
  `"@M00B"` 0x48 id 0x1f5 (Sony's `getIsoMin`) went 0x14 → 0x0b → 0x14: the ISO floor is 800 with the profile and
  100 at Off.
- **Frame rate / record setting: not found.** No movie-model group changed except 0x0a ids 0x200/0x207, once, at
  ~290 s. Id 0x200 is read near `ViewMovieExpModeToInstance` (movie exposure mode), and focus distance (`"@M00B"`
  0x04 id 0x10a) changed at the same time.
- **Why the scan was slow.** In movie standby Sony redraws the screen only about 1.7 times a second (16–19 strips per
  10 s), so a full pass took ~22 s, not 4 s. Changes made 15 s apart landed on passes in a row, so the WB groups were
  muted.
- **Battery:** no power-model value changed.
- **Sony's record-quality, frame-rate and battery icons** (`ACT_IconMovieRecQuality`, `ACT_IconFrameRate`,
  `ACT_IconBattery`) don't call `getModelInfo` themselves. They update through the widget cache framework, so the
  offline route to their values is long.

## Test d (2026-12-23, not camera-tested)

Pack `experimental/expo_info/` (MLV2.TAR `32e0f44b…`, CinemaHUD `55c871f1…`, 22392 B).
- **PP label:** picture profile (`"model/CAMERA"` 0x4a id 0x275) drawn at the strip's top-left ('PP10', 'PP OFF',
  14 px) and after WB on the micro line. It is read with WB every third strip read, and independently of the
  `"@M00B"` name check.
- **Faster scan:** 16 groups per read with a 6 ms budget (test c: 6 groups took 2–5 ms), so a pass takes ~9 s at
  Sony's ~1.7 redraws/s. Pass lines carry the movie model name and camera time.
- **Camera steps:** Record Setting 24p → 30p → 60p → 120p → 24p and File Format 4K → HD, 30 s apart, from live view.

## Camera test d (2026-12-23 20:17)

Logs: `experimental/expo_info/camera_logs/20261223_201735/` (git-ignored).

- **PP label works:** `hud_exp_pp` went 10 → 0 → 10 → 9 → 8 as the owner used the PP key, and the strip followed.
  **But its place is wrong.** In the picked design H, PP sits in the **top bar** (12 px grey, left of the battery,
  with the recording format on the left; `tools/cinema/gen_expo_design.py design_h`), not at the strip's top-left.
  The top bar covers Sony's top icons, so it needs the format, frame rate and battery values before it can be drawn.
- **Faster scan:** passes took 2–8 s in live view and longer across menus. Draw cost: 322 rectangles, slowest draw
  3–6 ms. Strips per 10 s varied from 8 to 140.
- **Frame rate: still not found, for a fixable reason.** The scan muted the still-model group 0x6f in its first
  ~11 s. That group holds id 0x2a2, which Sony reads next to its `ACT_IconMovieRecQuality` code. It was muted because
  its ids 0x2a3/0x2a4 (type 2) are heap addresses that change on every read. The same happened to S54/Sd1/Sd3
  (type 6 addresses) and to B04/B07 (type 5 bytes whose upper 3 bytes are leftover memory).
  - Fix for the next scan: hash type 5 as its low byte only, and leave types 2, 3 and 6 (addresses) out of the hash.
    Still write them in the dumps.
- **The only movie-model change** was 0x0a id 0x207: 0 → 3 → 0, then muted, during the Record Setting steps.
- **Battery 21 % → 20 %:** no value in the unmuted groups followed it.

## Test e (2026-12-23, not camera-tested)

Pack `experimental/expo_info/` (MLV2.TAR `ff86aae9…`, CinemaHUD `80b82f81…`, 22260 B).
- PP no longer drawn (still read and logged): it belongs in design H's top bar.
- Scan change check: types 2/3/6 (addresses) left out of the hash, type 5 hashed by its low byte; dumps unchanged.
  Muted after 5 changed passes in a row (was 3).
- `gap <ms> t<time>` line on the first scan step 4 s or more after the last one (back from a menu, Playback or
  recording), so each setting change is time-stamped.
- Camera steps: Record Setting 24p → 30p → 60p → 120p → 24p and File Format 4K → HD from live view, 30 s apart,
  plus 3 min of live view for battery.

## Camera test e (2026-12-23 20:30) and offline follow-up

Logs: `experimental/expo_info/camera_logs/20261223_203034/` (git-ignored). The owner wasn't sure of the exact order
of steps. Battery went 24 % → 22 %. The owner plugged in USB without switching Exposure Info off, so the last pass
shows the movie groups empty and `hud_plane 0` (USB screen). That is expected.

- **The fixed change check worked.** Only one group was muted (`C59`, id 0x298, values 0x1a–0x1f, probably a
  temperature). There were 6 `gap` marks; 5 match `hud_busy` menu visits, and 1 is the PP key screen.
- **Record setting: movie model group 0x0a** (`@M0C7`):

  | id | seen | meaning (inferred) |
  |---|---|---|
  | 0x207 | 0 → 3 → 2 → 4 → 0, then 3 in 4K | frame rate: 0 = 60p, 2 = 30p, 3 = 24p, 4 = 120p (1 probably 60i) |
  | 0x200 | 0xa; 0xe at 120p and in 4K | bitrate class: 0xa = 50M, 0xe = 100M |
  | 0x206 | 0; 4 in 4K | image size: 0 = HD, 4 = 4K |
  | 0x258 | 1; 6 in 4K | file format (1 = XAVC S HD, 6 = XAVC S 4K?) |

  Evidence for the frame-rate values:
  - At 0x207 = 4, still group 0x35 id 0x1bd (slowest shutter) went 4 → 125, which is 120p's 1/125 limit.
  - Sony's code at viewUnified2 0x5ec772 starts a timer when 0x206 == 4 or 0x207 == 4 (4K or 120p).
  - Sony's code at 0x4a4e84 tests 0x206 == 4 && 0x207 == 2 (4K 30p, the A7 III's cropped 4K).
  - 3 = 24p fits the owner's stored 4K 24p setting.
  - The visual check is still to do: show the decoded label and compare it with Sony's own.
- **Battery: found in Sony's battery icon** (`ACT_IconBattery`, viewUnified2 0x5037d4). It reads:
  - `"@M007"` group 5 id 0x110 (power state; already scanned);
  - `"@M084"` group 1 id 0x101;
  - `"model/POWER"` group 0 (no request list): 0x100 (must be 2), 0x102 / 0x104 (bytes, non-zero), 0x105 (battery
    index), 0x103 (count/state, compared with 2 or 3);
  - then `"model/POWER"` group 1 **with a request list** {0x107 = battery index}, ids 0x108 (== 1), 0x10b (== 2),
    0x10c → its percent/label routine 0x503738.

  The scan never saw these, because they go through the wrapper at 0x2db19c (stack argument), which the scan's slot
  finder didn't include. Reading battery % needs Sony's request-list form: a new parameter element made by Sony's
  own helper, `ParamList::add`, then the query.

## Test f: design H top bar (2026-12-23, not camera-tested)

Build `be16c298…` (25872 B), pack `experimental/expo_info` MLV2.TAR `bc7fe88a…`. 54 emulator tests.

- **Top bar** over rows 0..pic_y-1, only when the picture starts at row 44 or lower (16:9 video and Open Gate with LV
  Desqueeze Off: row 60; not Open Gate Top (0) or Centred (26)), and only while the battery % reads. Black fill, 12 px
  grey stroke font (new `EXF12_*` size in `expo_font.h`, `gen_expo_font.py` size (12, 2.2), plus `%`):
  - left at x 16: `HD`/`4K` + `60P`/`60I`/`30P`/`24P`/`120P` from movie group 0x0a ids 0x206 / 0x207 (`-- --`
    otherwise);
  - right: `72%` at the right edge, a 22 × 11 battery outline with a 2 × 5 nub and a fill of round(18 · % / 100)
    px (at least 1), and `PP8` / `PP OFF` / `PP--` 22 px left of the battery (no PP label if the PP group is absent).
- **Record setting** read with WB (every third read): `hud_exp_rec` = 0x206 << 16 | 0x207 << 8 | 0x200 (0xff when
  0x200 is missing; ffffffff when the group or 0x206 / 0x207 is missing).
- **Battery** every sixth read (first read included), as `ACT_IconBattery` does it:
  - `"model/POWER"` group 0 without a request: 0x100 == 2, 0x102 and 0x104 (type 5, low byte) non-zero, 0x105 =
    index 1..4;
  - request list: `ParamList` ctor, then viewUnified2 +0x1617f4 (`new(0x14)` + +0x1617cc integer ctor with the
    word at src+0x10; the mod passes a 5-word template holding only the index), then libObj
    `ParamList::add(0x107, element)` at +0x863c03;
  - check that `get(0x107)` on the request list returns that same element. If not, `hud_exp_bbad` and no more
    battery reads this ON: the element isn't the mod's to free, so at most one 20-byte element leaks;
  - `getModelInfo("model/POWER", 1, &out, &req)`: 0x108 == 1, 0x10b == 2, 0x10c = % (≤ 100);
  - both lists destructed; the request list's destructor deletes its elements (libObj 0x862e4c → 0x862cf2 calls each
    element's deleting destructor at vtable+8 when the reference count reaches 0).
  - `hud_exp_bat` = index << 16 | % (ffff for not read).
- **Fingerprints:** three more (bits 19 `ParamList::add` 48 bytes, 20 clone 24 bytes, 21 integer ctor 32 bytes;
  the ctor is never called directly). `hud_exp_fp 003ffffe` = all 21 parts. Relocated words 31 (18 viewUnified2 +
  13 libObj).
- **Emulator:** clone and add stubs (add appends to the list's array and records ownership; the dtor deletes owned
  elements), request-list `getModelInfo` stub for `("model/POWER", 1, index)`. New tests 49–53: top bar contents,
  record labels and change timing, fails closed for every bad POWER answer and every fingerprint, refused element
  (one leak, no more reads), battery cadence, Open Gate Top / Centred without the bar.
- Open question for the camera: whether the bar hides Sony's recording counter while recording.

## Camera test f (2026-12-23 20:56)

Logs: `experimental/expo_info/camera_logs/20261223_205608/` (git-ignored). Owner: top bar showed `HD 24P`, `PP8`,
battery 22 %, "battery now showing and its exact".
- `hud_exp_fp 003ffffe`; no `hud_exp_bbad`. `hud_exp_bat` 0x16 → 0x15 → 0x14 (22 → 20 %).
- `hud_exp_rec`: `0000030a` → `0000020a` → `0004030e` → (`hud_plane 0`, plane back) `00ffff0a` → `0000000a` →
  `0004030e`. So 0x206 = 4 with 0x200 = 0x0e in 4K 24p, and 0x207 read 0xff once while the live view restarted after
  the format change. Holding the last good label while 0x207 is out of range would hide that.
- PP followed every key press. Red frame clean-up through Sony's pending count ran at the end of recording
  (`hud_clr 00000002`, `hud_clr_n 00000001`); Exposure Info Off likewise (`hud_exp_clr 00000002`).
- `hud_exp_cost` 0x187–0x18f rectangles, slowest 4–8 ms, one 26 ms window right after recording started.

## Test g: top info in Open Gate (2026-12-23, not camera-tested)

Owner picked "Top A" and "Centred A" from the Open Gate mockups. Build `9f0933d8…` (25968 B), pack MLV2.TAR
`f2617638…`.
- `EX_TOP_MIN` 44 → 26: the band above the picture now also holds the top info in Open Gate Centred (rows 0..25,
  text at row 9).
- Open Gate Top (picture from row 0): when the strip has layout H (52+ rows), the info is a 12 px row inside the
  strip at strip_y + 4 (432), left text at x 20 and the right group ending at x 622, lined up with the strip's
  shutter and WB. No extra fill. The strip's 16 px values start at row 450 and the amber EV value is in the middle,
  so nothing overlaps.
- Emulator test 53 now checks all three Open Gate layouts against the expected drawing, that nothing lands on the
  picture rows, and that the info goes away when the battery stops reading. 54 tests OK.

## Camera test g (2026-12-23 21:13)

Logs: `experimental/expo_info/camera_logs/20261223_211324/`. All placements as designed (`hud_area` 3 → 2 → 3 → 1,
120p with Desqueeze Off, back to 0). `hud_exp_rec 00ffff0a` once after every Open Gate switch (frame rate 0xff while
the live view restarts). Owner photos show Sony's own `STBY` / `0:00`, AF frame and card icon still drawn, and in
Centred Sony's exposure line half visible above our 26-row band. Owner asked to hide Sony's own icons.

## Hiding Sony's own live-view icons: research start (2026-12-23, offline)

- Sony's display debug dump in viewUnified2 (0x29a000–0x29f000; 345 named lines, each `bl getter` then `snprintf`
  with the name) lists display switches. Several read `FeatureManager::TARGET_SETS_val` (GOT slot 0x8eb5f4), the
  per-model feature table, not runtime state:
  - `MDT_0132_00_DISP_MODE()` 0x17a0d0 = byte +0x5b;
  - `MDT_0135_03_FnLOWER_BELT()` 0x2980f8 = +0x52; `IsDisplay_LowerBelt()` 0x298114 = +0x53;
  - `MDT_0030_01_ICON_DISPLAY()` 0x298ab4 = +0xd5; `MDT_7066_01_DISPLAY_STBY()` 0x29902c = +0x115.
  Changing one would change that feature for the whole camera (EVF, photo, playback too); its effect isn't known.
- Movie live-view layouts (`LG_viewmovierecpatch`, typeinfo names): LCD `ST_MOVR_INFO_ON_LR` (Display All Info),
  `ST_MOVR_INFO_OFF_LR` (No Disp. Info.), `ST_MOVR_HISTOGRAM_LR`, `ST_MOVR_LEVEL_LR`, `ST_MOVR_GRAPH_LR`; EVF
  `ST_MOVR_EVF_*`; plus `BOTTOM_ICONS` and the header layouts `CMN_M_REC_HEADER_MOVIENOINFO_LR` (`LG_master_camera`).
  So Sony's "No Disp. Info." for movie still has a header layout.
- The layouts are data-driven: vtables 0x8e1088 (INFO_OFF_LR) / 0x8e1138 (INFO_ON_LR), constructors 0x5d9c70 /
  0x5d9ca4 (vtable via GOT 0x8eae28 / 0x8e9d54, then the shared base 0x5d97fc). They differ only in three virtuals
  that return constants: INFO_OFF_LR returns 0x0203a024 (slots 9, 10) and 0xa8b46ab1 (slot 3). The children come
  from `/usr/share/app/viewmovierecpatch.uxc` (41716 B, "uxc" header, hashed names), not from code.
- Next: see what Sony's own No Disp. Info. leaves on the LCD (owner test, no patch), then target what is left.

## Sony's DISP modes on the LCD (owner photos, 2026-12-23, stock, Exposure Info off)

- **No Disp. Info.** still shows: movie-mode icon (M), card icon (slot 2, `----`), battery %, `STBY`/`REC` and the
  time (`0:00`), the exposure line `1/50  F2.8  ±0.0  ◎Tv  ISO AUTO`, the AF frame.
- **Level:** the same plus CH1/CH2 audio meters and the level gauge. **Histogram:** card, audio meters, STBY/time,
  exposure line and the histogram (no M, no battery). **Display All Info:** everything.
- So no Sony mode is clean: the owner wants the items our readout replaces hidden.

## How Sony hides a live-view item (offline, 2026-12-23)

- Each item is its own widget class (`ACT_*`, a `LayoutableWidgetBaseCustom` subclass; `ACT_X::cast(w)` compares
  `w->vfunc[0x190]()` with the class's type word). The display mode is a byte at widget `+0x21`;
  **mode 3 = hidden**: `ux::wgtsys::Widget::setMode(WidgetMode)` (libObj `+0x5e255c`) stores it and calls
  `gfxeng::Element::setVisible(node +0x30, mode != 3)`.
- Every mode change for these classes goes through that one function: the PLT `Widget::setMode` (Widget::WidgetMode
  overload, libObj `+0x5e29b8`) calls vtable `+0x18`, which in every class below is `+0x5e255c`. Sony's own update
  `LayoutableWidgetBaseCustom` `+0x144` (viewUnified2 `0x2daece`): mode = `vfunc[0x194]()` (display check) ?
  `getDefWidgetMode()` (`+0x180`) : 3, then `setMode`.
- First 12 bytes of `+0x5e255c` (reference `0x068a255c`): `b0b5c9b290f8213000af0446` (push / uxtb / ldrb / add r7 /
  mov: no PC-relative code). No other mod hooks it (Fn Tiles `0x063cdcc4`, `0x06ad5a7c`; Menu Touch `0x068a6dd8`,
  `0x068a6ee4`; Open Gate `0x06562da4`).
- Widget ID: `WidgetBase::getID()` = `this + 0x24`, one 32-bit word (`ID::operator==` compares one word).
  Parent: `Widget::getParent()` (libObj `+0x5e2809`).
- Movie layouts (`LG_viewmovierecpatch`) return a name-hash word from vtable slot 3 (e.g. `ST_MOVR_INFO_OFF_LR`
  0xa8b46ab1, `INFO_ON_LR` 0xc6aa2239, `HISTOGRAM_LR` 0xd1603563, `LEVEL_LR` 0x8b8467ec, `GRAPH_LR` 0xa763ef64;
  EVF ones differ: `ST_MOVR_EVF_INFO_OFF_LR` 0xea795de7 …) and a resource ID 0x0203a0xx from slots 9/10. Whether a
  layout's root widget carries the slot-3 word as its ID is not known yet (camera log needed).
- Item classes and vtables (viewUnified2, address point), found through each `cast`'s type word and checked against
  the RTTI result for `ACT_IconShutterSpeed`:

| On screen | Class | vtable |
|---|---|---|
| 1/50 | `ACT_IconShutterSpeed` | 0x8c75d8 |
| F2.8 | `ACT_IconIris` | 0x8bb120 |
| ±0.0 | `ACT_IconExposureCompensation` / `ACT_MeterEvDisplay` | 0x8b7bf0 / 0x8bd830 |
| ISO AUTO | `ACT_ISOSensitivity` | 0x8c7970 |
| ◎Tv | `ACT_IconJogDialGuide` / `ACT_IconTriDialGuide` | 0x8b2fa0 / 0x8aea70 |
| STBY / REC | `ACT_IconRecControl` | 0x8c5d18 |
| 0:00 | `ACT_LabelMovieRecTime` / `…WithTCUB` | 0x8c12a8 / 0x8c7410 |
| M | `ACT_IconExpModeMovie` | 0x8babd0 |
| battery | `ACT_IconBattery` / `_Rec` / `Level_C` | 0x8c3ef0 / 0x8b9308 / 0x8c6420 |
| card | `ACT_IconMediaMovieRec` / `RecordMedia` / `MediaDoubleSlot` / `MemCard` / `NoCard` / `RemainMediaWritingAnimation` | 0x8c6978 / 0x8b3168 / 0x8b0de8 / 0x8ada78 / 0x8b54e0 / 0x8bcbb8 |
| CH1/CH2 | `ACT_AudioLevelMeter` / `…5Ch` | 0x8cb238 / 0x8beb98 |

- Plan (not built): one loader hook on `Widget::setMode`. While Exposure Info and a new "Sony info: Hide" option are
  on, a mode change for one of these classes becomes mode 3, only for LCD movie live view (never in the viewfinder
  or photo mode); everything else runs Sony's code untouched. Widgets get their mode when Sony builds a layout, so
  the change shows after the next layout build (closing MENU, DISP); this needs the camera to confirm.

## Test h: Sony Info: Hide (2026-12-23, camera-tested: no effect on screen)

Built from the plan above, with these offline findings (viewUnified2 / libObj 4.04, extracted libraries):

- **Layout classes are not widgets.** The `LG_*` classes (slot-3 name hash) are `ux::wgtlay::LayoutConverter`
  subclasses (their vtable slots from `+0x2c` are `LayoutConverter::getSint8…`): layout descriptions, not nodes of
  the widget tree. So a widget's ancestors never carry a layout vtable, and the slot-3 hash can't tell LCD from EVF.
- **Widget IDs repeat across layouts.** In the UI resource files a widget record is `[class id u32][widget id u32]…`,
  and the same widget ID appears in several layouts (e.g. the shutter item `0xe740fe2e` in `FOOTER_INFO_LL`,
  `VERTICAL_CLASSICAL_AUTO_LR` and others). An item's own ID does not tell LCD from EVF either.
- **Which classes are used where** (WidgetClassInfo registrations in viewUnified2, matched to the class IDs in the UI
  resource files): `ACT_IconBattery` (0xa1977083), `ACT_IconMemCard`, `ACT_IconNoCard` and
  `ACT_RemainMediaWritingAnimation` appear only in playback / browser / network / still screens; `ACT_IconRecordMedia`,
  `ACT_IconMediaDoubleSlot`, `ACT_AudioLevelMeter5Ch` in none; `ACT_MeterEvDisplay` only in the tri-dial view. They
  are left out, so Playback is safe by class alone. The movie screens use `ACT_IconBattery_Rec` (0xf3800161),
  `ACT_IconBatteryLevel_C` (0xc9758b3f), `ACT_IconMediaMovieRec` (0x3c4d4703), `ACT_IconRecControl` (0x9b2bfae7, 12
  uses in `viewmovierecpatch`), `ACT_LabelMovieRecTime` (0x27129e1a).
- **The 14 classes** (vtable address points; in every one `+0x18` is the dynamic import of `Widget::setMode`, `+0x10c`
  `LayoutableWidgetBase::getDefWidgetMode`, `+0x144` 0x2daecf, `+0x194` 0x2daffb): shutter 0x8c75d8, iris 0x8bb120,
  exposure comp. 0x8b7bf0, ISO 0x8c7970, jog-dial guide 0x8b2fa0, tri-dial guide 0x8aea70, rec control 0x8c5d18,
  rec time 0x8c12a8, rec time with TC/UB 0x8c7410, movie exposure mode 0x8babd0, battery rec 0x8b9308, battery level
  0x8c6420, movie media 0x8c6978, audio meter 0x8cb238. They sit in the data segment (file offset = vaddr − 0x8000).
- **"Movie live view open" without arguments:** `CmnForUseMultipleViewStatus::getMovieModeStatus()` (`+0x2f37f4`)
  returns bit 11 of a view-status word (data 0xa85dd4 through GOT slot 0x8e8c88). Its unexported setter (`+0x2f3810`)
  is called only by `ViewMovieRecPatch`: with 1 at the start of its view-open function (`+0x5fc9dc`, before the
  layouts are built) and with 0 when it closes (`+0x603b00`). `getCurrentViewPbBase()` (`+0x2f35a8`) reads the same
  word: non-zero while a playback view is open. Both only read; 28 and 68 bytes are fingerprinted (code + literal
  pool).
- **Rejected:** `WrapperSettingUtil::isMovieMode(p)` (calls `getExposureMode`, a long chain through a product pointer,
  null-safety not shown); the mode dial (`getRecViewFromDial`, many sub-cases); `isEVFLineout` (`0x2d10d4`), which
  reads the menu setting, not the eye sensor. **No live EVF/LCD getter was found**, so the viewfinder is a camera
  question in test h.
- `Widget::getParent()` (`+0x5e2808`) calls a helper at `+0x5fb848` that only reads tree nodes (`this + 4`) and turns a
  node into its widget; 8 + 62 bytes fingerprinted. Used only to log up to 6 parent IDs per event.

The hook (`src/cinema_hud/cinema_sonyinfo.inc.h`, `cinema_hud_trampoline.S`): the loader writes a 12-byte jump at
`+0x5e255c`; `hud_setmode_entry` saves r0–r4/lr, calls `hud_setmode(widget, mode)`, puts the result in r1 and runs
Sony's 12 displaced bytes, then jumps to `+0x5e2568`. `hud_setmode` returns the mode unchanged unless all of: Sony
Info = Hide, Exposure Info = On, HUD ON, `hud_si_fp` bit 0, the vptr is one of the 14, our strip's getters are 4.04,
`getMovieModeStatus() != 0`, `getCurrentViewPbBase() == 0`; then it returns 3. Option bytes are checked first, and
Sony's getters run only for the 14 classes. No system call inside setMode.

## Camera test h result and test h2 (2026-12-23)

Camera test h (log `experimental/expo_info/camera_logs/20261223_221847/cinema_hud.log`): `hud_si_fp 00000003`; with
Hide on, every logged event was Sony mode 2 turned into 3, 136 in total, 0 kept. Owner: all Sony items stayed on the
LCD, their values still followed the dials, DISP changed nothing. So the items were drawn live while Sony's widget
record said "hidden".

Offline (libObj 4.04):

- `Widget::setMode` (+0x5e255c): `if mode == old return; +0x21 = mode; if mode: vfunc +0x48 (Widget::reset(mode != 3));
  tail Element::setVisible(this + 0x30, mode != 3)`. `Element::setVisible` (+0x5f6780) returns at once if the node's
  visible bit (node +4 flags bit 1) already matches; else sets it, then marks the screen dirty (+0x5e1340: GraphicsEngine
  +0x224 = 0). `Widget::reset` (+0x5e2bac) resets animation descriptors only.
- The overload `Widget::setMode(Widget::WidgetMode)` (+0x5e29b8, the one viewUnified2 imports) calls vtable +0x18, which
  for all 14 classes is the hooked function. A second setMode-like body at +0x5f7172 (sets the node bit directly) sits
  in an unnamed libObj vtable (+0x124bcc8), not in the 14 classes.
- +0x5e4818 sets visible on an object's elements at +0x20 and +0xa0 (with a full-redraw request); one caller
  (+0x5e4a66) and one vtable slot (+0x124aaac), both libObj-internal. Not traced further.
- Not proven which call re-showed the items. The likely reason is timing: our mode came during Sony's first setMode of
  each item, while Sony was still filling the item (+0x138 → +0x1a4 pictures and text).

Test h2 (build `4a3625b4…`): setMode only notes the item; `hud_step` (Sony's UI thread, right after a render, after the
scene is drawn) calls Sony's own setMode(item, 3) through `hud_setmode_orig` (no hook re-entry), at most 16 per step,
then the full-redraws-pending count. Show / Exposure Info Off / photo mode / Playback / HUD OFF: setMode(item, the mode
Sony asked). A second hook on `Widget::~Widget` D2 (+0x5e25f8, `_ZN2ux6wgtsys6WidgetD2Ev`) drops deleted items; its
prologue has two PC-relative loads (`ldr r3,[pc,#0x24]` = 0x00c88852, `ldr r2,[pc,#0x24]` = 0x6a64, `add r3,pc`
= libObj's GOT, DT_PLTGOT +0x126ae58), replayed in `hud_wdtor_entry` with the GOT as a relocated word (runtime
0x0752ae58). Before each call the item's vtable and widget ID (+0x24) are checked again. If items still stay on screen,
`hud_si` says whether Sony's visible bit went 1 → 0 at our call, and `hud_si_r` / `hud_si_rv` say whether something set
the mode or the visible bit back afterwards.

## Camera test h2 result and test h3 (2026-12-23)

- **h2 (build `4a3625b4…`, after a battery pull):** the hiding works. Every hide: Sony's mode 2 → 3 and the element's
  visible bit 1 → 0, no reverts, nothing shown again by Sony. Classes hidden: shutter, F, EV, ISO, tri-dial guide, both
  rec-time labels, movie exposure-mode icon, rec battery, audio meter. STBY/REC control, battery level bars, movie card
  icon and jog-dial guide were never set up through setMode on that screen. Owner: the EVF went clean; on the LCD
  only the audio meters went; WB, AF-C, focus area, PP / STD, DRO, card remaining and the record format stayed (also in
  Open Gate). Our strip drew over a clip playing in Playback.
- **Where the LCD icons come from:** Sony's shooting layouts are `usr/share/app/master_camera.uxc` (98 `ACT_` widget
  classes by class ID; `viewmovierecpatch.uxc` only adds STBY/REC, rec time, markers and a few warnings). Class IDs come
  from viewUnified2's WidgetClassInfo registrations (the `…Converter` factories), vtables from the type-info names.
- **h3:** 34 status classes of `master_camera.uxc` added (48 in all; list and order in `cinema_hud_trampoline.S`
  `hud_si_vt`). All 48 have the same slots: +0x18 `Widget::setMode` (import), +0x48 `Widget::reset`, +0x10c
  `LayoutableWidgetBase::getDefWidgetMode`. Left out: warnings (`IconCautionTemp`, `IconCautionDb`,
  `IconCameraShakeWarning`, `IconCautionSteady`, `IconSteadyShotError`, `MemoryCardCaution`), focus frames / tracking,
  MF / zoom bars, histogram, grid / markers / centre guide, the `ManageShootingInfo` container, photo-only items.
  Table 128 items, 16 logged events, class masks `hud_si_cs/cs2/ch/ch2`. The packer relocates words only in data runs
  of ≤ 256 bytes between code, so the 192-byte list sits after the hook entries, not with the API tables.
- **Playback gate:** movie playback leaves the plane see-through, so the busy check doesn't stop us. hud_step now asks
  `getCurrentViewPbBase()` (playback open → no guides, no strip) and `getMovieModeStatus()` (strip only in the movie
  rec view); log `hud_allow`. Only with the 4.04 fingerprints (si_ok bit 0); otherwise as before.

## Camera test h3 result and test h4 (2026-12-23)

- **h3 (build `104e3907…`, after a battery pull, log `experimental/expo_info/camera_logs/20261223_232632`):** the EVF
  went clean; on the LCD only the audio meters went and Sony's shutter value still followed the dial. Classes seen
  through setMode: 0, 1, 2, 3, 5, 7, 8, 9, 10, 11, 13, 24, 25, 27, 29, 30, 31, 36, 39, 42, 45; classes 14–23 (WB,
  focus, AF area, metering, colour mode, DRO, remain, rec quality, frame rate, movie audio) never. 18–19 items per
  screen. So the LCD's shooting-screen items are built before the mod loads and are not passed through
  `Widget::setMode` again (the EVF screen is rebuilt when the eye sensor switches, so its items are seen).
- **Sony's tree accessors (libObj 4.04, all plain reads):** `Widget::getParent` +0x5e2809, `getPrevSibling`
  +0x5e283f, `getNextSibling` +0x5e2849, `getFirstChild` +0x5e2879. Each works on the widget's tree node at
  `this + 4` and returns the node's owner `[node + 0x18]`: previous / next sibling nodes through +0x5fb866 /
  +0x5fb87c → +0x826f5a / +0x826e9e → link words `[+4] & ~3` / `[+0]` (minus 4); first child through +0x826e76: the
  node's virtual +0xc (node vtable libObj +0x124b940, slot +0xc = +0x5f28d7 `adds r0, #0x10`, the child list head),
  then +0x82f3c0 `[head] & ~3`, minus 4. No locks, no writes, no allocation.
- **Object sizes:** the WidgetBase constructor (+0x5fb6e4) has three callers: `Widget::Widget` (two, size ≥ 0x13c:
  it writes +0x138) and one larger class at +0x5f72a8 (members up to +0x1cc). So reading +0x21 (mode), +0x24 (ID)
  and +0x38 (element flags) stays inside any object found in the tree.
- **h4:** `si_walk` (cinema_sonyinfo.inc.h), once a second in hud_step while Hide applies, only with all tree
  fingerprints matching (si_ok bit 2: 80 bytes over the three accessors, 44 / 56 / 28 / 50 / 14 bytes of the node
  helpers). From each tracked item: getParent up to the top (≤ 32), getPrevSibling to the first top (≤ 96 steps),
  then depth-first with getFirstChild / getNextSibling over that top list (≤ 1024 items, ≤ 24 levels, ≤ 4 lists).
  Items of the 48 classes not in mode 3 are tracked exactly like the hook's (mode when found = the mode Show gives
  back) and hidden by si_apply. Census: an open-addressing table of 128 slots (vtable → items, visible), up to 96
  classes, logged the first 4 times it changes (`hud_st_w/r/ms`, `hud_st` or `hud_stx`/`hud_stn`, `hud_st_a/b/mx`).
  Emulator cost: about 150–260 Thumb instructions per item plus Sony's accessors; 1024 items ≈ 0.3 M instructions.

## Camera test h4 result and test h5 (2026-12-24)

- **h4 (build `a1c22053…`, log `experimental/expo_info/camera_logs/20261223_235053`):** `hud_si_fp 7`, walks of
  1–2 ms, always stopped at 1024 items with the census full (96 kinds). The walk added 27 items; every item of the 48
  classes it met went off screen. Still drawn per the census after the hide: `ACT_PictureProfile`,
  `ACT_IconArtFilter`, `ACT_IconRemoteControl`, `ACT_IconMediaMovieDualRec`, `ACT_LabelMovieRemainRelayRec`,
  `ACT_IconAfPoint`, `ACT_IconSmileShutter`, `ACT_IconMovieFileFormat`, `ACT_IconCautionSteady` (one item each), plus
  `PAS_` parts (children of `ACT_` items: their own visible bit says nothing when a parent is hidden). Owner photo:
  PP8, brush OFF, remote, card, `[face] AF ON`, a SteadyShot icon and a 0:00 left. 572 items are one class outside
  viewUnified2 (libObj; this boot's libObj place unknown, so unnamed).
- **Slots:** all 24 candidates checked have viewUnified2 relocations `Widget::setMode` at +0x18, `Widget::reset` at
  +0x48 and `LayoutableWidgetBase::getDefWidgetMode` at +0x10c, like the 48. `ACT_IconSelfCheck` and
  `PAS_IconRosarioEx` left out (meaning unknown / a part).
- **Pruning:** the only WidgetBase constructor callers are in libObj (Widget's, and one unexported class), so every
  viewUnified2 class in the tree is a Widget (Element at +0x30, flags at +0x38, bit 1 = visible). Its vtable lies
  in viewUnified2's rw segment (4.04 offsets 0x851000..0xa62000). h5 does not enter such an item when its visible
  bit is 0; items of other libraries are always entered.
- **h5:** 70 classes (`hud_si_vt` 48 + `hud_si_vt2` 22, two data runs under the packer's 256-byte limit), a class
  hash (128 slots) built in `si_on` and used by the setMode hook and the walk, three-word masks, census by effective
  visibility in a 256-slot hash (≤ 160 kinds), 2048 items / 32 levels, `hud_st_p`, `hud_si_ob`. 116 relocated words
  (90 viewUnified2, 26 libObj). 73 emulator tests.

## Camera test h5 result and test h6 (2026-12-24)

- **h5 (build `1ec5d88b…`, log `experimental/expo_info/camera_logs/20261224_005658`):** pruned walks of 141–307 items
  (93–127 subtrees skipped), 0–1 ms, never cut short. After the hide none of the 70 classes is visible; owner: only a
  0:00 left. Still drawn (effective visibility): containers plus 2 PAS_Icon, 2 GEN_Icon (libObj +0x121e848), 2
  GEN_Label (libObj +0x121d5d0), 1 PAS_LabelCustom, 1 PAS_LabelFixedFont, 1 GEN_Button, 1 PAS_TouchPosition.
  `hud_si_ob` gives libObj's place, so libObj vtables are now named (typeinfo at vptr−4).
- PAS_LabelFixedFont / PAS_LabelCustom / PAS_Icon derive from LayoutableWidgetBaseCustom (same Widget slots).
  GEN_Label::getText (libObj +0x10d24f) returns a resource ID (TextSprite at +0x16c), not the text, so it can't name
  the 0:00. PAS_LabelFixedFont also appears in viewFnMenu.uxc, so hiding the class blindly is not safe.
- DISP flash: census 4 (a new screen) had every status item visible again before the walk hid it; walks ran once a
  second. **h6:** a walk at every hud_step (200 ms back-off only after a walk of ≥ 4 ms), 64 hides per step, walks
  keep hiding while a census is logged (counting paused), census only for settled walks (6 max, 500 ms apart), then
  up to 16 effectively visible non-container items with widget ID and parent chain (`hud_sv*`). 74 emulator tests.

## Camera test h6 result and test h7 (2026-12-24)

Camera h6 (log `experimental/expo_info/camera_logs/20261224_011625/cinema_hud.log`, fresh): walks at every step took
at most 1 ms; DISP now hides almost at once. All six settled censuses list one PAS_LabelFixedFont (viewUnified2 vtable
0x8d0eb0) still drawn, its parent a libObj LayoutMaster (+0x1248268) and grandparent a WidgetNode (+0x121d200); the
owner saw only a 0:00, bottom left in Open Gate Top and Centred, gone while recording. Its widget ID changes with each
screen rebuild. While recording with everything hidden, Sony rendered 5 times in 10 s (`hud_pr_rec 00050005`, both
recordings), against 26–127 renders in 10 s in earlier logs with Sony's items shown.

h7 (Cinema HUD `2304fe79…`, pack MLV2.TAR `a2d2aaa9…`, not camera-tested):

- **0:00 by place** (`st_label`, kind index SI_LBL = 70): during the walk, a PAS_LabelFixedFont drawn with a
  LayoutMaster parent and WidgetNode grandparent is a candidate. PAS_LabelFixedFont is also used 4 times in
  viewFnMenu.uxc, so it is tracked only when it is the only candidate in the walk, has stayed 2 walks and 250 ms,
  and `overlay_busy` stayed 0 meanwhile; then si_apply hides it with Sony's setMode(3) and Show / OFF give it back.
  The setMode hook keeps a tracked label hidden but never adds labels. PAS_LabelFixedFont's vtable has the same
  Widget::setMode (+0x18), reset (+0x48) and getDefWidgetMode (+0x10c) slots as the 70 kinds (relocations checked).
- **Rec timer** (owner's picks: top bar centre; grey `STBY 0:00:00` in standby): red 8 x 8 dot + H:MM:SS white
  while recording, from the step that sees isMovieRecording go 1 (4 Hz query, so up to ~0.25–0.5 s late). Band
  layouts: centred; Open Gate Top: 16 px after the record label (ends left of the EV label even at -2.0 EV with
  `HD 120P`). ':' added to the stroke font.
- **Repaint while recording:** the HUD draws only at Sony's renders, so with Hide on the setMode hook (Sony's UI
  thread, outside our render) calls the full-redraw request (libObj +0x5e1320) when the second on screen is stale,
  at most every 400 ms. Offline, no setMode call site in viewUnified2 sits in the rec-time label's per-second code
  (ACT_LabelMovieRecTime +0x140 → 0x4fc7ca only builds ParamLists), so this may not fire every second; `hud_tm`
  (requests, setMode calls while recording), `hud_tm_d` (draws, longest gap) and `hud_tm_s` measure it.
- BSS +64 bytes (TM_BYTES, after the tree walk state); the hook reads the clock only while recording with
  Exposure Info and Hide on. Emulator: 76 tests (new test_80 timer and repaint requests, test_81 the 0:00 rule).

## Camera test h7 result and test h8 (2026-12-24)

Camera h7 (log `experimental/expo_info/camera_logs/20261224_015053/cinema_hud.log`, fresh, `hud_si_fp 00000007`):
a 0:00 still on screen; our timer stayed `STBY 0:00:00`; everything else stayed hidden through DISP.

- **The label h7 hid** (`hud_si_l 00033eab`) is a PAS_LabelFixedFont in Sony's TC/UB group: its parent's children
  were PAS_TcubCtrl (`0x8dc1f0`), ACT_LabelMovieStanbyWithTCUB (`0x8ad8b0`, class 25), ACT_LabelMovieRecTimeWithTCUB
  (`0x8c7410`, class 8) and the label. Every census after the hide: no PAS_LabelFixedFont on screen, but one
  **PAS_LabelCustom** (vtable `0x8d68d0`; IDs 3e09, then 4288 / 46bb on later screens) right on a libObj LayoutMaster
  under a WidgetNode, beside PAS_Icon (3e02, 3e44 while recording) and PAS_TouchPosition (3e3b). It is the likeliest
  remaining 0:00, not proven: no positions were logged.
- **The timer drew but was not shown.** Recording 1: `hud_tm 0003003b`, `hud_tm_d 000b2452` (11 draws, longest gap
  9298 ms), `hud_tm_s 0b`, `hud_pr_rec 00070007`. Recording 2: `hud_tm 0002003d`, `hud_tm_d 0008720d` (8 draws,
  29197 ms), `hud_tm_s 1f`, `hud_pr_rec 00050005`.
- **Why (offline, libObj 4.04):** GraphicsEngine render (entry +0x5e8490, called indirectly, no symbol) tests
  [this+0x232]; if 0 it reads Sony's "full redraws pending" count (+0x60de74): not 0 → the whole screen marked dirty
  (0x805820 / 0x829b4a) and the count decremented (+0x60de8c), else +0x5e1352. Then +0x8297c6 tests the dirty ring:
  empty → +0x60dfd8, nothing drawn or presented; else the 640×480 check, the dirty union rect (+0x829d86) passed to
  +0x60df38 as the presented region, draw (+0x60e050, postRender inside) and present (+0x60de18). So our drawing
  reaches the LCD only inside Sony's own dirty area or at a whole-screen repaint; `set_scissor(0,0,640,480)` in our
  callback does not widen it. h7's setMode-hook request (`hud_obj_api[7]` = +0x5e1320) only sets ResourceUpdater
  state (+0x224, read by +0x5e1352), which no render reads.

Test h8 (`CinemaHUD.mod` `769673935fb29c9c…`, 40300 B, 3 hooks; pack MLV2.TAR `4b068a6579f156b4…`):

- **Third loader hook on render's entry**, `0x068a8490:b0b5044682b000af25f0e0fc` (`push {r4,r5,r7,lr}; mov r4,r0;
  sub sp,#8; add r7,sp,#0; bl +0x60de5c`). `hud_render_entry` saves r0–r4/lr, calls `hud_render_hook()`, restores,
  replays the 12 bytes with the call made absolute (`ldr.w ip, =+0x60de5c|1; blx ip`, relocated word) and returns to
  +0x5e849c (relocated word). +0x60de5c loads a function pointer from a table (+0xc) and calls it if set; ip is scratch
  there and at +0x5e849c.
- `hud_render_hook()` (Sony's UI thread, before render reads the count; no log, no file): only with the HUD ON, magic
  set and the count's reader fingerprinted (`s->pend`). It sets the count to 1 (if 0) when (bit 0) the HUD's drawing
  signature (FNV-1a over every `gpu_fill_rect` x / y / w / h / colour of one postRender) differs from the one at the
  last whole-screen repaint, (bit 1) recording with the timer drawn and its second stale, or (bit 2) Hide applies
  (set by hud_step: plane present, not busy, `si_wanted`) and no hud_step for 500 ms. At most one every 150 ms; the
  clock is read only when one of the three can apply. A drawing made during a whole-screen repaint (count not 0
  after the hook) counts as shown, so a changed drawing costs one repaint, not two.
- Logged in pr_log's 10 s window: `hud_rh` = calls << 16 | repaints asked (≤255) << 8 | reasons; per recording
  `hud_tm_f` = repaints asked for the timer. BSS +64 (RH_BYTES, after TM).
- Our timer is drawn only with Sony Info: Hide (Show leaves Sony's own on screen).
- The 0:00 rule has a second kind, PAS_LabelCustom (`SI_LBL2`, class bit 7 of word 3), same place test and guards
  (only candidate, 2 walks and 250 ms, not busy), own candidate state and log lines (`hud_si_m`, `_m2`, `_mp`, `_mq`).
- Positions: `st_pos()` = whole part of the Element's world position floats (widget +0x5c / +0x60), x << 16 | y,
  integer bit work only; size words raw (widget +0x88 / +0x8c, Element +0x58 / +0x5c; int or float not settled).
  Each hidden label: `_lx` / `_ls` / `_lt` (`_mx` / `_ms` / `_mt`); each census item: `hud_svx` / `hud_svs` /
  `hud_svt`. 13 census items (was 16) so the tree state still fits 3264 bytes; 3 items logged per step.
- Emulator: 78 tests. New: test_82 (render hook: changed drawing, timer second, heartbeat, 150 ms limit, log window,
  busy plane, Show, OFF, no count reader), test_83 (PAS_LabelCustom rule). The harness now runs render's entry through
  the loader's jump and checks Sony's registers, stack and the +0x60de5c call after the replay; widgets are 0x140
  bytes.

## Camera test h8 result (2026-12-24 02:57)

- Owner, after a battery pull: Sony's own items all gone, only our UI shows; our timer counts one second at a time;
  DISP still flashes Sony's screen briefly. Frame Blink not tested. Logs `experimental/expo_info/camera_logs/
  20261224_025750` (private).
- The launcher's new old-pack check ran first (no receipt on both path forms, 0x10000006), then the load.
- Timer: longest gap between timer draws 547 to 599 ms in 4 recordings (h7: about 6 s); one repaint asked per second
  (`hud_tm_f` = seconds). Confirms the h7 diagnosis: Sony presents only its dirty area unless the "full redraws
  pending" count is set, and setting it from the render entry gets our drawing onto the LCD.
- 0:00: PAS_LabelFixedFont (73, 391) 100 x 32 was already hidden in h7; its pixels stayed because nothing repainted
  there. PAS_LabelCustom (489, 120) 90 x 36 is hidden too.
- Census items still flagged visible but blank on screen: PAS_Icon (491, 86) 12 x 24 and (444, 36) 75 x 40.
- Left: the brief DISP flash (Sony draws its new layout before our setMode hook hides it), Frame Blink check.

## Test h9: hide before Sony draws (2026-12-24)

- **Why the DISP flash (h8 log):** each DISP press rebuilds the screen. `hud_si_t` drops to 0–3 (the destructor hook
  forgets the old items) and climbs back to ~0x25 mostly through the setMode hook; the walk adds only 2 per screen
  (`hud_st_a` +2: the two 0:00 labels). So the hook saw the new items in time, but `hud_step` runs from postRender,
  i.e. after the render that drew them (and at most every 50 ms). The labels waited 2 walks + 250 ms on each screen.
- **Render order (libObj +0x5e8490):** hook → +0x60de5c → +0x6121b8 (a GraphicsSystem virtual, no widget work) →
  [this+0x232] / pending count → dirty test (+0x805820(this+0x74) → +0x8297c6) → draw (+0x60e050, postRender) →
  present. Sony's widget changes come from its event handling before render, so at the hook the new screen is built.
- **si_pre (render entry):** runs only when `si->fresh` (set by the setMode hook when it records a new item, and by the
  destructor hook when it forgets a tracked one; cleared by si_pre and by hud_step, which handles the same items).
  Then, if `si_wanted` (Sony Info Hide, Exposure Info On, 4.04 getters, movie rec view, no playback): `si_walk(quiet)`
  (no census, no log line, labels only through `st_lbl_fast`) and `si_apply` (Sony's own setMode(3), then the
  pending count). No new hook or Sony address (118 relocations, 28 libObj).
- **st_lbl_fast:** a label of kind kd at exactly `lbl_pos` / `lbl_sw` / `lbl_sh` (remembered when the full rule hid one)
  and still the only candidate with `busy` 0 is tracked at once. Also used by hud_step's walk.
- **Re-hide:** an item we hid that is visible again with mode still 3 gets setMode(asked) then setMode(3) (Sony's
  setMode returns at once on 3 -> 3), once per item; `hud_si_rh`.
- Census: 12 items (was 13) so the new label fields fit ST_BYTES. `hud_rh_p` = passes << 16 | items hidden per 10 s.
- Emulator: 80 tests. New test_84 (a rebuilt screen hidden at the render entry with hud_step not run, one quiet walk,
  nothing when nothing is new, Show, no count reader) and test_85 (the 0:00 at its place at once; another place by
  the full rule, which then remembers it; never with a menu on the plane). test_71 / test_81 updated.
- Build: `CinemaHUD.mod` `8ebde067d02e5892…` (41236 B, 3 hooks); pack MLV2.TAR `feb16a0f358111e3…`. Not camera-tested.

## Camera test h9 result (2026-12-24 03:28)

- Owner: no flash at all at DISP (all four screens, twice round); Frame Blink blinks for the whole recording. Returns
  from MENU / Fn / Playback / mode dial not watched. Logs `experimental/expo_info/camera_logs/20261224_032851`.
- `hud_rh_p`: 26 passes, 195 of the session's 224 hides done at the render entry (the rest: Hide switched on in the
  menu, and the labels' first careful hide). `hud_si_lf 000a000a`: 10 + 10 labels hidden at once. No re-hide
  (`hud_si_rh` absent). Longest walk 2 ms; draw cost at most 22 ms.
- Frame Blink: `hud_clr_n` 12 / 10 / 10 in 12 / 11 / 12 s recordings, so the frame-off steps reached the LCD all the
  way through (the h8 render hook's whole-screen repaints; camera h7 had "blinks 3 times, then stays").

## h10: settings scan removed (2026-12-24, offline, not camera-tested)

Owner: "okay go" (remove the scan). The test c-f settings scan (`ex_scan_*`, `expo_scan_slots.h`, the `hud_sc_walk`
layout check, 1120 bytes of BSS) is gone from Cinema HUD: the top bar reads its five groups directly ("@M00B" 0x13,
"model/CAMERA" 0x4a, the movie model 0x0a, "model/POWER" 0 and 1). CinemaHUD.mod `572a0a51` (37628 B, BSS 5968),
77 emulator tests (new test 44: no scan file, no scan line, only those five groups). Test pack
`experimental/hud_noscan` = v6 with only this module changed; its steps also ask for the return-flash check
(MENU / Fn / Playback with Sony Info: Hide) that h9 did not cover.
Camera result 2026-12-24 13:04: owner "its good"; logs show no scan files or lines and every value following the
owner's changes.

## h11: the EV scale follows Sony's meter (2026-12-24, offline, not camera-tested)

Owner (after h10): the EV scale should respond to the exposure like Sony's own metering, not only to the exposure comp
dial. Sony's live-view exposure icon (ACT_IconExposureCompensation, viewUnified2 4.04) reads "@M00B" group 0x2f:
- +0x515844 reads ids 0x19d, 0x19f, 0x1a0; +0x5158e4 turns them into a "gap": 0x19d == 1 -> none; step 0x1a0 = 1
  (1/3 EV): 0x19f = +-7 -> gap 1 / 2, beyond -> 4 / 3, -6..+6 -> 0; step 2 (1/2 EV): the same at +-5, -4..+4 in range;
- +0x515c0c: 0x19d == 0 -> the icon shows the meter 0x19f (range -6..+6 or -4..+4, clamped; out of range ->
  blink 0x271 through +0x569cf8); 0x19d == 1 -> another label; else hidden.
- Other ids the icon reads, for reference: 0x287 (group 0x51) = EV step setting (CmnViewModelWrpCameraEvStep), 0x1b8 =
  shutter, 0x1aa = flash mode, 0x22a = external strobe, 0x288 (group 0x52) = a blink condition.
Cinema HUD h11 reads group 0x2f at every value read (100 ms) with the same model reader: meter shown when 0x19d == 0 and
the step is 1 or 2; the marker at 15 px per 1/3 EV (22.5 per 1/2), clamped to +-2.0 and blinking in 625 ms phases when
off the scale; the micro line shows +-2.0 without blinking. Otherwise the exposure comp as before. With Hide, the
render hook's heartbeat runs after 250 ms instead of 500 while the meter shows (reason bit 3 = 8 in `hud_rh`).
Log `hud_exp_mm` = 0x19d << 24 | 0x1a0 << 16 | 0x19f (low 16 bits), at most 120 lines per ON.
CinemaHUD.mod `cecd2dfd` (38332 B), 82 emulator tests. Test pack `experimental/hud_meter` = hud_noscan with only this
module changed. Not known yet (the camera test will show): 0x19d in P / A / S and with ISO AUTO.


Camera result 2026-12-24: owner "it worked" (logs not fetched).

## h14: our own audio meter with Hide (2026-12-24, offline, not camera-tested)

Owner: "when sony info is hidden, we also hidden the audio channels. we need to draw our own audio channel indicator."
All three mock-up designs approved; shown always with Hide, in standby too. The menu is at the loader's 8 items, so the
designs are Hide options: **Sony Info: Show | Hide: Segments | Hide: Lines | Hide: Butterfly** (1..3 = Hide).

Sony's meter, offline (viewUnified2.so 4.04, ACT_AudioLevelMeter):
- `+0x4a17b8` update: Sony's getModelInfo wrapper `+0x2db19c` on `"model/AUDIO_LEVEL_METER"` (string `+0x743a5e`);
  group 2 id 0x104 and group 3 id 0x105, both type 6 (element +0x10 = pointer to two halfwords: CH1, CH2; accessor
  `+0x1618c0` = `ldr r0,[r0,#0x10]`). CH1's bar gets (0x104[0], 0x105[0]), CH2's (0x104[1], 0x105[1]); `+0x5b2040`
  stores them at +0x808 / +0x80a (level / peak, not proven which).
- `+0x4a1738` raw -> steps: highest i (0..14) with threshold[i] < raw, result i + 1; i = 14 only when `"model/MIC"`
  (`+0x72619c`) group 7 id 0x1200c006 == 6.
- `+0x4a19a0` thresholds: preset 0xffff, then `BackupManager::Bkup_Read(id, &u16)` (PLT `+0x159c54`, ARM, GOT slot
  `+0x8e42e4`; static: r0 = id, r1 = buffer, 0 = read) for ids `0x0107069f + i` (table `+0x758178`).
- `+0x4a18c0` show rule: Bkup_Read(0x010703d0) byte == 1 and group 1 id 0x101 == 1, else setDispState(false) on the
  four children. Not proven that 0x010703d0 is the Audio Level Display setting.
- `requestModelExecute("model/AUDIO_LEVEL_METER", 0xf01)` in setInitForRec is a model load: not called by the mod.

Cinema HUD h14 (`src/cinema_hud/cinema_audio.inc.h`): hud_vu_api [18] / [19] the two names, [20] the PLT stub,
fingerprinted (`hud_am_fp` 0xf = draw). Reads only with Hide, in the Exposure Info read (100 ms): both blocks, null
and pointer checks; thresholds once per ON; mic type and show rule every 3rd read (rule logged only). Bar = lower of the
two step counts, peak mark = higher. Drawn in design H's top bar, right-aligned 16 px (band) / 8 px (Open Gate Top
row) left of PP (or the battery); Butterfly compact (61 px) in the Open Gate Top row so it clears the EV label at +2.0.
Render hook bit 4 (0x10): a repaint 150 ms after the last step while the meter shows sound. Logs: `hud_am_fp`,
`hud_am_thr` x15, `hud_am_rule`, `hud_am_mic`, `hud_am_e`, `hud_am_s` / `hud_am_p` (raw), every 10 s `hud_am_n`,
`hud_am_mx`, `hud_am_pmx`; at most 80 sample lines per ON.
CinemaHUD.mod `1077b651` (47324 B), 105 emulator tests (6 new). Test pack `experimental/hud_audio` = hud_hdmi4k with
only this module changed. Open: whether Sony fills the values with Audio Level Display or Audio Recording off.
