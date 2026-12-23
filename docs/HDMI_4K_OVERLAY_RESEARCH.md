# HDMI info overlay + face box over HDMI during internal 4K (research, 2026-12-24)

Owner's goal (2026-12-24): while recording **XAVC S 4K internally**, the HDMI output shows Sony's **full info
overlay** and **face detection with the tracking box**. Private research; nothing built yet.

## Stock A7 III limits (Sony help guide, ILCE-7M3)

- HDMI Info. Display: "When this product is connected to a 4K-compatible TV, [Off] is selected automatically."
  (helpguide.sony.net/ilc/1720/v1/en/contents/TP0001629777.html)
- Same page: with File Format XAVC S 4K and an HDMI device connected, movie shooting shows no image on the
  camera's monitor.
- 4K Output Sel.: Memory Card+HDMI records and outputs at once; HDMI Only (24p/30p/25p) sets HDMI Info. Display to
  Off temporarily. With File Format XAVC S 4K and HDMI connected, **Face/Eye Prty in AF, Face Prty in Mlti Mtr and
  Center Lock-on AF are not available** (helpguide.sony.net/ilc/1720/v1/en/contents/TP0001661928.html).

So stock: 4K + HDMI = no face detection at all, and no info overlay with a 4K sink.

## The goal, from another user's patched camera (owner, 2026-12-24)

The photo the owner sent is **another user's patched camera**, not the owner's stock A7 III (my first reading was
wrong). It shows on a FEELWORLD monitor over HDMI (1080p signal): XAVC S 4K 24p recording (`REC 0:18`), Sony's full
icon set laid over a **full-frame 16:9 picture**, and a white face box with Face/Eye `AF ON`.

Owner: on a stock A7 III the HDMI view with icons is usually **3:2 or 4:3** (the picture in a smaller box with the
icons around it, like the camera's 4:3 LCD layout); the goal is the 16:9 full-frame picture with the icons over it,
plus face detection in 4K 24p with HDMI connected (stock greys Face/Eye Prty in AF out with 4K + HDMI).

Not known yet: what the owner's own A7 III sends today (photos of the stock HDMI view in movie 4K 24p and HD), and
which camera model the other user patched (a model with a 16:9 rear screen would have a 16:9 HDMI layout natively).

## Screen layouts (viewUnified2.so 4.04, offline)

- Movie live-view layouts (`LG_viewmovierecpatch`, 36 typeinfo names) come in two sets only: the LCD set
  (`ST_MOVR_INFO_ON_LR`, `ST_MOVR_INFO_OFF_LR`, `ST_MOVR_HISTOGRAM_LR`, `ST_MOVR_LEVEL_LR`, `ST_MOVR_NML`, …) and the
  viewfinder set (`ST_MOVR_EVF_*`). Names like `Layout_43_5w_Rec_…` say 4:3. No HDMI / TV / 16:9 movie layout
  exists, so the HDMI view with icons reuses a 4:3 layout (fits the owner's "3:2 or 4:3").
- HDMI routing class: `CmnViewHdmiLcdEvfController` (which screen gets the UI); setting elements
  `CmnViewProcessDataElementCustomHdmiInfoDisplay`, `…HDMIResolution`, `…HDMI4kOutput`, `…HdmiOutputSwitch`,
  `…SetupCtrlForHDMI`. Not traced yet.
- The other user's photo shows two card-slot icons (`1`, `2`), so it's a dual-slot body (A7 III / A7R III / A9 class),
  not a single-slot 16:9-screen body.

## Firmware leads (libObj.so 4.04, offline)

- Exclusion-parameter name switch at libObj +0xb1ca9c (emulated for ids 0..0xffff; 301 names). Face-related:
  - `0xc0a1 PARAMID_RECOGNITION_FACTOR_IN_4K`, values `VALUEID_RECOGNITION_FACTOR_4K`, `_4K_MOVIE`,
    `_4K_MOVIE_BODYREC`, `_4K_MOVIE_BODYREC_PROXY`, `_4K_MOVIE_BODYREC_RSRC_RELEASE`;
  - `0xc0a0 PARAMID_4K_MOVIE_BODYREC_RECOGNITION_RSRC`;
  - `0xc0e7 PARAMID_EXC_FACE_RECOGNITION_RESTRICTION`, values `..._MOVIE`, `..._MOVIE_PROXY`, `..._MOVIE_PROXY_4K`;
  - `0xc07f INTERNAL_FACE_DETECTION_MODE`, `0xc13f FACE_DETECTION_REGARDLESS_OF_MENU_MODE`.
  No HDMI-specific exclusion parameter in that list: the HDMI case likely goes through the resource manager
  (`RSRC_EVENT 0xc0c9`, `RSRC_ACSR_ID 0xc0ca`; ObjDisplay accessors `ACSRID_DISPLAY_EE_HDMI_STATE`,
  `ACSRID_DISPLAY_HDMI_OUTPUTTING`) and the `..._RSRC_RELEASE` recognition factor. Not traced yet.
- HDMI settings in CautionConfig.so: `HdmiInfoDisplay` On/Off nodes, `SetupHDMI4kOutputSelect` (MemCard_Hdmi,
  Hdmi_24P/25P/30P, _Super35). ObjDisplay logs `PRM_APP_HDMI_RESO_QFHD`, `PARAMID_HDMI_OUTPUT_SWITCH
  [switchMode, panelDispMode]`.
- Template: Face Track 120p (`src/face_120p`) unlocked face detection in HFR with the same three layers: libSysDef
  `DefInh::sm_refTbl` inhibit bits (menu), libObj `CamUser::ExcBase` forced-OFF exclusions (0xc09e handlers), and
  5 av-cam sites (face processing request). The 4K + HDMI case probably needs the same three layers, plus whatever
  the resource manager releases when HDMI is outputting.

## Open questions

1. Is the info overlay missing at 2160p HDMI output only (display hardware / OSD plane), and does it work with
   HDMI Resolution 1080p while recording 4K internally? (stock baseline test)
2. Which of the three layers blocks face detection when HDMI is connected in 4K, and does the face engine still get
   its input picture in that mode (the LCD goes dark with 4K + HDMI)?
3. No unknown hardware register writes: if the 2160p overlay is a display-hardware limit, the route is 1080p HDMI
   output with the overlay while the card records 4K.
