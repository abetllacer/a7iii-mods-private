# Eye AF in movie mode: offline research (2026-12-29)

Owner's request: enable Eye AF (eye tracking) in movie mode; stock A7 III 4.04 detects faces only in movie mode.
All findings below are offline, from our own 4.04 libraries (`emulator/a7m3_extracted_404/usr/lib`, libObj sha256
`1117453a…`). Not camera-verified.

## 1. How Linux tells the camera core about eye AF

- **PARAMID_INTERNAL_EYE_AF_MODE = 0xc17d** (not in libObj's PARAMID name table, which ends at 0xa0f0; found through
  the converter below). Values: **0x2c16 = OFF**, **0x2c17 = ON**.
- **Converter** `SetEyeAfModeForLiro` libObj **+0xab3530**: accepts message **0xa0a9**, builds the camera-core message
  bytes `[0]=5, [2]=0x34, [3]=0x41` and `[8]` = 0 (OFF) / 1 (ON).
- **Decision** libObj **+0xa83f18** (inside an inhibit-update handler that recomputes several internal AF params,
  e.g. 0xc13f just before it):
  ```
  +0xa83f18  movw r0, #0x4e1
  +0xa83f1c  bl   +0xc5dd7c        ; MWF::InhInfo::GetInhInfo(feature 0x4e1, msg, 1) -> param 0x1000 (bool "inhibited")
  +0xa83f20  mov  r5, r0
  +0xa83f22  ... bl +0xb10b70      ; last value sent; equal -> nothing sent
             r5 == 0 -> 0xc17d = 0x2c17 (ON) ; r5 == 1 -> 0xc17d = 0x2c16 (OFF) ; message 0xa0a9
  ```
  `movw #0xc17d` appears only here (+0xa83f58, +0xa83f78) and in the converter (+0xab3566).
- So the eye-AF setting the camera core gets is decided by **one inhibit check: DefInh feature 0x4e1**.

## 2. The inhibit table (libSysDef `DefInh::sm_refTbl`)

- VA +0x20794, **0xcc6 features × 0x304 bytes** (0xc1 words; `GetFeatureIdMax` 0xcc6, `GetFactorTblMax` 0xc1,
  `GetFactorIdMax` 0x180f). Row of feature f at `0x20794 + f × 0x304`; factor id = word × 32 + bit. File offset =
  VA − 0x8000 (second PT_LOAD). Checked against Face Track 120p's stock words.
- **Feature 0x4e1** has 114 factors. 48 of them are not in the row of 0x798 (Face/Eye Prty in AF, which stays usable
  in movie mode): `91d 921 922 969–971 9c2–9c4 9ca 9cb ae1 ae2 b18 b4e b4f b88 b8e b92 b94 b97–b9b ca1–ca3 ca6–ca8
  df1–df5 1138 113a 113c 113d 113f 1140`. The movie-mode block should be one of these.
- **Their names are not known offline.** None of them is set by libObj with a constant (602
  `MWF::InhMgr::ChangeInhFactorStatus` calls scanned, 177 constant ids). They come from elsewhere (libBizFw2
  `UInhMgr`, `MprIf::GetInhFactors`, tables). Dead end checked: the switch at +0x476a92 that lists 0x94f..0x99a in
  order maps **ISO values**, not camera modes (its caller pushes `PARAMID_PUSH_MR_2_ISO_SPEED_RATE`).

## 3. Test a (built, not camera-run)

- `src/eyeaf_movie/` → **EyeAFMovie.mod** "Eye AF Movie test" (1504 B, sha256 `2876f6f8…`, 0 hooks, RLC1: one entry,
  viewUnified2 +0x2eddb3 `isMovieRecording`). Patch: libObj +0xa83f1c `d9 f1 2e ff` (bl) → `00 20 00 bf`
  (`movs r0,#0 ; nop`). 12 bytes checked (stock or patched, else nothing written), RWX only for the write, I-cache
  flush, read back, rollback, skipped while recording, OFF restores only its own patch.
- Emulator: `test_eyeaf_movie_unicorn.py` 9/9 OK on the real libObj bytes.
- Pack: `experimental/eyeaf_movie/` (loader core + this mod only; v6 is at the 12-mod limit). Steps in its README.
- **Effect if it works:** the change applies in every mode, not just movie (photo mode normally sends ON already).
  A final version should limit it to movie mode, e.g. clear only the movie factor bit(s) in row 0x4e1 once the
  camera shows which one is active.
- **Unknown:** whether the camera core's movie AF uses eye detection when told ON. If not, the block is in av-cam
  (Face Track 120p needed camera-core changes in `GetPrcRequest` for its face case), a much larger job.

## 4. Test a camera result (2026-12-29) and test b

- Owner: movie mode with the mod ON (after mode dial P → Movie) showed **only the face box**; photo mode on the same
  face showed the eye box. Log `ea_on 00000002`, `ea_off 00000001`: the patch went in and came out cleanly.
- Not known from that: whether Sony re-ran the decision and sent ON. The decision is reached unconditionally in its
  handler (+0xa83c00; both 0xc13f branches end at +0xa83f18), and after sending Sony stores the value with
  +0xb10b8e into its status object (getter +0x9fc92c = function-local static at libObj .bss **+0x13294c4**, guard
  +0x13294c0) at field **+0x18a4** (0 = ON, 1 = OFF; .bss starts at 0, so 0 also means "never sent").
- **Test b** (`experimental/eyeaf_movie_b/`, EyeAFMovie.mod 1600 B `038c08fd…`, 12/12 emulator tests): logs that field
  (and +0x1530, the 0xc13f value) read-only at every switch, before any change. The value logged when the switch goes
  OFF in movie mode after the mode-dial round trip answers it: 0 = ON reached the camera core (block in av-cam),
  1 = not sent (block still on the Linux side).

## 5. Test b camera result (2026-12-29, log `experimental/eyeaf_movie_b/camera_logs/20261229_144250`)

| Step | Mode | Switch | `ea_last` (before the change) | Meaning |
|---|---|---|---|---|
| 6 | P (photo) | ON | 0 | photo: Sony last sent eye AF **ON** (stock) |
| 6 | P | OFF | 0 | unchanged |
| 7 | Movie | ON | **1** | movie, stock: Sony last sent **OFF** (confirms the field and the movie block) |
| 8 | Movie, after P → Movie with the patch | OFF | **0** | Sony re-ran the decision and **sent ON in movie mode** |

`ea_guard 1` every time (object built), `ea_c13f 0` every time, patch on/off clean (`ea_on 2`, `ea_off 1`).
Owner: step 8 showed **the face box only** (photo finds the eye on the same face).

**Conclusion:** the Linux-side block is gone with the patch (Sony sends `PARAMID_INTERNAL_EYE_AF_MODE` = ON in movie
mode), but the camera core (av-cam) still does not track eyes in movie mode. The remaining block is in the camera
core: either a movie-mode gate in its face/eye processing (Face Track 120p needed such gates in `GetPrcRequest` for
faces in 120p) or no eye path in its movie AF at all. Not traced. Test packs a and b stay as research tools; neither
is for the final pack.

## 6. Camera core (av-cam 4.04), offline, and test c

- The core receives the setting in `PID_SET_EYE_AF_MODE` (setter 0x63be05d0: `[msg+8]` stored as a word at settings
  block 0x645ff774 **+0x878**; neighbours +0x870 `SET_DETECTION_TARGET_MODE`, +0x874 `SET_ANIMAL_EYE_FRAME_MODE`).
  Only two readers of +0x878 found (0x63bd8796, 0x63bd8b6e), both combined with the detection target / animal frame
  (animal-eye paths); no direct movie gate seen there.
- Eye detector: `Camera::FC::Drv::ProcessEdt::StartEdt(DataMonFace, CallBackEvent)` at 0x63b26c60 (`fc_drv_edt.cpp`,
  `idt_edt_start`). Called from 0x63dad74a (run every frame from 0x63b335d8 at 0x63b3386a) only if the face-control
  object's byte +0x201 is set, a face qualifies (0x63da9930), and the IDT lock (`fc_lib_resource` 0x63b2df10, bit 0x20)
  is free. A per-face +0x201 is cleared for some face poses/sizes (0x63d9e0d8..0x63d9e10a).
- The lock keeps its held bits at 0x643b6e74 and the lr of the last bit-0x20 taker at **0x643b6e6c** (release clears
  only the bits). Bit-0x20 takers: 0x63dad781 (StartEdt path), 0x63dad89b, 0x63dadd45 (same class).
- **Test c** (`experimental/eyeaf_movie_c/`, EyeAFMovie.mod 2312 B `efb76320…`, 16/16 emulator tests): test b plus a
  read-only core look at every switch (`/dev/mem` O_RDONLY, one PROT_READ page at a time, ORIL + 3 code fingerprints
  first). Movie first after power-on; the step-8 `ea_cown20` says whether the eye detector ever ran in movie with
  "eye on" sent. Strings worth following next: `[TRK]: [EDTSA] CORE3 RESOURCE CONTENTION`, `CPafStateEyeStart`,
  `LcEyeData`/`EyeDataObserver` (AF side), `CheckSetEyeStartAF`.

## 7. Test c camera result (2026-12-29, log `experimental/eyeaf_movie_c/camera_logs/20261229_150001`)

| Step | Mode | `ea_last` | `ea_ceye` (core) | `ea_cown20` (last lock taker) | `ea_cmask` |
|---|---|---|---|---|---|
| 5 | Movie, stock | 1 | **0** | 63dad89b (DetSA) | 0 |
| 8 | Movie, patch, after cap-on P → Movie | 0 | **1** | 63dad89b (DetSA) | 0 |
| 10 ON | Photo after half-press | 0 | 1 | 63dadd45 (iro2g) | 0x200 |
| 10 OFF | Photo | 0 | 1 | 63dad89b (DetSA) | 0 |

Owner: no eye AF in movie (face box only). Core fingerprints all matched (no `ea_core_bad`).

- Confirmed: the camera core **receives and stores** eye AF ON in movie with the patch (`ea_ceye` 0 → 1).
- The lock (bit 0x20) is **shared by three users**: face detection (DetSA, `fc_drv_detsa.cpp`, taker 0x63dad89b),
  eye detection (EDT, 0x63dad781) and `fc_drv_iro2g.cpp` (0x63dadd45). Face detection takes it every frame and the
  switch reads happen with the menu open (live view paused), so "last taker" never showed EDT, **not even in photo,
  where eye AF works**. Test c therefore **cannot tell** whether the eye detector runs in movie: inconclusive.
- `idt_edt_start` (0x63789270) only posts a message (type 1, command 9) to the IDT task; no persistent counter found.
- Next possible probe: sample the lock taker repeatedly **during live view** (e.g. from Sony's UI render callback,
  as Cinema HUD draws) and count EDT vs DetSA in movie vs photo. Not built; owner's call. Odds note: Sony never shipped
  movie eye AF on the A7 III, and the core logs `[EDTSA] CORE3 RESOURCE CONTENTION`, a hint that the eye detector shares
  an engine that movie mode may keep busy.

## 8. Lead (2026-12-29): "eye AF works in movie, the eye frame is just not drawn; eyes once a face is > 7.5% of the frame"

Offline, what fits it:
- Each face record in the core's face control holds **two eye positions** (+0x1e4/+0x1e6 and +0x1ec/+0x1ee, halfwords),
  per-eye valid flags (+0x200, +0x201), eye states (+0x264, +0x268; 3 = ?) and +0x206 (eyes present). 0x63d9e118 /
  0x63d9e076 sanity-check the pair: if the eye distance squared (x2 coords) is below (2*face width)^2/64, and the face
  pose (+5, 0..14) is in mask 0x71c0 / 0xe38, one eye is dropped. That is an eye-pair check, not a frame-size gate;
  no 7.5 % rule found yet.
- The face-control object is reached only through virtual / member-function tables (dispatch table at 0x64725cf0,
  per-frame entry 0x63b335d8); no static global found, so a probe cannot read the face records yet.
- Not traced: where the AF side (LC: `LcEyeData`, `EyeDataObserver`, `CPafStateEyeStart/EyeFocus`) chooses the eye,
  and where the eye frame is drawn (core VDF face frame: `VdfFaceFrameUtility::UpdateFaceFrameNormal`,
  `SetFaceFrameCommonDesign/OptionDesign`).

Next step proposed: an optical camera test (stock vs patch, small vs large face, wide open) to see (1) whether movie
focuses on the near eye in stock and (2) whether the patch makes that happen at smaller face sizes. Only then the eye
frame display.

## 9. Camera core deeper (offline, 2026-12-29, after the lead)

What decides each piece, as far as the 4.04 code shows:

| Piece | Where (av-cam VA) | What it checks | Photo/movie check? |
|---|---|---|---|
| Which eye to show | `AedDisplayEyeCalculator` method 0x63db138c | compares the two eyes' size/angle, with hysteresis; skips when a mode value (vtable +0x148) is 0x15 | none found |
| Per-face frame flag (FC_YC_FACE_INFO +0x1c) | `FC_Sync` builder 0x63bd87f0 (fc_sync_main.cpp) | model has the face-detection menu (`FunctionEnabler` 7 = FaceDetectionMenu) **and** face detection on (+0x834) **and** Face Detection Frame Display on (+0x838 == 1) **and** AF mode not 0 (+0x544) **and** face record +0x9b == 0 | none |
| Core's EYE_AF_MODE (+0x878) | readers 0x63bd8796, 0x63bd8b6e | used only on the **animal** path (Subject = animal +0x870, Animal Eye Display +0x874) | n/a |
| Eye detector minimum face | EDT start 0x63789434 | face size (halfword +0x20) <= 39 → `[EDTSA] Face size is too small`; 40-79 / 80-159 / >= 160 pick a 160 / QVGA / VGA crop | none (same for both) |
| Eye detector runs this frame | fc_seq_mon_face.cpp per-frame 0x63b335d8 → 0x63dad74a | sequence byte +0x201 and a main face (state +0x20 == 2) | **unknown** |
| Where +0x201 comes from | 0x63b2beb4 copies halfword +0xa0 of a 0x100-byte block at **fixed address 0x645cc630** (PA 0x045cc630, twin block 0x645cc530) to sequence +0x200 | the block is filled as a whole by another module (IDT YC table at 0x64727274); its writer is not found offline | **this is the candidate gate** |

Notes:
- `Camera::FC::FunctionEnabler` (vtable 0x646ba2c8, object at 0x641f75a4) is a model-capability switchboard:
  0 BackgroundDetection, 1 AstraRosetta, 2 Dslr, 3 Dsc, 4 Cam, 5 FCsim, 6 ZpdWholeDetection, 7 FaceDetectionMenu,
  8 HumanDetection, 9 Sample. Not a photo/movie switch.
- A debug byte block at 0x64623ca6 (+0x11, +0x1e) can force the face flags; zero in the file, no writer found.
- The eye detector's own minimum (40 units of its detection image) fits the lead's "face must be big enough", but the
  exact 7.5 % depends on that image's size, which is not pinned down.
- So nothing in the human-face display path checks movie vs photo, and the core's EYE_AF_MODE only matters for animals.
  The one place left that can switch the eye detector off in movie is the enable byte block above.

Next step (proposed, not built): **test d, read-only**. Same mod as test c plus four reads from fixed memory
(no pointers chased): both 0x100-byte blocks 0x645cc530 / 0x645cc630, the settings fields +0x544 / +0x834 / +0x838 /
+0x850 / +0x851 / +0x870 / +0x874 / +0x878 of 0x645ff774, and the debug block 0x64623ca6. Logged in photo (eye on, eye
off) and movie (stock, patched). If byte +0xa1 is 1 in photo and 0 in movie, that is the gate and its writer is the
next target. If it is 1 in movie too, the eye detector likely runs in movie and the missing part is only the eye frame
(the lead's claim), which moves the work to the display side.

## 10. PARKED (2026-12-29)

Stopped by the owner after test d was built (commit 67e083f, pack `experimental/eyeaf_movie_d`, MLV2 92160 B
`4acd9180…`, 17 emulator tests pass). Test d has **not** been camera-run.

Resume order:
1. Run test d (steps in `experimental/eyeaf_movie_d/README.md`), fetch the log, compare byte +0xa1 of `ea_bA` / `ea_bB`
   across the six snapshots (movie stock, movie eye-on, photo eye on x2, photo eye off x2).
2. If +0xa1 is 1 in photo and 0 in movie: find the module that fills the block (IDT YC table 0x64727274 owner) and
   where it decides the byte. If 1 in movie too: move to the eye frame display side (core VDF face frame / Linux
   PAS_FaceFrame), and/or run the optical test from section 8.
3. Any patch that comes out of it must still fit the MODS 12-mod limit (v6 is full) and the RAM-only rules; an RTOS
   code patch needs the power-switch OFF/ON I-cache reload.
