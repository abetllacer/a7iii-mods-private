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
- Where MapGen keeps the colour of each OSD type (a table in RAM, pattern images, an OSD palette, or display hardware
  registers) is **not found yet**.
- `VdfCh::drawFocusLockFrame` takes an HDMI input parameter: VDF draws the frames for the HDMI output too, so a change
  made in VDF / MapGen would likely show on both the LCD/EVF and HDMI (not checked).

## Routes

1. **Recolour Sony's own frames (av-cam side).** True recolour of every AF frame, likely on HDMI too.
   - a) Swap frame types in `BuildOsdType` (for example draw the normal frame with another existing type): only
     Sony's existing looks/colours; a code patch in av-cam, so it needs the power switch OFF 5 s → ON after enabling
     (RTOS instruction cache), like the 10-bit patches.
   - b) Change the colour data of a MapGen OSD type: needs more offline work to find it first. If it is a data table in
     RAM: verified stock bytes, readback, rollback, as usual. If it is display hardware registers: blocked by our rule
     against writing unknown hardware registers.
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
