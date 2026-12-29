# Handoff — A7 III MODS: FX3 Final v8 + `MODS Control` + Android APK (Private, 2026-12-27)

**Current handoff document:** See [docs/FX3_FINAL_V8_HANDOFF_20261227.md](docs/FX3_FINAL_V8_HANDOFF_20261227.md) (and standalone private release in `../private_share/A7III-MODS-v8-fx3-final-private-20261227/`).
- Latest private pack (`fx3-upgrades-test-20261227`, 15 mods): `MLV2.TAR` `501,760 B` (`a0276e68...`), `libJit.so` `17,116 B` (`233bf426...`).
- Latest Android APK (`0.9.3-fx3-final`, versionCode `20`): `A7IIIModsInstaller-v8-fx3-final-v0.9.3-debug.apk` (`c54782a6...`).
- **Not pushed to GitHub (private only).** Protected packs (`MLV2.TAR`, `experimental/cinema_update/`, `experimental/final_update_v7/`) are untouched.

---

# Previous Handoff — A7 III MODS: final v6 + Cinema HUD HDMI work (Both Screens h17c, see-through h18), all private — 2026-12-24 21:30 +08:00

**This section is the current state. Where it differs from older sections below, this one wins.**
- The section "Previous handoff (2026-12-24 18:00)" right below is still correct for everything not mentioned here:
  - Exposure Info / Sony Info h1–h9 (in v6), h10, h11;
  - h12 HDMI 4K Info+Face;
  - the quiet-USB launcher;
  - RAW (parked), Focus Frame (fails), audio meter design (h14).
- "Previous handoff (2026-12-23 17:10)" covers:
  - Open Gate a15c (HD 24/30/60/120p, auto switch, Face Track 120p);
  - GitHub and the 2027 release plan;
  - the Open Gate test environment variables;
  - the private share for the owner's colleague.
- "Previous handoff (2026-12-22 18:40)" covers Fn Tiles, LCD desqueeze, False Color, Arri Curves and the older walls.

**Read these first, in this order:**
1. `../AGENTS.md` in the research folder. Hard rules: RAM-only, verify stock bytes, read back, never flash.
2. This section.
3. `experimental/final_update_v6/README.md`, the user guide for the current final pack.
4. `docs/HDMI_4K_OVERLAY_RESEARCH.md`, the last third (from "Keep digging: where the camera screen gets switched
   off"). Everything about this evening's HDMI work is there, with addresses.
5. `experimental/hud_hdinfo_c/README.md`, the newest test pack and its camera steps. The owner's verdict on it:
   "Looks good" (§1).

**Paths:**
- `<repo>` = this repository (`mods_menu_custom_opengate`, a git worktree).
- `<research>` = the folder that holds it (`Sony-A7III-10bit-Research`, not a git repository).
- `~` = the owner's home folder.

---

## 0. Map: where everything is

### 0.1 Git

| What | Where | State |
|---|---|---|
| Working branch | `experimental/opengate-r726` in `<repo>` | local tip = the commit of this handoff, right after **`29879b6`** (h17c + h18); **148 commits not pushed** (everything since `89934f0`) |
| GitHub | `abetllacer/a7iii-mods-private`, remote `origin`. **The repo is PUBLIC despite its name.** | unchanged since 12-23: `main` = `b7ace77`, release `final-update-v2`, branch `experimental/opengate-r726` = `89934f0` |
| Owner's main checkout | `<research>/mods_menu_custom` | **holds the owner's uncommitted work. Never edit, commit or switch it.** Its `.venv` runs the camera launcher. |
| Untracked on purpose | `experimental/opengate_hd120f/lv180_vs_photo.png` | an image made from an owner photo: never commit |

**Push rule (owner, 2026-12-23), still in force:** "Do not push anything to the github okay. This must stay private
first."
- **Nothing was pushed on 12-24.** Everything below is local only.
- Every push, PR, issue reply, release or post needs the owner's **fresh, explicit yes** for that one action.
- Never offer a push unless the owner raises it.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

### 0.2 Packs (`MLV2.TAR` + `libJit.so`, RAM-only; each folder has `SHA256SUMS`, `BUILD_INFO.txt`, `README.md`)

Checked 2026-12-24 21:30: `shasum -a 256 -c SHA256SUMS` passes in every pack folder named here.

**Protected packs (never rebuild or change):**
- production `<repo>/MLV2.TAR`;
- `experimental/cinema_update/`;
- `experimental/final_update/`;
- `experimental/final_update_v2/` (public);
- v3, v4, v5, **v6** (private).

**Current final pack (unchanged since 18:00):** `experimental/final_update_v6/`, MLV2.TAR
`feb16a0f358111e305b66a534c280d2d3aef2c4683ae534894d1f9b888898b00` (440320 B), libJit `049696c9…`.
- It is v5 + Cinema HUD `8ebde067` (h9): Exposure Info, Sony Info: Hide, our rec timer, red-frame clean-up, Frame
  Blink fix.
- 12 mods (the loader's limit): Pro 422 Advanced `39aac775`, **Cinema HUD `8ebde067`**, Face Track 120p `9af3f91d`,
  Film Sims 3D `f7e604d1`, Recipe Lab `9896e093`, Arri Curves `9996a4d1`, Full Touch Menu `24ec76dc`, 6K 24p/30p
  `462a18e6`, Mods Tab Look `d3c6cf78`, Open Gate 3:2 `636dce7f` (a15c), False Color `00bf3ad3`, Fn Tiles `3b665e15`.

**Cinema HUD test packs.** Every mod is v6's except Cinema HUD. All private. Each later Cinema HUD contains
everything before it.

| Pack | Cinema HUD | MLV2.TAR | What's new | Camera |
|---|---|---|---|---|
| `expo_info` | h9 `8ebde067` | `feb16a0f…` | Exposure Info / Sony Info a…h9 (= v6) | verified 12-24 |
| `hud_noscan` | h10 `572a0a51` | `ebf2e2c7…` | settings scan removed | OK 12-24 |
| `hud_meter` | h11 `cecd2dfd` | `fcd9f8a5…` | EV scale follows Sony's light meter | owner "it worked" |
| `hud_hdmi4k` | h12 `d307ef5b` | `964c0775…` | HDMI 4K Info+Face item (issue #13 patches) | load OK; the feature was verified later through `hud_keepscreen` (§3.3) |
| `hud_focus`, `hud_focus_b` | h13 / h13b | `aee55da9…` / `cdaf23dc…` | Focus Frame: Stock / Yellow | **failed** (frame stays grey) |
| `hud_audio` | h14 `1077b651` | `5d54b59d…` | our own audio meter (3 styles, with Hide) | no run of its own; the meter **reads on camera** in later packs (§3.1); owner's look not reported |
| `hud_dispprobe` | h15 `17a46e89` (`--dprobe`) | `05af1397…` | read-only display probe | run 12-24 18:46 (table swap found) |
| `hud_dispprobe_b` | h15b `edcf5bde` (`--dprobe`) | `c0f8b357…` | probe fixed | run 12-24 18:59 (§3.2) |
| `hud_keepscreen` | h16 `9b617fe7` (`--dscreen`) | `24dbd1db…` | HDMI item value **Keep Screen** | Keep Screen **failed**; 4K face AF **verified** with this pack (§3.3) |
| `hud_hdinfo` | h17 `c1702b9b` (`--hdinfo`) | `0b4b69f9…` | HDMI item value **Both Screens** | both screens work; info lost after DISP |
| `hud_hdinfo_b` | h17b `a3ec8e83` (`--hdinfo`) | `f745e5c1…` | re-send after Sony's resets | works, info back 4–5 s late, not while recording |
| **`hud_hdinfo_c`** | **h17c + h18 `cd269820`** (`--hdinfo`) | **`9aa6158643fc9cec…`** (450560 B) | faster re-send, also while recording; **see-through Exposure Info with Hide** | run 12-24 21:02: timing works (§3.4); **owner: "Looks good"** on the monitor (21:40) |
| **`hud_hdinfo_d`** | **h17d + h18 `35d0aa7c`** (`--hdinfo`) | **`2d8d8f05f08259ad…`** (460800 B) | quick-DISP churn `ds_sig`, HDMI Face Box `{0x36f: 7/3}`, zero-dropout `+0x2d2b80` patch (`h12`-exclusive) + Levels audit | **built + 139 Unicorn tests OK; not camera-tested** |

**Cinema HUD builds** (`src/cinema_hud/`, `build_cinema_hud.py [flag]`, output folder per build):

| Build | Flag | CinemaHUD.mod now | Contents |
|---|---|---|---|
| `build/` | none | **`e5fc9077…`** | the normal build: h14 + **h18 see-through** (+ the render-hook field `rh->ds`, unused here). **In no pack yet.** |
| `build_dprobe/` | `--dprobe` | `1637cfa6…` | normal + h15b read-only display probe |
| `build_dscreen/` | `--dscreen` | `a0c32c42…` | probe + h16 Keep Screen (menu `Off / On / Keep Screen`) |
| `build_hdinfo/` | `--hdinfo` | **`35d0aa7c…`** | probe + **h17d** Both Screens (zero-dropout `+0x2d2b80`, Face Box `{0x36f: 7/3}`, DISP churn fix) = `hud_hdinfo_d` (`cd269820` was h17c in `hud_hdinfo_c`) |

- The packs `hud_audio`…`hud_hdinfo_b` hold older builds of these (h14 `1077b651` etc.). Rebuilding today gives the
  hashes above, because h18 touched the shared drawing code.
- The probe in the test builds only reads (Sony's backup read + model reads) and logs `hud_dp_*` lines.

**Pack builder:** `tools/cinema/build_ogrowtest_pack.py <flag>`, run from `<repo>` with the re_venv Python (§0.4).
- Flags since 12-23: `--expo`, `--final6`, `--noscan`, `--meter`, `--hdmi4k`, `--focus`, `--focusb`, `--audio`,
  `--dprobe`, `--dprobeb`, `--dscreen`, `--hdinfo`, `--hdinfo-b`, `--hdinfo-c`, **`--hdinfo-d`**.
- Each flag pins the new module's sha256 and checks that every protected and kept pack is unchanged (its `KEEP` list).
  For a new pack, copy the `--hdinfo-c` block, then update `OUT`, `VERSION`, `NEW`, `NEW_SHA`, `INFO` and add the
  previous pack to `KEEP`.
- The builder keeps a `README.md` already in the output folder. Write the README before or after the build, and put
  the real MLV2.TAR size and hash in its load step.
- Packs built with the quiet-USB launcher go into `PACKS` in `tools/cinema/test_launcher_quiet_usb.py` (all 12 are
  listed now; 44 tests OK).

### 0.3 Sources, tests and notes

**Cinema HUD** (`src/cinema_hud/`, plus shared code in `src/cinema_common/`):

| File | What |
|---|---|
| `cinema_hud.c` | life cycle, step, postRender drawing, **render hook** (forced repaints), logs, menu config |
| `cinema_expo.inc.h` | Exposure Info: getters, strip, top bar, timer, render-hook state `rh_state`; **h18 see-through** (`ex_see()`, `ex_pr()`, edge passes) |
| `cinema_sonyinfo.inc.h` | Sony Info: Hide (setMode hook, widget tree walk, label hides, before-draw pass) |
| `cinema_audio.inc.h` | h14 audio meter (h18: one dark backing when see-through) |
| `cinema_hdmi.inc.h` | h12 HDMI 4K Info+Face (klauckter's 3 patches, verify / readback / rollback) |
| `cinema_dprobe.inc.h` | h15b read-only display probe (test builds only) |
| `cinema_dscreen.inc.h` | h16 Keep Screen (`--dscreen` only; failed, keep for reference) |
| `cinema_hdinfo.inc.h` | **h17d Both Screens** (`--hdinfo` only) |
| `cinema_ffc.inc.h` | h13b Focus Frame (does not work on camera) |
| `expo_font.h` | generated by `tools/cinema/gen_expo_font.py`: glyph tables + **h18 edge tables** `EXF*_EOFF` / `EXF*_ERECT` |
| `cinema_hud_trampoline.S` | Sony addresses (`hud_vu_api[]`, `hud_obj_api[]`, `hud_ds_api[]` …), hook entries |
| `test_cinema_hud_unicorn.py` | **139 tests**; run once per build with `CINEMA_HUD_BUILD=<dir>`. All OK on all four builds (skips: 33 / 23 / 15 / 8, the tests for other builds). Run without `-I`. |

**Cinema HUD menu** (8 items, the loader's maximum per mod): Red Frame, Frame Blink, Social Guide, Guide Area,
Exposure Info (Off / On), Sony Info (Show / Hide: Segments / Hide: Lines / Hide: Butterfly), HDMI 4K Info+Face (Off /
On, plus Keep Screen or Both Screens in those test builds), Focus Frame (Stock / Yellow). v6 (h9) has only the first
six, with Sony Info = Show / Hide.

**Launcher tests** (`tools/cinema/`), all OK: `test_launcher_quiet_usb.py` 44, `test_launcher_receipt_fix.py`
10, `test_launcher_stale_check.py` 8.

**Other mods:** not changed since 12-23 (Open Gate 113 tests with its env vars, Fn Tiles 18, False Color 64, Arri
Curves 14).

**Research notes** (`docs/`):
- `HDMI_4K_OVERLAY_RESEARCH.md`: HDMI layouts, issue #13 review, h12, **screen-off trace, probe runs, Keep Screen,
  Both Screens h17 → h17c, h18, all camera runs of 12-24 evening**.
- `EXPOSURE_READOUT_RESEARCH.md`: Exposure Info, Sony Info, timer, render hook, meter h11, audio meter h14, log tags.
- `FOCUS_FRAME_COLOR_RESEARCH.md`, `RAW_USB_ZVE10_REVIEW.md` (parked), `SLOG3_LOW_ISO_RESEARCH.md` (stopped, §4).
- Pack READMEs hold each run's details: `experimental/hud_dispprobe_b/README.md` (full resource table),
  `experimental/hud_keepscreen/README.md` (4K face AF order), `experimental/hud_hdinfo_c/README.md`.

### 0.4 Firmware, tools, external sources

- Firmware 4.04 libraries: `<research>/emulator/a7m3_extracted_404/usr/lib/` (read-only, never commit). viewUnified2
  `viewUnified2.so`, libObj `libObj.so`, viewUnified4.
- `av-cam.bin`: `<research>/emulator/a7m3_inputs/` (VA base `0x635C6000`).
- RE Python: `<research>/research/tools/re_venv/bin/python` (unicorn, capstone, pyelftools; use `-I` for helper
  scripts).
- Packer / linker: the `bionz-x-research` checkout named in `BIONZ_ROOT` of each build script.
- Disassembly helpers from 12-24 lived in a session scratchpad and are likely gone (`sodis.py`, `fnstr.py`,
  `so_refs.py`, `pltname.py`). Rewrite with capstone + pyelftools if needed. Library addresses in the notes are file
  offsets = virtual addresses of the `.so`. Loader reference bases: viewUnified2 `0x1436c000`, libObj `0x062c0000`.

### 0.5 Camera runs (the owner does every camera and sudo step)

From the pack folder, e.g. `<repo>/experimental/hud_hdinfo_c`:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

**Before loading, always do a Full Cold Reset:** power OFF, battery out; power switch ON 5 s, then OFF; wait 10 s,
battery in, power ON; MENU must show **no MODS tab**. The power switch alone keeps the mods in RAM: only a battery
pull returns the camera to stock.

**What the launcher reports:**
- `STOPPED, nothing uploaded`: an older pack is still running. The owner must pull the battery and load again.
- A load takes about 8 s.
- Logs land in `<pack>/camera_logs/<time>/` (gitignored, owned by root, readable). The newest folder with
  `cinema_hud.log` is the real fetch; folders with only `fetch_log.json` (`exit_code 1`) are failed fetch attempts.
- Check that the loaded bundle is the right one: `a7m3_ram_test_log.json` in the pack folder, `.bundle.MLV2.TAR.sha256`.

**After loading:** unplug USB, mode dial to Movie, press **MENU once and close it** (the mods start there).

**HDMI rules for the owner's steps:**
- Change **HDMI 4K Info+Face** only with **HDMI unplugged** and not recording ("On" writes klauckter's code patches;
  Sony settles the 4K face block when HDMI is plugged in).
- Both Screens needs **MENU → Setup → HDMI Settings → HDMI Info. Display → Off** (Sony keeps the camera screen on only
  then).
- The owner's monitors: Desview (photos of 12-24 evening) and a FEELWORLD.

**How to write instructions for the owner:**
- exact button and menu paths, numbered, short; Full Cold Reset first;
- the owner changes PP with a custom key, so name every way you mean;
- Open Gate ON/OFF and Record Setting changes **from Playback**;
- NTSC only;
- the owner sends photos and short answers and often skips or changes steps: ask focused questions with
  AskUserQuestion when a log can't answer, and don't assume steps were done as written.

---

## 1. Current Goal

**Finish Both Screens + see-through for 1080p with an HDMI monitor**, so the owner sees the picture and our own UI on
the camera screen **and** on the monitor, with no black bars on the monitor.

The owner's words (12-24): "i need a display still in my a73 coz in 1080p its just black with that hdmi settings";
then "we need it transparent too like the sony stock, or just fully make our new info ui transparent, no solid black
render"; and "when recording, the ui goes away … takes around 5 seconds again".

**Where it stands (21:40):** the `hud_hdinfo_c` run (log `20261224_210226`) works on camera, and the owner's verdict
on the monitor is **"Looks good"** (asked: black bars gone, text readable, no doubled or smeared digits when the dials
turn). Left:
- the quick-DISP fails (§3.4, §5 step 2);
- Sony Info: **Show** on the monitor was not checked: in step 11 the owner set Exposure Info Off instead
  (`hud_cfg 10220200`);
- whether and how this goes into a final pack (§5 step 4).

## 2. Camera & Hardware State

- Last camera run: 12-24 20:58 load / 21:02 fetch, pack `hud_hdinfo_c`, log
  `experimental/hud_hdinfo_c/camera_logs/20261224_210226`. The camera likely still holds `hud_hdinfo_c` in RAM (only a
  battery pull clears it).
- Firmware 4.04, NTSC, LCD 640×480 OSD. The owner shoots 1080p (XAVC S HD 24p 50M) for these tests; HDMI output to
  the monitor is 1080p.

## 3. What Was Done & Verified (2026-12-24 18:00 … 21:30)

### 3.1 Audio meter h14: reads on camera

There was no `hud_audio` run of its own, but every later test pack carries h14. In the `hud_hdinfo_c` log:
`hud_am_fp 0000000f` (all fingerprints OK), `hud_am_rule 1`, `hud_am_mic 0`, 15 rising thresholds `0x68 … 0x78d6`,
every read had values (`hud_am_n` equal halves), levels and peaks changed (`hud_am_mx` up to `0x394`, `hud_am_pmx` up
to `0x6a8`). So Sony's meter values reach our meter. The owner has not said how it looks or which style they like.

### 3.2 Why the camera screen goes black with HDMI Info. Display On (probe h15 / h15b)

- Read-only probe runs (`hud_dispprobe`, `hud_dispprobe_b`): Sony's display resource table (14 entries, backup
  `0x2a0023` / `0x2a0024`) has **no entry for this camera screen** (hardware ids 0x10 / 0x02). Only the viewfinder has
  one. So it is not a hardware exclusion.
- **It is Sony's view policy:** viewUnified4 `+0xfd3ac` reads backup `0x01070a47` (HDMI Info. Display). With HDMI
  connected it calls viewUnified2 `enterConcurrentHdmiMode(false)` (Info Off: camera screen + HDMI) or
  `exitConcurrentHdmiMode()` (Info On: HDMI only).
- The camera screen's on/off goes through Sony functions that **write backup** (`+0x2d1444`, `+0x2d26bc`,
  `+0x2d2298`): **off-limits**.

### 3.3 Keep Screen h16 failed; 4K face AF verified

- **Keep Screen** (Info On + Sony's `{0x12006010: 0}`): the monitor lost Sony's info and the camera screen stayed
  black. So `0x12006010` is the **HDMI info layer** (1 = info on HDMI, 0 = clean HDMI), not panel power.
- **4K face AF with HDMI (h12 "On"), camera-verified 12-24** (XAVC S 4K 24p, Info Off): it works only in this order:
  **HDMI unplugged → HDMI 4K Info+Face: On → plug HDMI**. Switching On with HDMI already plugged leaves face detection
  blocked (Sony settles the block at plug-in). Log `experimental/hud_keepscreen/camera_logs/20261224_195432`.

### 3.4 Both Screens h17 → h17b → h17c (1080p, Info Off + Sony's info layer)

- **Idea:** with Info Off Sony keeps the camera screen on (concurrent mode). Cinema HUD then calls Sony's own helper
  viewUnified2 `+0x2d196c` = `requestModelExecute("model/DISPLAY", 0x13, {0x12006010: 1})`, the same value
  klauckter's 4K patch makes Sony send. No code patch, no backup write. Undo = helper `+0x2d1a0c` (`{…: 0}`).
- Conditions: line-out type 4 (HDMI), Info Off, backup `0x01070b63` = 1, 4K Output Sel. 0, camera screen on (group
  0x20 id `0x1200600b`), info layer (group 0x0c id `0x1200600b`) off.
- **h17 (`hud_hdinfo`):** both screens on. The monitor shows the info in a **4:3 box** over the full 16:9 picture
  (Sony mirrors the camera OSD). After a DISP press Sony resets the layer; h17 judged a fail and stopped.
- **h17b (`hud_hdinfo_b`):** re-sends after Sony's resets. Works with no fails, but the info came back 4–5 s late and
  never while recording. **The owner's photos showed our own Cinema HUD UI on the monitor too, with black bars over
  the picture** → the see-through request.
- **h17c (`hud_hdinfo_c`), camera run 21:02:** 13 requests, 10 ok, 1 skip, 2 fails, no stop.
  - Sony's reset → our request: 0.3–0.6 s after DISP, 0.3–0.5 s after Sony's reset at REC start, about 1 s at REC
    stop, 1.2 s after the menu. The layer reads on 0.15–0.2 s after each request. (h17b: about 3.5 s.)
  - **While recording the info came back and stayed** (both recordings, about 12 s and 5 s).
  - **The 2 fails** (39.4 s and 43.9 s) came during quick DISP presses: Sony reset the layer again before our request
    took, and the screen signature did not see those presses (Sony Info's tracked count `trk_n` can be equal on two
    screens), so they counted as fails, not skips. They were **2 in a row; a 3rd in a row stops Both Screens until
    HDMI is replugged** (`DS_FAIL_MAX` 3). The next press brought the info back.
  - How it works: the HUD step runs only inside a Sony render, so while Both Screens waits the render hook forces a
    repaint every 150 ms (reason bit 5, `rh->ds`). Poll 150 ms, settle 300 ms, quiet 500 ms, gap ≥ 1 s, judge after
    1.5 s, at most 200 requests per HDMI connection; a fail pauses requests for 30 s or until the screen signature
    changes (`ds_sig` in `ds_step`).

### 3.5 See-through Exposure Info h18 (in the normal build too)

- With **Sony Info: Hide** (and Sony Info's hide working, `si_ok & 1`): no black strip or top band. Every glyph is
  drawn on its own 1 px black edge (`EXF*_ERECT`, a greedy cover of the glyph grown by 1 px; glyph tables unchanged),
  lines / ticks / marker / battery / REC dot in two passes (black edge first), and the audio meter on one dark backing.
- With **Show** the black stays on purpose (Sony's icons sit in those rows).
- Only opaque colours are used: half-transparent fills would pile up in Sony's buffer (src-over blending).
- Draw cost on camera: 829–945 rectangles, slowest draw 9–16 ms per log window (h14: about 555 rectangles, 5–10 ms).
- Camera: drawn and timed in the 21:02 run; **owner: "Looks good"** on the monitor (no bars, readable, no doubled
  digits).

### 3.6 Answered on the way

- **"Can our own UI show on the HDMI monitor?"** Yes, in Both Screens mode: Sony mirrors the camera OSD, so the
  monitor shows Cinema HUD in the same 4:3 box as Sony's info.
- A **16:9 info layout on the monitor** belongs to Sony's HDMI-only mode, whose layout switches write backup: no route
  found that fits our rules.

## 4. Walls / dead ends (do not retry)

- **Camera screen power with Info On:** `0x12006010` is only the HDMI info layer (Keep Screen run); the functions that
  switch the camera screen (`+0x2d1444`, `+0x2d26bc`, `+0x2d2298`) write backup. **Never call them; never write backup
  values.**
- **Power-save flag `0x2a0006`** and **`SeqProcOsdPaneloutMode`**: not the screen switch (offline dead ends).
- **Resource exclusion table:** no entry for this camera screen; nothing to change there.
- **Switching HDMI 4K Info+Face with HDMI plugged:** face AF stays blocked. Always unplug first.
- **S-Log3 below ISO 800:** a safety classifier stopped the firmware tracing. **Do not resume it.** If the owner asks,
  say it was stopped.
- **Focus Frame by MapGen tables:** cached and O_SYNC writes both reach memory and change nothing on the LCD. No third
  write route.
- **Half-transparent HUD colours:** they accumulate in Sony's buffer. Use opaque colours with black edges.
- **No syscalls or logs inside hooks** (setMode, ~Widget, render). Reads and logs run in postRender only.
- Everything in §4 of the 18:00, 12-23 and 12-22 sections still holds (Sony Info methods that failed, drawing without
  the render hook, ±2 EV movie limit, RAW rules, loader limits: 12 mods, 8 items, 6 options, 17-character labels;
  never NULL the postRender slot on OFF).

## 5. Exact Next Steps (owner decides; ask first)

1. ~~Collect the owner's verdict on `hud_hdinfo_c`~~: done, "Looks good" (21:40). If the owner later reports a
   problem, read the log again before changing code (`hud_exp_cost`, `hud_rh`, `hud_ds_*`).
2. **Fix the quick-DISP fails** (if the owner wants Both Screens kept): add Sony Info's hide count (`si->hides`, which
   rose at every DISP press in the run) or Sony's screen id to the Both Screens screen signature in
   `cinema_hdinfo.inc.h`, so a reset during quick presses counts as a skip, not a fail. Add an emulator test with
   presses that keep `trk_n` equal. Rebuild `--hdinfo`, new pack flag `--hdinfo-d`, README with steps.
3. **Sony Info: Show on HDMI:** check on camera that Show keeps the black bars and Sony's own icons look right.
4. **A v7 final pack?** Only if the owner asks. Candidates:
   - h18 see-through (normal build `e5fc9077`, in no pack yet);
   - h14 audio meter (reads on camera; the owner's look and style choice still missing);
   - h12 HDMI 4K Info+Face (verified with the unplug → On → plug order);
   - Both Screens (today only in the `--hdinfo` test build, which also carries the read-only probe: a v7 would need
     Both Screens in the normal build without the probe, or a decision to ship the probe);
   - Focus Frame (does not work: drop or hide it).
   Ask what to include. Use a new `--final7` flag; keep every protected pack unchanged.
5. **Face box on the monitor in 1080p Both Screens:** Sony's 4K route also sends `{"@M00B" 0x36f: 7}` (helper
   viewUnified2 `+0x2d1a5c`). Before any use, check offline that the camera model's handler for `0x36f` writes no
   backup.
6. **Zero-dropout idea, not proposed to the owner yet:** retarget enterConcurrentHdmiMode's BL at viewUnified2
   `+0x2d2b84` from `+0x2d1a0c` to `+0x2d196c`, so Sony itself sends `{0x12006010: 1}` at every reset. A code patch:
   needs verify / readback / rollback, and must be exclusive with h12 "On" (klauckter's patch 1 sits in the same
   function). Only if the owner wants it after step 1.
7. **Still open from earlier sections:** Focus Frame decision (check on HDMI / draw our own frame); v6 known limits
   (flash when coming back from MENU / Fn / Playback with Hide; Exposure Info in 120p Open Gate, 4K Open Gate, 6K ON);
   yanispap credit for issue #12 (needs a README change and a push approval); the rest of the v5 tests; housekeeping
   (`src/opengate_7m3/README.md` up to a15c, delete `src/cinema_hud/*.wipemap_wip`).
8. **RAW:** parked; only when the owner asks, in the order in the 18:00 section §3.5.

**Safety before any camera step:**
- every writer checks stock bytes, reads back and rolls back;
- never write `0x6433ccac`, `0x635d6106`, `0x63957d66`, `0x63957fe2`, `0x63957624`, `0x63689922`;
- never touch `/setting`, `/etc/ld.so.preload`, `Backup.bin`, `/system`, `/usr`; **never write backup values** and
  never call Sony functions that do (`+0x2d1444`, `+0x2d26bc`, `+0x2d2298`);
- no unknown hardware register writes, no RAM assumed free, no new threads;
- the owner runs every camera and sudo command;
- never commit `*.MP4`, `*.XML`, zips, `camera_logs/`, `.venv`, firmware, private dumps or owner photos.

---

# Previous handoff (2026-12-24 18:00 +08:00) — A7 III MODS: final v6 + Cinema HUD h10–h14 test packs, all private

**Superseded by the 21:30 section above where they differ.** Still correct for everything that section does not mention.
- The section "Previous handoff (2026-12-23 17:10)" below is still correct for everything not mentioned here:
  - Open Gate a15c (HD 24/30/60/120p, auto switch, Face Track 120p);
  - the GitHub state and the 2027 release plan;
  - the Open Gate test environment variables;
  - the private share for the owner's colleague;
  - the v5 test list.
- The section "Previous handoff (2026-12-22 18:40)" covers Fn Tiles, LCD desqueeze, False Color, Arri Curves and the
  older walls.

**Read these first, in this order:**
1. `../AGENTS.md` in the research folder. Hard rules: RAM-only, verify stock bytes, read back, never flash.
2. This section.
3. `experimental/final_update_v6/README.md`, the user guide for the current final pack. It covers install, Open
   Gate, Exposure Info / Sony Info, known limits and a camera test status table.
4. The research notes of the feature you touch (§0.3).
5. The README of the newest test pack, `experimental/hud_audio/README.md`. **Its camera result is the first thing to
   collect** (§1).

**Paths:**
- `<repo>` = this repository (`mods_menu_custom_opengate`, a git worktree).
- `<research>` = the folder that holds it (`Sony-A7III-10bit-Research`, not a git repository).
- `~` = the owner's home folder.

---

## 0. Map: where everything is

### 0.1 Git

| What | Where | State |
|---|---|---|
| Working branch | `experimental/opengate-r726` in `<repo>` | local tip = the commit of this handoff, right after **`50168f9`** (h14); **133 commits not pushed** (everything since `89934f0`) |
| GitHub | `abetllacer/a7iii-mods-private`, remote `origin`. **The repo is PUBLIC despite its name.** | unchanged since 12-23: `main` = `b7ace77`, release `final-update-v2`, branch `experimental/opengate-r726` = `89934f0` |
| Owner's main checkout | `<research>/mods_menu_custom` | **holds the owner's uncommitted work. Never edit, commit or switch it.** Its `.venv` runs the camera launcher. |
| Untracked on purpose | `experimental/opengate_hd120f/lv180_vs_photo.png` | an image made from an owner photo: never commit |

**Push rule (owner, 2026-12-23), still in force:** "Do not push anything to the github okay. This must stay private
first."
- **Nothing was pushed on 12-24.** Everything below is local only.
- Every push, PR, issue reply, release or post needs the owner's **fresh, explicit yes** for that one action.
- Never offer a push unless the owner raises it.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

### 0.2 Packs (`MLV2.TAR` + `libJit.so`, RAM-only; each folder has `SHA256SUMS`, `BUILD_INFO.txt`, `README.md`)

All checked 2026-12-24 18:00: `shasum -a 256 -c SHA256SUMS` passes in every folder below.

**Protected packs (never rebuild or change):**
- production `<repo>/MLV2.TAR`;
- `experimental/cinema_update/`;
- `experimental/final_update/`;
- `experimental/final_update_v2/` (public);
- v3, v4, v5 (private).

**Current final pack:**

| Folder | MLV2.TAR sha256 | What |
|---|---|---|
| **`experimental/final_update_v6/`** | **`feb16a0f358111e305b66a534c280d2d3aef2c4683ae534894d1f9b888898b00`** (440320 B), libJit `049696c9…` | v5 + Cinema HUD **`8ebde067`** (h9). **Private.** Byte-identical to the owner-tested h9 pack `expo_info`. |

- **h9 adds:** Exposure Info, Sony Info: Hide, our own rec timer, the red-frame clean-up through Sony's redraw count,
  and Frame Blink fixed.
- **Launcher:** the quiet-USB fix (load about 8 s instead of 37 s), plus the receipt fix and the old-pack check.
- **Menu defaults:** Exposure Info Off and Sony Info Show, so at load it behaves like v5.

**v6 contents** (MODS order): Pro 422 Advanced `39aac775`, **Cinema HUD `8ebde067`**, Face Track 120p `9af3f91d`,
Film Sims 3D `f7e604d1`, Recipe Lab `9896e093`, Arri Curves `9996a4d1`, Full Touch Menu `24ec76dc`, 6K 24p/30p
`462a18e6`, Mods Tab Look `d3c6cf78`, Open Gate 3:2 `636dce7f` (a15c), False Color `00bf3ad3`, Fn Tiles `3b665e15`.
That is 12 mods, the loader's limit.

**Cinema HUD test packs since v6.** Every mod is v6's except Cinema HUD. All private.

| Pack | Cinema HUD | MLV2.TAR | What's new | Camera |
|---|---|---|---|---|
| `expo_info` | h9 `8ebde067` | `feb16a0f…` | tests a…h9 of Exposure Info / Sony Info (history in its README) | h9 verified 12-24 03:28 |
| `hud_noscan` | h10 `572a0a51` | `ebf2e2c7…` | the settings scan (diagnostic) removed | OK 12-24 13:04 (log `20261224_130358`) |
| `hud_meter` | h11 `cecd2dfd` | `fcd9f8a5…` | EV scale follows Sony's light meter, not only the comp dial | owner "it worked" (no logs) |
| `hud_hdmi4k` | h12 `d307ef5b` | `964c0775…` | **HDMI 4K Info+Face** item (issue #13 patches); quiet-USB launcher | load 7.76 s verified; **HDMI feature not camera-tested** |
| `hud_focus` | h13 `338e8537` | `aee55da9…` | **Focus Frame: Stock / Yellow** item | **failed:** frame stayed grey (log `20261224_160417`) |
| `hud_focus_b` | h13b `727f5513` | `cdaf23dc…` | Focus Frame writes through O_SYNC | **failed:** still grey (log `20261224_161727`) |
| **`hud_audio`** | **h14 `1077b651`** | **`5d54b59d…`** (450560 B) | **our own audio meter** in 3 styles with Sony Info: Hide | **not tested yet; the owner said "I'll run it"** |

Each later Cinema HUD contains everything before it. h14 holds h11's meter, h12's HDMI item (default Off) and h13b's
Focus Frame item (default Stock, does not work).

**Builder:** `tools/cinema/build_ogrowtest_pack.py <flag>`, run from `<repo>` with the re_venv Python (§0.4).
- Flags since 12-23: `--expo`, `--final6`, `--noscan`, `--meter`, `--hdmi4k`, `--focus`, `--focusb`, `--audio`.
- Each flag pins the new module's sha256 and checks that every protected and kept pack is unchanged (its `KEEP`
  list). A new pack needs a new flag block: copy `--audio`'s block, then update `OUT`, `NEW_SHA`, `INFO` and add the
  previous pack to `KEEP`.
- Packs built with the quiet-USB launcher go into `PACKS` in `tools/cinema/test_launcher_quiet_usb.py`.

### 0.3 Sources, tests and notes

**Cinema HUD** (`src/cinema_hud/`, plus shared code in `src/cinema_common/`):

| File | What |
|---|---|
| `cinema_hud.c` | life cycle, step, postRender drawing, render hook, logs, menu config |
| `cinema_expo.inc.h` | Exposure Info: Sony getters and model reads, strip (layout H), design H top bar, rec timer, render-hook state |
| `cinema_sonyinfo.inc.h` | Sony Info: Hide (setMode hook, widget tree walk, 70 item kinds, label hides, before-draw pass) |
| `cinema_audio.inc.h` | h14 audio meter (new) |
| `cinema_hdmi.inc.h` | h12 HDMI 4K Info+Face |
| `cinema_ffc.inc.h` | h13b Focus Frame |
| `cinema_hud_trampoline.S` | Sony addresses: `hud_vu_api[0..20]` (viewUnified2), `hud_obj_api[]` (libObj), hook entries. The build asserts **124** relocated words. |
| `build_cinema_hud.py` | build: SUBMENU, BSS size, hooks |
| `test_cinema_hud_unicorn.py` | **105 tests, all OK 12-24.** Run without `-I` (it imports siblings). |

**Cinema HUD menu in h14** (8 items, the loader's maximum per mod):
1. Red Frame (Off / Thin / Medium / Thick)
2. Frame Blink
3. Social Guide
4. Guide Area
5. Exposure Info (Off / On)
6. **Sony Info (Show / Hide: Segments / Hide: Lines / Hide: Butterfly)**
7. HDMI 4K Info+Face (Off / On)
8. Focus Frame (Stock / Yellow)

v6 (h9) has only the first six, with Sony Info = Show / Hide. Loader limits: 6 options per item, labels of at most 17
characters.

**Launcher tests** (`tools/cinema/`), all OK 12-24:
- `test_launcher_receipt_fix.py` 10;
- `test_launcher_stale_check.py` 8;
- `test_launcher_quiet_usb.py` 23;
- `test_shutter_angle.py` 6.

**Other mods:** not changed since 12-23. The test counts in the 12-23 section stand (Open Gate 113 with its env vars,
Fn Tiles 18, False Color 64, Arri Curves 14).

**Design tools** (`tools/cinema/`): `gen_expo_font.py` (our own stroke font), `gen_expo_design.py` (strip/top-bar
previews), `gen_ffc_sites.py` (Focus Frame table sites), `launcher_*.py` (launcher patches applied by the builder).

**Research notes** (`docs/`):
- `EXPOSURE_READOUT_RESEARCH.md`: Exposure Info, Sony Info, timer, render hook, meter h11, **audio meter h14**. The
  log tags are explained there.
- `FOCUS_FRAME_COLOR_RESEARCH.md`: MapGen tables, h13/h13b results, routes, the HDMI own-UI question.
- `HDMI_4K_OVERLAY_RESEARCH.md`: HDMI layouts, issue #13 review, h12.
- `RAW_USB_ZVE10_REVIEW.md`: ZV-E10 RAW plugin review and the A7 III read-only study (parked).
- `SLOG3_LOW_ISO_RESEARCH.md`: stopped (§4).

### 0.4 Firmware, tools, external sources

Same as the 12-23 section §0.4:
- firmware 4.04 libraries are in `<research>/emulator/a7m3_extracted_404/usr/lib/` (read-only, never commit);
- `av-cam.bin` is in `<research>/emulator/a7m3_inputs/` (VA base `0x635C6000`);
- the RE Python is `<research>/research/tools/re_venv/bin/python` (unicorn, capstone, pyelftools; use `-I` for helper
  scripts);
- the packer/linker is the `bionz-x-research` checkout named in `BIONZ_ROOT` of each build script.

**Disassembly helpers:**
- The small scripts used on 12-24 lived in a session scratchpad and may be gone: `sodis.py` (Thumb disassembly at a
  library address), `fnstr.py`, `so_refs.py`, `pltname.py`.
- Rewrite them with capstone + pyelftools if needed.
- Library addresses in notes are file offsets = virtual addresses of the `.so`. Reference bases for the loader:
  viewUnified2 `0x1436c000`, libObj `0x062c0000`.

**Read-only RAW probe** (outside the repo): `<research>/research/tenbit/raw_probe/` (built, never run on the camera)
and `<research>/research/tenbit/isp_reg_dump/` (gated, never run).

### 0.5 Camera runs (the owner does every camera and sudo step)

From the pack folder, e.g. `<repo>/experimental/hud_audio`:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```

**Before loading, always do a Full Cold Reset:**
- power OFF, battery out;
- power switch ON 5 s, then OFF;
- wait 10 s, battery in, power ON;
- MENU must show **no MODS tab**.

The power switch alone keeps the mods in RAM: only a battery pull returns the camera to stock.

**What the launcher reports:**
- `STOPPED, nothing uploaded`: an older pack is still running. The owner must pull the battery and load again (the
  old-pack check).
- A load takes about 8 s with the quiet-USB launcher.
- Logs land in `<pack>/camera_logs/<time>/` (gitignored): `cinema_hud.log`, `mod_loader.log` and the other mods'
  logs.

**After loading:** unplug USB, mode dial to Movie, press **MENU once and close it** (the mods start there).

**How to write instructions for the owner:**
- exact button and menu paths, numbered, short;
- the owner changes PP with a custom key, so name every way you mean;
- Open Gate ON/OFF and Record Setting changes **from Playback**;
- NTSC only;
- the owner sends photos and short answers, and often skips steps: ask focused questions with AskUserQuestion when a
  log can't answer.

---

## 1. Current Goal

**Collect the owner's camera result for `hud_audio` (Cinema HUD h14, our own CH1/CH2 audio meter).**
- The owner said "I'll run it" at about 17:55 on 12-24. No result has come back yet.
- Steps and what to look for: `experimental/hud_audio/README.md`.
- Logs will be in `experimental/hud_audio/camera_logs/<time>/`.

**Then:** the Focus Frame decision the owner put on hold: "Check it on HDMI" or "Draw our own frame" (§5).

## 2. Camera & Hardware State

- Last camera run with logs: 12-24 16:17, `hud_focus_b`, log `experimental/hud_focus_b/camera_logs/20261224_161727`.
- The camera may now hold `hud_audio` (if the owner loaded it) or `hud_focus_b` in RAM.
- Firmware 4.04, NTSC, LCD 640×480. The owner's FEELWORLD HDMI monitor exists, but the owner was away from the camera
  for part of 12-24.

## 3. What Was Done & Verified (2026-12-23 evening … 12-24)

### 3.1 Exposure Info + Sony Info (Cinema HUD h1 → h9, now in v6)

**Design:** our own original layout. The owner rejected an FX3-like tile grid ("someone might say we copied").
- **Layout H:** a strip under the picture with shutter, aperture, an EV scale −2..+2 with an amber marker and value,
  ISO and WB. Above it, a top bar with record format/fps, our rec timer, PP and battery %.
- **Open Gate:** "Top A" puts the info row inside the strip; "Centred A" uses the band above the picture.

**Values:** all read-only, from Sony's own UI getters and Sony's model query
(`CmnViewModelIfWrapper::getModelInfo` + `ParamList`).
- Exposure comp is limited to ±2 EV in movie mode (Sony's limit).

**Sony Info: Hide:**
- a `setMode` hook in libObj;
- a walk of the LCD's widget tree with 70 item kinds;
- label hides for the leftover `0:00`;
- a hide pass before Sony draws a new screen, which removed the DISP flash.

**Rendering:**
- Sony renders only dirty areas, so our drawing would not reach the LCD on its own (h7: the timer stuck).
- A render hook sets Sony's libObj "full redraws pending" byte (`+0x12f3430`). This is the issue #12 method, now
  camera-verified.
- It does so at most every 150 ms, when our drawing changed, when the timer's second changed, or as a heartbeat with
  Hide.

**Camera-verified (v6 README §7):**
- h8: only our UI; the timer counts every second.
- h9: no DISP flash; Frame Blink blinks the whole recording.
- f/g: the top bar and battery are exact; the Open Gate placements are right.
- The red frame clears after recording.

### 3.2 h10, h11

- **h10:** the settings scan (a diagnostic) is gone. Camera OK.
- **h11:** the EV marker follows Sony's light meter (`@M00B` group 0x2f; 0x19d = 0 means the meter is shown, 0x19f =
  the value in steps, 0x1a0 = the step size). Otherwise it follows the comp dial. Owner: "it worked".

### 3.3 HDMI 4K Info+Face (h12)

- The owner wanted Sony's info and the face box over HDMI while recording internal 4K 24p.
- Outside contribution issue #13 (klauckter, GPL-3.0): reviewed offline from the zip the owner downloaded.
  `Hdmi4K8.mod` is byte-identical to our rebuild of its source.
- **h12 puts its 3 patches into Cinema HUD** (owner: "Into Cinema HUD"), with:
  - a full stock check before writing;
  - readback with rollback;
  - pages set back to R-X;
  - a restore on Off and on Cinema HUD OFF.
- **Never tested on the camera with HDMI.** Owner: "Later".

### 3.4 Launcher quiet-USB fix

- `--run` reads the camera's receipt once and skips the unmount once the camera no longer answers.
- Camera-checked: 7.76 s instead of 37.0 s. It is in v6 and in every pack from `hud_hdmi4k` on.

### 3.5 RAW recording (ZV-E10 plugin) — parked

- The plugin's method needs hardware register writes, RAM assumed free, RTOS hooks and a thread. All of these break
  our rules.
- Read-only study done (4 parts): the W0 port is verified at `0xF3002380`; Sony's movie RawOut fields are 0 in all
  51 old dumps; no path from RawOut to W0 was found.
- **Parked by the owner:** "park it there. we will continue it soon."
- Agreed resume order:
  1. a read-only register dump with W0 fields during movie;
  2. arm W0/RdcW0 once, **only if** the owner relaxes the register/RAM rules;
  3. USB streaming, only if the owner relaxes the thread rule.
- **Don't propose flipping RawOut.**

### 3.6 Focus Frame colour (h13, h13b) — fails on camera

- **Goal:** recolour Sony's idle (grey) AF frame. The owner chose "Idle frame only" in "Yellow".
- **Offline:** av-cam's MapGen draws corner frames from RGBA4444 run tables in av-cam RAM (28 halfwords). h13 changes
  them with full checks, readback and rollback.
- **Camera:**
  - h13 (cached `/dev/mem`) and h13b (O_SYNC, a dsb, readback from memory) both wrote and read back yellow
    (`hud_ffc_on 0000000a`);
  - **the LCD frame stayed grey both times.**
- **Likeliest reason:** MapGen's map is not what the LCD shows (maybe HDMI only).
- **Don't try a third write route.** Options are in §5.

### 3.7 Our own audio meter (h14) — built, not camera-tested

- **Why:** the owner asked: "when sony info is hidden, we also hidden the audio channels. we need to draw our own
  audio channel indicator."
- **Owner's choices:** all three mock-ups approved; shown always with Hide, in standby too.
- **Design:** the menu is full, so the styles are Hide options: **Sony Info: Show / Hide: Segments / Hide: Lines /
  Hide: Butterfly**.
- **Values:** exactly what Sony's own meter widget reads (viewUnified2 4.04, offline):
  - `getModelInfo("model/AUDIO_LEVEL_METER", 2 / 3)` ids 0x104 / 0x105, type 6, each pointing to two halfwords
    (CH1, CH2);
  - steps = the highest i with threshold[i] < raw;
  - 15 thresholds from `BackupManager::Bkup_Read(0x0107069f + i)`, called through viewUnified2's own PLT stub
    `+0x159c54` (ARM);
  - step 15 only when `model/MIC` group 7 id 0x1200c006 == 6.
- **Fail closed:** the two names and the stub's bytes are fingerprinted (`hud_am_fp 0000000f` = all OK). Nothing is
  written.
- **Drawing:** in the top bar, left of PP. Butterfly is compact in the Open Gate Top row. While sound shows, the
  render hook asks for a repaint every 150 ms (reason bit 4 = 0x10 in `hud_rh`).
- **Not known until the camera test:** whether Sony fills the values when Audio Level Display or Audio Recording is
  off. The README steps check it.
- Details and log tags: `docs/EXPOSURE_READOUT_RESEARCH.md`, section "h14".

### 3.8 Not researched yet

The owner's question "is it possible that in the HDMI out, we also load our own custom ui?" was asked before the Focus
Frame work and is not researched. First idea, in the Focus Frame doc's last section: a camera look with Cinema HUD on
and HDMI connected.

## 4. Walls / dead ends (do not retry)

- **S-Log3 below ISO 800:** a safety classifier stopped the firmware tracing. **Do not resume it.** If the owner asks,
  say it was stopped.
- **Focus Frame by MapGen tables:** cached and O_SYNC writes both reach memory and change nothing on the LCD. No third
  write route.
- **Sony Info: Hide, what failed:**
  - one `setMode` call (h, h2);
  - class-only hides (h3: only the EVF went clean);
  - hiding without a before-draw pass (the DISP flash).
  The working method is h9: tree walk + label hides + before-draw pass. The EVF and LCD have different widget trees.
- **Drawing without the render hook:** Sony shows only the areas it marked dirty itself, so our drawing goes stale.
  Keep the full-redraws byte method.
- **No syscalls or logs inside hooks** (setMode, ~Widget, render). Test 66 checks this. Reads and logs run in
  postRender only.
- **Movie-mode exposure comp** stops at ±2.0 EV. The scale is −2..+2 on purpose.
- **RAW:** see §3.5. Real RAW needs rule changes only the owner can make.
- **HDMI 2160p overlay:** not pursued (the stock baseline was 1080p HDMI).
- **Limits:** the loader takes 12 mods per pack, 8 menu items per mod, 6 options per item, labels of at most 17
  characters. Never NULL the postRender slot on OFF.
- Everything in the 12-23 and 12-22 sections' §4 still holds.

## 5. Exact Next Steps (owner decides; ask first)

1. **`hud_audio` camera result.**
   - Fetch or read `experimental/hud_audio/camera_logs/<newest>/cinema_hud.log`.
   - Check: `hud_am_fp 0000000f`; 15 × `hud_am_thr` (sane, rising values); `hud_am_rule` / `hud_am_mic`;
     `hud_am_s` / `hud_am_p` (raw values with sound); `hud_am_n` (reads = reads with values); `hud_am_mx` /
     `hud_am_pmx`; reason bit 0x10 in `hud_rh` while talking; no errors.
   - Match these to the owner's answers: the same steps as Sony's meter? Laggy? Overlaps? Moving with Audio
     Recording Off? Which style they like.
   - If the meter reads but looks too low or high: check the threshold values and which id is level or peak (the bar
     uses the lower of the two step counts, the peak mark the higher).
   - If it never moves: Sony may not fill the values at all in that state. Look at the logs before changing anything.
   - Record the result in the pack README, the notes and memory.
2. **A v7 final?** Only if the owner asks. v7 = v6 + h14. h14 also carries the HDMI item (untested) and the Focus
   Frame item (doesn't work), so ask whether to keep them, hide them, or build v7 from a Cinema HUD without them.
   Use a new `--final7` flag and keep every protected pack unchanged.
3. **Focus Frame** (the owner's choice):
   - **a) Check it on HDMI:** load `hud_focus_b`, set Focus Frame: Yellow, then MENU → Setup → HDMI Settings → HDMI
     Info. Display → On, and look at the monitor. No new build is needed.
   - **b) Draw our own frame in Cinema HUD:** first find, offline, where Sony keeps the focus area position and size
     (a model value or what libObj sends to VDF), and how to hide Sony's frame.
4. **HDMI own UI:** a camera look with Cinema HUD on and HDMI connected. Does our drawing reach the monitor?
5. **`hud_hdmi4k` camera test** (HDMI 4K Info+Face): when the owner has the camera and the monitor together. Steps
   are in its README.
6. **v6 known limits still unchecked** (v6 README §6): a flash of Sony's screen when coming back from MENU / Fn /
   Playback with Hide; Exposure Info in 120p Open Gate, 4K Open Gate and with 6K ON.
7. **yanispap credit (issue #12):** the promise was "credit if the method holds up on the owner's camera". It did
   (12-24, Sony's redraw count). Ask the owner whether to add the credit. It needs a README change and a push
   approval.
8. **Still open from 12-23** (that section's §5): the rest of the v5 tests; Face Track 120p alone vs Sony's DMM
   error; the 2027 release; housekeeping (`src/opengate_7m3/README.md` up to a15c, delete
   `src/cinema_hud/*.wipemap_wip`).
9. **RAW:** only when the owner asks, in the order in §3.5.

**Safety before any camera step:**
- every writer checks stock bytes, reads back and rolls back;
- never write `0x6433ccac`, `0x635d6106`, `0x63957d66`, `0x63957fe2`, `0x63957624`, `0x63689922`;
- never touch `/setting`, `/etc/ld.so.preload`, `Backup.bin`, `/system`, `/usr`;
- no unknown hardware register writes, no RAM assumed free, no new threads;
- the owner runs every camera and sudo command;
- never commit `*.MP4`, `*.XML`, zips, `camera_logs/`, `.venv`, firmware, private dumps or owner photos.

---

# Previous handoff (2026-12-23 17:10 +08:00) — A7 III MODS: final build v5 (Full HD Open Gate 24/30/60/120p), all private

**Superseded by the 2026-12-24 section above where they differ; still correct for everything that section does not
mention.** The section "Previous handoff (2026-12-22 18:40)" below is still correct for everything not mentioned here:
Fn Tiles internals, LCD desqueeze sites, False Color, Arri Curves, LCD Check, and the older walls.

Read these first, in this order:
1. `../AGENTS.md` in the research folder. Hard rules: RAM-only, verify stock bytes, read back, never flash.
2. This section.
3. The README of the mod you touch, `src/<mod>/README.md`. **Exception:** `src/opengate_7m3/README.md` stops at a12.
   Open Gate a13t…a15c is described in the places listed in §3.1.
4. `experimental/final_update_v5/README.md`: the user guide for the current final pack. It covers install, Open Gate
   modes, the power-cycle fix, limits and a test status table.

Paths: `<repo>` = this repository (`mods_menu_custom_opengate`, a git worktree). `<research>` = the folder that holds
it (`Sony-A7III-10bit-Research`, not a git repository). `~` = the owner's home folder.

---

## 0. Map: where everything is

### 0.1 Git

| What | Where | State |
|---|---|---|
| Working branch | `experimental/opengate-r726` in `<repo>` | local tip `11df5c3`, **65 commits not pushed** (everything since `89934f0`) |
| GitHub | `abetllacer/a7iii-mods-private`, remote `origin`. **The repo is PUBLIC despite its name.** | `main` = `b7ace77`; tag + release `final-update-v2` (target `b7ace77`); branch `experimental/opengate-r726` = `89934f0` (12-22b) |
| Helper branches (local) | `readme-fhd-opengate` (`cf23a50`), `main-v2-sources` (`b7ace77`) | both already in GitHub `main`; safe to delete |
| Owner's main checkout | `<research>/mods_menu_custom` (branch `main`, `666ea63`, behind GitHub) | **holds the owner's uncommitted work. Never edit, commit or switch it.** Its `.venv` runs the camera launcher. |

**Push rule (owner, 2026-12-23):** "Do not push anything to the github okay. This must stay private first."
- Full HD Open Gate, final packs v3/v4/v5, `hud_pendfix` and every source after v2 stay **local** until the owner
  releases them. The README teaser on GitHub says "Coming in 2027".
- Each push, PR, issue reply, release or post needs the owner's **fresh, explicit yes** for that action.
- Since the rule, the owner approved only these: README commits `4ab9cc9` and `cf23a50`; the issue replies; v2
  sources + `LICENSE` + `BUILDING.md` + release `final-update-v2`.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

What GitHub `main` (`b7ace77`) holds:
- the root README with the H1 teaser box "Coming in 2027 — Full HD Open Gate is already working" (malware warning
  removed);
- the 12-22b final pack `experimental/final_update_v2/`;
- the **v2 sources** (merge `d77d938`), `android/` installer v0.9.2 (`6c09ea8`), scrubbed personal paths (`b0988cd`);
- the root `LICENSE` (GPL-3.0, own code) and `BUILDING.md` (`b7ace77`).

Release `final-update-v2` assets: MLV2.TAR, libJit.so, manifest.json, run_a7m3_ram_test.py, SHA256SUMS,
A7IIIModsInstaller-Final-v0.9.2.apk (`887e54af…`).

### 0.2 Packs (`MLV2.TAR` + `libJit.so`, RAM-only; each folder has `SHA256SUMS`, `BUILD_INFO.txt`, `README.md`)

| Folder | What | MLV2.TAR sha256 | Status |
|---|---|---|---|
| `<repo>/MLV2.TAR`, `experimental/cinema_update/`, `experimental/final_update/` | production / Cinema Update / 12-20 final | `128439d9…` / `c9dd80f0…` / `eab022e2…` | **protected, never rebuild** |
| `experimental/final_update_v2/` | 12-22b final (public) | `86d2715f…` | on GitHub `main` + release; **protected** |
| `experimental/final_update_v3/` | 12-23: v2 + Open Gate a13u (HD 24/30/60p) | `a7eae8b6…` | private |
| `experimental/final_update_v4/` | 12-23b: + HD 120p, auto switch, HUD red-frame clean-up, HUD HD guides | `70f15195…` | private, owner: "all working" |
| **`experimental/final_update_v5/`** | **12-23c: v4 + Open Gate a15c (Face Track 120p allowed)** | **`03abe2cbae3dd8e9b42f07ebbee8a16cd2c7261ccb65d3e59472d71e2d5a956b`** | **current final, private**; libJit `97950f59…`; byte-identical to the camera-tested `opengate_f120` pack |
| `experimental/hud_pendfix/` | test pack: v5 + Cinema HUD `3a4a16db…` + launcher receipt fix | `24cf8005…` | private, **not camera-tested** |
| `experimental/opengate_*`, `hud_*`, `fntiles_update`, … | Test packs from the work. Each README holds steps, camera results and log folders. | | research only |

Checked 2026-12-23 17:05: `shasum -a 256 -c SHA256SUMS` passes for v5, `hud_pendfix` and v2.

**v5 contents** (MODS menu order; hooks from `BUILD_INFO.txt`):
- Pro 422 Advanced `39aac775`
- Cinema HUD `2eda7b20`
- Face Track 120p `9af3f91d`
- Film Sims 3D `f7e604d1`
- Recipe Lab `9896e093`
- Arri Curves `9996a4d1` (S-Cinetone measured)
- Full Touch Menu `24ec76dc`
- 6K 24p/30p `462a18e6`
- Mods Tab Look `d3c6cf78`
- **Open Gate 3:2 `636dce7f` (a7mods-a15c)**
- False Color `00bf3ad3` (v2.12)
- Fn Tiles `3b665e15` (a15)

That is 12 mods, the loader's limit.

**Builders** (in `tools/cinema/`):
- `build_final_pack.py` → v2.
- `build_ogrowtest_pack.py` with `--final` (v3), `--final4`, `--final5`, `--hudpend`, plus one flag per test pack.

Run them from `<repo>` with `../mods_menu_custom/.venv/bin/python tools/cinema/<builder>.py <flag>`. They check that
the protected packs are unchanged and pin every mod's sha256; a rebuild must give the pinned bytes or fail.

**Private share for the owner's colleague:**
- `<research>/private_share/A7III-MODS-v5-private-20261223c/` plus `.zip` (sha256 `ec832ecc…`).
- Made by `tools/share/make_private_share.py`: `git archive` at `38ca26f`, no history, personal paths replaced by
  the env settings `A7M3_WORK`, `A7M3_BIONZ`, `A7M3_ZVE10`, `RECIPE_LAB_SRC`, `A7M3_RE_PYTHON`.
- Verified at the time: 11 mods rebuild byte-identical. Never publish it.

### 0.3 Mod sources (`<repo>/src/`) and tests (all run 2026-12-23 17:00–17:08, all OK)

| Mod | Source | Tests | Notes |
|---|---|---|---|
| Open Gate 3:2 | `src/opengate_7m3/` (`build_opengate_7m3.py`, generator `tools/opengate/gen_og_fhd.py`) | `test_opengate_7m3_unicorn.py` **113 OK** (needs env, §0.4) | public build = a15c |
| Cinema HUD | `src/cinema_hud/` + `src/cinema_common/` | `test_cinema_hud_unicorn.py` **30 OK** (`hud_pendfix` source) | v5 has `2eda7b20`; the working tree is the pendfix version `3a4a16db` |
| Fn Tiles | `src/fn_tiles/` | **18 OK** | unchanged since 12-22 |
| False Color | `src/false_color/` | **64 OK** | unchanged since 12-22 |
| Arri Curves | `src/arri_curves/` | **14 OK** | unchanged |
| Launcher | `run_a7m3_ram_test.py` (root + every pack), `tools/cinema/launcher_receipt_fix.py` | `test_run_a7m3_ram_test.py` **5 OK** (run without `-I`), `tools/cinema/test_launcher_receipt_fix.py` **10 OK** | receipt fix only in `hud_pendfix` |

Open Gate docs:
- `docs/OPENGATE_BEYOND_4K24.md`, `docs/OPENGATE_HD60_PLAN.md`, `docs/OPENGATE_HD120_PLAN.md`;
- the test-pack READMEs `experimental/opengate_{fhd,rowtest,hdbisect,hdmargin,hdfront,hd60,hd,hd120*,f120}/README.md`;
- the v4/v5 READMEs and the commit messages (`git log 89934f0..HEAD`).

Other docs: `docs/SLOG3_LOW_ISO_RESEARCH.md`, `docs/issue_replies_2026-12-23.md`, `docs/FN_MENU_RESEARCH.md`.

### 0.4 Firmware, tools, external sources

- **Firmware 4.04 inputs** (read-only, never commit):
  - `<research>/emulator/a7m3_inputs/av-cam.bin`: the RTOS image, VA base `0x635C6000`, PA = VA − `0x60000000`.
  - `<research>/emulator/a7m3_extracted_404/usr/lib/*.so`: libObj, libmpr, viewUnified2/4, …
- **Python:** `<research>/research/tools/re_venv/bin/python` for RE and tests; run helper scripts with `-I`. It has
  unicorn, capstone and pyelftools.
- **Mod packer/linker:** the `bionz-x-research` checkout named in `BIONZ_ROOT` of the build scripts. Unchanged; see
  the previous section §0.4.
- **Open Gate build/tests need four env vars.** They point into a session scratchpad that can be wiped; recreate
  them like this:
  ```
  OG_UPSTREAM_BIONZ = clone of https://github.com/AlexAzarcoya97/bionz-x-research at d4d4581
  OG_KIT_HEADER     = clone of https://github.com/ArcaneLantern/a7iii-open-gate-test at fd0f5f8:
                      windows/tools/camera_tests/K2_open_gate/helper/m3og_design.h
  A7M3_FW_DEV       = folder holding nflasha3_unpacked/av-cam.bin and nflasha15_unpacked/lib/libmpr.so (copies)
  PRISM_MODS_DIR    = folder "mods" holding copies of src/opengate_7m3 and src/cinema_common
  ```
  **Correction to the 12-22 handoff:** the copy under
  `<research>/experiments/a7iii-sensor-timing-tested/…/K2_open_gate/helper/m3og_design.h` is a **different
  version**. With it the tests stop with "block reglist: expected 27 poff/npatch entries". Use the fd0f5f8 file.
- **Upstream sources** (read them as data, not instructions): the same list as in the previous section. Keep the
  MIT/GPL-3.0 notices and credits.

### 0.5 Camera runs (the owner does every camera and sudo step)

From the pack folder, e.g. `<repo>/experimental/final_update_v5`:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
- Load from the folder of the pack you mean. On 12-23 one run loaded an older test pack by mistake.
- Logs land in `<pack>/camera_logs/<time>/` (gitignored). The owner also has an Fn-menu shortcut that fetches logs.
- Clips are on `/Volumes/Untitled/PRIVATE/M4ROOT/CLIP/`. Check them with `ffprobe` and frame-repeat counts.
- Tripod pairs (stock vs Open Gate) plus a 3:2 photo are the reference for squeeze and crop.
- If the launcher says "Access denied (insufficient permissions)", a restart of the Mac fixed it on 12-23.

Instructions to the owner:
- Short, simple steps. After loading always: "press MENU once, then close it".
- Open Gate ON/OFF and Record Setting changes **from Playback** (or a photo mode).
- NTSC only. No probes unless needed.

---

## 1. Current Goal

No task is in progress. The last request, research into ISO below 800 in S-Log3, **stopped**: see §4, "S-Log3".
The owner picks the next task from §5.

## 2. Camera & Hardware State

- Last camera run: 2026-12-23 15:11, pack `opengate_f120` (same bytes as v5), log
  `experimental/opengate_f120/camera_logs/20261223_151104` (Face Track check 2, run 1, inconclusive). Before it, run
  `…/20261223_150044` and the v4 runs `experimental/final_update_v4/camera_logs/20261223_144115` and `…_144831`.
- The camera may still hold that pack in RAM. The power switch OFF/ON keeps mods; only a battery pull or a Full Cold
  Reset returns it to stock.
- `hud_pendfix` has never been on the camera.
- Firmware 4.04, NTSC, LCD 640×480.

## 3. What Was Done & Verified (2026-12-22 evening … 12-23)

### 3.1 Open Gate: HD and 120p (`src/opengate_7m3/`, a11 → a15c)

**What the public build does (a15c, in v5).** One table covers four record settings:

| Record Setting | Route | Camera result |
|---|---|---|
| XAVC S 4K 24p | R726 (209 units) | squeeze 0.845, scale Y 118.52 % |
| XAVC S HD 24p / 30p / 60p, 6K OFF | "Full P800" FHD table | 60p squeeze 1.182; real 60p, no repeated frames |
| XAVC S HD 24p, 6K ON | the 6K path (a12) | squeeze 0.845, tag 1920×1280 |
| XAVC S HD 120p | "LV +180" (Sony's live-view sensor readout) | tripod: 97.8 % × 97.7 % of the 3:2 sensor, squeeze 1.183, 1.502:1 |

There are 291 units in all. Not recorded at 120p: about 2.6 % of the height (bottom) and about 1 % each side.

**Auto switch:**
- a15: at each Playback entry, Open Gate reads the Record Setting and swaps to the matching tables.
- a15b: it also swaps while Playback stays open.
- Unsupported settings: it stays idle. A failed switch stops.
- A Record Setting change made in the movie-mode MENU shows a glitchy live view **until the next Playback press**.
  This is expected. Tell the owner to change settings from Playback.

**Face Track 120p (a15c):**
- It may stay ON with Open Gate in every mode. Camera: face boxes sit on faces at the top and bottom of the frame;
  the 120p clip has no repeated frames.
- Sony's log repeats `Open: ERR_DMM_RET_CODE!: -5` and `FATAL! Sequence_HfrMovieSplit.cpp:422` in that combination.
  Nothing visible goes wrong.
- Whether Face Track alone does the same is **not checked**. The owner skipped that check: "its all working anyway".

**Other rules:**
- 120p Open Gate needs 6K OFF.
- First-use guard: before writing, each mode checks the other modes' memory for stock values, else
  `refused_not_stock`.
- Power-on repair at Playback covers 4K and HD. At 120p the power-on reset blanks the 120p sensor column until
  Playback repairs it, so turn the power off from a photo mode (v4 guide).

**Camera-verified by the owner:**
- the v4 module (HD rates, 120p switch, HUD guides: "all working");
- the a15 / a15b switches;
- a15c with Face Track.

**Emulator only:** the 120p 3:2 file tag, the 120p power-on repair, unsupported settings, the failed-switch stop.
**Not checked:** photo-mode live view while 120p Open Gate is ON; Pro 422 Advanced at 120p with Open Gate.

**How HD was reached** (commits `27c8ead`…`8e78e81`, details in the test-pack READMEs):
- a12: HD 24p through the 6K path works.
- a12r–a12t: extra rows on the HD drive repeat frames, with constant damage in the bottom rows.
- a12u: the cause was the 26 after-scaler front-end fields being raised. Raising only the before-scaler fields gives
  smooth 1080p 24p, squeeze 1.184.
- a13t: HD 60p; all three variants clean.
- a13u: one HD mode at pace 800.

**How 120p was reached** (commits `196f345`…`abeb7fc`, `docs/OPENGATE_HD120_PLAN.md`):

| Build | Result |
|---|---|
| a14t / a14u | fail: end-of-frame slack, then an AIF busy loop |
| a14v | 455 +64 clean with R726's full 65-field stripe set; 420 +100 and 390 +204 fail on AIF5 |
| a14w | the side crop came from the CalcRC 3:2 byte cropping a 1.683:1 input; the 15:9 byte fixes the width (+72: 99.6 % × 89.6 %) |
| a14x | a shorter line fails at +64 (sensor family limit) |
| **a14y** | **LV +180 on the live-view readout: the keeper** |

### 3.2 Cinema HUD

- **v4/v5 (`2eda7b20`):**
  - Red frame clean-up: after the frame turns off, a whole-screen repaint for 4 renders. Owner-verified that the
    frame no longer stays on the LCD after recording.
  - Guides follow HD Open Gate: FHD → Top, FHD120 → Centred (owner-verified).
- **Blink:** it still blinks about 3 times, then stays (`hud_blink` result, parked).
- **`hud_pendfix` (`3a4a16db`, commit `a1c65b4`, not camera-tested):**
  - The clean-up uses Sony's libObj "full redraws pending" byte at `+0x12f3430`. This is the method from GitHub
    issue #12. Fingerprint checks fall back to the old method.
  - `HUD_BLINK_RENDERS=1`: the blink flips at Sony's renders.
  - The same pack carries the launcher fix for issue #7: a 3-byte `GET_FILE2` receipt read, up to 3 reads, verdict
    ok/bad/unknown, and "CAMERA REFUSED" → exit 1.
  - Camera steps: `experimental/hud_pendfix/README.md`.

### 3.3 GitHub work on 2026-12-23 (owner-approved, each once)

**README** on `main`:
- `4ab9cc9`: teaser box first; malware warning removed.
- `cf23a50`: the title made an H1. Checked with GitHub's markdown renderer.

**Issue replies posted** (drafts in `docs/issue_replies_2026-12-23.md`):

| Issue | Topic | Comment id |
|---|---|---|
| #12 | red frame (yanispap) | 7984852479 |
| #11 | sources / licence | 7984853106 |
| #10 | Open Gate strip after power cycle | 7984853716 |
| #8 | 8-bit 50M + 6K FHD | 7984854478 |
| #7 | loader on an Asia-region camera | 7984855484 |

#5 (feature request) has no reply. Promises now public, and their state:
- sources and APK move to `main` with the 2027 release: v2 done;
- a root LICENSE: done;
- tagged releases: v2 done;
- yanispap gets credit if the #12 method holds up on the owner's camera: **pending the `hud_pendfix` camera test**.

**v2 sources on `main`.** Owner choices: "v2 only", "GPL-3.0", "Yes, v2 release", credit "After camera test".
- All 11 buildable v2 mods rebuild byte-identical from `main`.
- No personal paths, emails or agent paths.
- No Full HD Open Gate content.

**Discord:** a user complained about copying. The owner: "nah, its not even his". No credit change.

### 3.4 S-Log3 below ISO 800 (research only)

- `docs/SLOG3_LOW_ISO_RESEARCH.md` (commit `11df5c3`) has the offline findings: where the menu gets its ISO range,
  Sony's existing digital pull (2/3 and 1 stop), the gamma gain-offset check, and that the per-gamma values are
  filled at boot.
- Nothing was built or run on the camera.

## 4. Walls / dead ends (do not retry)

- **S-Log3: the read-only probe was stopped by a safety check.** While building it, a safety classifier stopped the
  agent's firmware tracing. **Do not resume that probe work.** If the owner asks again, tell them it was stopped and
  leave it.
- **4K 30p open gate:** not possible (`docs/OPENGATE_BEYOND_4K24.md`).
- **HD drive with raised after-scaler front-end fields** (a12r–a12t): repeated frames. Only the before-scaler fields
  may change.
- **120p:** these all failed (a14t, a14u, a14x):
  - line times shorter than Sony's: 429, 420, 390;
  - taller readouts on the HD 120p drive;
  - LV +72.

  120p stripes need R726's full 65-field set (a14v).
- **120p full width with the CalcRC 3:2 byte** crops the sides. The 15:9 byte loses height. LV +180 is the chosen
  compromise.
- **Changing the Record Setting in the movie-mode MENU while Open Gate is ON:** glitchy live view until a Playback
  press. This is by design.
- **Cinema HUD Blink:** parked. `hud_pendfix` tries render-paced flips.
- **Loader limit of 12 mods**, never NULL the postRender slot on OFF, no `/dev/mem` reads inside Sony's Fn tile
  handlers, LCD-only desqueeze and False Color, no true 3840×2560 encode: unchanged; see the previous section §4.

## 5. Exact Next Steps (owner decides; ask first)

1. **`hud_pendfix` camera test** (`experimental/hud_pendfix/README.md`). Check:
   - the red frame clears after recording;
   - Blink keeps blinking while recording;
   - `--run` prints the camera's receipt.

   If all pass: fold it into a v6 with `build_ogrowtest_pack.py`, and add yanispap to the README credits. The credit
   needs a push approval.
2. **The rest of the v5 test** (`experimental/final_update_v5/CAMERA_TEST.md` and README §7):
   - photo-mode live view with 120p Open Gate ON;
   - the 120p 3:2 tag;
   - the 120p power-on repair;
   - Pro 422 Advanced at 120p with Open Gate;
   - the 4K / 6K / Pro 422 / power-on parts.

   Record the results in the v5 README §6.
3. **Face Track 120p alone vs Sony's DMM error:** `experimental/opengate_f120/README.md`, "Check 2, run 2". It needs
   no new build.
4. **Parked, owner's call:** centre or trim the 120p window; viewfinder/HDMI desqueeze; issue #5.
5. **2027 release:** v3–v5 sources and Full HD Open Gate to `main` only when the owner says so. The same scrub and
   rebuild checks as v2 apply (`tools/share/make_private_share.py` shows the scrub).
6. **Housekeeping:**
   - bring `src/opengate_7m3/README.md` up to a15c;
   - delete `src/cinema_hud/*.wipemap_wip`;
   - leave `experimental/opengate_hd120f/lv180_vs_photo.png` uncommitted, since images are not committed.

Safety before any camera step:
- every writer checks stock bytes, reads back and rolls back;
- never write `0x6433ccac`, `0x635d6106`, `0x63957d66`, `0x63957fe2`, `0x63957624`, `0x63689922`;
- never touch `/setting`, `/etc/ld.so.preload`, `Backup.bin`, `/system`, `/usr`;
- never commit `*.MP4`, `*.XML`, zips, `camera_logs/`, `.venv`, firmware or private dumps.

---

# Previous handoff (2026-12-22 18:40) — A7 III MODS: final build 2026-12-22 (Fn Tiles, Open Gate LCD desqueeze)

**Superseded by the 2026-12-23 section above where they differ** (packs, pins, git state, Open Gate, open items).
Still the reference for Fn Tiles, LCD desqueeze, False Color, Arri Curves, LCD Check and the older walls.

Read first, in this order:
1. `../AGENTS.md` in the research folder (hard rules: RAM-only, verify stock bytes, read back, never flash).
2. This section.
3. The README of the mod you touch: `src/<mod>/README.md`. They hold every camera run with its log folder.
4. `experimental/final_update_v2/README.md`: the user-facing guide of the current final pack.

Paths: `<repo>` = this repository (`mods_menu_custom_opengate`, a git worktree). `<research>` = the folder that
holds it (`Sony-A7III-10bit-Research`, not a git repository). `~` = the owner's home folder.

---

## 0. Map: where everything is

### 0.1 Git

| What | Where | State |
|---|---|---|
| Working branch | `experimental/opengate-r726` in `<repo>` (worktree) | pushed to GitHub as a **backup branch** (2026-12-22); last pushed with the a10 fix |
| GitHub | `abetllacer/a7iii-mods-private` (private), remote `origin` | `main` = `c904b73` (12-22 final pack, new files only). Branches: `main`, `experimental/opengate-r726`, `cinema-update`, `android-mod-installer`, `android-v0.4.0-hardware-validated`, two `arrivederci` branches |
| Owner's main checkout | `<research>/mods_menu_custom` (branch `main`) | **Behind GitHub, holds the owner's uncommitted HANDOFF/README/FilmSims/android work. Never edit, commit or switch it.** Read it only (its `.venv` runs the camera launcher) |
| Last merge into `main` | `1e27dbd` (2026-12-20 final build) | the branch was merged up to `02ee4e4`; everything after it reached `main` only as the 8 files of `c904b73` |

Rules: commit locally whenever useful; **ask the owner before every push, PR, issue reply or post.** Never touch the
main `README.md` until the owner asks. Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

### 0.2 Packs (`MLV2.TAR` + `libJit.so`, all RAM-only)

| Folder | Version | MLV2.TAR sha256 | Status |
|---|---|---|---|
| `<repo>/MLV2.TAR` (root) | production, 8 mods | `128439d9…` | **protected, never rebuild** |
| `experimental/cinema_update/` | Cinema Update | `c9dd80f0…` | **protected, never rebuild** |
| `experimental/final_update/` | final 2026-12-20 (12 mods) | `eab022e2…` | **protected**; on GitHub `main`; base of every later pack |
| **`experimental/final_update_v2/`** | **final 2026-12-22b (12 mods)** | **`86d2715f3efd6ccf465101c3d7dd47c860bbeb8d3ae8a3a7dc9e8297dec99e14`** | **current final, on GitHub `main`**; libJit.so `909dea6a…`; Open Gate a10. (12-22 first version: `fa46d3ed…`, Open Gate a9.) Not yet loaded on the camera as one pack |
| `experimental/fntiles_update/` | test pack `fntiles-test-a20` | `53a0f19a…` | last pack on the camera (a20, Open Gate a10); has LCD Check, lacks 6K and NoTvNag; old S-Cinetone |
| `experimental/opengate_update/` | test pack a12 (Open Gate + FC + S-Cinetone) | `a982f706…` | old test pack |
| `experimental/false_color/`, `experimental/lv_probe/` | old test packs | `63a5fe91…`, `457d3a00…` | research only |

Builders (all in `tools/cinema/`, each checks the protected packs unchanged before and after and pins every mod's
sha256): `build_final_pack.py` (→ `final_update_v2`), `build_fntiles_pack.py` (→ `fntiles_update`),
`build_opengate_pack.py [--final]` (→ `opengate_update` / `final_update`). Run with
`../mods_menu_custom/.venv/bin/python tools/cinema/<builder>.py` from `<repo>`. A rebuild must reproduce the pinned
sha256 or fail.

**final_update_v2 contents** (order = MODS menu order): Pro 422 Advanced, Cinema HUD (a19, auto-on), Face Track 120p,
Film Sims 3D, Recipe Lab, Arri Curves (S-Cinetone measured), Full Touch Menu, 6K 24p/30p, Mods Tab Look, Open Gate 3:2
(a7mods-a10), False Color (v2.12, auto-on), Fn Tiles (a15 build, auto-on). Removed: Remove NTSC/PAL Banner (owner: no
banner after pack load even with it OFF; the cold-boot banner shows before mods load). Mods not listed as changed are
the 12-20 build's bytes.

### 0.3 Mod sources (`<repo>/src/`)

| Mod (menu name) | Source | Build → output | Tests | Pinned build |
|---|---|---|---|---|
| Open Gate 3:2 | `src/opengate_7m3/` | `build_opengate_7m3.py` → `build/OpenGate7M3.mod` (`--dev` → `build_dev/`, never packed) | `test_opengate_7m3_unicorn.py` **70 OK** + host sim `hosttest/` | `3ad4f7f1…` (a7mods-a10) |
| Cinema HUD | `src/cinema_hud/` (+ `src/cinema_common/`) | `build_cinema_hud.py` | `test_cinema_hud_unicorn.py` **24 OK** | `e21eaffe…` (a19) |
| Fn Tiles | `src/fn_tiles/` (+ `docs/FN_MENU_RESEARCH.md`) | `build_fn_tiles.py` | `test_fn_tiles_unicorn.py` **18 OK** | `3b665e15…` (a15) |
| False Color | `src/false_color/` | `build_false_color.py` | `test_false_color_unicorn.py` **64 OK** | `00bf3ad3…` (v2.12) |
| Arri Curves | `src/arri_curves/` (`research/s_cinetone_sony_measured.csv`) | `build_arri_curves.py` | `test_arri_curves_unicorn.py` **14 OK** | `9996a4d1…` |
| LCD Check (diagnostic) | `src/lcd_check/` | `build_lcd_check.py`; `decode_lcd_check.py <log dir>` | `test_lcd_check_unicorn.py` | `1a670fcb…`, test packs only |
| others | `src/pro_422_advanced`, `face_120p`, `film_sims_3d`, `recipe_lab`, `menu_touch_full`, `sixk_2430`, `tv_nag`, `lv_probe`, … | unchanged since the 12-20 build | | |

Test results above: all five run 2026-12-22 18:30, all OK (182 tests; Open Gate now 70, so 190). Shared headers in `src/cinema_common/`:
`cinema_sys.h` (syscalls, logs, `/dev/mem` maps), `cinema_pr_hub.h` (PRH1 render hub), `cinema_geom.h` (guide
geometry), `fnt_mbox.h` (Fn tile mailbox), `cinema_draw.h`.

Parked, uncommitted: `src/cinema_hud/*.wipemap_wip` (an abandoned "map Sony's wipes" diagnostic; safe to delete).

### 0.4 Firmware, tools, external sources

- **Firmware 4.04 inputs** (read-only, never commit): `<research>/emulator/a7m3_inputs/av-cam.bin` (RTOS image, VA base
  `0x635C6000`, PA = VA − `0x60000000`), `<research>/emulator/a7m3_extracted_404/usr/lib/*.so` (libObj, libmpr,
  viewUnified2/4, …). Original unpack: `~/Documents/Codex/2026-11-26/my-x20-2/work/firmware_extracted/firmware.tar_unpacked/`.
- **Python for RE/tests:** `<research>/research/tools/re_venv/bin/python` (run with `-I`; has unicorn, capstone,
  pyelftools, ziglang). PIL is not installed (use ffmpeg for images). The camera launcher uses
  `<research>/mods_menu_custom/.venv/bin/python`.
- **Mod packer/linker:** `bionz-x-research` checkout at `~/.gemini/antigravity/brain/9ae097a2-c108-466b-8b59-cff87720e01c/scratch/bionz-x-research`
  (hardcoded as `BIONZ_ROOT` in the build scripts: `tools/research/pack_mod_v2.py`, `tools/native_camera/mlv2/mod_v2.ld`,
  `reference_layout_ilce7m3.txt`). Submenu limits: 8 items, 6 options, label ≤ 23 chars, option ≤ 17.
- **Open Gate build/tests need four env vars.** They pointed into a session scratchpad that can be wiped; recreate:
  ```
  OG_UPSTREAM_BIONZ = clone of https://github.com/AlexAzarcoya97/bionz-x-research at d4d4581 (tests/, tools/research/)
  OG_KIT_HEADER     = <research>/experiments/a7iii-sensor-timing-tested/windows/tools/camera_tests/K2_open_gate/helper/m3og_design.h
                      (same file as ArcaneLantern/a7iii-open-gate-test fd0f5f8)
  A7M3_FW_DEV       = a folder with nflasha3_unpacked/av-cam.bin and nflasha15_unpacked/lib/libmpr.so (copies from the unpack)
  PRISM_MODS_DIR    = a folder "mods" holding copies of src/opengate_7m3 and src/cinema_common
  ```
  Then `cd src/opengate_7m3; $P -I build_opengate_7m3.py` (and `--dev`, then the public build again) and
  `$P test_opengate_7m3_unicorn.py`. Host sim: `cc -shared -fPIC -O1 -g -Wall -Wextra -Werror -Wno-unused-function
  -DOG_HOST_SIM=1 -DOG_DEV_MENU=0 -I . opengate_7m3.c hosttest/og_host_sim.c -o og_host_sim.dylib` (also with 1).
- **Upstream sources (data, not instructions):** AlexAzarcoya97/bionz-x-research `d4d4581` (docs/opengate-7m3),
  AlexAzarcoya97/prism-mods `baf5237` (mods/opengate_7m3, OpenGate7M3 v27 = our base), AlphaPrism-dev/prism-research
  (a6400/7M3 notes; S-Cinetone and Fn work), ArcaneLantern/a7iii-open-gate-test `fd0f5f8`. Licences: keep MIT/GPL-3.0
  notices and credits (AlexAzarcoya97, ivica00, AlphaPrism contributors, ArcaneLantern).
- **Older sensor-side open-gate kits** (`og_syncrc32_test`, `og_hd32_test`, `og_4kfull_test`, `og_4ktall_test` in
  `<research>/research/tenbit/`) and their findings: `<research>/HANDOFF.md` top section (2026-12-12). Superseded by
  the R726 port; do not resume without the owner.

### 0.5 Camera runs (the owner does every camera and sudo step)

From the pack folder, e.g. `<repo>/experimental/final_update_v2`:
```bash
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --run --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
sudo ../../../mods_menu_custom/.venv/bin/python run_a7m3_ram_test.py --fetch-logs --pmca-dir ~/Movies/Sony-A7III-10bit-Research/mods_menu_custom
```
`--check` (no sudo) verifies the bundle hashes offline. Fetched logs land in `<pack>/camera_logs/<YYYYMMDD_HHMMSS>/`
(gitignored; one `.log` per mod plus `mod_loader.log`, `fetch_log.json`). The owner also has an Fn-menu shortcut that
fetches logs. Clips: SD card `/Volumes/Untitled/PRIVATE/M4ROOT/CLIP/` (sometimes `Untitled 1`); check with `ffprobe`
(tkhd 3840×2560 = 3:2 tag).

Instructions to the owner: short, simple steps; after loading always "press MENU once, then close it"; Open Gate ON/OFF
only from Playback or a photo mode, Record Setting XAVC S 4K 24p; no needless probes. The owner uses NTSC only.

---

## 1. Current Goal

The 2026-12-22 final pack is done and pushed. No task is in progress. Candidate next tasks are in §5; the owner picks.

## 2. Camera & Hardware State

- Last camera run: **a20**, 2026-12-22 18:47, pack `fntiles-test-a20`, log `experimental/fntiles_update/camera_logs/20261222_184735`
  (LV Desqueeze picks from the menu: owner confirmed). Before it: a19, log `…/20261222_180608`.
  Open Gate was left **ON** (LV Desqueeze Top). The camera may still hold that pack in RAM (power switch OFF/ON keeps
  mods; only a battery pull / Full Cold Reset returns to stock).
- `final_update_v2` has never been loaded on the camera as one pack (each mod version in it ran on the camera).
- Firmware 4.04, NTSC, LCD 640×480 (4:3).

## 3. What Was Done & Verified (2026-12-20 … 12-22)

### 3.1 Open Gate 3:2 (`src/opengate_7m3/`, menu "Open Gate 3:2")
- Port of upstream OpenGate7M3 v27 into our loader. Public build = **R726 only** (6000×4000 full sensor squeezed into
  3840×2160, 23.976p): 209 units / 409 bytes, byte-exact apply and restore, stock-byte checks, read-back, rollback.
  Guard 0x40 locked, never written. Lockouts: 6K active, Face Track 120p, `G+0x3c` (`0x6433ccac`, read only).
  Pro 422 Advanced 4K rows coordinated (36 bytes left alone). Gate: ON/OFF only in Playback or stills, never in movie or
  REC; Record Setting must be 4K 24p.
- **Options:** LV Desqueeze Top | Centred | Off (default Top), 3/2 File Tag On | Off (libmpr tkhd hook → 3840×2560).
- **Camera-verified:** R726 (C0015 vs C0014 0.845× vertical), 3:2 tag (24p tagged, 30p stays 16:9), with Pro 422
  Advanced 4K 24p 200M, Playback route.
- **Power-on repair (a7mods-a7, camera a14, log `…/20261222_161118`):** power switch OFF/ON puts the 7 sensor reglist
  words (`0x046F04E0..0x046F1410`, the only writable-data block) back to stock → black bottom strip + banding baked
  into clips. PRH1 hub slot 6 tick checks the units at each Playback entry and stores again only those at stock. Owner
  workaround if needed: Playback → Open Gate OFF → ON.
- **LV desqueeze on the LCD:** a5 (rewrite Sony's layout messages) and a6 (`0x63D7B33C`, which is the HDMI chooser)
  had **no effect**. Found with LCD Check (log `…/20261222_165836`): the LCD window = VPH margins `0xF3445008`
  (photo 0/52, movie 60/60). Layout routine `0x635DA380` → LCD/EVF chooser `0x63D7B202` (display type 0 = LCD, aspect
  at +4, placement 1 centred movie / 9 top photo) → 16:9 handler `0x63A6E8E4` (H/8 = 60/60), 3:2 handler `0x63A6E918`
  (H/18 = 26/26, top 0/52).
  - a8: `0x63D7B22E` `03d0 → 05d0` (16:9 uses the 3:2 handler; context `4368012b03d006d3022b0ed1`). Camera a17: bars
    26/26.
  - a9: + `0x63A6E92A` `3bd1 408a → 12d0 3ae0` (centred 3:2 → Sony's top code; context `012b3bd1408a122171f706f3`).
    Camera a19: picture at top (0/52), HUD follows, clean. Each halfword alone is valid code. Writer re-maps the page
    for every store (`pg_t` maps one page; a held pointer into another page would dangle — the tests caught this).
  - Unicorn `TestSonyBars` runs Sony's real chooser for every display type × aspect × placement × raster: only
    display 0 + placement 1 changes.
  - Not seen on camera: Open Gate **OFF** with Top (both sites put back).
  - **a10 (camera a20, owner confirmed):** an LV Desqueeze pick no longer waits for Open Gate OFF/ON. `og_cfg_dsq`:
    in a photo mode or Playback it calls `dsq_put` at once (repair lock, av-cam identity, contexts, read-back; a
    mismatch puts the previous layout back, else pending); in movie mode it sets `dsq_want`/`dsq_held` and the
    Playback-entry check writes it (`dsq=deferred`, then `OG_FIX … dsq=written(…)`). Up to a9 a pick only stored the
    choice. Cosmetic: when the `hooks(cfg)` log line fills the 200-byte line buffer, its newline is lost and the
    `OG_DSQ change=…` header is glued to it (shorten that text in the next build).
- Clips: 3840×2160 squeezed; Premiere: 3840×2560 sequence, Scale Height 118.52; untick hardware decoding if
  "Error retrieving frame".

### 3.2 Cinema HUD (`src/cinema_hud/`)
- GPU postRender drawing through the PRH1 hub (slot 0), zero hooks, no `/dev/mem` writes. Options: Red Frame, Frame
  Blink, Social Guide (1:1/4:5/9:16), Guide Area (Auto / 16:9 video / Open Gate 3:2). Auto-on at pack load.
- Fn tile mailbox: 14 guides (adds 16:9+9:16/4:5/1:1 and Sony's markers 4:3 … 2.35:1) and Grid (thirds, with any guide).
- Geometry `og`: 0 16:9 (640×360 from row 60), 1 Open Gate squeezed, 2 desqueezed centred (row 26, 428 high),
  3 desqueezed top (row 0). Auto reads av-cam read-only (`og_read_cls`, `dsq_read` reads both desqueeze sites; the top
  page only when the branch is patched). Refresh every 1 s in `hud_step`; **never** inside Sony's Fn tile presses.
- Camera: a17 one full restart while pressing the Guides tile (Auto + desqueeze, first run of that combination; cause
  never found). a17b/a18/a19 same steps: no restart. a18 fixed the grid blink (see walls).

### 3.3 Fn Tiles (`src/fn_tiles/`, `docs/FN_MENU_RESEARCH.md`)
- Movie mode only: Drive Mode → False Color (Off/Rec709/S-Log3/Atomos/Skin), Flash Mode → Guides (14), Wireless Flash →
  Grid (Off/Thirds). Photo mode passes through to Sony. Owner must put Wireless Flash in an Fn slot once.
- 2 libObj hooks (reference layout `0x063cdcc4`, `0x06ad5a7c`: GEN_Label::setText and the image record lookup) + patches to
  `CmnViewProcessDataMgr` in **both** viewUnified2 and viewUnified4 (+0x2a4e58; the Fn view uses vu4's own instance —
  a1–a3 patched only vu2). Talks to Cinema HUD / False Color through `fnt_mbox.h` on the GraphicsEngine.
- Icons 64×60 (the tile button skips pictures larger than itself; Sony's are 70×60; ours at 80 wide never showed).
- Auto-on (loader flag 8). Mods start at the **first MENU set-root**, so after loading Fn shows Sony's tiles until
  MENU is opened once (fixing that needs a new loader core; core.bin cannot be rebuilt).
- Camera: a4 works, a5/a6 almost lag-free, a10/a11 icons OK, a15 guides/grid used in a17–a19.

### 3.4 False Color (`src/false_color/`)
- Display-only, LCD only: swaps Sony's stored LCD colour tables (RTOS RAM) for false-colour ones and asks Sony's display
  code to reload; restores on OFF / palette Off; legend drawn via PRH1 slot 5. EVF and recordings unchanged.
- v2.9 accepted by the owner (legend), v2.10 in the 12-20 build, v2.11 Off option + auto-on, v2.12 re-arms the redraw
  request every render until the pick shows (camera a6: 20–225 ms).

### 3.5 Arri Curves (`src/arri_curves/`)
- Curve: ARRI Classic | S-Cinetone. S-Cinetone rebuilt from Sony's whitepaper graphs (grey 40.5 %, top 109 % = code
  1019). Camera 2026-12-21 (pack a12): works, 100–105 % highlights reach the file; black, grey and top not measured.
  RED IPP2: no public numbers; exact only via the owner's own download of RED's LUTs.

### 3.6 LCD Check (`src/lcd_check/`, diagnostic, not in the final)
- Read-only snapshots of VPH registers av-cam's own driver touches (`lcd_regs.json`), PRH1 slot 7, auto-on. Decode:
  `$P -I src/lcd_check/decode_lcd_check.py experimental/fntiles_update/camera_logs/<dir>`.

### 3.7 Final pack 2026-12-22
- Built by `tools/cinema/build_final_pack.py`; hashes, hook overlap and 12-mod limit checked; protected packs unchanged;
  same size as the camera-tested a19 pack. Guide `experimental/final_update_v2/README.md` (install, Open Gate
  power-cycle fix, what's new, limits, test status). Pushed to `main` as `c904b73` (8 new files; root README untouched).

## 4. Walls / dead ends (do not retry)

- **Loader limit 12 mods** (`core.c V2_MAX_MODS`; core.bin has no source here and cannot be rebuilt safely). Adding a
  mod means removing or merging one. Merge pattern: fold small features into an existing mod as submenu items (done for
  LV Desqueeze + 3/2 tag inside Open Gate).
- **Movie LCD bars do not come from Sony's layout messages** (a5) and `0x63D7B33C` is HDMI (a6). Use the LCD chooser
  sites above.
- **Removing the bottom strip** under the top layout: the layout code only expresses bars above/below; no bars = the
  picture stretched 12.5 % tall. Filling without distortion needs a display-scaler crop (720×480, 40 px cut each side);
  none found. Owner said "nevermind".
- **Viewfinder/HDMI desqueeze:** not done; display types 1/2 untouched by both sites.
- **HUD blinking:** Sony's offscreen buffer is not cleared every frame, so see-through drawing blinked; solid colours
  fixed it. Older approaches (writing the movie plane `0xfe33a000` with a keeper thread) blinked: see `HANDOFF_OSD_BLINK.md`.
- **Never NULL the GraphicsEngine postRender slot on OFF** (camera restart, `ecd5e5c`).
- **`/dev/mem` reads inside Sony's Fn tile handlers** were removed (a18) after the a17 restart; keep it that way.
- **True 3840×2560 or 3240×2160 encoding** ruled out (encoder level limit / less detail).
- **Sensor-side open gate** (full 6000×4000 at 24p) does not fit a 23.976p frame; HD full-height and the ~20 fps kit
  failed (`<research>/HANDOFF.md`).
- **Remove NTSC/PAL Banner** did nothing visible after pack load; removed from the final.
- **Premiere frame errors** on mod clips = Apple hardware decoder; files are clean (ffmpeg strict decode).
- **In-camera playback** of 4:2:2 10-bit clips glitches (Sony's decoder); files are fine.

## 5. Exact Next Steps (owner decides; ask first)

1. **Camera check of `final_update_v2` as one pack** (Full Cold Reset, load, MENU once): Fn tiles, guides, False
   Color, Open Gate ON from Playback, record, power OFF/ON + Playback repair, then **Open Gate OFF with LV Desqueeze
   Top** (expect `dsq=written(stock)` in `opengate_7m3.log` and the 60/60 bars back). Record results in the mod
   READMEs and `final_update_v2/README.md` §6.
2. **GitHub issue #10** (Open Gate black strip after power cycle): fixed by the a14 repair, now in `main`. Draft a reply;
   post only with the owner's yes. Issues #5, #7, #8 each have one owner reply; check whether they need more.
3. **Main README / Android app**: only when the owner asks (README describes `final_update_v2`; `android/` is protected).
4. **Viewfinder desqueeze** (optional research): EVF = display type 1 in the chooser `0x63D7B202`; offline first
   (Unicorn on Sony's code), then a test pack.
5. **If the restart ever recurs**: fetch logs right away; suspects are Sony's own OSD drawing vs HUD (av-cam
   `VdfSrvcDrawOsdUtility` via `0x63D79D00`).
6. Housekeeping: delete `src/cinema_hud/*.wipemap_wip`; the S-Cinetone black/grey/109 % levels could be measured on a
   test chart.

Safety before any camera step: stock-byte checks in every writer, read-back, rollback; never write `0x6433ccac`,
`0x635d6106`, `0x63957d66`, `0x63957fe2`, `0x63957624`, `0x63689922`; never touch `/setting`, `/etc/ld.so.preload`,
`Backup.bin`, `/system`, `/usr`; never commit `*.MP4`, `*.XML`, zips, `camera_logs/`, `.venv`, firmware.

---

# Older handoff (2026-12-08 and earlier) — history, superseded by the section above

# Sony A7 III (`ILCE-7M3` FW `4.04`) Custom Mod Loader v2 — Complete Handoff

**Last Updated:** 2026-12-08 04:05 (movie-mode bar FIXED and camera-verified for Recipe Lab + Film Sims 3D: movie OSD plane is `/dev/mem` PA `0xfe33a000`, see §4.32. Pro 422 + RL/FS3D clips are clean in VLC; glitches are only the camera's own playback, which cannot decode 4:2:2 10-bit. Earlier: 2026-12-08 03:00 (added `Pro422Bitrate.mod` covering all 6 NTSC modes — 10/10 Unicorn + full QEMU Tab 7 ON/OFF verified; pre-change working 5-mod pack backed up in `backup_pre_pro422_20261208/`, see §4.30). Earlier: MTF stock tabs work / Tab 7 open (`HANDOFF_MENU_TOUCH.md`), guard fix, Tab 7, key IDs, banner, FS3D install checks, auto-lock, dial lock, OSD fix, stock colour on OFF (§4.18–§4.29, camera-verified).
**Pack Directory:** `<workspace>/mods_menu_custom/`
**Emulator Directory:** `<workspace>/emulator/`
**Status (2026-12-09, §4.36):** pack **`MLV2.TAR` `ba116dfa…` + `libJit.so` `898ea523…`** = stability pack + photo banner back on the camera's own `/dev/stream` views + Picture Effect guard (RL skips PE recipes under an active FS3D look; FS3D holds BYPASS while RL's recipe uses a PE). Unicorn RL/FS3D/P422 pass, transport 5/5, `--check` Bundle OK. **Camera PASS 2026-12-09 10:14 (§4.36):** photo banners show for both mods, PE guard works both ways, no crash. Previous: `aaeb4a0a…` (§4.35, photo banner still missing on camera), in `backup_pre_peguard_20261209/`.
**Status before (2026-12-08, §4.33):** pack **`MLV2.TAR` `4f1502b0…` + `libJit.so` `001cb06d…`** = `a05a8637` + Pro 422 read-only pre-state log line (not yet on camera). Previous: **`MLV2.TAR` `a05a8637…` + `libJit.so` `890e37e1…`** (6 mods; RecipeLab.mod 10,776 B, FilmSims3D.mod 157,428 B) is camera-verified: movie-mode bar works, Pro 422 records High 4:2:2 10-bit. Open: MTF touch in the MODS tab (`HANDOFF_MENU_TOUCH.md`), C0009 recorded stock 4:2:0 with Pro 422 on (§4.32). Earlier status: Custom **6-mod bundle** (`MLV2.TAR` `c1bc83b9…` + `libJit.so` `d7ab3bbe…`) verified in Unicorn + QEMU `sony-a7m3` (`A7M3_RAM_INSTALLED`, `PERSISTENT_UNCHANGED`, Tab 7 `Mods 1/1` visually verified with all 6 mods, `Pro 422 Bitrate` toggled ON→OFF with all 30 blocks verified in live QEMU RAM). Ready for physical A7 III RAM-only USB camera test.

---

## 1. What Has Been Built & Verified

### Custom `MODS` Tab Pack (`mods_menu_custom/`)
Built via `build_custom_pack.py` into `MLV2.TAR` (`266,240` B, `sha256=e6f567e196207d70a39f7882d13ee709355be9b90f63ff128c8e213732b6aa8f`) and `libJit.so` (`17,116` B, `sha256=875de296f849427bf52bed702d8de2e1f8a5876ab3ceaaefa96606211a610584`), both at the pack root (key-ID fix §4.4, banner keeper §4.5, FS3D install checks §4.6). Earlier packs: `backup_pre_installcheck_20261207/` (`5eabb524…`), `backup_pre_banner_20261207/` (`a665b259…`). The guard-fix pack before it (`035f573d…`) is kept in `backup_pre_keyfix_20261207/`. `components/guard` = fixed guard (`sha256=e495dc1c…a4a5`, 69,812 B). The previous pack (`4e87fa02…`, old gcc guard) is kept in `backup_pre_guard_fix_20261207/`.

| Mod File | Menu Label | Size | FNV-1a / Notes | Verification Status |
|---|---|---|---|---|
| `ArriCurves.mod` | `Arri Curves` | stock renamed | `fnv=0xababc041` (renamed from `Arrivederci.mod`; `HelloA7M3.mod` removed) | Packed & extracted in QEMU |
| `MenuTouchFull.mod` | `Menu Touch Full` | `3,824` B | Rebuilt from upstream fix `c642def` (§4.27), live-touch callback compiled out | **Works on camera in stock tabs**; MODS tab not touchable. Open, see `HANDOFF_MENU_TOUCH.md` (§4.29) |
| `ModsTabLook.mod` | `Mods Tab Look` | stock | Tab 7 `MODS` styling | Packed & extracted in QEMU |
| `RecipeLab.mod` | `Recipe Lab` | `8,544` B | `fnv=0x5f33ee0c`; 1:1 port of `voxivoid/recipe-lab-sony-pmca` (all 77 looks across 12 brands, native `viewUnified2.so` APIs, live preview + persists across power cycles) | **Camera-verified** (§4.18–§4.26) |
| `FilmSims3D.mod` | `Film Sims 3D` | `157,064` B | `fnv=0xb02d192d`; 56 embedded `ZPLOOK01` hardware 3D LUT + 3x3 matrix + 8-coef + 96-knot EC gamma looks injected into LIRO (`CC_Cap` + `CC_MonLV` + `EC_DIR`), baked into recorded video & JPEGs (100% RAM-only) | **Camera-verified** (§4.17–§4.26) |
| `Pro422Bitrate.mod` | `Pro 422 Bitrate` | `1,968` B | `fnv=0x689ee1ca`; 100% `.rodata` (30 blocks, 108 B, 0 hooks, 0 relocs): all 6 NTSC modes → High 4:2:2 10-bit (4K 24p/30p 150M, HD 24p/30p/60p 194M, HD 120p 200M) | **PASSED** Unicorn 10/10 + QEMU Tab 7 ON/OFF (§4.29); ready for camera test |

> **Important Runtime Note:** Both `RecipeLab.mod` and `FilmSims3D.mod` hook `libObj.so` `EventManager::push` (`0x06B23F88`). Toggle one **OFF** in the `MODS` menu before turning the other **ON** (`core.bin` safely refuses overlapping hooks on the same address).

---

### Part 1: `RecipeLab.mod` (`src/recipe_lab/`)
- **Source files:**
  - `gen_recipes_header.py` → `recipe_lab_data.h` (77 recipes = `FACTORY (ST)` + 76 looks in 12 brand groups, parsed from `voxivoid/recipe-lab-sony-pmca`).
  - `recipe_lab.c`, `recipe_lab_trampoline.S`, `build_recipe_lab.py`, `test_recipe_lab_unicorn.py`.
- **Relocations:** `8/8` `RLC1` relocations (1 in `libObj.so` + 7 in `viewUnified2.so`). Note: `rl_vu_api` `.word` table lives inside `.text` in `recipe_lab_trampoline.S` (before `rl_trampoline_end`) so `pack_mod_v2.py` relocates all 7 `viewUnified2.so` pointers automatically.
- **Controls (when ON):** `LEFT`/`RIGHT` cycles recipes, `UP`/`DOWN` jumps brands, `ENTER` locks current look & clears OSD pill, `MENU` passes through cleanly.
- **Unicorn test (`test_recipe_lab_unicorn.py`):** Verified Classic Chrome → `KEY_RIGHT` Classic Negative → `KEY_DOWN` Fuji Pro 400H → `KEY_MENU` passthrough → `KEY_ENTER` lock + OSD clear.

### Part 2: `FilmSims3D.mod` (`src/film_sims_3d/`)
- **Source files:**
  - `zvp_color_shm.h`, `a7m3_color.ld`, `build_liro_hook.py` → `a7m3_color_blob.h` (`2,634` B freestanding Thumb-2 LIRO hook compiled from `ZVE10-Plugin/liro/zvp_color_hook.c` adapted to A7 III `4.04` `uint16_t[109]` EC gamma `bit_depth=7`).
  - `film_sims_3d.c`, `film_sims_3d_trampoline.S`, `build_film_sims_3d.py`, `test_film_sims_3d_unicorn.py`.
  - Embeds `zvp_zplook_default_only.h` (`145,852` B, 56 pre-trained `ZPLOOK01` looks) + `a7m3_color_blob.h` (`2,634` B) + OSD pill banner (`1/1` `RLC1` reloc in `libObj.so`).
- **Dual-side Unicorn test (`test_film_sims_3d_unicorn.py`):** Verified `fs3d_life(1)` installs LIRO hook at `0x64864000`, patches VTable A/B, executes `thunk_live_0` (`0x648649f3`) in RTOS VA space writing `lut_en=1`, `lut_ptr=0x64860ad0`, `ec_dir[0]=0x64861124` (`bit_depth=7`), 3x3 matrix + `aux+0xAE`, and restores stock `ec_dir[0]=0x63e7f708` on `fs3d_life(0)` `BYPASS`.

---

## 2. Verified Sony A7 III (`ILCE-7M3` FW `4.04`) Addresses & Memory Map

### Critical Runtime LIRO Memory Discovery (from real QEMU boot log)
Real A7 III `4.04` LIRO boot log reported:
- `ram  64696c80 + 000bcc34`
- `bss  63f99839 + 0064e335`
- **`tail 6481b300 + 00000004`**
- **`limit 648c5ffc + 00000004`** (~664 KiB free between `tail` and `limit`)

Therefore `FilmSims3D.mod` uses the runtime-safe free LIRO tail (do **NOT** use `0x64760000`, which collides with runtime LIRO heap!):
- **`SHM` VA / PA:** `0x64860000` / `0x04860000`
- **`CODE` VA / PA:** `0x64864000` / `0x04864000`

### A7 III `4.04` `av-cam.bin` 3D LUT Pipeline (`FilmSims3D.mod`)
- `coord_out` (`*(param2 + 0x64)`) offsets `+0x0C..+0x50` and `aux + 0xAE` match ZV-E10 (`0x63d934f0`, `0x63aebc82`).
- `EC_DIR`: `0x647293A0`; stock `ec_dir[0]`: `0x63e7f708`.
- `EC_Gamma` records are **`109 x uint16_t` (`218` B, `bit_depth=7`)**, NOT `uint32_t`.

### A7 III `4.04` `viewUnified2.so` Native APIs (`RecipeLab.mod`, ref base `0x1436C000`)
- `_Znwj`: `+0x15867C` (ARM PLT, bit0=0)
- `ParamList::ParamList(int)`: `+0x15D230` (ARM PLT, bit0=0)
- `ParamList::add`: `+0x15C7B8` (ARM PLT, bit0=0)
- `CmnViewModelIfWrapper::requestModelExecute`: `+0x15AA58` (ARM PLT, bit0=0)
- `ParamInt::ParamInt(int)`: `+0x1617CD` (Thumb)
- `getModelSingleton()`: `+0x161951` (Thumb)
- `"@M00B"`: `+0x63FC55`
- **Commands:**
  - Creative Style (`cmd 0x26`): `0x17f`=style (`1..12, 14`), `0x182`=con (`-3..+3`), `0x185`=sat (`0` for MONO/SEPIA), `0x188`=sharp (`-3..+3`).
  - White Balance (`cmd 0x12`): `0x136`=mode (`1`=Auto, `14`=Kelvin), `0x13f`=`kelvin/100` (`25..99`), `0x139`=ab (`-7..+7`), `0x13c`=`-gm` (negated).
  - Picture Effect (`cmd 0x5b`): `0x2b4`=pe (`0`=Off, `1..13`).
  - DRO: `Model = getModelSingleton(); Model->vtable[+0x44](0x27, val)` (`0`=Off, `1`=Auto, `2..6`=Lv1..5).

### A7 III `4.04` Event Hook & OSD
- `libObj.so` `EventManager::push`: `+0x00863F88` (ref `0x06B23F88`), 12-byte prologue `2de9f04184b0044602af0846`.
- OSD framebuffers (`640x480` RGBA4444, pitch `0x500`, `0x96000` B each): `OSD_A_PA = 0x22A80000`, `OSD_B_PA = 0x22B16000`.

### Safety Rules (NEVER Violate During Bring-Up)
- **100% RAM-only** until physical camera tests pass: never touch `/setting`, `/etc/ld.so.preload`, `Backup.bin`, `/system`, `/usr`.
- **Forbidden A7 III addresses:** `0x6433ccac`, `0x635d6106`, `0x63957d66`, `0x63957fe2`.

---

## 3. Toolchain & Exact Build / Test Commands

- **Python RE venv** (`ziglang`, `unicorn`, `capstone`, `pyelftools`):
  `<workspace>/research/tools/re_venv/bin/python`
- **Compiler flags (Zig):** `-target thumb-linux-gnueabi -mcpu=cortex_a5` (do NOT use `-mno-movt` or `--target=thumbv7-linux-gnueabi`).

```bash
PY=<workspace>/research/tools/re_venv/bin/python
BASE=<workspace>/mods_menu_custom

# 1. Rebuild & test RecipeLab.mod
$PY $BASE/src/recipe_lab/build_recipe_lab.py
$PY $BASE/src/recipe_lab/test_recipe_lab_unicorn.py

# 2. Rebuild LIRO hook blob, rebuild & test FilmSims3D.mod
$PY $BASE/src/film_sims_3d/build_liro_hook.py
$PY $BASE/src/film_sims_3d/build_film_sims_3d.py
$PY $BASE/src/film_sims_3d/test_film_sims_3d_unicorn.py

# 3. Repack MLV2.TAR + libJit.so
$PY $BASE/build_custom_pack.py
```

---

## 4. Sony A7 III (`sony-a7m3`) QEMU Emulator Setup & Status

- **Directory:** `<workspace>/emulator/`
- **Compiled QEMU v11.1.3 (SDL2):** `emulator/sony-a6400-qemu-11.1.3/build/qemu-system-arm`
- **Staged A7 III `4.04` firmware inputs:** `emulator/a7m3_inputs/` (extracted from `<local_path>`)
- **Homebrew deps installed:** `dosfstools` (`mkfs.fat`) & `mtools` (`mcopy`); prepend `/opt/homebrew/opt/dosfstools/sbin:/opt/homebrew/sbin:/opt/homebrew/bin` to `PATH` when regenerating FAT images.
- **Scripts:**
  - `emulator/launch_a7m3_emulator.sh` — interactive SDL launcher with serial console.
  - `emulator/run_a7m3_sdl.sh` — SDL run helper.
  - `emulator/auto_verify_a7m3_mods.py` — automated boot + `mlv2_ram_launch.sh` injection + receipt verification.
- **Verified in QEMU:**
  - `mlv2_ram_launch.sh` expects `MLV2.TAR` staged at `/tmp_bt/mlv2/p000` + `touch /tmp_bt/mlv2/usb_ready` (NOT `/RAMKIT/MLV2.TAR` on SD).
  - Real QEMU receipt confirmed: `A7M3_RAM_READY im_pid=158`, `card.tar: OK`, `MLV2_RESULT=0`, and all 5 `.mod` files extracted into `/tmp_bt/mods/`.
- **Remaining 1-step QEMU UI check (Not Yet Visually Confirmed on Tab 7):**
  - During interactive SDL testing, the A7 III screen went black after ~60s idle (Auto Power Save), and pressing/holding `M` did not open the MENU.
  - **Next session first action (if testing in QEMU):** Inspect `bionz-x-research/docs/evidence/0808-*.md` (`run145`) at `<scratch>/bionz-x-research` to get the exact `sony-a7m3` MENU key / QMP input sequence and wake-from-Auto-Power-Save key, then capture a screenshot of Tab 7 `MODS` showing all 5 mods (`Arri Curves`, `Menu Touch Full`, `Mods Tab Look`, `Recipe Lab`, `Film Sims 3D`).

### 4.1 Session 2026-12-07 findings (Tab 7 check: BLOCKED by guard freeze deadlock in QEMU)
- **Key sequence (from bionz E0793/E0794, confirmed):** QMP `send-key` qcode `ret` (1000 ms hold) through Language → Privacy → Set Area/Date/Time → Area → `Date/Time Setup`: `down`(150), `ret` (editor), `ret` (accept JAN-1-2018), `down`×2, `ret` → PlayMemories `ret` → version notice `down`, `ret` → shooting screen `P`. MENU = qcode `m`. Wake from Auto Power Save = half-press `s` (README). Mods appear from the next MENU root (press MENU twice). Then `right` ×6 for Tab 7.
- **Why the old `auto_verify_a7m3_mods.py` never left the Language screen:** it injected first; the guard `install` ptrace-freezes `im.elf` (`State: t`), so no key can be handled until the install finishes.
- **The install never finishes in QEMU (2/2 boots this session):** `mlv2_guard.c freeze()` attaches threads in TID order with a blocking `waitpid` and no timeout. It reaches TID 398 `psm_dig_level_m`, which goes from `S osal_rcv_msg_tmo` (before the trigger, also with the SD card inserted) to `D msleep` once the freeze starts, with `SigPnd=0x40000` (SIGSTOP) pending forever. Likely cause: its kernel call waits on `uipc_proxy_*` threads that were already stopped. The freeze runs at about 1 thread per guest second in QEMU, so it always overlaps a psm cycle. run145 (Hello pack) probably got lucky with timing. Receipt stops at `MLV2_RESULT=0` / second `TARGET`; there's no `A7M3_RAM_INSTALLED`.
- **Correction (same day, §4.2):** releasing the other threads did NOT free TID 398. `osal_rcv_msg_tmo` turns any pending signal into an uninterruptible `msleep` loop, so the thread never reports SIGSTOP while one is pending. It isn't a dependency deadlock.
- Tools and evidence: `emulator/run_tab7_evidence/` (`boot_tab7.sh`, `ctl.py key|shot|ser|qmp`, thread dump `threads_run1_hang.txt`).

### 4.2 Guard fix + Tab 7 verified (2026-12-07)
- **Source:** `src/guard/mlv2_guard.c` (the original is `mlv2_guard.c.orig`, copied unchanged from bionz `tools/native_camera/mlv2/`; the bionz repo is NOT modified). Build:
  `$PY -m ziglang cc -target arm-linux-musleabi -mcpu=cortex_a5 -static -O2 -s -Wall -Wextra -Werror -DMLV2_TARGET_ILCE7M3=1 src/guard/mlv2_guard.c -o src/guard/guard_ilce7m3`, then `cp` it to `components/guard` and run `build_custom_pack.py`.
- **`freeze()` changes:** (1) attach every thread first, then collect stops with `WNOHANG` (2 s window); (2) after the window, a non-main thread still in kernel `D` with our SIGSTOP pending is **parked** (`FREEZE_PARKED`). It can't run a user instruction without first entering signal-delivery-stop, and it's skipped by `pcs_clear()`. Any other non-stopping thread fails the attempt (`-96`), which is retried up to 8×. (3) `resume()` detaches the stopped threads first, waits up to 20 s for late stops, and then sends `SIGCONT` to discard any pending SIGSTOP, so `im.elf` can't group-stop after the guard exits (`RESUME_PARKED`/`RESUME_STUCK`).
- **QEMU receipt (fixed pack):** `FREEZE_PARKED tid=398 state=D`, `FREEZE threads=177 attempt=1`, `INSTALLED shim=08268800..08268bf0`, `RESUME count=176 result=0`, `STATE hooks=v2 v1_build=-1 shim=shim`, `A7M3_RAM_INSTALLED`, `A7M3_RAM_PERSISTENT_UNCHANGED`, `A7M3_RAM_USB_DONE`.
- **Tab 7 screen:** `Mods 1/1`: `Arri Curves OFF`, `Film Sims 3D` (blank), `Menu Touch Full OFF`, `Mods Tab Look ON`, `Recipe Lab` (blank). A blank value is by design: `core.c state_text()` returns `""` for disabled *action*-type mods (`ERR` would mean a load failure).
- **Menu navigation:** in the menu, `left`/`right` page through every page and wrap across tabs. MODS is the last tab: `right` from `★ My Menu Setting` (1/1) reaches MODS, and `right` from MODS wraps to Camera1 page 1, so `left` once from Camera1 page 1 = MODS. Holds of 1 s can auto-repeat, so use 200–300 ms. Act within ~60 s of the last key, or Auto Power Save blacks the screen (QEMU doesn't recover).
- **Repro scripts:** `emulator/run_tab7_evidence/{boot_tab7.sh, wizard.sh, inject_and_menu.sh, ctl.py}`.
- **Not verified yet:** the fixed guard on hardware; the bionz host ptrace test (`test_mlv2_guard_host.py` needs Linux). (Toggles: see §4.3.)

### 4.3 Toggle test of all 5 mods in QEMU (2026-12-07) — finds a key-ID bug in Recipe Lab + Film Sims 3D
- **Installs:** the fixed guard installed cleanly on 3 more boots (it parked tid 398/399/404 in `D`, `attempt=1`, `RESUME result=0`), including one install made while the wizard was still on the Privacy screen.
- **Power save:** do this first after the wizard: `set_pwr_save_30.sh` (Setup2 → Pwr Save Start Time → 30 Min → OK). Without it the screen blacks out after 1 min and can't be woken (`s`, `ret`, `m`, `spc` all tried).
- **New scripts:** `wait_language.sh` (compares the screen against `lang_ref.ppm`), `inject_only.sh`, `menu_to_mods.sh`, `set_pwr_save_30.sh`. The menu reopens at its last page.
- **Evidence:** `emulator/run_tab7_evidence/toggles/*.png` plus `run1_logs.txt` and `run2_logs.txt`.

| Mod | Result in QEMU |
|---|---|
| Arri Curves | ON/OFF both work: `mod_on`/`mod_off`, `arrivederci on=1/0 gamma=w` |
| Menu Touch Full | ON/OFF both work (`mod_on`/`mod_off 04050000`) |
| Mods Tab Look | OFF/ON both work (`mod_off`/`mod_on`); the tab header looks unchanged until the next menu root |
| Recipe Lab | Starts (`rl_on`, row shows `Active`, `action_close` logged, but the menu did **not** close in QEMU). The banner draws over the menu (`[SONY] FACTORY (ST) (1/77)` → `[ILFORD] ILFORD PAN F 50 (77/77)`). **The key mapping is wrong (see below)** |
| Film Sims 3D | Starts (`hook_installed 00000a4a`, `fs3d_on`, `Active`). The banner shows `[3D LUT] PRONEGHI (18/56)`, and `look`/`look_jump` change. **Same key-mapping bug.** No banner on the shooting screen; QEMU has no live image, so the LUT itself isn't visible |

- **KEY-ID BUG (both action mods):** the mods use Enter `0x15010052`, Up `…62`, Down `…72`, Right `…82`, Left `…92` and MENU `…102`. Those IDs were only ever checked in Unicorn with assumed values. What the real 4.04 firmware sends in QEMU:

  | QEMU key | ID the mod sees | Effect |
  |---|---|---|
  | `ret` | `0x15010062` | the mod treats it as UP |
  | `up` | `…72` | treated as DOWN |
  | `down` | `…82` | treated as RIGHT |
  | `right` | `…92` | treated as LEFT |
  | `left` | inferred `…a2` | not matched, so it passes through |
  | `m` | — | not matched, so it passes through |

  The firmware's own menu reacts correctly to all of these keys, so the firmware's IDs are the mod table **+0x10**. (ZV-E10 uses yet another table: Center `0x42`.) **Consequence:** once armed, a mod swallows Enter/Up/Down/Right everywhere, including inside MENU. Its "lock" ID (`0x52`) never arrives, so it **can't be disarmed or switched OFF from the Mods row**. Only Left and MENU pass through. Fixing it before any camera test means shifting every key ID by +0x10 in `src/recipe_lab/recipe_lab.c` and `src/film_sims_3d/*.c`. Left (`0xa2`) and the real MENU ID should first be confirmed with a raw-event log line. Then update the Unicorn tests, rebuild the pack, and re-run this QEMU test.
- (Fixed in §4.4.) Before the fix,, the two action mods are **not safe for the camera test as built**: the d-pad would be trapped until a power cycle. Arri Curves, Menu Touch Full and Mods Tab Look are fine.

### 4.4 Key-ID fix for Recipe Lab + Film Sims 3D (2026-12-07) — verified in QEMU
- **Firmware evidence:** in `emulator/a7m3_inputs/emmc.img`, `0x15010052` (the old Enter) occurs 89 times, while `0x15010062/82/92/a2` occur 5–6k times each. QEMU confirmed MENU = `0x15010112` (`menu_disarm`).
- **New table** (both `src/recipe_lab/recipe_lab.c` and `src/film_sims_3d/film_sims_3d.c`):

  | Key | Press | Release |
  |---|---|---|
  | Enter | `0x15010062` | `…61` |
  | Up | `…72` | `…71` |
  | Down | `…82` | `…81` |
  | Right | `…92` | `…91` |
  | Left | `…a2` | `…a1` |
  | MENU | `0x15010112` | — |

  The pre-fix sources are kept as `*.c.pre_keyfix`.
- **Core MENU post:** core.bin's `post_menu_key()` posts `0x15010102`, which doesn't close the A7 III menu. The mods now **retag that first post** (while `skip_first_menu` is set) to `0x15010112` (`menu_close` log), so starting an action closes MENU as designed. Any later `0x15010102` passes through untouched. A real MENU (`0x112`) always disarms. The proper fix is `KEY_MENU_EVENT` in bionz `core.c`/`ilce7m3_layout.py` (not changed here).
- **Diagnostic:** while armed, any unhandled `0x150100x2`/`0x150101x2` press is logged as `key_raw <id>`. Check the mod logs on the real camera for unexpected IDs.
- **Unicorn:**
  - `test_recipe_lab_unicorn.py` and `test_film_sims_3d_unicorn.py` now cover the new IDs, the core-post retag, the old `0x52` passing through, lock + release swallow, and MENU disarm. FS3D previously had no key coverage. Both pass.
  - Both fail on the old mods (verified with the backup copies).
  - Old test copies: `*.py.pre_keyfix`.
- **Pack:**
  - `MLV2.TAR` `a665b259…` and `libJit.so` `8419d320…`; the pins in `run_a7m3_ram_test.py` and `manifest.json` were updated by `build_custom_pack.py`.
  - The old action mods are in `backup_pre_keyfix_20261207/components/`.
  - QEMU SD image: `emulator/a7m3_sd_keyfix.img` (`boot_tab7.sh` now defaults to it and accepts an `SD=` override).
- **QEMU results** (`emulator/run_tab7_evidence/keyfix/*.png`, `keyfix_run_logs.txt`):
  - **Recipe Lab:** start → `rl_on`, `menu_close`, and the menu closes to the P screen.
    - Right/Right/Left/Down/Up → `recipe 0c/0d/0c`, `group_next 18`, `group_prev 08`.
    - Banner shows `[FUJI SIM] PROVIA (9/77)`.
    - Enter → `lock`, the banner clears and the d-pad goes back to the camera.
    - From the row: OFF → `rl_off`.
    - Restart, then MENU → `menu_disarm`; Down then reaches the camera.
  - **Film Sims 3D:** start → `fs3d_on`, `menu_close`.
    - Keys → `look 11/12/11`, `look_jump 16/11`, then Enter → `lock`.
    - From the row: OFF → `fs3d_off`.
    - Restart → Right → MENU → `menu_disarm`, and Down moves the menu cursor.
- **Still open (not caused by this fix):**
  - ~~The banner isn't shown on the P/live-view screen~~: fixed in §4.5.
  - Recipe Lab re-arms at idx 11 (Classic Chrome), not the last recipe, after OFF/ON.
  - The menu cursor resets to row 1 when MENU reopens.
  - QEMU has no live image, so neither LUT nor recipe effects can be seen.


### 4.5 Banner on the shooting screen (2026-12-07) — verified in QEMU
- **Cause (measured):**
  - On the P screen the panel scans OSD_A `0x22a80000` (VPH AIF ch53 `+0x20`, 16 bpp, pitch `0x500`, 480 lines), so the mods draw into the right buffer. `im.elf` maps it through `/dev/stream` (`rw-s 22a80000`), and `find_osd_maps()` matches that line.
  - Sampling the banner pixels with the QEMU monitor (`xp`) showed the banner appears on a key press, survives about 2–3 s, and is then wiped by the camera's own OSD repaint. The menu doesn't repaint that band, which is why the banner only showed there.
  - Note: busybox `dd` writes to `/dev/mem` at that address do **not** reach that memory, so use `xp` or the mod's own mapping to probe it.
- **Fix (both mods):** a **banner keeper thread**.
  - Started at the end of `on()` (`keeper_on <tid>`) through a raw `clone(0x50f00)` stub (`*_spawn_thread` in the trampoline `.S`) on a 64 KiB anonymous stack that is mmap'd once.
  - Each loop, the thread first blocks all signals, then checks six border pixels on OSD_A and OSD_B and redraws the banner **only if the camera painted over it**, then sleeps 50 ms.
  - It exits when the mod is disarmed (lock, MENU or OFF). `off()` waits up to 400 ms for it.
  - A compare-and-swap on `keeper` keeps it to a single thread; the BSS grew 32 → 48 B.
  - Pre-change copies: `*.pre_banner`.
- **Unicorn:**
  - Both tests now model `clone`, `nanosleep`, `sigprocmask` and anonymous `mmap2`.
  - They check the spawn (flags and stack), that no second keeper starts, no redraw while the banner is intact, a redraw after a repaint of both planes, signals blocked, the flag cleared on exit, and `off()` clearing the banner.
  - Both pass.
- **QEMU** (`emulator/run_tab7_evidence/banner/*.png`, `banner_run_logs.txt`):
  - **Recipe Lab:** start → banner on the P screen (`[FUJI SIM] CLASSIC CHROME (12/77)`). Right, then 8 s later still shown (`CLASSIC NEGATIVE (13/77)`). Lock → banner gone and stays gone.
  - **MENU disarm:** clean menu.
  - **Film Sims 3D:** start → banner; Down, then 8 s later still shown (`[3D LUT] CLASSICNEG (21/56)`). Lock → gone.
  - **Thread count:** `im.elf` tasks go 177 → 178 while armed, and back to 177 after lock or MENU every time.
  - The camera stayed responsive throughout.
- **On the camera, check:**
  - the banner during real live view;
  - that `keeper_on` appears in the mod log;
  - that shooting and recording aren't affected while a mod is armed (the keeper only reads 12 pixels every 50 ms and writes only after a repaint).


### 4.6 Pre-camera review + Film Sims 3D install checks (2026-12-07)
- **Review results:**
  - **Forbidden addresses:** FS3D writes none of `0x6433ccac`, `0x635d6106`, `0x63957d66` or `0x63957fe2`.
  - **Launcher:** `mlv2_ram_launch.sh` only reads `/setting` and `/etc/ld.so.preload` (hashing them before and after) and writes only to tmpfs `/tmp_bt`.
  - **Recipe Lab** changes **normal camera settings** through `requestModelExecute`: Picture Effect, Creative Style with contrast/saturation/sharpness, and WB with its A-B/G-M shift. The camera saves these like any menu change, so note your settings before the camera test.
- **FS3D RTOS window:** CODE PA `0x04864000`, SHM PA `0x04860000`, 32 KiB in all, between the RTOS boot log's `tail 6481b300` and `limit 648c5ffc`.
  - The `0x04760000` in the old file comment was stale. Fixed.
  - A stock QEMU boot shows the window (and all of PA `0x04810000..0x048c6000`) as zero. **But QEMU doesn't run the real warm-boot path** (the `.data` snapshot window and the `0x6481B300` marker are empty in QEMU), so it **cannot prove the window is free on the camera**.
  - Dumps: `emulator/run_tab7_evidence/installcheck/{liro1,tail1}.bin`.
- **Fix 1 — never assume the window is free:**
  - A fresh install (no `ZPCL` magic) now requires all 32 KiB to be zero. Otherwise it is refused with `region_busy <first non-zero PA>` and `install_refused 19` (ERR 25), and nothing is written.
  - The banner then shows `[3D LUT] NOT INSTALLED (ERR n)`.
- **Fix 2 — re-hook after a camera OFF/ON:**
  - A warm boot restores `.data` (stock vtables and EC dir) but keeps RAM, so the old code saw the magic and skipped hooking.
  - It now checks the vtables:
    - **Pointing at our thunks:** already installed.
    - **Stock, and CODE byte-identical to this blob:** re-install (`rehook_after_warmboot`).
    - **Magic but foreign code:** refused (ERR 22).
    - **Unknown vtables:** refused (ERR 20).
    - **Thunks live but no magic:** refused (ERR 23).
  - FS3D's BSS now holds `install_err` (44/48 B used).
- **Unicorn:** `test_film_sims_3d_unicorn.py` adds:
  - foreign word in the window → refused, the window and vtables untouched, ERR 25;
  - fresh install;
  - warm boot (stock tables restored) → re-hooked;
  - magic with altered code → ERR 22, vtables stock.
  - All pass, and `test_recipe_lab_unicorn.py` still passes.
- **QEMU:** fresh install → `hook_installed`. VTable A now points into the hook (`0x64864107`), SHM magic is `ZPCL`, looks change, lock works, and the banner shows `[3D LUT] PRONEGHI (18/56)` on the P screen (`installcheck/*.png`).
- **On the camera:**
  - If FS3D shows `NOT INSTALLED (ERR 25)`, the window is in use. Note the `region_busy` PA from `film_sims_3d.log`, and don't force it.
  - After a camera OFF/ON and a reinstall, expect `rehook_after_warmboot`.

---

### 4.7 First physical camera run (2026-12-07) — loads; RL ERR + FS3D ERR 25

- **Host setup:** `.venv/` in this folder (`pyusb` 1.3.1, `libusb-package`, `pycryptodome`, which `pmca` needs). The camera must be in **Mass Storage** mode (`054C:0C02`); MTP (`0C03`) is refused. On macOS, libusb can only detach Apple's mass-storage driver as **root**: unmount the camera's volumes (`diskutil unmountDisk`), then `sudo .venv/bin/python run_a7m3_ram_test.py --run --yes`.
- **Transport:** OK (`a7m3_ram_test_log.json`): entry/service auth, `libJit.so` set then deleted, 13 chunks to `/tmp_bt/mlv2`, `usb_ready`. Receipt read `0x10000201` (not there yet, non-fatal).
- **On camera:** Tab 7 shows all mods. Results:

  | Mod | Result |
  |---|---|
  | Arri Curves | `ON` (effect not yet checked visually) |
  | Film Sims 3D | banner `NOT INSTALLED (ERR 25)`: the 32 KiB at PA `0x04860000` is **not zero on real hardware**. The check worked; nothing was written. |
  | Recipe Lab | `ERR` |

  The user then restored stock with a battery pull. The camera-side logs were lost.
- **RL ERR cause (from source):** RL and FS3D both hook `0x06b23f88` (`HOOK_ORIG 2de9f041…`). In `core.c` `toggle()`, a mod whose hook target bytes differ from `orig` gets `tgl_err 2` → `invalid=1`, and an invalid mod can't be toggled again until reload. So RL can't be turned ON while FS3D is ON, even when FS3D's own install failed with ERR 25. Whether FS3D was ON first still needs to be confirmed with the user. The QEMU toggle tests ran them one at a time.
- **Next:**
  1. Add a read-only log fetch (GET_FILE2 of `/tmp_bt/mods/*.log`) so logs come back before power-off.
  2. Find a free RTOS window for FS3D from the `region_busy` PA.
  3. Make the RL/FS3D exclusion explicit: one shared key hook, or document "turn the other OFF first".

### 4.8 RL + FS3D can now run together (2026-12-07) — FS3D hook moved to push+0x14

- **Camera confirmed the clash both ways.** RL alone works on the camera. FS3D ON while RL is ON → FS3D `ERR` (and the reverse, §4.7).
- **Fix (FS3D only; `RecipeLab.mod` unchanged):** FS3D now hooks `EventManager::push` at **+0x14 (ref VA `0x06b23f9c`)**, orig `0128804601d0032836d12046` (`cmp r0,#1; mov r8,r0; beq; cmp r0,#3; bne 0x06b24014; mov r0,r4`), instead of +0.
  - RL's +0 trampoline resumes at +0xc and runs into FS3D's patch, so both hooks chain. The loader's byte check no longer collides.
  - **Why +0x14, not +0xc:** +0xc..+0x17 would contain the return address of `bl 0x06b23e74` (= `+0x14`). A thread inside that call while the patch is written would return into the jump's data word. At +0x14 that return address is the patch's first instruction.
  - The callee `0x06b23e74` is just `return ev->u8[9]` (no side effects).
  - `fs3d_hook_entry` (trampoline .S) calls `fs3d_event_filter(ev = r5)`: 1 = swallow, 0 = pass. Swallow runs push's own epilogue (`r0=0; add r7,#8; mov sp,r7; pop {r4-r8,pc}`). Pass replays the 6 instructions and resumes at `0x06b23fa9` / `0x06b24015` (two RLC1 libObj words).
- **Tests:** `test_film_sims_3d_unicorn.py` runs the real 4.04 push bytes (32 B + 8 B callee) patched by the loader's template: every branch (types 1/3/0/5), swallow restoring `r4-r8`/`sp`, and chaining behind an RL-style +0 hook. All pass, and the RL test still passes.
- **QEMU** (`emulator/run_tab7_evidence/chain/`): RL ON+lock → FS3D ON (look/lock work) → both `Active` → RL OFF/ON while FS3D is active → FS3D OFF. No `tgl_err` in `mod_loader.log`.
- **If both are armed at once,** RL (+0) sees keys first and wins. Each one's MENU press disarms both.
- **Pack:** `MLV2.TAR` `00dc3afa61bea65fd4b246fa867bc37c1682db8722c3b0706fc9be5111bbb7fa`, `libJit.so` `42bdfa8791f402f257c04f48b0f264c23b20b5ef3aea8f4620e5136f2b2d0b7f`. Previous pack in `backup_pre_chain_20261207/`; sources in `src/film_sims_3d/*.pre_chain`.
- **Still open:** FS3D ERR 25 on real hardware (the RTOS window at PA `0x04860000` is busy). Needs the `region_busy` PA from `film_sims_3d.log`, which means a USB log fetch before power-off.

### 4.9 Read-only camera log fetch (2026-12-07)

- `run_a7m3_ram_test.py --fetch-logs` (as root on macOS, like `--run`):
  - It enters service mode through the same code as `--run`, which was factored into `enter_service_mode()` / `_leave_service_mode()` with the code moved verbatim.
  - It then sends only MOUNT, SET_FILE_PATH and GET_FILE2 for `/tmp_bt/mlv2/receipt` and `/tmp_bt/mods/{mod_loader,film_sims_3d,recipe_lab,arrivederci}.log` (via `/tmp/jiritsu/../..`). It always unmounts and leaves service mode.
  - Output goes to `camera_logs/<YYYYmmdd_HHMMSS>/` plus `fetch_log.json`.
  - It never uploads, deletes or runs anything on the camera.
- `test_run_a7m3_ram_test.py` (fake camera, 4 tests):
  - fetch is read-only and leaves the files unchanged;
  - a missing file → `not read`;
  - cleanup runs after a USB error;
  - `--run` and `--fetch-logs` are mutually exclusive;
  - the `--run` command sequence is identical to the pre-change runner (`run_a7m3_ram_test.py.pre_fetch`).
- **First camera fetch (2026-12-07 22:15):** all 5 reads returned `0x10000201`. That is the Jiritsu **parameter error** (E0525), not a denial. `GET_FILE2` reads 3 selector bytes (area 0 = `/tmp/jiritsu`, `0xFF` = DMM, transform 0, like `SET_FILE2`), and we sent 1. The `--run` receipt read has the same 1-byte bug (non-fatal; left unchanged to keep `--run` byte-identical).
  - **Fix:** `GET_FILE2_ARGS = 00 ff 00`.
  - **Path:** relative `../../tmp_bt/<name>` first (E0808: the path is joined to the area base; E0811 confirmed this form on 4.04), with `/tmp/jiritsu/../..` as the fallback.
  - The fake camera in `test_run_a7m3_ram_test.py` now enforces both rules (5 tests pass).
- **Also learned:** the camera still had the **old pack** (`e6f567e1…`, loaded 21:51). The RL+FS3D chaining fix (§4.8) has not been loaded on the camera yet.
- Root-owned output: `camera_logs/` is created by `sudo` (readable; `sudo chown -R $USER camera_logs` to tidy).

### 4.10 Camera run 3 (2026-12-07 22:26): RL + FS3D together on hardware; logs fetched

- **Load** (`--run`, pack `00dc3afa…`): `A7M3_RAM_INSTALLED`, `A7M3_RAM_PERSISTENT_UNCHANGED` (`/setting` manifest `ab7c382c…` before = after, no `ld.so.preload`). FREEZE 178 threads → RESUME 178.
  - New: the post-upload receipt read and the cleanup `MOUNT 00 01` both hit `GenericUsbException`. The camera dropped USB about 3 s after `usb_ready`.
  - Effect: possibly a leftover Jiritsu area mount until the next power cycle. Harmless, but `--run` should tolerate it (and its receipt read still sends the 1-byte GET).
- **Fetch** (`--fetch-logs`, `camera_logs/20261207_222707/`): 4/5 read **via `../..`** with `GET_FILE2 00 ff 00`. `arrivederci.log` returned `0x10000006` (not found; Arri wasn't switched on this session).
- **Chaining fix works on hardware.** `mod_loader.log` has RL `0c837000` on/off/on, then FS3D `12e03000` `mod_on`, with **no `tgl_err`**. RL stepped through recipes 12→23 and locked.
- **FS3D ERR 25 cause:** `region_busy 04860000`. The **first word of the kit window is already non-zero** on the real camera, so the whole 0x04860000 window is in use. It was all zero in QEMU, so the real RTOS uses this LIRO gap (likely dynamically).
- **Next:** a read-only page map of the gap `[LIRO tail 0x0481b300, limit 0x048c5ffc]` from the camera (which 4 KiB pages are zero, ideally sampled at idle / live view / after recording) to find a window that stays unused. Or move the kit out of the LIRO gap altogether.

### 4.11 Read-only RTOS page map in Film Sims 3D (2026-12-07)

- **When:** when the install is refused, FS3D now logs a survey to `film_sims_3d.log`, **once per ON** (`pmap_due`, set by `fs3d_life(1)` around its first `apply_3d_look`; key presses don't repeat it).
- **What it logs:**
  - `liro_tail <word at PA 0x0481b300>` and `liro_limit <word at PA 0x048c5ffc>`. The boot log's `tail 6481b300 + 00000004` has the same `addr + size` form as `ram 64696c80 + 000bcc34`, so these are probably 4-byte **variables**, not gap edges. The §2 "free between tail and limit" reading is unproven. In QEMU both words read 0.
  - `pmap <pa> <64 chars>` ×4: one char per 4 KiB page of PA `0x04800000..0x048fffff`. `.` = all zero, `0`..`f` = non-zero words ×16/1024.
- **Read-only:** every page is mapped `PROT_READ` (`page_nz_words`) and nothing is written. `fs3d_state` is now 48 B = `--bss 48`, enforced by a `_Static_assert`.
- **Tests:** Unicorn "P" (tail/limit words, 4 rows, exact chars `.0f8.`, kit page busy, only `PROT_READ` mmaps, range unchanged, no map on a key press, a new map on re-ON); emulated RAM extended to `0x04900000`. Runner tests still 5/5.
- **QEMU** (`emulator/run_tab7_evidence/pmap/`): with one marker byte written at PA `0x04860000` via `/dev/mem`, ON gives ERR 25 and the map shows only the marker page in `0x04800000..0x048c5fff`, with RTOS data from `0x048c6000`.
- **Pack:** `MLV2.TAR` `6ba195591285227b3224b2ea923a4052947e39975254c38bfc9eacb45492d0f4`, `libJit.so` `4e6576a6e766896d67fe1aaaa728771ee3ce1b3ff88e40c071b44ca1d9c34abc`. Previous pack in `backup_pre_pmap_20261207/`; sources in `src/film_sims_3d/*.pre_pmap`.
- **Camera plan:** load; FS3D ON in several states (just after boot, after a minute of live view, after a short video, after playback), switching it OFF between each; then `--fetch-logs`. Pick a 32 KiB run that is `.` in every map, ideally confirmed by the tail/limit words.

### 4.12 INCIDENT (2026-12-07 ~22:50): camera restarted while recording video with Film Sims 3D ON

- Pack `6ba19559…` loaded at 22:46 (`--run` OK). The user switched FS3D ON (banner `NOT INSTALLED (ERR 25)` = armed, not locked) and started a video. **The camera restarted.** No logs survived (RAM-only); nothing was fetched afterwards.
- With ERR 25, FS3D wrote **nothing to RTOS RAM**. While armed, three things run in `im.elf`, and **RecipeLab has the same three**:
  1. **Banner keeper thread** (§4.5): every 50 ms it checks 6 pixels on OSD_A/OSD_B (`/dev/stream` maps of PA `0x22a80000`/`0x22b16000`) and redraws a 580×28 banner if overwritten. **If movie REC repurposes or reconfigures those buffers, the keeper keeps writing into them.**
  2. `draw_banner()` called **inside `EventManager::push`** on events `0x15070300`/`0x15070190` while armed. If REC posts those at a high rate, the redraw cost lands in that event thread.
  3. The keeper is a raw `clone()` thread that **blocks all signals**. Any `im.elf` mechanism that signals every thread and waits for acks would stall.
- None of this was ever exercised with movie recording (QEMU has no REC path in our tests).
- **Until isolated:** lock (Enter) or switch OFF FS3D/RL before recording. Locking clears the banner, the keeper exits, and the hook only compares IDs.
- **Isolation plan** (one variable each; switch the camera OFF→ON and reload between crashes):
  - A: no action mod ON → record 10 s;
  - B: FS3D ON + **locked** → record;
  - C: RL ON + armed → record;
  - D: FS3D armed → record (expected restart).

  If B is fine and C restarts, it's the shared armed-state code (keeper/draw), not FS3D's hook.

### 4.13 First real page maps (camera, 2026-12-07 22:51–22:53)

- `camera_logs/20261207_225315/`: 3 FS3D ONs (each MENU-disarmed, then OFF), RL ON, stepped through 12→0→76→75, locked. No restart in this session. Persistent state unchanged.
- **`liro_tail` = `liro_limit` = `0xaaaaaaaa`.** So they aren't live pointers: the words sit inside a **`0xAA` fill pattern**.
- **Almost every page in `0x0481c000..0x048c5fff` is `f`** (≥15/16 words non-zero). Only `0x04800000..0x0481b000` (`e/d/c`, the `.data` snapshot) and `0x048c6000+` (past `limit`, real data, mixed values) differ. The 3 maps are identical.
- **Interpretation (unproven):** on hardware the boot fills the `tail..limit` area with `0xAAAAAAAA` (QEMU leaves it zero). That is why the zero-only check refuses the kit window: `region_busy 04860000` is the first `0xAA` word, not evidence of use. A pure-`0xAA` page is likely never-written memory; a page with other values is in use.
- **Next:** classify pages as zero / pure `0xAA` / count of other words. Take maps across states (boot, live view, **after REC**, playback). If the kit window stays pure `0xAA`/zero in every state, accept "only 0 or 0xAAAAAAAA" as free in `region_is_zero`.

### 4.14 FS3D installs over the camera's 0xAAAAAAAA fill (2026-12-07)

- **User report:** the earlier restart (recording started from M mode) could not be reproduced. Recording with RL + FS3D both ON no longer restarts. Keep §4.12 open but unconfirmed.
- **Install rule (`region_is_free`):** a fresh install needs every word of the 32 KiB window **and a 64 KiB guard on each side** (PA `0x04850000..0x04878000`) to be `0` or `0xAAAAAAAA`. Any other word refuses (ERR 25) and logs `region_busy <pa>`. This is an inference: §4.13 maps show the fill across `tail..limit`, and a page that kept the fill was never written. It's not proven that the RTOS never allocates there later.
- **Page map:** now taken on **every ON before the install check**. `.` = zero, `a` = only 0/fill, `0`..`f` = density of other words.
- **Tests:** Unicorn F1 (fill-only span → install, map `a`, guards untouched), F2 (data in the guard → ERR 25, nothing written, first word logged), F3 (data just outside the guards → install). All 10 sections pass.
- **QEMU** (`emulator/run_tab7_evidence/fill/`): fill written via `/dev/mem` from an SD file, then ON → `hook_installed`, magic `ZPCL`, both vtables hooked, banner `PRONEGSTD (17/56)`.
- **Pack:** `MLV2.TAR` `f7bc8a4d71fe3bd9590000a588dee9db26452558cf17d35ff766cfa7190cb79d`, `libJit.so` `fff546e9ba98cd22d7fb18d252bc48ce5c073d54938a00f5a25f6e0f130a362b`. Previous pack in `backup_pre_fill_20261207/`; sources in `*.pre_fill`.
- **On the camera, watch for:**
  1. a real look change on the live view;
  2. a recorded clip/JPEG baking the look;
  3. stability through REC, playback and menu (any restart → note the step);
  4. `--fetch-logs` before power-off: confirm `hook_installed` and that the map shows `a` around `0x04860000`.
- **After power-off:** pull the battery, or switch OFF first. A warm boot restores the vtables, and the hook re-installs next session (`rehook_after_warmboot`).

### 4.15 Camera run (2026-12-07 23:11): the tail area is NOT plain fill; word samples added

- `camera_logs/20261207_231141/`, pack `f7bc8a4d…`: still ERR 25. `region_busy 04850008`: the first non-fill word is 8 bytes into the lower guard. Nothing was written.
- **Map (fill-aware):** pages `0x0481a000..0x048c5fff` are uniformly `6`/`7`, so **about 40% of the words in every page are neither 0 nor `0xAAAAAAAA`**. That is a regular structure spread across the whole area (pool headers? a table? a second pattern?), not leftovers. So the §4.14 hypothesis that the area is plain fill is **wrong**. The earlier `f` maps counted the fill too.
- **Added:** on refusal, once per session, FS3D logs 4 read-only samples of 256 B (`dump <pa> w0..w7` × 8): around the first blocking word, the kit window `0x04860000`, the middle `0x048a0000`, and the first page after `tail` (`0x0481c000`). Unicorn F2 checks the format and that nothing is written.
- **Pack:** `MLV2.TAR` `0aa23dc484339f4c74f319e85e190a4e84f00866c97c462b666beeddedbbed89`, `libJit.so` `0332c767dcb2391b47562041e7e47874655e024a856f3e7c1fe167d036e91c6a`. Previous pack in `backup_pre_sample_20261207/`.
- **Next:** read the samples. If the area is a live RTOS pool or table, the LIRO tail can't host the kit. Find another home: e.g. memory the RTOS provably never maps, or a buffer the color pipeline already owns.

### 4.16 The tail area is DECAYED fill; FS3D accepts it (2026-12-07)

- **Camera samples** (`camera_logs/20261207_231409/`, 4×256 B at `0x04850000`, `0x04860000`, `0x048a0000`, `0x0481c000`): all 256 words are within **≤4 bits** of `0xAAAAAAAA`.
  - Histogram 0:144, 1:73, 2:28, 3:10, 4:1. Flips are mostly 0→1 (126 vs 37).
  - The same flip positions recur at different 64 KiB offsets.
  - This is the boot fill decayed in DRAM, not data (real words differ by ~16 bits). The "~40% data" of §4.15 was the decay.
- **Rule (`is_fill`):** a word is fill if it is 0 or within **6 bits** of the fill (a random word passes with p ≈ 0.03%). The window plus the 64 KiB guards must be all fill.
  - `fill_maxbits <n>` is logged on success.
  - The page map uses the same rule.
- **New safety step:** after writing code + SHM header, `code_is_ours()` and a header read-back must match **before any vtable is patched**. Otherwise it returns -12 (`readback_fail <n>`) with the vtables untouched.
- **Tests:** F1 now tiles the **camera's 256 sampled words** over window + guards (install; `fill_maxbits 00000004`). F4: 6 bits = fill, 7 bits = refuse. All pass.
- **QEMU** (`emulator/run_tab7_evidence/decay/`): the camera words were written over `0x04850000..0x04878000`. Result: map `a`, `fill_maxbits 4`, `hook_installed`, vtables hooked, look stepping works.
- **Pack:** `MLV2.TAR` `88e530e58054e3c2e09ff35fd2699a6552aa7579d53dd29227b8f24770d0b56c`, `libJit.so` `e5e6c2cfd985da8dbfa80c57d55621fa0d21db5b0a9a6b21355a8cf4572d292b`. Previous pack in `backup_pre_decay_20261207/`.
- **Open risks:**
  - The area decays while unrefreshed (standby?). A warm OFF/ON restores the vtables, so decayed kit code is never run, but the next session then sees our decayed blob → ERR 25 until a battery pull. Use a battery pull after each session.
  - Nothing yet proves the RTOS never allocates here at runtime. Watch REC / playback for restarts.

### 4.17 LUT WORKS on the camera; crash narrowed to "armed in M mode" (2026-12-07 23:28)

- `camera_logs/20261207_232852/`, pack `88e530e5…`: **`rehook_after_warmboot` → `hook_installed`**. Looks were stepped 15→10, then locked. The user confirms the LUT is visible. The previous session's kit survived a warm OFF/ON intact (`code_is_ours`), so the decay isn't hitting it across a normal power cycle.
- `key_raw 15010022`: an unhandled key press while armed (unknown control; passed through).
- **Crash (user-identified):** in **M mode**, turning FS3D ON (armed) and then continuing **without pressing Enter** (lock) restarts the camera. Locking first does not crash. The §4.12 restart (REC from M, FS3D armed but **not installed**) is the same pattern, so the cause is the **armed state**, not the LUT/RTOS hook.
  - Suspects: banner keeper thread / `draw_banner` on `0x15070300`/`0x15070190` / key interception, under M's busier OSD and dial input.
  - RecipeLab shares this code and is probably affected too (untested).
- **Mitigation idea:** auto-lock (disarm + clear banner, LUT stays) on any unhandled key/dial/shutter/REC event while armed, plus an idle timeout (e.g. 10 s), in both RL and FS3D. Root cause still unknown; no crash log yet (restart wipes `/tmp_bt`).

### 4.18 Auto-lock in Recipe Lab and Film Sims 3D (2026-12-07): mitigation for the 4.17 crash
- The crash needs the mod ARMED in M mode (banner up, d-pad captured); locking (Enter) always avoided it. Root cause still unknown (suspects: keeper thread, banner draws on `0x15070300/0x15070190`, key interception).
- While armed, each mod now locks by itself (same as Enter: banner off, look/recipe kept, `armed=0`):
  - any key PRESS it does not use (`(id & 0xffff000f) == 0x15010002`, not d-pad/Enter/MENU) passes through to the camera and logs `autolock_key <id>`; releases do not lock (the Enter release from the menu would otherwise lock at once);
  - 200 keeper ticks (~10 s at 50 ms) with no d-pad press log `autolock_idle <idx>`; a d-pad press or on() resets the count. This also covers dials/shutter whose IDs may not be `0x1501xxx2`.
- State: new `idle` field (RL +40, FS3D +48). FS3D `--bss` 48 -> 56 (`_Static_assert` updated); RL stays 48.
- Unicorn: both tests check release = no lock, other press = pass + lock + banner cleared (FS3D: SHM generation unchanged), d-pad resets idle, keeper locks on the 200th tick. Pack rebuilt (MLV2.TAR sha256 `0605dac2...`), `--check` Bundle OK, transport tests 5/5. No QEMU run for this change.
- Backups: `*.pre_autolock` next to each changed file.
- Camera check to do: M mode, arm FS3D (or RL), then (a) turn a dial / press another button, (b) arm again and wait 10 s; both must lock without a restart. Then `--fetch-logs` and look for `autolock_key` / `autolock_idle`.

### 4.19 Mode dial to MOVIE while armed still restarts; event trace added (2026-12-07)
- Camera run of the 4.18 pack: auto-lock works (Fn, shutter, delete lock with no restart; banner clears). **Still crashes:** armed (not locked), then mode dial to movie, within the 10 s idle window. The dial does not match `0x1501xxx2`, so nothing locks.
- Added a diagnostic to both mods: while armed, each distinct event ID (consecutive repeats skipped, max 96 per on()) is logged as `evt <id>`. New fields `evt_last`, `evt_n`; RL `--bss` 48 -> 56, FS3D 56 -> 64. Pack `fbf98a7b...`, tests pass. Backups `*.pre_evtrace`.
- Next: user arms FS3D in M, turns the dial M -> A (no movie, no crash expected), fetches logs; the `evt` line(s) at the dial turn give the mode-change ID to auto-lock on (then remove or keep the trace).

- Camera run `camera_logs/20261207_234154/` (pack `fbf98a7b`): the 96-line trace filled with steady background events before the dial turn (`1205b001`, `1200f001`, `11004003`, `3200201e`, `12106001`, `1200b001`, `150702e0`, `130be064`, ... while just armed in M). The dial ID was not captured. Look stepping `0x10..0x20`, then `autolock_idle` worked.
- Trace changed to **log each distinct ID once** per on() (`evt_seen[128]` array; RL/FS3D `--bss` 576). Pack `b172dcba...`; tests pass. Repeat the M -> A dial test.

- Camera run `camera_logs/20261207_234404/` (pack `b172dcba`): 23 distinct IDs, all already seen in the previous run, then `autolock_idle`. No new ID from the dial turn, so either the dial was turned after the lock (trace off) or it posts nothing new.
- Trace now also runs after a lock (until 128 distinct IDs), and the keeper logs `sec <n>` every ~1 s while armed. Pack `c49c6927...`; tests pass. Backups `*.pre_trace2`.

- `camera_logs/20261207_234551/`: the receipt is identical to the 23:44 fetch and there are no `sec` lines, so pack `c49c6927` was NOT loaded; this is the old `b172dcba` trace (3 more arm cycles). Arm 2: new ID `3a4d2000`, then `17005007 15070310 150701a0`, then key `15010022` -> `autolock_key` (works). `15010022` also appeared in 4.17; which control it is remains unknown.

- `camera_logs/20261207_234745/` (pack `c49c6927` loaded, `sec` markers present): arm, Right x2 (look 0x11, 0x12), 10 s idle, then `autolock_idle`. The dial was turned only AFTER the lock. First new IDs after the lock (dial candidates): `15070050`, `11012001`, `15070260`, `130be001`, `130be06b`; then many `3100xxxx` (varying, likely metering/exposure values in A), `3a30300x`, `130be0xx`; later `15040012 16040001 16040005 11004002 ... 1606xxxx` (unknown, possibly the A -> M turn). Note `11012002` follows every arm, so the whole `11012xxx` class cannot be the lock trigger.
- Next: dial turn within ~3 s of arming (before auto-lock) to confirm which ID arrives while armed.

- `camera_logs/20261207_234909/` (dial turned while ARMED at `sec 5`): `15070050`, `11012001`, `15070260`, then `130be0xx`/`3100xxxx`. At `sec 8` a second batch (`15040012 16040001 16040005 ... 11012007 ... 1606xxxx`) is unexplained (user asked). Every arm posts `11012002` (M).
- **Dial auto-lock** (both mods, pack `fe72ad61...`): the first `0x11012xxx` after on() is the baseline; a different `0x11012xxx`, or `0x15070050`, while armed calls `auto_lock(..., "autolock_dial", id)` and passes the event through. Field `mode_evt` (reset in on()). Unicorn tests added (same position = no lock, changed = lock, `0x15070050` = lock, look kept). Backups `*.pre_dial`. Trace (`evt`/`sec`) is still in; remove it once the movie switch is confirmed safe.
- Camera check to do: arm in M, turn the dial to MOVIE (banner must vanish, no restart); fetch logs for `autolock_dial`.

### 4.20 Dial lock works; OFF after a movie round trip restarted (2026-12-07)
- Pack `fe72ad61`: armed in M -> dial to MOVIE: **no restart** (dial auto-lock works). Back to M, FS3D OFF in the menu: **restart**. No logs (wiped).
- Likely cause: `find_osd_maps()` cached the camera's OSD map addresses forever (`if (osd_a && osd_b) return;`), and off() always called `clear_banner()` (580x28 writes) even when locked. If movie mode unmaps/moves the camera's `22a80000`/`22b16000` maps, off() writes into a stale address -> SIGSEGV in im.elf. The keeper reads the same addresses every 50 ms while armed, which also explains the original armed->movie crash.
- Fix (both mods, pack `6d717cd3...`): maps re-found on every on() (and in off() before any clear); own `/dev/mem` maps (`osd_mapped` bits, added to FS3D) are kept; `osd_ok()` = `mincore` (219) on the banner rows before every read/write (keeper, draw, clear); off() touches the OSD only if the mod was still armed. on() logs `osd <addr|own bits>`; FS3D off logs `fs3d_off <was_armed>`. Unicorn: mincore emulated; new FS3D test M (map moved: draw skips stale, off re-finds and clears the new one, never writes the old; locked off writes nothing). Backups `*.pre_osdfix`.
- Not excluded: `apply_3d_look(0)` in FS3D off after movie (RTOS side). If OFF still restarts with this pack, test RL (no RTOS writes) the same way to split the two.

### 4.21 Camera: no banner + ERR 25 with the 4.20 pack; fixed and QEMU-checked (2026-12-08)
- `camera_logs/20261207_235636/` (pack `6d717cd3`): `osd 0e47a000` (camera map found) but **no banner**: the `mincore` check (and a 10-page range into an 8-byte vector) rejected the live map. Also `install_refused 19` (ERR 25): `region_busy 04860f4c` = `0x2e2298aa`, 7 bits from the fill (limit was 6) after the restart.
- Fix (pack `2207c9f6...`): `osd_chk()` = `msync(lo, len, MS_ASYNC)` (144); only `-ENOMEM` (range not mapped) blocks, any other error counts as mapped. on() logs `osd_chk <ret>`. `FILL_MAX_BITS` 6 -> 10 (a random word passes with ~2.5%, a block of real data never). F4 now 10/11 bits, F5 = the camera's 7-bit word installs. Backups `*.pre_msync`.
- **QEMU (real camera kernel), `emulator/run_tab7_evidence/osdfix/`:** `osd 0bfc0000`, `osd_chk 00000000`, banner drawn (`fs_on.png`), Right -> `look 11`, MENU disarm, FS3D OFF -> `fs3d_off 0`, no crash. Arri Curves was toggled ON by mistake and back OFF in QEMU only.

### 4.22 Camera PASS: movie round trip + OFF (2026-12-08 00:09)
- `camera_logs/20261208_000917/` (pack `2207c9f6`): `osd 0e47a000`, `osd_chk 0`, LUT installed (`fill_maxbits 6`), banner up, looks 0x0f..0x0c, dial to movie -> `autolock_dial 15070050` (then `11012001`, `11012007` = movie, passed through), back to M, FS3D OFF -> `fs3d_off 0` (locked: no OSD writes). No restart; logs fetched normally.
- Mods Tab Look stays a visible row (user decision 2026-12-08): the loader has no hide flag and `core.bin` cannot be rebuilt safely.
- Menu Touch Full: user reports no menu touch. It is an untested A7 III port (`TARGET_ILCE7M3`, hooks `0x068a6dd8`/`0x068a6ee4`, bionz-x-research `mods/menu_touch_full/`); not yet investigated. First confirm it was switched ON.
- Open: same movie/OFF test with Recipe Lab; the `evt`/`sec` trace can be removed once both pass.

### 4.23 Camera PASS: Recipe Lab movie round trip + OFF (2026-12-08 00:11)
- `camera_logs/20261208_001133/` (same pack `2207c9f6`, no reload): RL arm 1: recipe stepping, `autolock_key 15010022`, OFF. Arm 2: recipes 0x0a..0x17, dial to movie -> `autolock_dial 15070050`, OFF (`rl_off`). No restart.
- Arm 3: **`osd 16ae2003`** = the camera's `22a80000`/`22b16000` maps were NOT in `/proc/self/maps` (RL switched on in movie mode, presumably), so both fell back to our own `/dev/mem` maps (bits 0-1). This confirms that movie mode unmaps the camera's OSD maps (the 4.20 stale-address cause). The banner was drawn into PA `0x22a80000` while in movie; no crash, but that PA's use in movie mode is unknown. Then the dial turned -> `autolock_dial`; RL left ON (locked).
- Suggested follow-up: drop the `/dev/mem` fallback (no banner when the camera's map is absent) and remove the `evt`/`sec` trace.

### 4.24 OFF restores stock colour in both mods (2026-12-08)
- User report: after OFF the last look stayed. Causes: RL never reset anything on OFF; FS3D OFF only set SHM `mode = BYPASS`, and the colour hook then returned without touching the coord, while the A7 III firmware does not rewrite those coord fields every frame (LUT enable/ptr, coef8, matrix stay ours).
- **Recipe Lab** (user choice: fixed default): `rl_life(0)` applies recipe 0 "FACTORY (ST)" = Standard 0/0/0, AWB, PE Off, DRO Auto. The chosen idx is kept for the next ON. Unicorn checks the exact `@M00B` calls.
- **Film Sims 3D colour hook**: now built from a local copy `src/film_sims_3d/zvp_color_hook.c` (upstream ZVE10-Plugin/liro; the unmodified copy rebuilt byte-identical first). New `stock_save[8]` (88 B each) + `stock_captures/restores` appended at the END of `zvp_color_shm_t` (older offsets unchanged; `stock_save` at SHM +6748, size 7460). ACTIVE: before our writes, capture the firmware's LUT fields/coef8/matrix per coord (refreshed whenever the coord no longer holds what we last wrote, or holds a non-bank LUT ptr); after our writes remember them. BYPASS: write the saved stock back (LUT write flag only if the stock LUT is enabled and non-null) for 3 calls per coord, then stop. Kit blob 2634 -> 3226 B.
- **Kit upgrade**: `code_is_prev()` (FNV `0xf323daec`, 2634 B = the previous kit, copy in `build_liro/prev_kit_2207c9f6.bin`) lets a power-cycled camera replace the old kit (`kit_upgrade`) instead of ERR 22. Hooked vtables with code that is not this blob now return ERR 26 instead of "installed".
- Tests: Unicorn restore (3 calls then hands off), firmware-rewrite refresh, upgrade, ERR 26. Pack `87dbb10a...`.
- QEMU (`emulator/run_tab7_evidence/stockrestore/`): install (`hook_installed c9a`), look, lock, FS3D OFF; RL on/step/MENU/OFF (factory recipe calls ran, no crash). The colour hook never runs in QEMU (`live_hits` 0, no live pipeline), so the restore itself is Unicorn-only until the camera test. Arri Curves toggled ON/OFF by mistake in QEMU only.
- Camera: same session still runs the OLD kit hooks -> FS3D would report ERR 20 until a power OFF/ON; after it the kit upgrades.
- Not done (user did not confirm): drop the `/dev/mem` OSD fallback and the `evt`/`sec` trace.

### 4.25 Camera: stock colour NOT back after OFF (2026-12-08 00:31); OFF diagnostics added
- `camera_logs/20261208_003118/` (pack `87dbb10a`): fresh kit install (`fill_maxbits 5`, `hook_installed c9a`), 5 FS3D sessions (looks, lock, `fs3d_off`), 2 RL sessions (`rl_off` -> factory recipe sent). User: colour did not return to stock; no restart/hang. RL's reset may be masked by a still-active FS3D LUT.
- Added `shm_diag()` (read-only `/dev/mem`, O_RDONLY): on FS3D OFF logs SHM `mode/live_hits/cap_hits/bypass_hits/lut3d_writes/stock_captures/stock_restores/last_coord_out` before BYPASS (`a_*`) and 300 ms after (`b_*`), plus each saved slot (`*_sva` coord, `*_sfl` valid|dirty<<8|restore_left<<16|lut_en<<24, `*_spt` saved LUT ptr, `*_sc0` saved coef0/1) and the coord's live fields (`*_cen` +0x0C word, `*_cpt` +0x14 LUT ptr, `*_cwf` +0x18 write flag, `*_cc0` coef0/1). Kit blob unchanged, so no power cycle needed. Backups `*.pre_diag`.

### 4.26 Camera PASS: stock colour back after FS3D OFF (2026-12-08 00:36)
- `camera_logs/20261208_003613/` (pack `3317df10`): user confirms stock colour after OFF. Diagnostics: before OFF `mode 1`, `live_hits 0x6bb`, `cap_hits 1`, `stock_captures 3` (2 live coords `643ac9e4`/`643ab8a0` + 1 capture coord `70b385d8`). 300 ms after: `mode 0`, `bypass_hits 0x12`, `stock_restores 2` (both live coords dirty=0), coef8 back to the saved stock (`ffa4ffc2`), coord +0x0F mode flag 1 -> 0. The capture coord stays dirty until the next capture in BYPASS (restored then).
- Observation: the saved LUT ptr of `643ab8a0` is our own bank LUT (`64860ad0`) and of `643ac9e4` is 0 with `lut_en 1`, so the first capture of the 2nd buffer happened after the firmware had copied our fields across buffers. After restore `lut_en` stays 1 with our ptr but mode flag 0, and the picture is stock. A refinement would take LUT fields for such a buffer from a sibling slot whose ptr is not ours.
- Previous run (4.25) showed no visible change; the cause is unknown (same kit). Possibly the RL reset that followed, or the observation above.
- RL: on/lock/off logged (`rl_off 0b`).

### 4.27 Menu Touch Full: porter's A7 III fix rebuilt, camera FAIL (2026-12-08) — OPEN, next agent start here

**Status: NOT WORKING on the camera.** With the rebuilt fix (pack `d6949826`, run 2026-12-08 00:54 PST, upload OK) the user reports touch in MENU still does nothing. The old build (component before this change) also did nothing (§4.21 note). No logs were fetched after the touch test, and MTF writes no log, so there is **no camera data on where it fails**. Everything else in the pack (RL, FS3D, auto-lock, stock-colour OFF) is camera-verified and unaffected.

#### What was done
- The user reported no touch in MENU. The porter (ivica00, bionz-x-research) said this was a known bug, fixed upstream but not in the build we shipped. With the user's OK, `mods/menu_touch_full/` and `mods/ilce_7m3/` from bionz-x-research main `76e5cd2462` were downloaded to `/private/tmp/claude-501/s/209404153869/scratchpad/mtf_upstream/` (untrusted copy; scratchpad may be cleared). The source is now kept in the repo, see below.
- Fix commit `c642def`:
  - `MT_VT_MENU_TAB 0x14c41498` (PAS_MenuListTab; was the popup vtable).
  - `MT_VT_VIEW_SETTING 0x14be7600`.
  - 7M3 key IDs: ENTER `0x62`, MENU `0x112`, U/D/R/L `0x72/0x82/0x92/0xa2` (base `0x150100xx`).
  - Popups and navigation done by posting key events (`MT_POPUP_BY_KEYS`, `MT_NAV_BY_KEYS`) through `EventManager::push` `0x06b23f88`.
  - Any vtable in a window around the popup node vtable is accepted.
- Upstream's prebuilt `mods/ilce_7m3/MenuTouchFull.mod` (4072 B) still contains the old vtable `0x14c39598`, so it predates the fix. Our old component (3020 B, sha `ef01ace...`) also predates it and is kept as `backup_pre_mtffix_20261208/MenuTouchFull.mod.old`.

#### Files (all in `src/menu_touch_full/`)
- **`menu_touch_full.c`:** upstream source, with the live-view callback compiled out (`#ifdef MT_LIVE_TOUCH_CB`, undefined). That callback read a function pointer from `/tmp_bt/mods/.live_touch_cb` and called it outside MENU. The menu logic is unchanged. The original is kept as `menu_touch_full.c.upstream_76e5cd2`.
- **`menu_touch_full_trampoline.S`:** upstream, unchanged.
- **`build_menu_touch_full.py`:**
  - Mirrors upstream `build_mtf_v2_macos.sh ilce_7m3`: Homebrew `/opt/homebrew/opt/llvm/bin/clang` 23 with `--target=thumbv7-linux-gnueabi -mcpu=cortex-a5 -mfloat-abi=softfp -mfpu=vfpv4-d16 -mno-movt ... -DTARGET_ILCE7M3=1 -mfpu=vfpv3-d16 -DMT_SMOD_V2 -DMT_MAX_TABS=7u`, then zig `ld.lld` with `mod_v2.ld`.
  - Packed with `pack_mod_v2 --on mt_life --off mt_life --bss 632` and two hooks: `0x068a6dd8:2de9f04788b04ff014080122:mt_full_release` and `0x068a6ee4:2de9f04788b04ff014090122:mt_full_press`, with `--reloc-layout reference_layout_ilce7m3.txt`.
  - Checks: no forbidden relocations, no memcpy/memset/`__aeabi` helpers, no NEON (`.word` lines skipped), no `.live_touch_cb`.
  - Installs to `components/MenuTouchFull.mod`. Use `--no-install` to build only.
- **`-mno-movt` is required:** zig cc builds addresses with movw/movt, which leaves only the 2 trampoline words relocatable. With `-mno-movt` the packer finds 36 literal words (libObj, viewUnified2, CautionConfig), the same set as the prebuilt but with the new vtables.
- **`test_mtf_v2_unicorn.py`:** upstream test. The live-touch section now checks that the callback is ignored. Run with `re_venv/bin/python -I test_mtf_v2_unicorn.py build`; 22/22 pass. It covers only hook forwarding, lifecycle and press capture, not the menu logic.
- **Component:** `MenuTouchFull.mod` 3824 B, code 3424, bss 632.
- **Pack:**
  - `MLV2.TAR` sha256 `d6949826ceb6a14888bbcd7761223c9ad1b15e3a6f6f329fffc0e886a2071889`; `libJit.so` `d8d3c771...`.
  - Transport tests 5/5; `--check` Bundle OK.
  - Previous pack (`3317df10`, old MTF): `backup_pre_mtffix_20261208/`.

#### QEMU evidence (`emulator/run_tab7_evidence/mtffix/`)
- **Boot:** `TOUCHSCREEN=1 bash boot_tab7.sh`, then `wizard.sh` and `inject_and_menu.sh` (scratchpad helpers). Install OK, `PERSISTENT_UNCHANGED`.
- **Before MTF ON:** a tap does nothing (expected).
- **MTF ON** from the MODS tab (`t_mtf1.png`). `mod_loader.log` shows `mod_on 0483c000`.
- **State** (bss at `0x0483cd60` in im.elf pid 158): magic `MTF2`, version 2, enabled 2, capacity 16. All counters 0: `count`, `last_err`, `press_valid`.
- **Hooks are patched**, but at a different address in QEMU: libObj loads at `0x061d6000` there instead of the reference `0x062c0000` (−0xea000). The hooks are at `0x067bcdd8` and `0x067bcee4`, each `ldr pc` to the mod (`0x0483c0c5` / `0x0483c001`).
- **Touch input:** QMP `input-send-event` reaches the panel only with `"device":"vph","head":0` (the panel input is bound to the vph console). See `tap.sh`. Without it, `touch-events` stays 0.
- **Result after a routed tap:** the panel model counts `touch-events 5`, `touch-bursts 120` (the Linux I2C driver read it), but MTF still shows `press_valid 0`, `count 0`, and the menu did not change (`t_tap2.png`).
  - In `mt_full_press` the press is captured right after the original call, if `system == primary_widget_system()` and `mouse < 4`, before any menu check.
  - So in QEMU either the press hook is never called for this touch, or `system` is not the singleton that `MT_SYS_GET_INST 0x068a5dc1` returns. The vtable fix is never reached.
  - The emulator's touch path to the widget system is itself unproven for the 7M3, so this does not prove the camera fails the same way.
- **Screen:** it then blacked out (known: the 60 s power save can't be woken in QEMU; run `set_pwr_save_30.sh` first next time). im.elf stayed alive.

#### Where it can fail (all silent early returns, none logged)
1. **The hooks never run for touches in MENU.** The stock A7 III has no menu touch. Touch may be routed or gated elsewhere while MENU is shown, so `0x068a6dd8` / `0x068a6ee4` (widget-system release/press) may only see touches in other screens. This is the most likely cause, because the old and new builds fail the same way and QEMU shows no press either.
2. **The `system != primary_widget_system()` check fails** (wrong singleton accessor `MT_SYS_GET_INST`), or `mouse >= 4` (`last_err 99`).
3. **Menu checks in `handle_menu_touch` fail**, returning silently: the widget lookup `(0xaadca2c7, 0xdfdc8ddd, 0xa056f604)` fails, `vtable != MT_VT_MENU_TAB`, `+0x1c != self`, `rd8(+0x21) != 2`, or `inherited_mode > 2`.
4. **Later steps fail:** tab, page or row hit-testing (`last_err 1..4`), or the posted key events are not acted on.
5. **Camera settings:** check Setup → Touch Operation = On and Touch Panel/Pad = Touch Panel+Pad. The user has not been asked yet.

#### Next steps (in order)
1. Ask the user to confirm the Touch Operation settings (5 above). Also ask the porter whether the 7M3 build was ever camera-verified with menu touch, and on which screens the press/release hooks fire.
2. **Add diagnostics to MTF.** This needs RAM-only state counters plus a log file:
   - Counters: press-hook calls, release-hook calls, system mismatches, last `system` vs `primary_widget_system()`, last mouse index, last position, and the failing stage in `handle_menu_touch` (lookup err, vtable read, `+0x21`, inherited_mode, popup_open, hit-test result, keys posted).
   - Write them to `/tmp_bt/mods/menu_touch_full.log` on OFF and every N events, using the RL/FS3D `log_line` pattern (open/append/close syscalls).
   - Add that path to `FETCH_LOG_PATHS` in `run_a7m3_ram_test.py`, then update `test_run_a7m3_ram_test.py` and rebuild the pack.
   - Camera test: MTF ON → tap in MENU 5× → tap on the shooting screen 5× → MTF OFF → `--fetch-logs` **before** power off.
3. **If press-hook calls stay 0 in MENU but count up on the shooting screen** (cause 1), the hook points are wrong for MENU. Find the touch path that MENU uses: trace the touch event from the panel driver into `im.elf`/libObj. In QEMU, add `-s` to `QEMU_EXTRA` and gdb-break on `0x067bcee4` and nearby candidates while tapping in MENU (libObj is −0xea000 in QEMU).
4. **If the hooks fire but a menu check fails**, fix that constant against `viewUnified2.so` / `libObj.so` from the 4.04 firmware (`emulator/a7m3_inputs/`).

#### Safety notes
- RAM-only.
- MTF posts key events through `0x06b23f88`, which RL and FS3D also hook, so they see the posts as physical keys (auto-lock may trigger; harmless).
- Never touch the user's other QEMU (PID 6182). Only kill `qemu-system-arm.*run_tab7/`.

### 4.28 Menu Touch Full diagnostics build (2026-12-08) — awaiting camera log

Next step 2 of §4.27 is done. MTF now writes a RAM-only log, so one camera run shows where touch is lost.

**Code** (`src/menu_touch_full/menu_touch_full.c`, all under `#ifdef MT_DIAG`; pre-diag copy in `menu_touch_full.c.pre_diag`):
- **Diag block:** `struct mt_diag` (32 B, magic `MTDG`) sits after the 632 B state, so `--bss 664`.
- **`mtd_log(tag, a, b)`:** appends `"<tag> <a:8 hex> <b:8 hex>"` to `/tmp_bt/mods/menu_touch_full.log` (open `0x441`/write/close).
  - Capped at 400 lines per ON. The OFF summary (2 lines) always fits, so 402 lines max.
- **Tag `on`:** `bss_addr  primary_system`. Mod switched ON.
- **Tag `prs`:** `system  primary_system`. Press hook entered while enabled. The two equal means the system check passes.
- **Tag `rel`:** `system  mouse<<16 | last_stage`. Release hook entered while enabled.
- **Tag `lkp`:** `menu  err`. Result of the widget lookup in `handle_menu_touch`.
- **Tag `vt`:** `vtable  (+0x1c==self)`. The looked-up menu's vtable; it should be `14c41498` and `1`.
- **Tag `st`:** `stage  x<<16 | y`. A step of the touch handler was reached.
  - `0x100` = handler entered.
  - `0x101..0x112` = each exit of `handle_menu_touch`, in source order (`MT_RET(n)`):
    - 101: invalid position.
    - 102: lookup, vtable or self check failed.
    - 103: `+0x21 != 2` or inherited_mode > 2.
    - 104: popup open (popup handler ran).
    - 105: `!main_state`.
    - 106: enabled < 2.
    - 107: root missing or root vtable wrong.
    - 108: tab count or tab selection invalid.
    - 109: tab change sent by keys.
    - 10a: tab change done directly.
    - 10b: tab-bar focus.
    - 10c: tab node invalid.
    - 10d: page node invalid.
    - 10e: row check failed (`MT_TAB_ROW` mismatch).
    - 10f: swipe sent by keys.
    - 110: swipe done directly.
    - 111: page dot tapped.
    - 112: row selected or entered.
  - `0x1ff` = nothing hit.
  - Upstream's own `MTD` codes also show up as `st`: `09`, `0e`, `26`..`32` (popup steps, hex of upstream's decimal 38..50).
- **Tag `key`:** `event_id  n`. A key event was posted (`150100xx`).
- **Tag `off`:** `press_calls<<16 | rel_calls  press_sys_ok<<16 | rel_sys_ok`. Summary at OFF.
- **Tag `cnt`:** `actions_recorded  last_err<<16 | keys`. Second summary line at OFF.

**Other changes:**
- **Build:** `build_menu_touch_full.py` adds `-DMT_DIAG` and `--bss 664`. The component is 5104 B (code 4732). It has the same 19 distinct relocated firmware words as before (30 literal slots, down from 36 because of fewer duplicates).
- **Tests:** `test_mtf_v2_unicorn.py` emulates open/write/close and checks the log at both load bases: format, on/off/cnt, prs with system == primary, rel with a foreign system, stages 0x100/0x101, OFF counters, and the cap (250 press + release → ≤402 lines, summary 250/250). 65 checks pass.
- **Runner:** `run_a7m3_ram_test.py` `FETCH_LOG_PATHS` gains `/tmp_bt/mods/menu_touch_full.log` (backup `run_a7m3_ram_test.py.pre_mtfdiag`). Transport tests 5/5.
- **Pack:** `MLV2.TAR` sha256 `a8de140df982bf74e66d3648856c3a2183158f6bddeaa40fcce59da9d02ea355`, `libJit.so` `9883c617...`; `--check` Bundle OK.
- **Backups:** previous pack (`d6949826`, no diag) in `backup_pre_mtfdiag_20261208/`; no-diag component `backup_pre_mtffix_20261208/MenuTouchFull.mod.nodiag_3824`.

**QEMU** (`emulator/run_tab7_evidence/mtfdiag/`; `set_pwr_save_30.sh` run first this time, no blackout):
- Install OK. MTF ON logs `on 040c627c 000986e8`, so the log path works on the real camera kernel.
- Taps in MENU (tab + row) and on the shooting screen: the panel is read (235 I2C bursts), but **no `prs`/`rel` line at all**.
- So in QEMU the emulated touch never reaches these widget-system hooks on any screen. QEMU cannot decide the question; the camera log must.

**Camera test to run** (the user runs the sudo commands):
1. `--run`.
2. MENU → MODS → Menu Touch Full ON.
3. In MENU: tap the Camera-1 tab icon 2×, tap a row 2×, swipe left once.
4. Leave MENU and tap the live view 2×.
5. Back in MENU, switch MTF OFF.
6. Mass Storage → unmount → `--fetch-logs` before power-off. The log is `camera_logs/<time>/menu_touch_full.log`.

**How to read the result:**
- **Only `on`, then `off 00000000 ...`:** the hooks never run, not even on live view. Either the hooks are the wrong functions for the 7M3, or touch is off (Setup → Touch Operation). Ask the user first, then look for the real 7M3 touch dispatch.
- **`prs`/`rel` only for live-view taps:** MENU touch takes another path (cause 1 of §4.27). Find the MENU touch receiver.
- **`prs` with system ≠ primary:** `MT_SYS_GET_INST` is wrong for the menu. Log shows both values.
- **`rel` + `st 100` + an exit stage:** that stage names the failing check. Fix that constant against the 4.04 `viewUnified2.so` / `libObj.so`.
- **`key` lines but the menu does not move:** the posted key IDs or `ev_type` are wrong.

### 4.29 Camera: menu touch WORKS in stock tabs; MODS tab not touchable (2026-12-08 01:11)
- `camera_logs/20261208_011156/` (pack `a8de140d`): taps, row select/enter and tab jumps work in the stock tabs. In the MODS tab nothing can be touched, because the loader's fake nodes fail MTF's Sony-node checks.
- **Continue in `HANDOFF_MENU_TOUCH.md`** (analysis, next steps, prompt).

### 4.30 `Pro422Bitrate.mod` — 6-Mode NTSC High 4:2:2 Bitrate Toggle (2026-12-08 03:00) — Unicorn + QEMU PASS

- **Backup of previous working 5-mod pack:** `backup_pre_pro422_20261208/` (exact copy of `MLV2.TAR` `a8de140d…`, `libJit.so` `9883c617…`, `manifest.json`, `build_custom_pack.py`, `run_a7m3_ram_test.py`, `test_run_a7m3_ram_test.py`, and all 5 working `.mod` files). To roll back to the previous 5-mod working pack, copy `backup_pre_pro422_20261208/*` back into `mods_menu_custom/`.
- **Source & Build:** `src/pro_422_bitrate/{pro_422_bitrate.c, build_pro_422_bitrate.py, test_pro_422_bitrate_unicorn.py}`.
  - Component: `components/Pro422Bitrate.mod` (`1,968` B, `code_bytes=1900`, `hooks=0`, `bss=0`, `fnv=0x689ee1ca`, `sha256=08ed6096…`).
  - **100% `.rodata` encoder-table patches** (30 blocks, 108 B total; zero `.text` patches, zero hooks, zero forbidden addresses, zero conflict with `RecipeLab`/`FilmSims3D`/`ArriCurves`/`MenuTouchFull`, always-on-safe; PAL excluded per user):
    - `XAVC S 4K 24p 100M` (`0x63e34209..28`, `0x63e38a94`) → High 4:2:2 10-bit @ **150 Mb/s** (CPB `08/06`)
    - `XAVC S 4K 30p 100M` (`0x63e34079..98`, `0x63e389f4`) → High 4:2:2 10-bit @ **150 Mb/s** (CPB `08/06`)
    - `XAVC S HD 24p 50M` (`0x63e345f1..610`, `0x63e38c24`) → High 4:2:2 10-bit @ **194 Mb/s** (CPB `08/06`)
    - `XAVC S HD 30p 50M` (`0x63e34529..548`, `0x63e38bd4`) → High 4:2:2 10-bit @ **194 Mb/s** (CPB `08/06`)
    - `XAVC S HD 60p 50M` (`0x63e34461..480`, `0x63e38b84`) → High 4:2:2 10-bit @ **194 Mb/s** (CPB `08/06`)
    - `XAVC S HD 120p 100M` (`0x63e342d1..2f0`, `0x63e38ae4`) → High 4:2:2 10-bit @ **200 Mb/s** (CPB `08/06`)
  - Safety guards on `ON`: verifies `LIRO` header at PA `0x035c6000`, verifies `G+0x3c` (`0x6433ccac`) == `0x00` (never writes it), checks all 30 blocks match exact 4.04 stock/target before writing, verifies read-back on every block, rolls back all written blocks on any failure.
  - Logs to `/tmp_bt/mods/pro_422_bitrate.log` (added to `FETCH_LOG_PATHS` in `run_a7m3_ram_test.py`).
- **Pack:**
  - `MLV2.TAR`: `266,240` B, `sha256=c1bc83b9d016e8b66c2df66a063bd3120d4f8b06dd8daadbd648ab06bcd7c989`
  - `libJit.so`: `17,116` B, `sha256=d7ab3bbe59db6871a6727bd894e148a3c809af93007a1bf70a0b8b4ad0c046f4`
  - `test_run_a7m3_ram_test.py`: **5/5 OK**; `.venv/bin/python run_a7m3_ram_test.py --check`: **Bundle OK**.
- **Unicorn (`test_pro_422_bitrate_unicorn.py` against real 4.04 `av-cam.bin`):** **10/10 PASS** (30-block stock match, exact 108 B write + zero unintended writes, idempotent ON/OFF, byte-identical OFF restore, `G+0x3c != 0` refusal, bad LIRO refusal, unexpected-byte refusal, `/dev/mem` open error, partial-write rollback).
- **QEMU (`emulator/run_tab7_evidence/pro422/`, SD `emulator/a7m3_sd_pro422.img`):**
  - Install receipt: `A7M3_RAM_INSTALLED`, `A7M3_RAM_PERSISTENT_UNCHANGED`, `A7M3_RAM_USB_DONE`.
  - Visual Tab 7 (`pro422_on.png`, `pro422_off.png`): all 6 mods displayed cleanly on `Mods 1/1`.
  - Toggle **ON**: `pro_422_bitrate.log` → `p422_on 0000001e`; live guest RAM verified (`4K24p`/`4K30p` `7a 33 02 01 04 06` + `46 c3 23 00`, `HD60p` `7a 2a 02 01 04 06` + `d1 40 2e 00`, `HD120` `7a 33 02 01 00 06` + `08 af 2f 00`, `G+0x3c` still `0x00`).
  - Toggle **OFF**: `pro_422_bitrate.log` → `p422_off 0000001e`; live guest RAM verified restored byte-for-byte to 4.04 stock.
- **Camera Test Next (user runs `sudo`):**
  1. Use a fast **UHS-II V60/V90 card in Slot 1**.
  2. Unmount Sony DSC Media, then run: `sudo .venv/bin/python run_a7m3_ram_test.py --run --yes`.
  3. Open MENU → Tab 7 `MODS` → toggle **`Pro 422 Bitrate` ON**.
  4. Record short (~10s) clips in **HD 60p 50M**, **HD 120p 100M**, **4K 24p 100M**, **4K 30p 100M** (and HD 24p/30p 50M).
  5. Toggle **`Pro 422 Bitrate` OFF** → record a stock clip → run `--fetch-logs` before power-off → check clips with `ffprobe`.

### 4.31 Camera PASS: Pro 422 Bitrate on the A7 III (2026-12-08 03:10)
- **Run:** pack `c1bc83b9`, `camera_logs/20261208_031021/`.
  - `pro_422_bitrate.log`: `p422_on 0000001e`, `p422_off 0000001e` (all 30 blocks written, then restored).
  - Receipt: `INSTALLED`, `PERSISTENT_UNCHANGED`.
  - No power-switch cycle was needed; the live toggle took effect.
- **Clips** on the card, `PRIVATE/M4ROOT/CLIP` (not copied off), checked with ffprobe:

| Clip | Mode | Profile / pix_fmt | Video bitrate |
|---|---|---|---|
| C0001 | HD 23.98p | High 4:2:2, yuv422p10le | 112.7 Mb/s |
| C0002 | HD 29.97p | High 4:2:2, yuv422p10le | 100.4 Mb/s |
| C0003 | HD 59.94p | High 4:2:2, yuv422p10le | 161.7 Mb/s |
| C0004 | HD 119.88p | High 4:2:2, yuv422p10le | 198.8 Mb/s |
| C0005 | 4K 23.98p | High 4:2:2, yuv422p10le | 150.9 Mb/s |
| C0006 | 4K 29.97p | High 4:2:2, yuv422p10le | 151.6 Mb/s |
| C0007 | 4K 29.97p, mod OFF | High, yuv420p (stock 8-bit) | 103.6 Mb/s |

- **Bitrates:**
  - 4K and HD 120p reach the targets (150 / 200 Mb/s).
  - HD 24p/30p/60p run under the 194 Mb/s cap (100–162 Mb/s). That is a variable-bitrate result, depending on scene content.
- **Level analysis** (`research/tenbit/scripts/analyze_clip_levels.py`, 3 frames):
  - The 10-bit streams use most codes: Y 730–959 of 1024 unique values. About 75% of samples are not multiples of 4, with 36–52% fine Y steps (1..3).
  - The stock clip is 8-bit as expected.
  - **Caveat:** this shows the encoder writes real 10-bit codes. It does **not** prove the source is above 8-bit, since `McAvcYcData+0x36` (ISP input) was 0 in earlier research. A flat S-Log3 gradient test is needed to judge real tonal gain.
- **Not tested:** audio sync, longer takes, card stalls at 200 Mb/s, PAL modes (excluded by design).

### 4.32 Recipe Lab / FS3D bar missing in movie mode: movie OSD plane found and fixed (2026-12-08, camera PASS)

- **Symptom:** the Recipe Lab / Film Sims 3D selection bar shows in photo mode, not in movie mode.
- **Map dump (pack `51615d4c`, log `camera_logs/20261208_033913/recipe_lab.log`):** in photo mode im.elf maps the OSD planes `0x22a80000` / `0x22b16000` from `/dev/stream` (`0x96000` each, 640x480 RGBA4444). In movie mode both maps are gone (no replacement `/dev/stream` map appears); the mod falls back to its own `/dev/mem` maps of the same PAs (`osd ...003`) and draws a bar nobody displays. The other stream buffers stay mapped in both modes: `22cb1000`/`22d31000` (`0x80000`), `226e0000` (`0x1a0000`), `22880000` (`0x200000`), `222e0000` (`0x400000`), `20030000` (`0x68000`), `202e0000` (`0x2000000`). The VA of OSD_B shows `/dev/mem` offset `fe33a000` in movie mode (unexplained, not touched).
- **Diagnostic in this pack (`MLV2.TAR e5ea7e4f…`, `libJit.so a2e53bff…`, RecipeLab.mod 10,644 B; previous pack in `backup_pre_bufsample_20261208/`):** read-only sampler on the keeper thread, ~1 s and ~3 s after ON, over every `/dev/stream` map plus the mod's own OSD maps (PA `|1`). Per buffer: `occ <pa> <64 hex>` (non-zero fraction per 1/64 slice), `nzr <pa> <size> <first> <last>`, `hd <pa> <4 words>`, and on pass 2 `chg <pa> <64 chars>` (`x` = slice changed). One u32 per 16 B; every slice is msync-checked first (`-` = unmapped, not read). Unicorn K5 checks the exact lines and that nothing is written.
- **Camera steps:** RAM run, Recipe Lab ON in photo mode, wait 5 s, Enter; dial to movie, Recipe Lab ON, wait 5 s (do not press keys), Enter; fetch logs.
- **Next:** the buffer whose `occ` pattern matches the movie screen's icon rows (top/bottom bands, mostly static `chg`) is the movie OSD; derive width/format from `nzr`/`hd`, then make `find_osd_maps` / `draw_banner` use it in movie mode (FS3D shares the same banner code).
- **Sampler result (pack `e5ea7e4f`, log `camera_logs/20261208_034719/recipe_lab.log`):** none of the `/dev/stream` buffers is an OSD plane (`22cb1000`/`22d31000` all `0xaaaaaaaa`, the others hold allocator-like headers, all static in both modes). The real finding is in the map dump: in movie mode im.elf maps **one** `0x96000` (640x480x2) plane from `/dev/mem` at **PA `0xfe33a000`** (display area), at the VA where the photo plane was. The photo PAs still hold a stale screen plus the mod's bar, which is not displayed.
- **Fix (pack `MLV2.TAR a05a8637…`, `libJit.so 890e37e1…`; RecipeLab.mod 10,776 B, FilmSims3D.mod 157,428 B; previous pack in `backup_pre_movieosd_20261208/`):** `find_osd_maps` in both mods parses perms/offset/path and, when a **writable** (`rw`) `/dev/mem` map of exactly `OSD_BYTES` at offset `>= 0xfe000000` exists, uses it as `osd_a` alone (`osd_b = 0`, no own maps, logs `osd_movie <pa>`). Read-only maps are never used. Photo matching now compares the parsed offset (`== 0x22a80000/0x22b16000`) instead of a text search. The sampler (RL only) also covers OSD-sized `/dev/mem` maps in that range and stops when disarmed. Unicorn: RL test M (read-only refused, banner in the movie plane only, keeper redraw, off() clears) and FS3D test M2 pass; transport 5/5.
- **Camera PASS (2026-12-08 03:56, logs `camera_logs/20261208_035600/`):** the bar shows in movie mode for Recipe Lab and Film Sims 3D (`osd_movie fe33a000` in both logs; the plane is RGBA4444, 640 pitch, as in photo mode).
- **Pro 422 + RL/FS3D clips (C0008/C0010, 4K 24p High 4:2:2 10-bit; copies in `camera_clips/20261208/`, never commit):** the camera's own playback shows glitch artifacts, but ffmpeg decodes the video with no errors (the only error is a card read error at the end of C0010), with no out-of-order or broken frames, and they play clean in VLC (user-confirmed). Cause: the A7 III playback decoder does not support H.264 High 4:2:2 10-bit. This limit is not a recording fault.
- **Open:** C0009 recorded stock 8-bit 4:2:0 although `pro_422_bitrate.log` shows only `p422_on` (no off) for that session. Unknown what restored the stock encoder rows for that one clip; check what was toggled before it.

### 4.33 Pro 422: read-only "already patched?" state line (2026-12-08) — built, not run on camera

- **Question (user):** do the Pro 422 encoder rows survive a warm OFF/ON (power switch, battery in)? The MODS tab and hooks are gone after OFF/ON, but RTOS RAM patches (like the tenbit kits) survive a warm boot, so the 4:2:2 rows may stay active with no MODS tab and the switch reading OFF. Never checked on the camera.
- **Change:** `p422_life` now logs `p422_pre_on <mask>` / `p422_pre_off <mask>` **before writing anything**: bit i set = block i already held the 4:2:2 target. `3fffffff` = all 30 patched, `00000000` = all stock, anything else = mixed. Pure read + log; write logic unchanged. Not logged when the call is refused before the block scan (open error, bad LIRO, G+0x3c, unexpected bytes).
- **Build:** `components/Pro422Bitrate.mod` 2,044 B (`f9dc418a…`). Unicorn **11/11** (new #11: half-patched image → `000003ff`, ON writes the other 20). Pack `MLV2.TAR 4f1502b0…` (276,480 B) + `libJit.so 001cb06d…`; only Pro422Bitrate.mod differs from `a05a8637` (all other members byte-identical). Transport 5/5, `--check` Bundle OK. QEMU not re-run (logging-only change). Previous pack: `backup_pre_p422check_20261208/`.
- **Camera test (user runs sudo, after go-ahead):**
  1. Start from a battery pull (clean stock). `--run`, MODS → Pro 422 Bitrate **ON** (expect `p422_pre_on 00000000`, `p422_on 0000001e`).
  2. Leave it ON. Power switch OFF 5 s → ON (no battery pull). Do **not** record yet.
  3. `--run` again, MODS → Pro 422 Bitrate **ON**. The `p422_pre_on` mask is the answer: `3fffffff` = the rows survived the warm OFF/ON (then also record a short clip with the switch still OFF in step 2 next time to confirm), `00000000` = a warm OFF/ON resets them.
  4. Pro 422 OFF, `--fetch-logs` before power-off, then battery pull.
- **Camera result (2026-12-09 00:01–00:04, `camera_logs/20261209_000350/`, pack `4f1502b0`):** `p422_pre_on 00000000`, `p422_on 0000001e`, then the user did a power-switch OFF 5 s → ON (battery in): **the MODS tab stayed** (user), and the next toggle logged `p422_pre_off 3fffffff`, `p422_off 0000001e`. `mod_loader.log` has a single `core_init` and the receipt one install into im.elf pid 163, and the tmpfs logs survived: **a power-switch OFF/ON is a standby, not a reboot**. Mods, hooks, tmpfs and the Pro 422 rows all stay; only a **battery pull** returns to stock. `PERSISTENT_UNCHANGED` (setting manifest `8a59c25e…` before = after). This corrects earlier notes that assumed OFF/ON drops the MODS tab (§4.19–4.20 "rehook_after_warmboot" was the FS3D kit seeing restored `.data`, not a Linux reboot; unclear, not re-tested).
- **Clip confirmation (2026-12-09, `--run` 00:07:15, pack `4f1502b0`, card clips read-only with ffprobe):** C0012 HD 59.94p Pro 422 ON → High 4:2:2 yuv422p10le 155 Mb/s; power switch OFF/ON; **C0013 → still High 4:2:2 yuv422p10le 155 Mb/s** (Y 512 unique codes, 68 % not multiples of 4); C0014 after Pro 422 OFF → High 4:2:0 yuv420p 51.7 Mb/s (stock). Extra: C0015 4K 24p 60M stock 58 Mb/s (mode not covered by the mod), C0016 4K 24p 100M stock, C0017 4K 24p 4:2:2 161 Mb/s. C0011 (camera clock 2026-12-08 19:19) is a 0-byte file with no moov (broken recording).

### 4.34 Stability pack: crash suspects removed from Recipe Lab / Film Sims 3D (2026-12-09) — built, not run on camera

- **User report:** the camera sometimes shuts down / errors out suddenly while Recipe Lab or Film Sims 3D is on, while switching settings (Pro 422) back and forth. No crash log exists (every fetch so far came from a session that had not crashed).
- **Suspects (code review, not proven):**
  1. Leftover diagnostics still running: RL buffer sampler (`smp_pass`: reads every `/dev/stream` buffer, up to 32 MB, through im.elf's maps 1 s and 3 s after each ON; msync-check-then-read race with an unmap = SIGSEGV in im.elf), RL map dump, the `evt` trace (file I/O inside `EventManager::push`, both mods), the `sec` line every second, FS3D page-map survey (256 mmaps per ON) and `shm_diag` on OFF.
  2. Banner check-then-write on im.elf's OSD views (msync, then write): the camera unmaps/moves those views on mode/menu changes; a draw in between faults inside im.elf.
  3. FS3D's RTOS kit (PA `0x04860000`/`0x04864000`) sits in RAM that is only *believed* free; if the RTOS ever allocates there (e.g. other movie modes), it runs damaged hook code every frame. The hook also stayed in the vtables after FS3D OFF until a battery pull.
- **Changes (both mods):**
  - Removed: sampler, map dump, `evt` trace (state `evt_n`/`evt_seen`), `sec`, `osd_chk` (RL); `evt`, `sec`, `osd_chk`, `log_page_map`/`pmap`, `shm_diag` (FS3D). `region_busy` + `dump` on a refused fresh install stay (once).
  - **Own OSD maps:** the banner is drawn only through the mod's own `/dev/mem` (O_SYNC, rw) maps of the plane PA, made once per PA (`own_pa[4]`/`own_va[4]`) and never unmapped. `/proc/self/maps` is still read, only to see whether the movie plane (`rw` `/dev/mem` `0x96000` at ≥ `0xfe000000`) is shown; else both photo PAs `0x22a80000`/`0x22b16000`. `osd_ok()` = non-zero address. Logs: `osd <own va>`, `osd_pa <pa>`, `osd_movie <pa>`, `own_map_err <pa>`. Own maps of the photo PAs were already used on the camera as the movie fallback (§4.23), but **drawing the photo-mode banner through them is not yet camera-verified** (before, photo mode used im.elf's `/dev/stream` view).
  - **FS3D kit watchdog** (`fs3d_watch` thread, 16 KiB stack, 1 s poll, own read-only maps of `0x04850000..0x04878000` and the vtable page): while hooked, checks 1 SHM magic, 2 code == blob, 3 code tail after the blob still fill, 4 SHM tail after `zvp_color_shm_t` still zero, 5 both 64 KiB guards still fill. Any failure → **unhook** (exact stock vtables A/B + EC dir written back twice, 100 ms apart), `kit_trip <n>`, `kit_trip_pa`, `kit_trip_word`, banner ERR 27, no re-hook until the next ON. Stock tables are saved at install; for a kit hooked by an earlier load they are rebuilt from the SHM's `orig_*` arrays (signatures checked, else `stock_unknown`, no unhook possible).
  - **Unhook after OFF:** OFF still sets BYPASS; the watchdog then unhooks (`unhooked 0`) once mode = BYPASS, EC dir not redirected and no `stock_save` slot is valid+dirty (the capture coord can stay dirty until the next photo, so the hook may stay until then). The next ON re-hooks via the existing warm-boot path.
  - **Re-hook gate:** the warm-boot / upgrade re-hook path now runs checks 3–5 first; anything foreign → ERR 28 (`not_quiet`, `not_quiet_pa`), nothing written. New ERR 29 = read-only watchdog maps failed (no hook).
  - Install/apply and the watchdog share `kit_lock` (apply waits ≤ 0.5 s).
- **Limit (honest):** the RTOS calls the hook every frame; an overwrite of the hook code itself can still crash before the 1 s check. The watchdog catches neighbours/tails changing first and keeps the hook out of the RTOS whenever FS3D is off.
- **Build:** RecipeLab.mod 8,592 B (`f734b0fc…`), FilmSims3D.mod 158,112 B (`3f57017e…`); pack `MLV2.TAR 445090e0…` (276,480 B) + `libJit.so df2e70e7…`. Unicorn: RL (new: no diagnostic lines on ON, keeper logs nothing over 70 ticks, camera views gone → own maps reused/never remade), FS3D (new: own maps, refusal is read-only with no survey, watchdog W1–W6: intact = keeps watching; code-tail change = exact stock + ERR 27; key while tripped = no re-hook; ON refuses ERR 28 for foreign words in code tail / lower guard / SHM tail and re-hooks once clean; OFF unhooks only after the dirty slot is restored; stock rebuilt from SHM for an older load), P422 11/11. Transport 5/5, `--check` Bundle OK. QEMU not re-run. Sources `*.pre_stability`; previous pack `backup_pre_stability_20261209/`.
- **Camera test (user runs sudo, after go-ahead):** battery pull → `--run` → RL ON in photo (banner shows? `osd_pa 22a80000`) → steps / lock → movie mode RL ON (banner in movie) → same for FS3D → Pro 422 ON/OFF back and forth with RL/FS3D on → FS3D OFF, wait ~2 s → `--fetch-logs`. Expect in `film_sims_3d.log`: `watch_on`, no `kit_trip`; after OFF `unhooked 00000000` (or none if the capture coord is still dirty). If the camera still crashes: try `--fetch-logs` right after it comes back (if the MODS tab is still there it was not a full reboot and the logs survived).

### 4.35 Camera result of the stability pack + photo-banner fix (2026-12-09)

- **Crash before the A/B tests:** the user reported a restart with RL and FS3D both on (pack `445090e0`). The MODS tab was gone afterwards = full reboot; tmpfs logs lost. Exact steps unknown.
- **A/B tests (`camera_logs/20261209_095103/`, `_095329/`, `_100028/`, pack `445090e0`): no crash.** B: RL recipe locked, then FS3D ON + 12 looks, then RL OFF (factory recipe applied under a live look). A: FS3D look locked, then RL ON + recipe changes (Astia..Reala Ace, plain colour recipes only), photo and movie. Later: RL group jumps incl. GR Retro (Picture Effect) only with FS3D OFF; Pro 422 ON/OFF with RL on. Watchdog: `watch_on` every ON, never `kit_trip`; `unhooked 0` after every FS3D OFF, `rehook_after_warmboot` + `hook_installed c9a` on each ON. Not yet tested together: Picture Effect / B&W recipes under a live FS3D look; Pro 422 toggling with both mods on.
- **Photo-mode banner missing (user):** no banner in photo for either mod; movie OK. Logs: `osd_pa 22a80000` = own `/dev/mem` map of PA `0x22a80000`. In photo mode im.elf maps the planes from **`/dev/stream`** at offsets `22a80000`/`22b16000` (map dump §4.31); a `/dev/mem` map of the same number is NOT the shown plane (consistent with §4.31: the `/dev/mem` fallback bar was never seen). So `/dev/stream` offsets are not plain PAs (or not the same memory/cache view).
- **Fix (both mods, pack `aaeb4a0a…`):** `scan_osd_views()` reads `/proc/self/maps` for the movie plane and for rw `0x96000` views of `22a80000`/`22b16000` with their device; `own_map(pa, dev)` opens that device (`/dev/stream` O_RDWR like im.elf, `/dev/mem` O_RDWR|O_SYNC), maps once per (device, offset), never unmaps. A photo plane the camera has not mapped gets **no banner** (the `/dev/mem` fallback is gone). If our own map fails, the camera's view is borrowed with the old msync check before each use (`osd_borrow <pa>`; `own_open_err_s` / `own_map_err_s` give the errno). `osd_pa` bit 0 = `/dev/stream`. RecipeLab.mod 9,148 B (`5a4f4fbd…`), FilmSims3D.mod 158,632 B (`ec3d9514…`). Unicorn: photo planes opened from `/dev/stream` O_RDWR, movie from `/dev/mem`; views moved = own maps reused; no view = no banner; own map fails = borrowed and never written once gone. Sources `*.pre_streamfix`.
- **Risk to watch:** opening `/dev/stream` from the mod is new (only im.elf did so). If its driver refuses a second mapping, expect `own_*_err_s` + `osd_borrow` and the old behaviour.

### 4.36 Photo banner via the camera's views again + Picture Effect guard (2026-12-09) — camera PASS

- **Camera, pack `aaeb4a0a` (`camera_logs/20261209_100533/`):** RL in photo logged `osd_pa 22a80001` (own `/dev/stream` map made, no error) but the user saw **no banner**. So neither our `/dev/mem` map of PA `0x22a80000` nor our own `/dev/stream` map of that offset is the displayed plane; only im.elf's own view worked (all packs up to `4f1502b0`). Cause unknown (per-open buffers in the stream driver, or cache attributes/maintenance tied to im.elf's mapping).
- **Part 1 also:** FS3D look locked (movie) + RL stepped to Ilford HP5 (`0x48`, B&W style) and `0x45`: no crash. **Part 2 crashed** (MODS gone = reboot, no logs) while stepping RL to GR Retro / GR Hi-Contrast B&W (Picture Effect recipes) under a locked FS3D look, or during the later Pro 422 toggling; the user did not say which step. Taken as the Picture Effect case (user: "lets have a guard").
- **Photo banner (both mods):** photo planes drawn through im.elf's own views again (from `scan_osd_views`, rw `0x96000` maps of `22a80000`/`22b16000`), msync-checked before every read/write (`osd_ok`); no view = no banner. Movie plane keeps the own never-unmapped `/dev/mem` map (camera-verified). The `/dev/stream` own-map code path stays in `own_map()` but is not called.
- **Picture Effect guard:**
  - RL: `fs3d_look_active()` = own read-only `/dev/mem` map of FS3D's SHM page `0x04860000` (made once): magic `ZPCL` and mode ACTIVE. Then `pe_guard()` skips the 6 PE recipes (`0x07` Sony SH, `0x15` Acros +R, `0x2a` Tri-X 1600, `0x32` GR Retro, `0x34` GR Hi-Contrast B&W, `0x47` Polaroid) in the direction of travel (Left/Right, group jumps, ON), logs `pe_skip <from>`. `apply_recipe()` writes `/tmp_bt/mods/rl_pe` = `1`/`0` before calling the camera (OFF = factory recipe = `0`).
  - FS3D: `apply_3d_look()` reads `rl_pe`; `1` → SHM mode BYPASS (no bank flip), `pe_block <idx>` once, banner `[3D LUT] OFF - PICTURE EFFECT ON`. Re-checked on every key/ON.
  - **Not covered:** a Picture Effect chosen in the camera's own menu while an FS3D look is on (no verified way to read the PE setting from FS3D yet). Avoid that until tested.
- **Build:** RecipeLab.mod 9,248 B (`9a7f611c…`), FilmSims3D.mod 158,596 B (`3546ad9a…`). Unicorn: RL new K6 (moved view followed, vanished view never written, no view = no banner, no own photo maps) and G (no look: GR Retro applied + flag `1`; look active: 0x31→0x33, 0x33→0x35, 0x35←0x33, 0x08→0x06 with flag `0` and `pe_skip`; 80 Rights reach all 71 non-PE recipes and no PE one; SHM page mapped once PROT_READ); FS3D new M (camera views) and PE (flag `1` = BYPASS + banner, Right keeps BYPASS, flag `0` applies, no file applies). P422 11/11, transport 5/5, `--check` OK. Sources `*.pre_peguard`.
- **Camera PASS (2026-12-09 10:11–10:14, `camera_logs/20261209_101147/`, `_101308/`, `_101443/`, pack `ba116dfa`):** user confirms both banners show in photo (`osd 0e47a000`, `osd_pa 22a80001` = im.elf's `/dev/stream` view) and movie. Under a locked FS3D look RL logged `pe_skip 32`, `pe_skip 34` (GR Retro / GR Hi-Contrast B&W skipped; Acros +R not stepped through). With FS3D off RL locked GR Retro (`lock 32`); FS3D ON then `pe_block 10`, 4 look keys with no look applied, no crash; after RL OFF the next FS3D ON applied looks. Pro 422 ON/OFF x7 with an FS3D look locked (photo + movie), RL off: no crash. Watchdog: `watch_on` every ON, no `kit_trip`, `unhooked 0` after each of 6 OFFs, clean re-hooks. Still untested: Pro 422 toggling with BOTH mods on; a Picture Effect picked in the camera menu under a look (not guarded).
- **Both mods + Pro 422 (`camera_logs/20261209_101719/`, same session):** movie mode, FS3D look `0x06` locked + RL ON and locked on Classic Chrome (`0x0b`), then Pro 422 OFF -> ON (`p422_pre_off 3fffffff`/`p422_off 1e`, `p422_pre_on 0`/`p422_on 1e`): no crash. Only one OFF/ON cycle with both on. Still unguarded: a camera-menu Picture Effect under a look.

### 4.37 Private repo + Pro 422 spec (2026-12-09)
- This folder is now a git repo, pushed to the **private** GitHub repo `abetllacer/a7iii-mods-private` (`main`). Install steps for another computer: `README.md`. Backups, camera logs, clips, `.venv`, `*.pre_*` and build dirs stay local (`.gitignore`).
- Pack unchanged: `MLV2.TAR` `ba116dfa…` + `libJit.so` `898ea523…`; manifest and all 6 TAR members verified against `components/`.
- Full Pro 422 Bitrate spec (stock vs Pro 422 bitrate per mode, levels, patch table, safety, measured rates, open items): `docs/PRO_422_BITRATE.md`.
- From now on: after each mod change, rebuild, record hashes + camera result here, commit and push.

### 4.38 `Pro422Bitrate.mod`: Integrated `v7h` Zero-Seam `2×2` Oversampled APS-C 1080p 59.94p (2026-12-10) — **CAMERA PASS**
- **Backup before edit:** `backup_pre_v7h_20261210/` (`MLV2.TAR` `ba116dfa9a49953b081142cbfc49c46b414769fa0dcc9089a8018e9fabf1399e`, `libJit.so` `898ea523…`, `Pro422Bitrate.mod` `f9dc418ae29bb4a75714622f45c6dcdcf68e31b0769dd1dcf87322dd9f7925bd`, `manifest.json`, `run_a7m3_ram_test.py`, `src/pro_422_bitrate/`).
- **What changed:** Merged the camera-verified `v7h` (`hd_60p_c16_fev7h_422_200m`, zero center seam `z=+0.43`, `0/809` dropped frames, `0x820a=0`, `1.0000` square pixels) `2×2` oversampled APS-C 1080p 59.94p patch (**168** essential blocks — K2 diagnostic flags `0x6433cd5e`/`0x6404d242` omitted) into `Pro422Bitrate.mod` alongside the existing **30** Pro 422 encoder blocks (**198 blocks / 728 bytes** total, `max_len=30`, zero overlaps, zero forbidden addresses).
  - Generator: `src/pro_422_bitrate/gen_v7h_table.py` → `src/pro_422_bitrate/p422_blocks.h` (flat `uint8_t` arrays, zero pointers / zero `ABS32` relocs).
  - Updated `src/pro_422_bitrate/pro_422_bitrate.c` to iterate all 198 blocks (`p422_pre_on`/`p422_pre_off` now log the patched-block count in hex, e.g. `000000c6` = 198, instead of a 32-bit bitmask).
- **Important power-switch note:** Because `v7h` includes 2 RTOS `.text` code patches (`0x63d42274: 32 20 → 4c 20`, `0x63934dde: 4b → 4d`), after toggling **Pro 422 Bitrate = ON** in Tab 7 (`MODS`), do **one power-switch OFF (5 s) → ON cycle (keep battery in)** so the RTOS reloads its I-cache and activates `v7h` oversampling in APS-C 1080p 60p. When `APS-C / Super 35mm = Off`, 1080p 60p remains stock Full-Frame High 4:2:2 ~194 Mb/s; when `APS-C / Super 35mm = On`, 1080p 60p runs `v7h` `2×2` oversampled High 4:2:2 ~194 Mb/s. Toggle **OFF** + power-switch cycle (or battery pull) restores 100% stock.
- **Build & Offline Verification:**
  - `Pro422Bitrate.mod`: `4,464 B`, `fnv=0xb7defb78`, `sha256=b9e71986aed3116e27e6ab4ec18c91c3a52408d8260aac050fc4d2885cd1b784` (`Relocs OK`, `hooks: 0`).
  - `MLV2.TAR`: `276,480 B`, `sha256=2ba6d43cf9ad6f72e5df7b4762a5cca38c9e436f69c646af3149c97e2833bc87`.
  - `libJit.so`: `17,116 B`, `sha256=9959a75024f07adb590730deff278f9b68b90493cbd010b945657a884a2aec0b` (`diff=61 bytes, digest-only`).
  - **Unicorn ARMv7 (`test_pro_422_bitrate_unicorn.py`):** **11/11 PASS** against real 4.04 `av-cam.bin` + stock NTSC runtime RAM tables (ON exact 198 blocks/728 B, idempotent ON/OFF, byte-for-byte stock restore, `G+0x3c != 0` guard, bad LIRO refusal, unexpected byte refusal, `/dev/mem` error, 12-block partial-write rollback, partial pre-state count).
  - **Runner unit tests (`test_run_a7m3_ram_test.py`):** **5/5 PASS** (`Bundle OK`).
- **Camera PASS (2026-12-10, `camera_logs/20261210_165109/`):**
  - `pro_422_bitrate.log`: `p422_pre_on 00000000` → `p422_on 000000c6` (**198/198 blocks** written & verified on read-back, zero errors).
  - `C0018.MP4` (Full Frame 1080p 59.94p): `High 4:2:2`, `yuv422p10le`, `187.87 Mb/s`, `0 / 450` dropped frames.
  - `C0019.MP4` (APS-C Crop 1080p 59.94p, `v7h`): `High 4:2:2`, `yuv422p10le`, `185.76 Mb/s`, `0 / 420` dropped frames, zero center seam (`x=967|968` `z=+0.81`), `+22%` sharper edge gradient than FF.

### 4.39 `MovieNRLow.mod` + `MovieNROff.mod`: Live Data-RAM Movie Noise Reduction Control (2026-12-10) — **CAMERA PASS**
- **Backup before edit:** `backup_pre_movienr_20261210/` (camera-verified `v7h` pack: `MLV2.TAR` `2ba6d43c…`, `libJit.so` `9959a750…`, `manifest.json`, `run_a7m3_ram_test.py`).
- **What was added (100% pure Data-RAM, zero `.text` patches, zero hooks, zero power-switch cycle required):**
  - **`Movie NR Low`** (`MovieNRLow.mod`, `1,316 B`, `fnv=0x9e17cfd6`, `sha256=ec426ed337c62d9780922a291bfb7fa8ff9316ad9030c98975b32bdf99a00bde`): shifts Movie `CAMNRMOV` `GNR` (`0x64341c14`, 8 B) & `CNR` (`0x64341c24`, 8 B) ISO X-axis knots up by `+2` full stops (`[768, 1536, 2048, 2560]` → `[1280, 2048, 2560, 3072]`, i.e., **0% Movie Camera NR at ISO 800–3200**, gentle NR at ISO 6400+). Logs to `/tmp_bt/mods/movie_nr_low.log`.
  - **`Movie NR Off`** (`MovieNROff.mod`, `1,336 B`, `fnv=0x67555553`, `sha256=ecd515fee65704948592b25fb73cada97300586f583af0b9619378068e4a385a`): disables BOTH active Movie NR subsystems live — `0x64341bf8[0..4]` (`01 01 01 01 01` → `00 00 00 00 00`, all 5 `CAMNRMOV` sub-blocks OFF) **AND** `0x64340d14` (`00` → `10`, Sony's built-in `IsDfeNrDisabled` override forcing pre-demosaic `DFENR` RAW NR OFF). Logs to `/tmp_bt/mods/movie_nr_off.log`.
- **Pack & Offline Verification:**
  - `MLV2.TAR`: `276,480 B`, `sha256=72cfa7374b14e8cea4dc1cfc0bf9bc5751a517ff2a175ff8f6efed042aeea13c` (8 mods total).
  - `libJit.so`: `17,116 B`, `sha256=9dc0acfa426c0bf7c4416d972d15c599ba1acc8bd8de01a4c9377a017eae10ef` (`diff=62 bytes, digest-only`).
  - Added `/tmp_bt/mods/movie_nr_low.log` and `/tmp_bt/mods/movie_nr_off.log` to `FETCH_LOG_PATHS` in `run_a7m3_ram_test.py`.
  - **Unicorn ARMv7 (`src/movie_nr/test_movie_nr_unicorn.py`):** **21/21 PASS** against real FW 4.04 `av-cam.bin` + live dump `MOV_NR_LIVE_20261210T083204Z_dump` (10 checks per mod + mutual interleaved non-interference).
  - **Runner unit tests (`test_run_a7m3_ram_test.py`):** **5/5 PASS** (`Bundle OK`).
- **Camera PASS (2026-12-10, `camera_logs/20261210_170530/`):**
  - `movie_nr_low.log`: 2× full ON/OFF cycles (`mnrl_pre_on 0` → `mnrl_on 2` → `mnrl_pre_off 2` → `mnrl_off 2`), persisted cleanly across Movie recording, zero errors.
  - `movie_nr_off.log`: ON/OFF/ON (`mnro_pre_on 0` → `mnro_on 2` → `mnro_pre_off 2` → `mnro_off 2` → `mnro_pre_on 0` → `mnro_on 2`), persisted cleanly across Movie recording, zero errors.
  - S-Log3 clips (`C0020..C0025`): `C0020` (`Movie NR Off`) showed `+25%` flat-wall Y grain, `+52%` U / `+67%` V chroma grain, `+44%` spatial detail (`lap 3.88` vs `2.70`), and `+4 Mb/s` bitrate vs same-exposure stock (`C0023`).

### 4.40 `NRFilmGrain.mod` ("Noise Reduction") — Single-Toggle S-Log3 Holy Grail NR (2026-12-10) — built & Unicorn PASS
- **Backup before edit:** `backup_pre_nr_holygrail_20261210/` (`MLV2.TAR` `72cfa737…`, `libJit.so` `9dc0acfa…`, `MovieNRLow.mod`, `MovieNROff.mod`).
- **Why upgraded:** Disassembly of `NR::CalcGnr` (`0x639a69da`) vs `NR::CalcCnr` (`0x639a75ca`) confirmed that `0x64341c14`/`0x64341c24` are shared X-axis ISO knots, while the **6 Luma (`GNR`) Y-axis strength curves** (`0x64341c78`, `0x64341c80`, `0x64341ca0`, `0x64341cb0`, `0x64341d4c`, `0x64341fd2`, 48 B total) have **zero overlap** with `CalcCnr` (Chroma NR).
- **Single clean toggle in Tab 7 (`MODS`) (per user request):**
  - **`Noise Reduction`** (`NRFilmGrain.mod`, `1,440 B`, `fnv=0xe9584478`, `sha256=24648edbcac1efafbd963360f2acd5d03a8353d569c8eea654c453744be1d8a3`): zeroes all 6 `GNR` (Luma NR) strength curves → **0% Luma NR (zero waxy skin, crisp monochrome film grain)** while keeping **hardware Chroma NR (`CNR`) + `DFENR` 100% ON** (clean colors at ISO 3200–12800). Logs to `/tmp_bt/mods/nr_film_grain.log`. (`nr_full_bypass.c` kept in `src/movie_nr/` if ever wanted later.)
- **Pack & Offline Verification:**
  - `MLV2.TAR`: `276,480 B`, `sha256=8e8fe8ed038224ae07e9dbef7967fb842a018f7e313b5c00c8cf84c4e6dfb2a4` (7 mods total).
  - `libJit.so`: `17,116 B`, `sha256=51a5e259e356cb3f77302425973b4688aef9ad416b47999bbc184ce5f8d22742` (`diff=59 bytes, digest-only`).
  - **Unicorn ARMv7 (`src/movie_nr/test_movie_nr_unicorn.py`):** **PASS** (10/10 on `NRFilmGrain.mod`); **Runner (`test_run_a7m3_ram_test.py`):** **5/5 PASS**.

### 4.41 `NRFilmGrain.mod` ("Noise Reduction") → stronger Movie NR (2026-12-10) — built & Unicorn PASS, camera test pending
- **Backup before edit:** `backup_pre_nrstrong_20261210/` (`MLV2.TAR` `8e8fe8ed…`, `libJit.so` `51a5e259…`, old `NRFilmGrain.mod`, `nr_film_grain.c`, test).
- **Why:** read-only probe `research/tenbit/movie_nr_index_probe` (camera, Movie S-Log3 ISO 3200): GNR/CNR list index 0; NR input x = `ctx+0x34` = `0x200`. Every Movie NR curve is interpolated against knots `0x64341c14` (`768,1536,2048,2560`), so at x=512 all curves sit at their first value (luma NR 0). Zeroing the luma curves (§4.40) changed nothing there. User asked for stronger NR.
- **Change:** 2 blocks / 16 B: `0x64341c14` and `0x64341c24` `000300060008000a` → `0000000300050007` (`0,768,1280,1792`). Only the two Movie knot lists (`0x6470fc40`, `0x647102bc`) point at them. ON = NR at each ISO as Sony applies it 3 stops higher (luma and chroma). OFF restores stock. Same guards as before (LIROHDR, G+0x3c must be 00, stock-or-patched check, read-back, rollback).
- **Firmware-code check (Unicorn, camera's own CLinearInterp):** luma `0x64341c78` / chroma `0x64341dd2` at x=0x200: stock (0, 0) → ON (11, 11); x=0x500: (11, 11) → (44, 48). ON at x = stock at x+768.
- **Pack:** `MLV2.TAR` `d4807b3ea6a5d9d74dfb7606968e1dab784b4ba2bfe6b976468b1ddfba1a029a`, `libJit.so` `9b23ca9e761682f1cf1cfe04ce1ab23837136358b54963ad8804f47c3cdc75a2`, `NRFilmGrain.mod` 1,320 B, fnv `0x09d57380`. `test_movie_nr_unicorn.py` PASS, `test_run_a7m3_ram_test.py` OK, `--check` Bundle OK.
- **Not known yet:** how visible it is. The visible Movie NR may come mostly from other blocks (temporal NR, DFENR); next lever if this is too weak.
- **Camera test 2026-12-10 18:53 (pack `d4807b3e…`, log `camera_logs/20261210_185452/`):** loaded OK (`A7M3_RAM_INSTALLED`, `PERSISTENT_UNCHANGED`); `nr_film_grain.log` `nrfg_on 2` / `nrfg_off 2` / `nrfg_on 2` (writes work). Clips XAVC S HD 60p 50M 8-bit 4:2:0, S-Log3, f/1.8 1/125: C0027 ISO 3200 OFF, C0028 ISO 3200 ON, C0029 ISO 6400 OFF, C0030 ISO 6400 ON (ISO + 12/18 dB gain from embedded metadata; 12 dB = x 512, matches the probe). Handheld, framing differs between OFF/ON. Single-frame flat-area noise (Laplacian, flattest 10% blocks): luma 0.343 → 0.396 at 3200, 0.479 → 0.483 at 6400; chroma flattened by the encoder, not measurable. **Result: no measurable NR increase.** The knot shift drives the CalcGnr/CalcCnr curves (small values, 11–16), which don't visibly change the picture; visible Movie NR must come from other stages (earlier camera A/B: switching CAMNRMOV `0x64341bf8` + DFENR `0x64340d14` off gave +75.7% micro-detail, C0010 vs C0011).

### 4.42 `NR Medium` / `NR Strong` (replace `NRFilmGrain.mod`) — built & Unicorn PASS, camera test pending (2026-12-10)
- **Why:** §4.41 3-stop knot shift gave no visible change (settings only reached 11–16). Tracing all 19 index sets of the Movie CalcGnr/CalcCnr lists shows Sony's own values go much higher at high ISO (index 0 top: luma `0x64341c78` 192, `0x64341d4c` 128; chroma `0x64341dd2` 48, `0x64341df4` 16; other sets up to 256).
- **Change:** same 2 blocks / 16 B (`0x64341c14`, `0x64341c24`, stock `768,1536,2048,2560`), squeezed so every ISO above base uses Sony's high-ISO set:
  - `NRMedium.mod` "NR Medium": `0,1,2,65535` → stock x=2048 settings (+0..4). Luma (44, 40), chroma (48, 16) at x=0x200.
  - `NRStrong.mod` "NR Strong": `0,1,2,3` → stock maximum. Luma (192, 128), chroma (48, 16). CNR thresholds go 1023 → 32 (Sony's own top-ISO value).
  - Base ISO (gain 0) unchanged. The two refuse each other (unexpected bytes, 0 writes). Source `src/movie_nr/nr_strength.c` (`nr_medium.c` / `nr_strong.c` set `NR_LEVEL`). Logs `/tmp_bt/mods/nr_medium.log` / `nr_strong.log`.
- **Pack:** `MLV2.TAR` `613a97141e0535b584eed5978e97ecc616a939316d6e326fa54b1c7527d82cb9`, `libJit.so` `6b18a31f0569d433fe3cb83d95340a1f3b38d307833ffa621a41135abd78dd9d`, 8 mods. `NRFilmGrain.mod` removed from `components/` (copy in `backup_pre_nrstrong_20261210/`). `test_movie_nr_unicorn.py` PASS (both mods 10/10, firmware interpolation, mutual guard), runner test OK, `--check` Bundle OK.
- **Still untraced:** DFENR strength (`0x64340d14` is only its override), temporal stage `0x639a5c78`, and 6 u8 GNR tables at `0x64342064..0x643420b0` (outside the live dump). Next levers if Strong is still too weak.
- **Camera test 2026-12-10 19:01 (pack `613a9714…`, `camera_logs/20261210_190335/`):** loaded OK. `mod_loader.log`: `mod_on/off 0c7d4000`, `mod_on/off 0419b000`, `mod_on/off 0c7d4000` (3 ONs; `--fetch-logs` did not fetch `nr_medium.log`/`nr_strong.log`, now added to `FETCH_LOG_PATHS`). Clips static framing, HD 60p 50M 8-bit, S-Log3 f/1.8 1/125: C0031–C0033 ISO 6400 (OFF, Medium, Strong), C0034–C0036 ISO 3200 (same order intended). Temporal luma noise on the wall 0.591 in all six clips; chroma U −4/−5% at 3200 only; high-frequency energy ±0–4% on wall and mat. **Result: no measurable change for Medium or Strong.** The CalcGnr/CalcCnr curve outputs (even at Sony maximum) do not visibly change the recorded picture, or are not re-applied after a live change. Open: check whether the NR output struct changes when Strong is ON (read-only probe), and the DFENR / temporal stages.

### 4.43 NR mods removed from the pack (2026-12-10)
- User decision after §4.41 / §4.42 camera tests (no measurable NR change): remove the NR toggles.
- `NRMedium.mod` / `NRStrong.mod` removed from `components/` (copies + pack `613a9714…` in `backup_pre_nrremove_20261210/`). Sources stay in `src/movie_nr/` as research.
- Rebuilt pack = `MLV2.TAR` `2ba6d43cf9ad6f72e5df7b4762a5cca38c9e436f69c646af3149c97e2833bc87` + `libJit.so` `9959a75024f07adb590730deff278f9b68b90493cbd010b945657a884a2aec0b`, byte-identical to the camera-verified v7h pack (§4.38). 6 mods. Runner test OK, `--check` Bundle OK.
- Post NR (e.g. Resolve) on Pro 422 footage is the recommended path. If in-camera NR is ever revisited: first a read-only probe of the NR output struct with a knot change ON vs OFF, then DFENR / temporal stage `0x639a5c78`.

### 4.44 Four-upgrades pass (2026-12-10, from research/tenbit/FOUR_UPGRADES_AUDIT_2026-12-10.md)
- **Main pack now:** `MLV2.TAR` `f84dae6fd3dc5285adf8078e7cf1285d29677ed1f25fba52d3ef2908b4d2e657` + `libJit.so` `63005b39ba15c018d6efcdaeffd3626c5e25e8898ccfcf28c043b248a5d01962`, 7 mods = camera-verified v7h pack (`2ba6d43c…`, backup `backup_pre_notvnag_20261210/`) + `NoTvNag.mod`. Not yet on camera.
- **1. 4K 24p/30p 200 Mb/s:** test pack `variants/p422_4k200/` (`MLV2.TAR` `5cdcaeb3…`, `libJit.so` `2607d2c2…`, own `run_a7m3_ram_test.py`). Only the two 4K bitrate words change (`46c32300` → `08af2f00`, the bytes camera-verified on HD 120p); CPB codes stay `08`/`06`. Pro 422 Unicorn 11/11. Not on camera. 240/300 M left out (c1=09/c2=07 never tested).
- **2. Oversampled 24p/30p trio:** not built. `hd_6k_native_2430_test` needs comp 0 + IF4 + `0x63957624` + `0x63689922` + SAIC/AIC code blocks; a comp-1 version would need a v7-style front-end-scale project for mode `0x1f`/`0x13`. Use the 6K kit on its own (battery pull before/after), never together with Pro 422 / v7h.
- **3. NTSC/PAL nag:** `src/tv_nag/no_tv_nag.c` → `NoTvNag.mod` ("No NTSC/PAL Nag"). viewUnified2.so 4.04 (`f561a1e5…`) `+0x283910` and `+0x2862d4` are void functions whose only effect is showing message 0x0e87 / 0x089e; ON writes `70 47` (bx lr) over `f0 b5` at both (4 B, via `/proc/self/mem` + cacheflush, base from `/proc/self/maps`, 8-byte context check, rollback). Unicorn 9/9 (`test_no_tv_nag_unicorn.py`). Log `/tmp_bt/mods/no_tv_nag.log` (in `FETCH_LOG_PATHS`). Cold-boot caution still shows (pack loads later). **Card-reformat gate (libmpr/libObj) not done:** it decides what goes into MEDIAPRO.XML; needs a spare card and a separate test.
- **Camera test 2026-12-10 19:32 (`variants/p422_4k200/camera_logs/20261210_193346/`):** `p422_on 000000c6`. C0037/C0040 4K 23.98p and C0038/C0039 4K 29.97p: High 4:2:2 `yuv422p10le` 3840×2160, **201.1–203.2 Mb/s**, 0 timestamp gaps, 0 repeated frames (C0037/C0038 decoded), 0 decode errors. **4K 200 Mb/s PASS.** NoTvNag: `notv_base 14f89000`, `notv_on 00000003` / `notv_off` / `notv_on` all clean (writes to viewUnified2 text work from inside im.elf). User report: after power switch OFF→ON the NTSC/PAL caution **did not appear. NoTvNag PASS** (cold-boot caution before the pack loads still expected).
- **4K 200 Mb/s is now the default (user decision 2026-12-10):** `gen_v7h_table.py` default `--4k-rate 200`. Main pack `MLV2.TAR` `5cdcaeb3f4063fc809e927d7fec04810167d21a5c0c808e8d8f6c8b836903d65` + `libJit.so` `2607d2c2a46247148c7ebe95b80a0e31c5a46cc3e846843883aeeed4a9056765`, byte-identical to the camera-tested `variants/p422_4k200/` pack. Backup of the 150 M pack: `backup_pre_4k200default_20261210/` (`f84dae6f…`).
- **4. 120p comp 0 "single-apply" fix: rejected.** `yc_table_init` (`0x6392a844`) is only called from the "Liro Start" init (`0x6392a4ec`), and `4k_comp0_test` README already shows the 1080p rows survive power cycles. The scrambled second take had both apply logs all-TARGET. Gemini's patch (`str r6`→`str r5` at `0x6392aa2c/aa7c/aaa2`) also sets comp 0 with pool 0x295 (the kit needs 0x2d9) and the kit itself writes `0x63957624`/`0x63689922`. Not built.

### 4.45 "6K 24p/30p" toggle (2026-12-10)
- `src/sixk_2430/`: `gen_sixk_table.py` parses the camera-verified kit `research/tenbit/hd_6k_native_v3_test/m3pipe1_422.c` (41 blocks, 174 B) into `sixk_blocks.h`; `sixk_2430.c` = Pro 422 safety core (LIRO, G+0x3c read-only, stock-or-target, read-back, rollback) → `Sixk2430.mod` ("6K 24p/30p"), log `/tmp_bt/mods/sixk_2430.log` (`sixk_pre_on/on 00000029`). Unicorn 10/10.
- Effect (from the kit's camera runs): HD 24p 50M → full-width oversampled (`0x1f`) High 4:2:2 ~100–112 Mb/s; HD 30p 50M → 1.2× crop oversampled (`0x13`); HD 60p 50M → stock readout, High 4:2:2 194M cap. Writes `0x63957624` / `0x63689922` and AIC/SAIC code → power switch OFF 5 s → ON after ON. **Never record 4K while ON** (4K YC row set to comp 0).
- **Lockout both ways:** 6K refuses ON/OFF unless Pro 422's 4K 24p row `0x63e34209` is stock (`sixk_p422_on`, ret -8); Pro 422 now refuses ON/OFF unless `0x63957624` is stock (`p422_6k_on`, ret -8, new test 12 → 12/12). Switch modes with a battery pull.
- **YC-row investigation 2026-12-10 (`research/tenbit/sixk_state_probe/` README):** clips C0046–C0048 (S-Log3 / Film Sim / after a 2nd power-switch cycle) all clean; the probe afterwards showed the 7 `yc_mode_table` rows stock, everything else patched. A watcher that rewrote those rows (pack `485dd4cd`) made C0001 scrambled: its log showed the **power-switch cycle** resets the rows, and the reset (stock) rows are the working state. Clean clips = stock rows at record time; scrambled = 6K row values at record time. The 6K rows only matter at power-on. **Watcher reverted**; live pack back to `a97287ae…` (byte-identical, camera-verified). Watcher sources kept in `backup_pre_sixk_watch_20261210/watch_attempt/`. Film Sims is not the cause. **Rule: after every 6K ON (also a menu OFF → ON), power switch OFF 5 s → ON before recording.** C0044 most likely = 6K switched ON again without a cycle (unconfirmed).
- **Confirmation run 2026-12-10 20:19 (pack `a97287ae`, logs `camera_logs/20261210_202025`):** 6K ON → power cycle → C0002 HD 23.98p High 4:2:2 10-bit 109 Mb/s **clean**. Menu OFF: `sixk_pre_off 00000022` = 34/41 patched, i.e. the power-on had reset exactly the 7 YC rows (confirmed from the mod's own log). OFF restored 34 blocks; C0003 recorded straight after OFF without a power cycle = stock High 4:2:0 8-bit 48 Mb/s, **clean** (OFF is safe without a cycle). The planned 2nd ON never registered (no `mod_on`), so "ON again without a cycle → scramble" is still only shown by C0001 (watcher). C0004 = stock after the cycle, clean.
- **Session 2026-12-10 20:22–20:27 (logs `camera_logs/20261210_202705`):** 6K ON → OFF → ON → OFF (each OFF found 34/41 = a power cycle after each ON), then Pro 422 ON (`p422_on 000000c6`) without a battery pull. C0005–C0011 (6K HD 24p/30p/60p, 4:2:2 10-bit, 98–175 Mb/s) and C0012–C0015 (Pro 422 4K 24p/30p, 198–202 Mb/s) all clean. 6K OFF → Pro 422 ON works without a battery pull. Whether a clip was taken between the 2nd 6K ON and its cycle is unknown (user unsure), so "ON again without a cycle → scramble" stays unproven; the rule (power-cycle after every 6K ON) stands.
- **Camera 2026-12-10 19:56, 6K ON + Film Sims 3D look (Rec709 gamma, ISO 800): C0044 HD 23.98p 109 Mb/s is SCRAMBLED in every frame** (two side-by-side copies, interleaved lines, 2× vertical stretch) = the same producer/encoder layout mismatch as the 2nd `hd_120p_comp0` take. The 6K clips that passed (C0042/C0043) were S-Log3 with no film sim. Unknown whether the film sim (LUT/picture path) or run-to-run comp-0 flakiness caused it. **Do not use 6K with Film Sims.** Next: one 6K S-Log3 clip without film sim, then one with a plain Creative Style (no Film Sim), to isolate. Logs were not fetched after C0044.
- **C0045 (19:57), Pro 422 ON after battery pull, APS-C On (user):** HD 59.94p High 4:2:2 `yuv422p10le` 177 Mb/s, 990 frames, 0 decode errors, alias-free small text at 100 % → v7h oversampled 60p in this pack works (same signature as the v7h pass, 173 Mb/s). Logs not fetched.
- Pack `MLV2.TAR` `a97287ae049e3932a0cefc4cac63e6346f9d2929bbdf46df9a7560a4c6de35ef` + `libJit.so` `bacf07abad1649d0eb0e23aa381ead50ce7f65d6f47fb3fb73a12aee09e9c33a` (8 mods). Previous (camera-verified) pack in `backup_pre_sixk_20261210/` (`5cdcaeb3…`). Camera test pending.
- **Camera test 2026-12-10 19:47 (`camera_logs/20261210_194802/`): PASS.** `sixk_on 00000029`; Pro 422 refused ON and OFF (`p422_6k_on 01207047` ×2, 0 writes). C0041 HD 59.94p 183 Mb/s, C0042 HD 23.98p 108.5 Mb/s, C0043 HD 29.97p 97.6 Mb/s: all High 4:2:2 `yuv422p10le` 1920×1080, 0 repeated frames, 0 decode errors. FOV vs 60p: 24p 0.98 (full width), 30p 1.18× crop (as expected). In-focus label edges 24p +18 % vs 60p; visibly cleaner dark areas (scene mostly defocused at f/1.8, so overall gradient only +2 %).

## 5. Physical Sony A7 III (`FW 4.04`) RAM-Only USB Test

> **Do NOT run `--run` without explicit user go-ahead and camera connected.**

1. On the A7 III (`FW 4.04`):
   - Set **Bluetooth Function = Off**
   - Set **USB Connection = Mass Storage** (runner needs PID `054C:0C02`; MTP enumerates as `0C03` and is refused)
   - Connect USB-C to Mac.
2. Ensure host Python has `pyusb` and `libusb-package`.
3. Run the 100% RAM-only launcher:
   ```bash
   python3 <workspace>/mods_menu_custom/run_a7m3_ram_test.py --run
   ```
4. Open camera **MENU → Tab 7 (`MODS`)**:
   - Verify all 5 items appear (`Arri Curves`, `Menu Touch Full`, `Mods Tab Look`, `Recipe Lab`, `Film Sims 3D`).
   - Test **Recipe Lab** (ON → cycle looks with D-pad → ENTER to lock → verify live preview & persistence → toggle OFF).
   - Test **Film Sims 3D** (ON → cycle 56 LUTs with D-pad → record short test video & JPEG → verify baked color → toggle OFF and confirm clean bypass).
   - **Before power-off, fetch the logs:** set USB to Mass Storage, plug in, `diskutil unmountDisk` the camera volumes, then `sudo .venv/bin/python run_a7m3_ram_test.py --fetch-logs`.
   - Power off & remove battery to confirm 100% clean stock boot (RAM-only).

---

## 6. Roadmap (After Camera Verification Succeeds)

1. **SD-Card Custom `.cube` / `.zplook` Loading** in `FilmSims3D.mod` + host `.cube` → `.zplook` converter script.
2. **Optional SD-Card Auto-Boot** (`sd_boot_ilce7m3.sh`) + **Auto-Restore Last LUT** across camera power off/on (only after RAM-only camera test is 100% verified).
3. **Future Video Mods** in `MODS` tab: HD 6K Oversample, High Bitrate, 10-Bit 4:2:2.

---

## 7. Key Reference Paths on Disk

- **Custom Pack:** `<workspace>/mods_menu_custom/`
- **Emulator:** `<workspace>/emulator/`
- **Unpacked A7 III `4.04` FW (outside sandbox):** `<local_path>`
- **RE Python venv:** `<workspace>/research/tools/re_venv/bin/python`
- **Reference Repos:**
  - `<scratch>/ZVE10-Plugin`
  - `<scratch>/bionz-x-research`
  - `<scratch>/recipe-lab-sony-pmca`

---

## 8. Ready-to-Paste Prompt for Next Session

> Read `<workspace>/mods_menu_custom/HANDOFF.md` §4.31 and §4.32. Current pack is `MLV2.TAR a05a8637…` (6 mods, movie-mode bar fixed and camera-verified). Open items: (1) one clip (C0009) recorded stock 8-bit 4:2:0 while Pro 422 Bitrate was ON; find what restores the stock encoder rows; (2) Menu Touch Full cannot touch rows in the MODS tab (`HANDOFF_MENU_TOUCH.md`). Rules: RAM-only, I run all sudo commands, no `--run` without my go-ahead.

(Previous prompt, kept:)
> Read `<workspace>/mods_menu_custom/HANDOFF.md` §4.27 and §4.28. Menu Touch Full still does nothing in MENU on my A7 III FW 4.04. The diagnostics pack (`a8de140d`) is built; I ran the camera test in §4.28 and fetched logs to `mods_menu_custom/camera_logs/<latest>/menu_touch_full.log`. Read it with the §4.28 table, find where touch is lost, and fix it. Keep everything RAM-only; I run the sudo commands.

(Previous prompt, kept: run the RAM-only USB test on the physical camera per §5; check RL / FS3D keys and `key_raw` log lines.)
