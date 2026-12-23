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
