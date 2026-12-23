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

## Stock baseline test (owner, 2026-12-24): all three already work

Stock camera (battery pull, no pack), FEELWORLD monitor (bezel "4K | High-Bright") on HDMI, recording internally:
the monitor shows Sony's full overlay (`XAVC S 4K 24p`, `REC 0:18`, 1/50, F2.0, ISO 1000, audio meters, battery,
DRO, WB, PP OFF) **and a face detection box** (around a skeleton's skull), with the Face/Eye AF `AF ON` icon. So
internal 4K + full HDMI info + face box over HDMI is stock behaviour with this monitor and these settings; Sony's
"Face/Eye Prty in AF not available with 4K + HDMI" note did not apply here.

Owner: the monitor received **1080p**. So stock already gives internal 4K + 1080p HDMI with the full overlay and
face box. The only stock gap left is the overlay at a 2160p HDMI feed (a 4K sink forces HDMI Info. Display Off).
Not pursued: on a 1080p-panel monitor a 2160p feed shows nothing more, an external 4K recording should stay clean,
and the 2160p limit may be in the display hardware (no unknown register writes). Reopen only if the owner asks.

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
