# Focus frame colour for Cinema HUD — offline research (2026-12-24)

Owner: "we need to have a customizable color of focus area, we will add it to our cinemahud" (asked first, before our
own UI on HDMI). Same request as the private repo's issue #5 (AF focus frame colour). The A7 III has no "Focus Frame
Color" setting (newer bodies have White / Red). Offline only: firmware 4.04 files, no camera, nothing written.

## Who draws the focus frames: not the Linux UI

- viewUnified2 `CmnViewAfDraw::startDrawFrame` (0x2add11) only sends Sony's model command `@M106` with argument 3
  (`CmnViewModelIfWrapper::requestModelExecute`). Other members: `setInfoLockIconAndStartDraw`,
  `settingInvalidInfoToVDF`, `setCoordinatesOnVdfForDrag`, `setDataforFlexNCenter`.
- libObj passes the frame info on to **VDF** (Sony's display service, which runs in av-cam on the other processor):
  `OBJAVBBCBASECLASS::VdfCh::setFocusLockFrameInfo(VDF_PRM_SRVC_SET_FOCUS_LOCK_FRAME_INFO)` and
  `VdfCh::drawFocusLockFrame`.
- The Linux colour setters (`GEN_Lines::setColor` / `setColorDirect`, `GEN_Panel::setColor` / `setColorDirect` in
  libObj) are called in viewUnified2 only by menus (list popup, menu popup, edit box), the level gauge, the grid
  marker, the magnifier box (`PAS_ExpandFocus`) and `PAS_IconRosario`: 13 call sites, none for the AF frames.
- So Cinema HUD's usual way of changing Sony's UI (Linux widgets) does not reach the focus frames.

## How VDF draws them (av-cam 4.04, base 0x635C6000)

- Classes: `VdfSrvcCmdSetFocusLockFrameInfo`, `VdfSrvcAllowDrawingFocusLockFrame`, `VdfSrvcDrawOsdManager`,
  `VdfSrvcDrawOsdProcessorDoubleBuffer` / `QuadBuffer`, `VdfSrvcDrawOsdUtility`, `VdfDrawOsdProcessorBuildMapGenParam`,
  `VdfFaceFrameUtility`, `VdfInputCmdFocusInfoPin`, `VdfInputCmdUpdateFaceFramePin`, `VdfInputCmdUpdateAirTouchFramePin`.
- `BuildMapGenParam` / `BuildCreateInfo…` fill a `MAPGEN_CTRL_OSD_CREATE_INFO` for a drawing task called MapGen
  (a VEF task: "[VEF] change MapGen Tsk Priority", used at 0x63758158 / 0x637581fc).
- `BuildOsdType` (0x63743330): a `tbb` switch over Sony's AF image type 0..0x21
  (`DefStruct::FocusLockFrameInfo::WINDOW_STRUCT_IMAGE_TYPE`) returning a fixed MapGen OSD type number
  (`MAPGEN_CTRL_OSD_CREATE_OSD_TYPE`: 0, 2, 3, 4, 6, 7, 8, …, 0x12..0x19, 0x1e..0x25). 10 callers (0x63743574,
  0x63cb464a, 0x63cb46e6, 0x63cb487e, 0x63cb495c, 0x63cb4ba8, 0x63cb4bbe, 0x63cb4bd4, 0x63cb4bea, 0x63cb4c00).
- Per-window entry at the first caller (0x63743574): 16 bytes from create info +0x18: OSD type (u32), halfwords for
  position and size, a valid byte = 1. **No colour field**: each frame look (normal, focused, locked, …) is its own OSD
  type, and its colour belongs to that type inside MapGen.
- Where MapGen keeps the colour of each OSD type: **found** (next section). For the corner frames it is a data table
  in RAM.
- `VdfCh::drawFocusLockFrame` takes an HDMI input parameter: VDF draws the frames for the HDMI output too, so a change
  made in VDF / MapGen would likely show on both the LCD/EVF and HDMI (not checked).

## Where MapGen keeps the colours (found)

- MapGen's task (queue 0xe, receive loop at 0x63766200) handles message 4, the 0x128-byte create info that
  `BuildMapGenParam` fills, in 0x63765b98 → 0x63765c08: a switch over OSD types 0..0x25. Each type has its own draw
  routine (pointer from the GOT). `BuildOsdType` maps image type n to OSD type n, or n+1 from image type 5 up
  (image type 0x19 has its own code).
- Pixels are 16-bit RGBA4444 (red in the high nibble, alpha in the low nibble). The store helper 0x63cc37dc writes
  one halfword into the frame map, bounds-checked to 0x12c000 bytes. Colours seen: 0x0d0f green, 0xd80f orange,
  0xaaaf light grey, 0xdddf white, 0x000f black (the outline), 0x333c / 0x222c dark see-through.
- 28 of the 38 types draw from **run tables in RAM**, inside the av-cam image data (VA 0x647438f8–0x64745462,
  PA = VA − 0x60000000). A run is 8 bytes: row, first column, last column, colour; 0xffff ends the table. The drawer
  reads the colour from run +6 on every draw (`ldrh r3, [r7, #6]` in 0x63cc401c), so a new colour shows at the next
  redraw. A PIC scan finds only MapGen's draw routines (0x63765d92–0x63765fec) pointing at these tables.
- The other 10 types (rectangles and lines: 0x09, 0x0e–0x15, 0x18) take their colour from `movw` constants in code
  (for example 0x0d0f at 0x63cc3e22). Changing those would be code patches (power switch OFF 5 s → ON). The corner
  frames don't need it.

Corner frames (a 15×18 corner piece drawn at the four corners; the black outline 0x000f stays):

| Look (inferred from the colour) | OSD types | Table (VA) | Colour | Colour runs |
|---|---|---|---|---|
| Idle frame, thick | 0x1e | 0x64743d88 | 0xaaaf | 14 |
| Idle frame, thin | 0x1f, 0x24, 0x25 | 0x647439b8 | 0xaaaf | 14 |
| While moving the frame, thick | 0x02 | 0x64743f00 | 0xd80f | 14 |
| While moving the frame, thin | 0x03, 0x20, 0x21 | 0x64744fc8 | 0xd80f | 14 |
| In focus, 4 sizes | 0x01, 0x07, 0x08 | 0x647445d0, 0x64744928, 0x64744aa0, 0x64744eb0 | 0x0d0f | 14, 11, 7, 10 |
| Dim frame | 0x16 / 0x17, 0x22, 0x23 | 0x64744078 / 0x647438f8 | 0x333c / 0x222c | 14 / 14 |

Other run-table looks: 4×4 squares (green: 0x00, 0x06, 0x0a–0x0d; white: 0x19), the arrows shown while moving the
frame (0x1a–0x1d, greys), a 20×20 green disc and eye shapes (0x05), and two green shapes of 78×8 and 36×41 (0x04).
Which look appears where on screen is inferred from the colours (grey idle, orange while moving, green in focus); a
camera test confirms it.

Safety facts for a recolour of the idle frame:
- RAM data: not code (no I-cache maintenance), not hardware registers.
- 28 halfwords on 2 pages (PA 0x04743000 and 0x04744000), inside the av-cam memory reservation
  (0x02e68000–0x048c6000) that Open Gate already checks.
- No forbidden address in the range, and no other mod's footprint (`tools/opengate/og_footprints.py`) in it.
- A battery pull reloads av-cam from flash: stock again.

## The Cinema HUD option (design)

- A "Focus Frame" menu item: Stock or a colour. It applies as soon as it is picked: no mod OFF/ON, no power switch
  cycle.
- Write route: Open Gate's camera-proven one. `/dev/mem` without O_SYNC (Normal WBWA shareable, coherent with
  av-cam readers), one 4 KiB `mmap2` per page, every PA checked against the av-cam memory reservation, no scan.
- Before the first store, every byte of each table it touches (outline included) must match 4.04 stock (FNV-1a and a
  per-halfword compare). Built: if both tables already hold the colour and this mod did not put it there, it is
  left alone and never restored (`hud_ffc_other`). Anything else: refuse, write nothing, log.
- Aligned u16 stores, dmb, readback. On any mismatch: roll back in reverse (only halfwords still holding this mod's
  colour), log, stop. No retry.
- Stock, or Cinema HUD OFF: restore only halfwords holding this mod's colour; anything else is logged and left alone.
- No hook, no new thread; menu thread only.
- `og_footprints.py` must list the new Cinema HUD footprint (today it says Cinema HUD never writes av-cam memory).

## Built: Cinema HUD h13, test pack hud_focus (2026-12-24, not camera-tested)

Owner: "Recolour Sony's frames", then "Idle frame only" and the colour "Yellow".
- Menu: MODS → Cinema HUD → **Focus Frame: Stock | Yellow** (8th item = the loader's maximum, default Stock). Yellow =
  RGBA4444 0xfe0f (the HUD's guide yellow, 255/232/0).
- Writes only the 14 + 14 grey colour halfwords of the thick (0x64743d88) and thin (0x647439b8) idle tables, PA page
  0x04743000. The whole of both tables (370 bytes each, 46 runs, end marker) is compared with 4.04 first.
- Before opening that page for writing, the four MapGen stubs on page 0x03765000 (0x63765f5c / f50 / f08 / ee4: `ldr`
  + `add pc` + literal to the table, `b.w` to the drawer) are compared read-only (O_RDONLY, PROT_READ).
- Files: `tools/cinema/gen_ffc_sites.py` reads av-cam and writes `src/cinema_hud/cinema_ffc_sites.h` (`--check`
  compares); the logic is `src/cinema_hud/cinema_ffc.inc.h`; log tags `hud_ffc_on/off/fw/open/map/bad/other/rollback/
  left`. On = `0000000a` (both tables ours), Off = `00000005` (both stock).
- Emulator (`test_cinema_hud_unicorn.py`, class TestFocusFrame, real 4.04 page bytes): 9 new tests, 98 in all pass.
- `tools/opengate/og_footprints.py` now lists "Cinema HUD Focus Frame" (2 × 370 bytes): no byte and no page shared with
  Pro 422 Advanced, 6K, Face Track 120p, Film Sims 3D (and its guard), Arri Curves or any Open Gate mode; no forbidden
  address.
- Pack `experimental/hud_focus` = hud_hdmi4k with CinemaHUD.mod `338e8537…`; `MLV2.TAR` `aee55da9…`. Camera steps in its
  README.
- Open questions for the camera test: does the colour change at once or only on the next frame redraw; which focus
  areas use the two tables (thick vs thin); EVF and HDMI.

## Camera test h13 and next try h13b (2026-12-24)

- **h13 (hud_focus): the frame stayed grey.** Log `experimental/hud_focus/camera_logs/20261224_160417`:
  `hud_ffc_on 0000000a` ×3 (every value written and read back), `hud_ffc_off 00000005` ×3, no refusal. The owner's
  earlier stock photo shows the idle frame as four light corner marks, which fits the two corner tables.
- h13 wrote through the cacheable /dev/mem view (Open Gate's "wb" route). Its readback shows only what the Linux core
  sees. Open Gate's own values are read by av-cam later, at a mode change. Film Sims 3D writes the same av-cam data
  area (vtables 0x64725618 / 0x64725638, EC dir 0x647293a0) through the **O_SYNC** view, and its hooks and looks act
  live. So the likeliest cause is that the new colour didn't reach the memory av-cam reads; the camera can't prove
  this directly.
- **h13b (hud_focus_b):** /dev/mem `O_RDWR|O_SYNC|O_CLOEXEC` (Open Gate's `OG_DEVMEM_OSYNC` flags) behind Open Gate's
  `mmap.debug` gate (`mmdbg=0` in all 224 Open Gate log lines), dsb after the stores, readback from memory,
  `hud_ffc_off <before << 8 | after>`. CinemaHUD `727f5513…`, `MLV2.TAR` `cdaf23dc…`.
- Second possibility, covered by the same test: MapGen draws the frame once and keeps it. The test steps go through
  actions that make it draw again (moving the frame, focus area, Playback, mode dial, EVF, power switch OFF/ON) and
  note the first one that shows yellow.

## Camera test h13b (hud_focus_b, 2026-12-24): still grey

- Log `experimental/hud_focus_b/camera_logs/20261224_161727`: `hud_ffc_on 0000000a` once (O_SYNC write, dsb,
  readback from memory: all 28 values yellow), no refusal. The owner went on to Playback / mode / screen changes
  (`hud_plane` and `hud_si_t` changes); no Stock step, so no `hud_ffc_off` line. Owner: "still stock grey".
- So the colour is in memory, at the PA av-cam uses for this data area: Film Sims 3D's camera log
  (`camera_logs/20261208_003613`) shows av-cam acting on O_SYNC writes in the same area within 300 ms (`live_hits
  0x6bb`, then `bypass_hits` 300 ms after the mode write).
- MapGen redraws on every message 4: VDF (0x63cb7544..0x63cb75b4: memset 0x128, BuildMapGenParam 0x63744090,
  MapGen client 0x63762898 which sends message 4 to queue 0xe) asks for a draw, and the message-4 handler
  (0x637662da → 0x63765b98 → 0x63765b54 window loop → 0x63765c08 type switch → the type's draw routine) draws each
  window from the run tables. No per-type picture cache was found on that path.
- Shapes, drawn from the tables: 0x647439b8 (thin) = an L corner, 2-pixel grey line inside a 2-pixel black edge,
  which looks like the photo's corner marks; 0x64744b60 (types 0x1a–0x1d, four orientations) is an arrow head.
- Left as the likeliest explanation: what MapGen draws is not the frame shown on the LCD. `VdfCh::drawFocusLockFrame`
  takes an HDMI parameter, so MapGen's map may be the HDMI (or another output's) AF layer, and the LCD/EVF frame
  may come from somewhere else. A look at the frame on an HDMI monitor with Focus Frame: Yellow would tell (not done
  in either test).

## Routes

1. **Recolour Sony's own frames (av-cam side).** True recolour of every AF frame, likely on HDMI too.
   - a) Swap frame types in `BuildOsdType` (for example draw the normal frame with another existing type): only
     Sony's existing looks/colours; a code patch in av-cam, so it needs the power switch OFF 5 s → ON after enabling
     (RTOS instruction cache), like the 10-bit patches.
   - b) Change the colour data of a MapGen OSD type. **Found: for the corner frames it is a data table in RAM** (next
     section), so verified stock bytes, readback and rollback as usual, and no power switch cycle.
2. **Draw our own focus frame in Cinema HUD (Linux side).** Fits our current drawing code. Needs the focus area
   position and size from Sony (to find: the info libObj sends to VDF, or a Sony model value), and hiding Sony's frame
   (not found yet; otherwise two frames). Only the focus area frame: Sony's green in-focus, tracking and face frames
   stay as they are; up to about 100 ms behind when the focus point moves; LCD/EVF only (our drawing is not on HDMI
   today).

## Our own UI on HDMI (owner's second question)

Not researched yet. Cinema HUD draws into Sony's Linux graphics buffer (GraphicsEngine postRender). Whether that
buffer reaches the HDMI monitor when Sony's info is shown there (HDMI Info. Display On, the camera LCD then goes dark)
is unknown; HDMI uses its own layout set (`LkmLineout`), so positions would likely need their own layout. A camera look
with HDMI connected and Cinema HUD on would answer the first part.
