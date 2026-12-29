/* A7 III MODS adaptation (experimental/opengate-r726, build "a7mods-a5") of upstream OpenGate7M3 v27.
 * Upstream: AlexAzarcoya97/prism-mods baf5237 mods/opengate_7m3/opengate_7m3.c (MIT, see LICENSE-UPSTREAM-prism-mods.txt);
 * tables og_avcam_sites.h / og_libmpr_sites.h are upstream byte for byte (regenerated from our 4.04 av-cam.bin with
 * upstream tools/research/opengate_7m3_plan.py at d4d4581: identical, table digest 95c68890281ff8ac).
 * Changes against upstream (everything else, including every write, check, readback, rollback and restore rule, is
 * unchanged; see docs/OPENGATE_INTEGRATION.md):
 *   1. Menu. Public build (a3): no submenu, a plain ON/OFF switch that always applies R726 Full 3:2 (the cfg
 *      bytes are never read; R731 / R739 / A3rL17 / Probe are reachable only in the developer build). Guard 0x40 is
 *      locked Off (the byte is never written; it is read and logged only), DFE log Off, PAL B Refuse, RC fit Auto.
 *      -DOG_DEV_MENU=1 restores the five upstream items. All reads go through og_cfgv().
 *   2. Lifecycle gate before any store (apply or restore): stills mode (im.elf holds its /dev/stream views of the
 *      photo OSD planes 0x22a80000 / 0x22b16000, camera-observed 2026-12-08: gone in movie mode) or Playback
 *      (a2: WrapperSettingUtil::isPlaybackOpen, fingerprint-checked; lets the dial stay on Movie), and not recording
 *      (WrapperSettingUtil::isMovieRecording, fingerprint-checked; a failed query counts as recording). Apply only:
 *      Record Setting must read XAVC S 4K (0x01070c9c == 6) at 24p (0x01070c9a == 3) through libbackup Backup_read.
 *      Any failure: nothing is written and the reason is logged.
 *   3. Lockouts (read-only, through PROT_READ pages): 6K 24p/30p signature 0x63957624 must be stock, the five Face
 *      Track 120p RTOS sites must be stock, G+0x3c (0x6433ccac) must be 0. Otherwise refuse, nothing written.
 *   4. Pro 422 Advanced coordination: inside OTHER-mode check segments only (xsegs, Mode B encoder rows), the 36
 *      bytes in og_coord.h (Pro 422 Advanced 4K 24p / 30p rows, owned and verified by that mod) are hashed as their
 *      stock value. Every other byte must still be stock; Open Gate never writes them; own segments are unchanged.
 *   5. (a4, 2026-12-20) Two options in a submenu, both On by default, both acting only while R726 is applied:
 *      "LV Desqueeze" (1.185x: live view and EVF shown at 3:2) and "3/2 File Tag" (libmpr tkhd display height
 *      2160 -> 2560, port of the a6400 OpenGate v3 hook; one loader-installed libmpr hook, no av-cam byte).
 *   6. (a6, 2026-12-22) LV Desqueeze rebuilt. a4/a5 sent im.elf's live-view layout message to av-cam as a MAN box
 *      (upstream LiveView Desqueeze 7M3 hooks): two camera runs, no visible change. Now one Thumb branch in av-cam's
 *      auto aspect-bar selector (VA 0x63D7B33C; a8 found this is the HDMI output's selector, see 7):
 *      beq 16:9-picture handler (0xD003) -> beq 3:2-picture handler (0xD007), so the 16:9 pin of R726 is shown in
 *      Sony's own 3:2 window (LCD 640x428, EVF 1024x684) instead of 16:9 (640x360 / 1024x576). Written with R726
 *      only when the option is 1.185x, through the same /dev/mem alias and checks as the units (12 stock context
 *      bytes, readback), and put back at every R726 restore. Decided from the live bytes, not a flag (the loader
 *      zeroes the bss at every ON). Takes effect at the next live-view layout (Playback -> movie).
 *   7. (a8, 2026-12-22) LV Desqueeze moved to the LCD's bar path. Camera a14: the a6 branch changed nothing on the
 *      LCD. Offline: the layout routine 0x635DA380 sends output 0 (HDMI, timing table 0x63DD5D58) to 0x63D7B338 and
 *      the LCD/EVF output to 0x63D7B202. LCD Check (pack a16) measured Sony's movie window 60/60 (16:9 case
 *      0x63A6E8E4) and photo 0/52 (3:2 case 0x63A6E918, which the HDMI path has no case for). New site VA 0x63D7B22E
 *      (display type 0 = this LCD): beq 16:9 case (0xD003) -> beq 3:2 case (0xD005), so movie gets 26/26 bars and a
 *      428-row window and scaler. Same checks, readback and restore as a6.
 *   8. (a9, 2026-12-22) LV Desqueeze Top. Camera a17/a18: 26/26 works. The owner wants the photo-mode look, picture at
 *      the top with Sony's info strip below: a second site in the 3:2 bar function (0x63A6E92A, 4 bytes) sends
 *      placement 1 (centred) to the placement-9 (top) code: 0/52. Option LV Desqueeze: Top (default) | Centred | Off.
 *      Both sites are checked before any store, written in a fixed order, read back, and put back at OFF.
 *   9. (a11, 2026-12-22) FHD24: Open Gate for XAVC S HD 24p (59.94 Hz only). EXPERIMENTAL, offline-derived, NOT
 *      camera-tested. Mode bit 0x40 (free since v27), 110 units + the shared CalcRC 3:2 byte, generated into
 *      og_avcam_sites.h by tools/opengate/gen_og_fhd.py from og_avcam_sites_up.h (upstream, unchanged): the R726
 *      recipe moved to drive 0x07 (sensor column 17, 1/3 line skip): window 371/569 -> 59/673 (+208 lines, 4038
 *      sensor rows, the R726 field of view), DFE descriptor #14 lists / ports / HD driver record +208 lines, front
 *      end record 12 input +208 with a 4096 -> 4846 vertical step and the stock 1136-line output (squeezed 1.185x
 *      like R726), timing row 19 V2 1154 -> 1362 (ROM and boot-built copy; period 910 kept: 82.5 % of the frame).
 *      The public entry picks FHD24 when the Record Setting at ON is XAVC S HD 24p, R726 otherwise. Desqueeze, the
 *      3:2 file tag (1920 x 1080 -> 1920 x 1280) and the power-on repair follow the held 3:2 mode. HD 30p / 60p /
 *      120p share the HD tables: the user must stay in HD 24p while FHD24 is ON (README).
 * Never writes 0x6433ccac, 0x635d6106, 0x63957d66, 0x63957fe2, 0x63957624, 0x63689922 (tests check the tables).
 */
/* Open Gate 7M3 (SMOD v2 + SMNU submenu) -- ILCE-7M3 FW 4.04 only. EXPERIMENTAL, NOT TESTED ON A CAMERA.
 *
 * MENU -> Mods -> Open Gate 7M3:
 *   Mode      Open Gate R726 3:2 | R731 3:2 | R739 3:2 | A3rL17 17:10 | Probe read-only   (v27, cfg[0])
 *             (v27, sesion-29 v27/DESIGN.md: daily-use menu after the 2026-12-19 camera test of v26, where R726,
 *             R731, R739 and A3rL17 were clean. Index 0 = R726 is the default of a fresh load: Mod Status ON applies
 *             it. There is no Off option: Mod Status OFF restores, as before. The v26 "Full height" item, R750,
 *             R739m (wrong mask origin on the camera: PD row lines) and T2 (wrong list) are gone from the menu and
 *             from the tables; the two-selection conflict path went with the second selector. R726 / R731 / R739 /
 *             A3rL17 keep their v26 units byte for byte (same sites, values, order and counts). A3r / A3rL leave the
 *             menu like A3 / A3s in v23: their tables stay and Probe still classifies them. Menu index -> mode:
 *             menu_mode(); out of range = Off (nothing applied).)
 *   (v26 menu: Mode Off | A3r rule triple | A3rL mask 246 | A3rL17 246 17:10 | Probe read-only | T2 FHD24 P580;
 *    Full height Off | R750 +496 20:13 | R739 +556 3:2 | R731 +600 3:2 | R726 +624 3:2 | R739m o34 3:2, cfg[3])
 *             R739 / R731 / R726 = full-width (760-word lines) pace rungs: the A3rL rule at +556 / +600 / +624
 *                  rows and transfer period 739 / 731 / 726 (lead 635 as A3rL / P760), the rule block triple
 *                  (window first row 95 / 73 / 61: c = 0, the kit test 24 / A2 triple 0/21/27), DFE row-mask
 *                  origin 324 - (rows/2 + 8) = 38 / 16 / 4 (c = 0 term 8; clean on the camera, v26), CalcRC
 *                  tbb[0] 0x0E (3:2, data only, as A2). 209 units / 409 bytes each. R726 = A2 (kit test 24) words
 *                  with period 726 instead of 707, lead 635 instead of 506, plus the D14 origin. 59.94 Hz only.
 *             (v24, sesion-29 v24/DESIGN.md: menu_mode() maps index 0..4 to Off, A3r, A3rL, A3rL17, Probe. D1 and D2
 *             (camera-tested in v23) leave the menu like A3 / A3s; their tables stay and Probe still classifies them.)
 *             A3rL17 = A3rL + the two imm8 bytes of the CalcRC 15:9 case body (av-cam CODE, Thumb movs immediates):
 *                  PA 0x035D649A 0x0F -> 0x11 (movs r7,#num) and PA 0x035D649C 0x09 -> 0x0A (movs r1,#den), so the
 *                  body tbb[0] = 0x33 selects gives num:den 17:10 instead of 15:9 (FitAspect keeps the full A3rL
 *                  height and widens the rectangle: QEMU Q12 2996.12 x 1762.42 instead of 2937.37 x 1762.42).
 *                  208 units / 260 bytes. 59.94 Hz only. Class 6 (OG_CLS_RCCODE): written after the tbb byte
 *                  (last), restored before it (first), skipped with RC fit = Stock 16:9 like class 5. The bytes are
 *                  stored through the data alias WITHOUT av-cam I-cache maintenance (as Mode B's code units): the
 *                  log says "code_units=2 icache=unverified"; a stale I-cache line can make the camera ignore the
 *                  patch (picture = A3rL) or keep it after OFF until the line is evicted. Any mix of old and new
 *                  bytes is still movs r7,#imm / movs r1,#imm (15:9, 17:9 or 17:10 on the store order used here).
 *   (v23 menu: Off | A3r rule triple | A3rL mask 246 | D1 A3s pace 707 | D2 A3s FE 6888 | Probe read-only)
 *             (v23, sesion-29 v23/DESIGN.md 2 + VERIFY.md: the SMNU Mode item holds at most 6 options; menu_mode()
 *             maps index 0..5 to Off, A3r, A3rL, D1, D2, Probe. A3 and A3s leave the menu like A2, B and A3p in v22:
 *             their code and tables stay and Probe still classifies them. Index 3, A3s in v22, is now D1.)
 *             A3rL = A3r + the DFE row-mask origin: value word of 0xFC0A1D14 / 0xFC0A2D14 in the static DFE lists
 *                  (PA 0x03E16AEC / 0x03E17B68) 0x01440101 -> 0x00F60101 (origin 324 -> 246 = 324 - S, S = 78).
 *                  206 units / 258 bytes. 59.94 Hz only. Lines candidate (single variable against A3r)
 *             D1  = A3s + the A2 transfer pace: 0xFC0A1520 list word 0x02C20DC4 (period 707, lines 3525), lead
 *                  0x1FA (506), timing pair H2 707 (ROM + boot-built row), derived byte 0x20. 203 units / 230
 *                  bytes. 59.94 Hz only. A2 diagnostic (pace)
 *             D2  = A3s + the A2 FE vertical step 6888 (0x1AE81889 in fe_rec_0a / fe_rec_19, PA 0x03E0D9A4 /
 *                  0x03E12DA4). 199 units / 221 bytes, the same counts as A3s. 59.94 Hz only. A2 diagnostic (step)
 *             v23 mode bits 0x100 / 0x200 / 0x400: og_avcam_sites.h modes are u16 and every run mask is uint16_t
 *             (VERIFY B1); OG_BIT_RCFIT stays 0x80 and is masked off with ~OG_BIT_RCFIT, never with 0x7f.
 *             (v22 menu: Off | A3 823+148 NTSC | A3r rule triple | A3s +88 4K triple | Probe read-only)
 *             A3r = A3 with the sensor block triple of the stock rule for first row 299: reglist column 14
 *                  0x002C/0x002E/0x0012 = 2/19/25 (A3 writes the kit test-24 values 0/21/27; stock 4K 4/17/23).
 *                  Same 204 units / 254 bytes as A3; only the targets of 0x046F04E0, 0x046F0660, 0x046F0678
 *                  differ (sesion-29 lines/VERIFY 2 + 4). 59.94 Hz only
 *             A3s = test-24 rule at +88 rows (window 329/1750), block triple left stock (4/17/23 = the rule at
 *                  329), FE step 5969, transfer period by the occupancy rule (836 = stock), lead stock. 59.94 Hz only
 *             A3r and A3s take the CalcRC 15:9 byte 0x33 like A3 (RC fit = Auto)
 *             (v21 menu: Off | A2 A1+lead fix | A3 823+148 NTSC | B 3456x2304 | A3p +244 NTSC | Probe read-only)
 *             (v21: same modes and bytes as v20, plus the CalcRC aspect byte of the RC fit item below)
 *             (v20: Mode C, kit test 22, gave no frames on hardware and is gone; Mode A1, kit test 24, was truncated
 *             at ~69 % of the rows on hardware and is replaced by A2)
 *             A2 = Kit 2 test 24 exact (the hardware-run A1) + 0xFC0A1524 lead 635 -> 506 (period 707 - 201) at
 *                  0x63E19CEC (406 av-cam bytes; 59.94 Hz only; SYNTHESIS sesion-29 4.2 / Appendix B)
 *             A3 = test-24 rule at line period 823, +148 rows (59.94 Hz only; r3-dfe-timing + VERIFY R4)
 *             B  = test 25 minus the boot-only fmt_4k_size code (A1 + 98 bytes) + 4K descriptor halves + QEMU
 *                  round-3 sites (APL rows B-A6, strip width imm B-A9, T180 strip heights B-A10; [E] emulation
 *                  only) + libmpr.so FULL25 gate set (in-process); enc_ch_size and B-A9 are av-cam code: readback
 *                  is data side only. Unchanged from v19 (its own units, byte-identical); 50 Hz with "PAL B"
 *             A3p = test-24 rule at line period 801, +244 rows + 0xFC0A1524 lead 635 -> 600 (402 av-cam bytes;
 *                  59.94 Hz only; SYNTHESIS sesion-29 4.1 / Appendix A)
 *             Probe = physical test step 0: opens /dev/mem exactly as the writer route, maps one page at a time
 *                  PROT_READ only (ORIL page, then the check pages of A3p, A3, A2, B), runs the complete
 *                  stock/target classification of every mode and logs it with a per-mode verdict. It stores NOTHING
 *                  (no PROT_WRITE mapping, no restore of a held mode, no libmpr or flag write).
 *   Guard     On | Off   0x40 into 0x6433CD5E (byte OR, original saved; kit default On)
 *   DFE log   Off | Every start | Mode change  (diagnostic front-end print of FUN_637A35BC; default Off)
 *             Off         = no DFE-log byte is read or written (passive default)
 *             Every start = 0x01 into 0x6404D243 (print only, on every DrvSgc0Start; the bit-0x01 path loads its
 *                           arguments and calls only the av-cam printf 0x6396ABC0; bits 0x02-0x08 are not set
 *                           because those dump helpers strobe DFE latch registers)
 *             Mode change = 0x0F into 0x6404D242 (kit DFELOG: print + three HV dumps when the drive mode changes).
 *                           ACTIVE / diagnostic: the dump helper 0x637A2B50 reaches the DFE latch store at
 *                           0x637AB694 (regbase+0xA1114), so this writes a DFE register at every mode change
 *   PAL B     Refuse | Allow exp.   mode B on a 50 Hz body (row 27, experimental); A2, A3 and A3p are 59.94 Hz
 *             only and are always refused on a 50 Hz body
 *   RC fit    Auto | Stock 16:9  (v21) Auto (default) adds one unit to A2, A3 and A3p: tbb[0] of the CalcRC aspect
 *             switch (0x635D642E tbb [pc,r3], table 0x635D6432, PA 0x035D6432; stock 0x14 = case 16:9) set to the
 *             3:2 case byte 0x0E (A2) or the 15:9 case byte 0x33 (A3, A3p), so CalcRC keeps the extra rows instead of
 *             inscribing 16:9 again. Stock 16:9 skips that unit (v20 bytes; the table must then be fully stock).
 *             The byte is class OG_CLS_RCFIT: written last, restored first, same stock check / readback / restore /
 *             rollback as every other unit; tbb reads it as data, so it is not an I-cache (OG_AV_CODE) patch.
 *             B has no such unit. Probe logs the byte (tbb=..) and classifies with the current selection.
 *
 * av-cam write primitive (owner-authorized, r3-coherent-write + VERIFY):
 *   - open("/dev/mem", O_RDWR|O_CLOEXEC) WITHOUT O_SYNC: the mapping is Normal WBWA shareable, the same memory type
 *     as av-cam's own linear map, so it is coherent with av-cam CPU readers. -DOG_DEVMEM_OSYNC=1 builds the
 *     camera-proven Cine422 O_SYNC alias instead (it then refuses unless /sys/module/mmap/parameters/debug is 0).
 *   - one 4 KiB mmap2(MAP_SHARED) per page, munmap after each page batch; never read()/pread()/pwrite() on /dev/mem,
 *     no scan, no page-table walk, no kernel or dmm.ko address; every PA is checked against the av-cam memrsv.
 *   - full-block stock check of every block of the mode (per page segment, FNV-1a + per-unit compare) BEFORE the
 *     first store: all stock -> write; all target -> adopt (already applied); anything else -> refuse, write nothing.
 *     Every segment of every other mode (same TV system) must be fully stock as well, so leftovers of another mode
 *     refuse both a fresh apply and an adopt; for modes other than B the libmpr sites must be stock too.
 *   - aligned u32/u16 stores where the generator allowed them (og_avcam_sites.h), byte stores otherwise and for
 *     the two flag bytes (byte OR, original saved, re-read after the store); descriptor halves as u16; dmb after
 *     each page, readback; on any mismatch or mapping failure the stores made so far are rolled back in reverse
 *     order. Rollback, like restore, writes stock only into a unit that still holds the target; a unit holding
 *     anything else is logged as foreign and left alone (rollback incomplete).
 *   - OFF (or a mode change) restores in reverse: libmpr, flags (only the bits this mod set), then every unit whose
 *     current value is the target; a unit holding anything else is logged and left alone. While a restore or a
 *     rollback is incomplete the mode stays recorded as held, nothing new is applied, and every later ON/OFF retries
 *     the restore (a battery pull reloads av-cam from flash).
 *   - Mode B units inside av-cam code (enc_ch_size, strip_w_imm; OG_AV_CODE) are written through the data alias
 *     without av-cam I-cache maintenance: the log reports them as "icache=unverified"; their readback proves only the data side.
 * Menu presses only record the selection; the selection is applied on the next mod ON (toggle the mod OFF and ON).
 * a10 exception: LV Desqueeze (og_cfg_dsq) moves only the two display-layout sites at once, in a photo mode or
 * Playback; picked in movie mode, the next Playback entry writes it (the repair tick).
 * Timing: write in stills, before entering 4K movie (T14 and the descriptor are read only at 4K entry). Restore
 * (mod OFF, or a mode change) in stills too: on hardware, turning A1 OFF in movie mode was followed by a camera
 * restart. The mod cannot see the movie/REC state, so it logs the instruction and the operator must follow it.
 * Log: /tmp_bt/mods/opengate_7m3.log
 */
#include <stdint.h>
#include "og_libmpr_sites.h"
#ifndef OG_ROWTEST
#define OG_ROWTEST 0
#endif
#ifndef OG_HD60
#define OG_HD60 0      /* a13t: HD 60p test build (build_opengate_7m3.py --hd60, implies OG_ROWTEST) */
#endif
#if OG_HD60 && !OG_ROWTEST
#error "OG_HD60 needs OG_ROWTEST"
#endif
#ifndef OG_HD120
#define OG_HD120 0     /* a14y: HD 120p test build (build_opengate_7m3.py --hd120, implies OG_ROWTEST) */
#endif
#if OG_HD120 && (!OG_ROWTEST || OG_HD60)
#error "OG_HD120 needs OG_ROWTEST and excludes OG_HD60"
#endif
#if OG_HD120
#include "og_avcam_sites_hd120.h"     /* HD 120p test, R726 stripe set: live-view readout +180 / +72 at 420x1430, HD +32 at 462x1300 */
#elif OG_HD60
#include "og_avcam_sites_hd60.h"      /* HD 60p test: +128 stock pace / full pace 860 / full pace 800 (--variants) */
#elif OG_ROWTEST
#include "og_avcam_sites_rowtest.h"   /* HD 24p row-size test: FHD +16 / +64 / +128 (generator --variants) */
#else
#include "og_avcam_sites.h"
#endif
#include "og_coord.h"

#ifndef OG_DEV_MENU
#define OG_DEV_MENU 0
#endif
#if OG_HD120
#define OG_A7MODS_BUILD "a7mods-a14y"
#elif OG_HD60
#define OG_A7MODS_BUILD "a7mods-a13t"
#elif OG_ROWTEST
#define OG_A7MODS_BUILD "a7mods-a12u"
#else
#define OG_A7MODS_BUILD "a7mods-a15c"
#endif
/* a14z: the public header also holds the HD 120p table (mode FHD2, bit 0x400 = a14y's camera-verified "LV +180":
 * Sony's live-view sensor readout at 420 x 1430, +180 rows, 3:2). XAVC S HD 120p at ON picks it. */
#if !OG_ROWTEST && defined(OG_FHD2_BIT)
#define OG_PUB120 1
#else
#define OG_PUB120 0
#endif

/* a15: the public build follows the Record Setting by itself at each Playback entry (owner 2026-12-23: "Yes, add
 * it"). Test builds (row / HD 60p / HD 120p) keep the manual OFF / ON. */
#if !OG_ROWTEST && !OG_HD60 && !OG_HD120 && !defined(OG_HOST_SIM)
#define OG_AUTO 1
#else
#define OG_AUTO 0
#endif
enum { RES_FAIL = 0, RES_OK = 1, RES_SET = 2, RES_OFF = 3 };   /* og_run_body outcome (ST->res) */
#define OG_RSN_AUTO 3
#define OG_AUTO_POLL_MS 1000u   /* a15b: while Playback stays open (a Record Setting changed from MENU in Playback) */

#define OG_MAGIC 0x4f473733u /* "OG73" */

/* v27: T2, R750 and R739m are gone; the internal numbers after D1 moved down (internal only: log names are text). */
enum { OG_MODE_OFF = 0, OG_MODE_A2 = 1, OG_MODE_A3 = 2, OG_MODE_B = 3, OG_MODE_A3P = 4, OG_MODE_PROBE = 5,
       OG_MODE_A3R = 6, OG_MODE_A3S = 7, OG_MODE_A3RL = 8, OG_MODE_D1 = 9, OG_MODE_A3RL17 = 10,
       OG_MODE_R739 = 11, OG_MODE_R731 = 12, OG_MODE_R726 = 13, OG_MODE_FHD = 14,
       OG_MODE_FHD2 = 15, OG_MODE_FHD3 = 16, OG_N_MODES = 17 };   /* a12r: row-test variants (bits 10 / 12) */
/* cfg[] byte per SMNU item, in menu order. v27 removes the v25/v26 fourth item (Pace test / Full height): the layout
 * is the v24 one again, PAL B cfg[3] (page 1, sixth row) and RC fit cfg[4] (page 2). */
#define CFG_MODE  0
#define CFG_GUARD 1
#define CFG_DFE   2
#define CFG_PAL   3
#define CFG_RCFIT 4
/* a7mods change 5: two SMNU items after the upstream ones (public build: the only items). 0 = On (default), 1 = Off. */
#if OG_DEV_MENU
#define CFG_DSQ   5
#define CFG_TAG   6
#define CFG_ANAM  7
#else
#define CFG_DSQ   0
#define CFG_TAG   1
#define CFG_ANAM  2
#define CFG_ROWS  3   /* HD test build only: HD Test (a12u: +16 fixed | Full fixed | FE stock) */
#endif
enum { DFE_OFF = 0, DFE_EVERY = 1, DFE_MODECHG = 2 };    /* cfg[CFG_DFE]; 0 (default) = Off, passive */
enum { SITE_STOCK = 0, SITE_WANT = 1, SITE_OTHER = 2 };
enum { SYS_NONE = 0, SYS_NTSC = 1, SYS_PAL = 2 };
#define FL_GUARD  1u
#define FL_DFELOG 2u
/* Run mask flag (never a bit of og_unit_t.modes): set = the class-5 CalcRC unit (OG_CLS_RCFIT) of the mode is on
 * (RC fit = Auto); clear = it is skipped (RC fit = Stock 16:9), and its segment must then be fully stock.
 * v23: run masks are uint16_t (mode bits up to 0x400); OG_MODE_BITS removes the flag before a modes compare. */
#define OG_BIT_RCFIT 0x80u
#define OG_MODE_BITS ((uint16_t)~OG_BIT_RCFIT)

struct og_state {
    uint32_t magic;
    uint8_t  cfg[8];             /* __smod_bss + 4, one byte per SMNU item (CFG_*): [0] mode, [1] guard 0=On,
                                    [2] dfelog (DFE_*), [3] PAL 1=Allow, [4] RC fit 0=Auto 1=Stock 16:9;
                                    [5..7] spare (v27 = v24 layout; v25/v26: [3] Pace / Full height) */
    uint32_t run_count;
    uint8_t  applied;            /* mode whose av-cam bytes this mod holds (0 = none) */
    uint8_t  sys;                /* TV system at apply */
    uint8_t  flags_set;          /* FL_GUARD / FL_DFELOG: bits this mod set */
    uint8_t  guard_orig;
    uint8_t  dfelog_orig;
    uint8_t  applied_cfg[4];     /* guard, dfelog, PAL, RC fit at apply ([3] = RC fit: restore uses the selection of the apply) */
    uint8_t  pending;            /* 1 while a restore or rollback of 'applied' is incomplete (nothing new applied) */
    uint8_t  dfelog_sel;         /* DFE log byte this mod set: DFE_MODECHG (0x6404D242) or DFE_EVERY (0x6404D243) */
    uintptr_t mpr_base;          /* libmpr.so r-xp base found in /proc/self/maps (0 = not found) */
    uint32_t mpr_patched;        /* 1 while this mod holds the Mode B libmpr bytes */
    uint8_t  saved[OG_MPR_N_SITES][8];
    /* a7mods change 5 (2026-12-20): LV desqueeze + 3:2 file tag hooks. Read by the hooks in other threads; the
     * loader zeroes the bss at every ON (before og_on), so all of it starts at 0. */
    uint32_t lb_base;            /* libbackup.so base for the Record Setting reads (0 = not found / not 4.04) */
    uint8_t  s4k24;              /* 1 = the Record Setting read at ON was XAVC S 4K 24p (the tag hook reads only this) */
    uint8_t  dsq_st;             /* a6: desqueeze site after our last look: DSQ_* (log only; decisions read the bytes) */
    uint8_t  tg_nlog;            /* tkhd calls logged since ON (bounded) */
    uint8_t  dsq_held;           /* a7: 1 = the apply of this ON left the desqueeze branch patched */
    uint32_t tg_seen, tg_rw;
    uint32_t lv_seen;            /* a6: live-view layouts seen by the dispatcher hook (flag refreshes) */
    /* a7 (2026-12-22): power-on repair (og_tick_cb, shared PRH1 postRender hub slot 6). A power switch OFF/ON
     * puts 7 of the 209 R726 units back to stock (camera log 20261222_154748); the tick checks every unit at
     * each Playback entry and stores the target again only where a unit holds its stock value. */
    uint32_t ge;                 /* GraphicsEngine instance while the tick is published (0 = not published) */
    uint32_t tick_ms;            /* time of the last throttled tick */
    uint32_t ticks;              /* throttled ticks since ON */
    uint16_t rp_checks;          /* Playback entries checked */
    uint16_t rp_fixed;           /* units stored again by repairs */
    uint8_t  lock;               /* 1 while og_run or a repair runs (ldrexb/strexb; Linux memory, not /dev/mem) */
    uint8_t  tick_live;          /* 1 while og_tick_cb may act */
    uint8_t  pb_prev;            /* og_playback() at the last tick */
    uint8_t  rp_state;           /* RP_*: last repair result; RP_STOPPED ends repairs until the next ON */
    uint8_t  rp_nlog;            /* repair log lines written since ON (bounded) */
    uint8_t  dsq_want;           /* a9: LCD layout the apply asked for: 0 off, 1 centred (26/26), 2 top (0/52) */
    uint8_t  cl_n;               /* a11b: camera-log copies made since ON (bounded by OG_CAMLOG_MAX) */
    uint8_t  via6k;              /* a12: 1 = R726 held for XAVC S HD 24p through the 6K mod's mode 0x1f path */
    uint8_t  want6k;             /* a12: this ON asked for the 6K path (Record Setting XAVC S HD 24p at ON) */
    uint8_t  six_lost;           /* a12: 6K seen OFF at a Playback entry while via6k: the HD tag stops */
    uint8_t  last_dsq_pos;       /* 0 = Top, 1 = Centred (remembered across Fn tile Off -> 1.0x..2.0x) */
    uint8_t  anam_held;          /* 1 while ANAM_BR_PA -> ANAM_STUB_PA is installed */
    uint8_t  spare_a12[2];
    /* a15: auto switch at Playback entries */
    uint32_t sig;                /* Record Setting + lockouts at the last ON or switch (og_sig_now; 0 = unread) */
    uint8_t  res;                /* RES_*: outcome of the last og_run_body */
    uint8_t  lk_ref;             /* 1 = the last apply was refused by a lockout (6K / Face Track 120p), nothing written */
    uint8_t  auto_stop;          /* 1 = a switch failed: no more switches until the next manual ON */
    uint8_t  au_nlog;            /* "stopped" lines logged since ON (bounded) */
    uint16_t au_n;               /* switches done since ON */
    uint8_t  spare_a15[2];
    uint32_t au_ms;              /* a15b: time of the last Record Setting check while Playback stayed open */
    uint32_t pa_seen;            /* avc1 calls seen by pasp hook */
    uint16_t pa_rw;              /* pasp 27:32 boxes written to avc1 */
    uint8_t  pa_nlog;            /* pasp write calls logged since ON (bounded) */
    uint8_t  rp_poll_t;          /* standby .data sentinel poll counter (200ms ticks; fixes power-off/on black bar) */
};

/* ---------------------------------------------------------------- platform layer */
#if defined(OG_HOST_SIM)
/* Host unit-test build (mods/opengate_7m3/hosttest/og_host_sim.c): syscalls and stores go to a simulator. */
extern long og_sim_syscall(long n, long a, long b, long c, long d, long e, long f);
extern void og_sim_store(volatile void *p, int width, uint32_t v);
extern int og_sim_fhd;   /* a11: host sim stand-in for "Record Setting is XAVC S HD 24p" */
extern uint8_t og_sim_bss[];
#define BSS og_sim_bss
static long sc3(long n, long a, long b, long c) { return og_sim_syscall(n, a, b, c, 0, 0, 0); }
static long sc6(long n, long a, long b, long c, long d, long e, long f) { return og_sim_syscall(n, a, b, c, d, e, f); }
static void dmb(void) { __sync_synchronize(); }
static void dsb(void) { __sync_synchronize(); }
static void st_w(volatile uint8_t *p, int w, uint32_t v) { og_sim_store(p, w, v); }
#define OG_BUILD_TAG " og_test_build"
#else
extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
#define BSS __smod_bss
static long sc3(long n, long a, long b, long c) {
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    return r0;
}
static long sc6(long n, long a, long b, long c, long d, long e, long f) {
    register long r0 __asm__("r0") = a, r1 __asm__("r1") = b, r2 __asm__("r2") = c,
                  r3 __asm__("r3") = d, r4 __asm__("r4") = e, r5 __asm__("r5") = f;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5), "r"(r7) : "memory");
    return r0;
}
static void dmb(void) { __asm__ volatile("dmb ish" ::: "memory"); }
static void dsb(void) { __asm__ volatile("dsb ish" ::: "memory"); }
static void st_w(volatile uint8_t *p, int w, uint32_t v) {
    if (w == 4) *(volatile uint32_t *)(volatile void *)p = v;
    else if (w == 2) *(volatile uint16_t *)(volatile void *)p = (uint16_t)v;
    else *p = (uint8_t)v;
}
#define OG_BUILD_TAG ""
#endif
#define ST ((struct og_state *)(void *)BSS)

/* a7mods: the only place the SMNU bytes are read. Public build (a3, no submenu): Mode index 0 = R726 always (the
 * bss bytes are not read at all), Guard locked Off (1), DFE log Off (0), PAL B Refuse (0), RC fit Auto (0).
 * Developer build (-DOG_DEV_MENU=1): the five upstream items. */
static uint8_t og_cfgv(int i) {
#if OG_DEV_MENU
    return ST->cfg[i];
#else
    return i == CFG_GUARD ? (uint8_t)1u : (uint8_t)0u;   /* CFG_MODE 0 = R726 */
#endif
}
_Static_assert(sizeof(struct og_state) <= 256, "og_state must fit the 256-byte --bss");

static uint32_t ld_w(const volatile uint8_t *p, int w) {
    if (w == 4) return *(const volatile uint32_t *)(const volatile void *)p;
    if (w == 2) return *(const volatile uint16_t *)(const volatile void *)p;
    return *p;
}

#if defined(OG_DEVMEM_OSYNC) && OG_DEVMEM_OSYNC
#define OG_OPEN_FLAGS (2 | 0x80000 | 0x101000)   /* O_RDWR|O_CLOEXEC|O_SYNC: Normal non-cacheable alias */
#define OG_ROUTE "osync"
#else
#define OG_OPEN_FLAGS (2 | 0x80000)              /* O_RDWR|O_CLOEXEC: Normal WBWA shareable (coherent) */
#define OG_ROUTE "wb"
#endif

/* ---------------------------------------------------------------- log */
typedef struct { char b[200]; int n; } lbuf_t;
static void lb_ch(lbuf_t *l, char c) { if (l->n < (int)sizeof(l->b) - 1) l->b[l->n++] = c; }
static void lb_str(lbuf_t *l, const char *s) { while (*s) lb_ch(l, *s++); }
static void lb_hex(lbuf_t *l, uint32_t v) {
    for (int i = 28; i >= 0; i -= 4) {
        uint32_t d = (v >> i) & 0xfu;
        lb_ch(l, (char)(d < 10 ? ('0' + d) : ('a' + d - 10)));
    }
}
static void lb_hex2(lbuf_t *l, uint32_t v) {
    lb_ch(l, "0123456789abcdef"[(v >> 4) & 0xfu]);
    lb_ch(l, "0123456789abcdef"[v & 0xfu]);
}
static void lb_dec(lbuf_t *l, uint32_t v) {
    char t[10];
    int n = 0;
    do { t[n++] = (char)('0' + v % 10u); v /= 10u; } while (v && n < 10);
    while (n) lb_ch(l, t[--n]);
}
static void lb_flush(lbuf_t *l) {
    lb_ch(l, '\n');
    long fd = sc3(5, (long)"/tmp_bt/mods/opengate_7m3.log", 0x441 /* O_WRONLY|O_CREAT|O_APPEND */, 0644);
    if (fd >= 0) {
        sc3(4, fd, (long)l->b, l->n);
        sc3(6, fd, 0, 0);
    }
    l->n = 0;
}
static void log1(const char *a, const char *b) {
    lbuf_t l;
    l.n = 0;
    lb_str(&l, a);
    lb_str(&l, b);
    lb_flush(&l);
}

/* Mode names by offset into one string (a pointer table would need absolute relocations); 7-byte rows (v24). */
static void lb_mode(lbuf_t *l, int m) {
    static const char names[] = "0\0\0\0\0\0\0A2\0\0\0\0\0A3\0\0\0\0\0B\0\0\0\0\0\0A3p\0\0\0\0P\0\0\0\0\0\0"
                                "A3r\0\0\0\0A3s\0\0\0\0A3rL\0\0\0D1\0\0\0\0\0A3rL17\0"
                                "R739\0\0\0R731\0\0\0R726\0\0\0"
#if OG_ROWTEST
                                "FHD24\0";
#else
                                "FHD\0\0\0";   /* a13u: HD 24p / 30p / 60p */
#endif
    _Static_assert(sizeof names == 7 * (OG_MODE_FHD + 1), "lb_mode row stride");
#ifdef OG_FHD2_LBL
    if (m == OG_MODE_FHD || m == OG_MODE_FHD2 || m == OG_MODE_FHD3) {   /* test builds: generator labels */
#ifdef OG_FHD3_LBL
        lb_str(l, m == OG_MODE_FHD ? OG_FHD_LBL : m == OG_MODE_FHD2 ? OG_FHD2_LBL : OG_FHD3_LBL);
#else
        lb_str(l, m == OG_MODE_FHD2 ? OG_FHD2_LBL : OG_FHD_LBL);   /* a14z public: FHD / FHD120 */
#endif
        return;
    }
#endif
    lb_str(l, names + 7 * (m >= OG_MODE_A2 && m <= OG_MODE_FHD ? m : 0));
}
static void lb_dfe(lbuf_t *l, int v) {
    static const char t[] = "off\0\0\0\0\0every\0\0\0modechg\0?";
    lb_str(l, t + 8 * (v >= DFE_OFF && v <= DFE_MODECHG ? v : 3));
}
/* flag_set result -1..2 and flag_clear result -2..2 as text, by offset into one string (no pointer table). */
static void lb_setres(lbuf_t *l, int r) {
    static const char t[] = "+ERR\0\0\0\0\0\0+already\0\0+set\0\0\0\0\0\0+set+race";
    lb_str(l, t + 10 * (r >= -1 && r <= 2 ? r + 1 : 0));
}
static void lb_clrres(lbuf_t *l, int r) {
    static const char t[] = "=skip\0\0\0\0\0\0\0\0\0=skip_err\0\0\0\0\0=cleared\0\0\0\0\0\0=cleared\0\0\0\0\0\0"
                            "=cleared+race";
    lb_str(l, t + 14 * (r >= -2 && r <= 2 ? r + 2 : 1));
}
static uint16_t mode_bit(int m) {
    return m >= OG_MODE_A2 && m <= OG_MODE_A3P ? (uint16_t)(1u << (m - 1)) :
           m == OG_MODE_A3R ? 0x10u : m == OG_MODE_A3S ? 0x20u :           /* v22: og_avcam_sites.h bits 4 / 5 */
           m == OG_MODE_A3RL ? 0x100u : m == OG_MODE_D1 ? 0x200u :         /* v23: bits 8 / 9 */
           m == OG_MODE_A3RL17 ? 0x800u :                                  /* v24: bit 11 */
           m == OG_MODE_R739 ? 0x2000u : m == OG_MODE_R731 ? 0x4000u :     /* v26 bits 13-15 (v27: 6, 10, 12 free) */
           m == OG_MODE_R726 ? 0x8000u : m == OG_MODE_FHD ? 0x40u :      /* a11: FHD24 bit 6 (OG_FHD_BIT) */
#ifdef OG_FHD2_BIT
           m == OG_MODE_FHD2 ? (uint16_t)OG_FHD2_BIT :                     /* a12r test variant; a14z public HD 120p */
#endif
#ifdef OG_FHD3_BIT
           m == OG_MODE_FHD3 ? (uint16_t)OG_FHD3_BIT :                     /* a12r test variant */
#endif
           0;
}
/* a11/a12r: the HD 24p modes (FHD24; row test: FHD +128, +16, +64). */
static int og_is_fhd(int m) { return m == OG_MODE_FHD || m == OG_MODE_FHD2 || m == OG_MODE_FHD3; }
/* v27 SMNU Mode item: R726 (index 0, the default) | R731 | R739 | A3rL17 | Probe. Out of range = Off (nothing
 * applied; Mod Status ON then only restores a held mode). The only selector: no conflict path. */
static int menu_mode(uint8_t sel) {
    static const uint8_t map[6] = {OG_MODE_R726, OG_MODE_R731, OG_MODE_R739, OG_MODE_A3RL17, OG_MODE_PROBE,
                                   OG_MODE_FHD};   /* a11: dev menu 6th option */
    return sel < sizeof map ? map[sel] : OG_MODE_OFF;
}
static int sel_mode(void) { return menu_mode(og_cfgv(CFG_MODE)); }
#if !OG_A3_ENABLED
/* Modes built by the A3 rule (refused when the generator disabled it). */
static int a3_rule(int m) {
    return m == OG_MODE_A3 || m == OG_MODE_A3R || m == OG_MODE_A3S || m == OG_MODE_A3RL || m == OG_MODE_D1 ||
           m == OG_MODE_A3RL17 || m == OG_MODE_R739 || m == OG_MODE_R731 || m == OG_MODE_R726 || og_is_fhd(m);
}
#endif
/* a11: the two 3:2 modes of this build (R726 4K 24p, FHD24 HD 24p): LV desqueeze, 3:2 file tag, power-on repair. */
static int og_is32(int m) { return m == OG_MODE_R726 || og_is_fhd(m); }
/* Mode bit plus OG_BIT_RCFIT when the RC fit selection is Auto (rc_sel 0). */
static uint16_t run_bit(int m, int rc_sel) {
    uint16_t b = mode_bit(m);
    return b && rc_sel == 0 ? (uint16_t)(b | OG_BIT_RCFIT) : b;
}
static void lb_rcfit(lbuf_t *l, int v) { lb_str(l, v == 0 ? "auto" : v == 1 ? "stock" : "?"); }
/* Modes that exist for the 59.94 Hz 4K 23.976 drive only (their tables carry no 50 Hz rows). */
static int ntsc_only(int m) {
    return m == OG_MODE_A2 || m == OG_MODE_A3 || m == OG_MODE_A3P || m == OG_MODE_A3R || m == OG_MODE_A3S ||
           m == OG_MODE_A3RL || m == OG_MODE_D1 || m == OG_MODE_A3RL17 || m == OG_MODE_R739 ||
           m == OG_MODE_R731 || m == OG_MODE_R726 || og_is_fhd(m);
}

/* ---------------------------------------------------------------- libmpr.so in im.elf's own maps */
static uintptr_t parse_hex(const char *s, int *pos, int n) {
    uintptr_t v = 0;
    while (*pos < n) {
        char c = s[*pos];
        uintptr_t d;
        if (c >= '0' && c <= '9') d = (uintptr_t)(c - '0');
        else if (c >= 'a' && c <= 'f') d = (uintptr_t)(c - 'a' + 10);
        else break;
        v = (v << 4) | d;
        (*pos)++;
    }
    return v;
}

static int ends_with_libmpr(const char *s, int beg, int end) {
    static const char want[] = "/usr/lib/libmpr.so";
    int wl = (int)sizeof(want) - 1;
    if (end - beg < wl) return 0;
    for (int i = 0; i < wl; i++) if (s[end - wl + i] != want[i]) return 0;
    return 1;
}

/* Start of the "r-xp 00000000 ... /usr/lib/libmpr.so" line whose size is OG_MPR_TEXT_LEN, else 0. */
static uintptr_t find_libmpr(void) {
    char buf[1024];
    long fd = sc3(5, (long)"/proc/self/maps", 0 /* O_RDONLY */, 0);
    if (fd < 0) return 0;
    uintptr_t found = 0;
    int keep = 0;
    for (;;) {
        long n = sc3(3, fd, (long)(buf + keep), (long)(sizeof(buf) - (unsigned)keep));
        if (n <= 0) break;
        int len = keep + (int)n, ls = 0;
        for (int i = 0; i < len; i++) {
            if (buf[i] != '\n') continue;
            int p = ls;
            uintptr_t lo = parse_hex(buf, &p, i);
            if (p < i && buf[p] == '-') {
                p++;
                uintptr_t hi = parse_hex(buf, &p, i);
                if (p + 14 <= i && buf[p] == ' ' && buf[p + 1] == 'r' && buf[p + 2] == '-' && buf[p + 3] == 'x' &&
                    buf[p + 6] == '0' && buf[p + 7] == '0' && buf[p + 8] == '0' && buf[p + 9] == '0' &&
                    buf[p + 10] == '0' && buf[p + 11] == '0' && buf[p + 12] == '0' && buf[p + 13] == '0' &&
                    ends_with_libmpr(buf, p, i) && hi > lo && hi - lo == OG_MPR_TEXT_LEN)
                    found = lo;
            }
            ls = i + 1;
        }
        if (found) break;
        keep = len - ls;
        if (keep >= (int)sizeof(buf)) keep = 0;          /* a line longer than the buffer: drop it */
        for (int i = 0; i < keep; i++) buf[i] = buf[ls + i];
    }
    sc3(6, fd, 0, 0);
    return found;
}

/* FNV-1a over identity window i of the live mapping, in file coordinates: libmpr.so is linked with DT_TEXTREL, so
 * ld.so has added the load base to every R_ARM_RELATIVE word and a symbol value to every R_ARM_ABS32 word of the
 * r-x segment (v17 step 0 on the body: raw page hashes gave id=bad at base 0744e000). RELATIVE words are read back
 * as (live - base), ABS32 words as 0, and every site window as its stock bytes, so the check gives the same answer
 * before and after a Mode B patch and at any load base. */
static uint32_t ident_fnv(uintptr_t base, uint32_t i) {
    uint32_t off = OG_MPR_IDENT[i].off, len = OG_MPR_IDENT[i].len;
    uint32_t r = OG_MPR_IDENT[i].r_first, r_end = r + OG_MPR_IDENT[i].r_count;
    uint32_t h = 0x811c9dc5u;
    const volatile uint8_t *p = (const volatile uint8_t *)(base + off);
    for (uint32_t k = 0; k < len;) {
        if (r < r_end && r < OG_MPR_N_IDREL && (uint32_t)(OG_MPR_IDREL[r] & 0x0fffu) == k && k + 4u <= len) {
            uint32_t w = 0;
            if (!(OG_MPR_IDREL[r] & 0x8000u))
                w = ((uint32_t)p[k] | (uint32_t)p[k + 1] << 8 | (uint32_t)p[k + 2] << 16 | (uint32_t)p[k + 3] << 24) -
                    (uint32_t)base;
            for (uint32_t j = 0; j < 4u; j++) {
                h ^= (w >> (8u * j)) & 0xffu;
                h *= 0x01000193u;
            }
            k += 4u;
            r++;
            continue;
        }
        uint8_t c = p[k];
        uint32_t a = off + k;
        for (uint32_t s = 0; s < OG_MPR_N_SITES; s++)
            if (a >= OG_MPR_SITES[s].off && a < OG_MPR_SITES[s].off + OG_MPR_SITES[s].len)
                c = OG_MPR_SITES[s].stock[a - OG_MPR_SITES[s].off];
        h ^= c;
        h *= 0x01000193u;
        k++;
    }
    return h;
}

/* 0 when every identity window matches, else 1 + the index of the first window that does not; its live hash goes
 * to *got (for the log). */
static uint32_t mpr_identity_check(uintptr_t base, uint32_t *got) {
    for (uint32_t i = 0; i < OG_MPR_N_IDENT; i++) {
        uint32_t h = ident_fnv(base, i);
        if (h != OG_MPR_IDENT[i].fnv) {
            *got = h;
            return i + 1u;
        }
    }
    return 0;
}

static int site_state(uintptr_t base, uint32_t s) {
    const volatile uint8_t *p = (const volatile uint8_t *)(base + OG_MPR_SITES[s].off);
    int st = 1, wa = 1;
    for (uint32_t k = 0; k < OG_MPR_SITES[s].len; k++) {
        if (p[k] != OG_MPR_SITES[s].stock[k]) st = 0;
        if (p[k] != OG_MPR_SITES[s].want[k]) wa = 0;
    }
    return st ? SITE_STOCK : wa ? SITE_WANT : SITE_OTHER;
}

/* ---------------------------------------------------------------- libmpr writer (in-process, Mode B only) */
#define PROT_RX  5
#define PROT_RWX 7
static void flush(uintptr_t beg, uintptr_t end) {
    /* cacheflush maintains only the calling CPU on this kernel: flush on CPUs 0-3 (as mlv2_sys.h). */
    uint32_t old = 0, mask;
    sc3(242, 0, 4, (long)&old);
    for (uint32_t cpu = 0; cpu < 4u; cpu++) {
        mask = 1u << cpu;
        if (sc3(241, 0, 4, (long)&mask) == 0) sc3(0x0f0002, (long)beg, (long)end, 0);
    }
    if (old) sc3(241, 0, 4, (long)&old);
    sc3(0x0f0002, (long)beg, (long)end, 0);
}

static int set_prot(uintptr_t base, uint32_t s, int prot) {
    uintptr_t a = base + OG_MPR_SITES[s].off;
    uintptr_t beg = a & ~(uintptr_t)0xfffu, end = (a + OG_MPR_SITES[s].len + 0xfffu) & ~(uintptr_t)0xfffu;
    return sc3(125, (long)beg, (long)(end - beg), prot) == 0 ? 0 : -1;
}

static int store_site(uintptr_t base, uint32_t s, const uint8_t *src) {
    volatile uint8_t *p = (volatile uint8_t *)(base + OG_MPR_SITES[s].off);
    uint32_t n = OG_MPR_SITES[s].len;
    if (set_prot(base, s, PROT_RWX) < 0) return -1;
    for (uint32_t k = 0; k < n; k++) p[k] = src[k];
    flush((uintptr_t)p, (uintptr_t)p + n);
    int ok = 1;
    for (uint32_t k = 0; k < n; k++) if (p[k] != src[k]) ok = 0;
    if (set_prot(base, s, PROT_RX) < 0) ok = 0;
    return ok ? 0 : -1;
}

/* Restore every site this mod changed; returns 0 when all sites read back as the saved originals. */
static int mpr_restore(uintptr_t base) {
    int rc = 0;
    for (uint32_t s = 0; s < OG_MPR_N_SITES; s++) {
        int st = site_state(base, s);
        if (st == SITE_STOCK) continue;
        if (st != SITE_WANT) { rc = -1; continue; }   /* someone else changed it: do not touch */
        if (store_site(base, s, ST->saved[s]) < 0) rc = -1;
    }
    if (rc == 0) ST->mpr_patched = 0;
    return rc;
}

/* Rollback after a failed apply: put sites [0, upto] back to the saved originals whatever their state. */
static void mpr_rollback(uintptr_t base, uint32_t upto) {
    int rc = 0;
    for (uint32_t s = 0; s <= upto && s < OG_MPR_N_SITES; s++)
        if (site_state(base, s) != SITE_STOCK && store_site(base, s, ST->saved[s]) < 0) rc = -1;
    if (rc == 0) ST->mpr_patched = 0;
}

static int mpr_all(uintptr_t base, int want) {
    for (uint32_t s = 0; s < OG_MPR_N_SITES; s++)
        if (site_state(base, s) != want) return 0;
    return 1;
}

/* All sites must hold stock bytes; otherwise nothing is written. On any write error everything written so far
 * (including the failing site) is put back. */
static int mpr_apply(uintptr_t base) {
    if (!mpr_all(base, SITE_STOCK)) return -2;
    for (uint32_t s = 0; s < OG_MPR_N_SITES; s++) {
        const volatile uint8_t *p = (const volatile uint8_t *)(base + OG_MPR_SITES[s].off);
        for (uint32_t k = 0; k < OG_MPR_SITES[s].len; k++) ST->saved[s][k] = p[k];
    }
    ST->mpr_patched = 1;
    for (uint32_t s = 0; s < OG_MPR_N_SITES; s++) {
        if (store_site(base, s, OG_MPR_SITES[s].want) < 0) {
            mpr_rollback(base, s);
            return -1;
        }
    }
    return 0;
}

/* ---------------------------------------------------------------- av-cam page access (/dev/mem) */
typedef struct {
    long fd;
    uint32_t page;                 /* PA of the mapped page, or 0xffffffff */
    volatile uint8_t *va;
    uint32_t maps;
    long prot;                     /* 3 = PROT_READ|PROT_WRITE (writer), 1 = PROT_READ (Probe) */
} pg_t;

static int pa_allowed(uint32_t pa) { return pa >= OG_AV_MEMRSV_LO && pa < OG_AV_MEMRSV_HI; }

static void pg_drop(pg_t *g) {
    if (g->page != 0xffffffffu) {
        dsb();
        sc3(91 /* munmap */, (long)(uintptr_t)g->va, 4096, 0);
        g->page = 0xffffffffu;
        g->va = (volatile uint8_t *)0;
    }
}

/* Pointer to the byte at pa through a one-page MAP_SHARED mapping (re-used while pa stays in the same page). */
static volatile uint8_t *pg_at(pg_t *g, uint32_t pa) {
    uint32_t page = pa & ~0xfffu;
    if (!pa_allowed(pa)) return (volatile uint8_t *)0;
    if (g->page != page) {
        pg_drop(g);
        long r = sc6(192 /* mmap2 */, 0, 4096, g->prot, 1 /* MAP_SHARED */, g->fd, (long)(page >> 12));
        if ((unsigned long)r >= (unsigned long)-4096L) return (volatile uint8_t *)0;
        g->va = (volatile uint8_t *)(uintptr_t)r;
        g->page = page;
        g->maps++;
    }
    return g->va + (pa & 0xfffu);
}

static int oril_ok(pg_t *g) {
    const volatile uint8_t *h = pg_at(g, OG_AV_ORIL_PA);
    if (!h) return 0;
    for (int i = 0; i < 16; i++) if (h[i] != OG_AV_ORIL_HDR[i]) return 0;
    return ld_w(h + 0xb8, 4) == OG_AV_ORIL_B8 && ld_w(h + 0xbc, 4) == OG_AV_ORIL_BC;
}

/* TV system from the boot-built T14 drive table (kit rule): HMAX 525 in slot 28 and 1 in slot 27 = 59.94 Hz. */
static int tv_system(pg_t *g, uint32_t *h28, uint32_t *h27) {
    const volatile uint8_t *a = pg_at(g, OG_T14_HMAX28_PA);
    if (!a) return -1;
    *h28 = ld_w(a, 4);
    const volatile uint8_t *b = pg_at(g, OG_T14_HMAX27_PA);
    if (!b) return -1;
    *h27 = ld_w(b, 4);
    if (*h28 == OG_HMAX_4K && *h27 == 1u) return SYS_NTSC;
    if (*h27 == OG_HMAX_4K && *h28 == 1u) return SYS_PAL;
    return SYS_NONE;
}

/* Class 5 (CalcRC tbb byte) and class 6 (v24 CalcRC 15:9 body immediates) units are on only with RC fit = Auto. */
static int unit_on(const og_unit_t *u, uint16_t bit, int sys) {
    return (u->modes & bit & OG_MODE_BITS) && (u->sys == 0 || u->sys == sys) &&
           ((u->cls != OG_CLS_RCFIT && u->cls != OG_CLS_RCCODE) || (bit & OG_BIT_RCFIT));
}
static int seg_on(const og_seg_t *s, uint16_t bit, int sys) {
    return (s->modes & bit & OG_MODE_BITS) && (s->sys == 0 || s->sys == sys);
}

static int in_code(const og_unit_t *u) {
    for (uint32_t i = 0; i < OG_AV_N_CODE; i++)
        if (u->pa >= OG_AV_CODE[i].pa && u->pa < OG_AV_CODE[i].pa + OG_AV_CODE[i].len) return 1;
    return 0;
}

/* Full-block check of one segment (one block part inside one page) for one mode:
 * 0 = every byte stock, 1 = every unit of the mode holds its target and every other byte is stock, -1 = other,
 * -2 = mapping failed. Bytes covered by a unit of the mode are hashed as their stock value, so the FNV-1a of the
 * segment equals the stock hash exactly when every byte outside those units is stock. */
static int seg_state(pg_t *g, const og_seg_t *s, uint16_t bit, int sys) {
    const volatile uint8_t *p = pg_at(g, s->pa);
    if (!p) return -2;
    uint32_t h = 0x811c9dc5u, j = s->u_first, jend = (uint32_t)s->u_first + s->u_count;
    int all_st = 1, all_tg = 1, any = 0;
    for (uint32_t k = 0; k < s->len; k++) {
        uint32_t pa = s->pa + k;
        uint8_t c = p[k], hb = c;
        while (j < jend && (!unit_on(&OG_AV_UNITS[j], bit, sys) ||
                            OG_AV_UNITS[j].pa + OG_AV_UNITS[j].width <= pa)) j++;
        if (j < jend && OG_AV_UNITS[j].pa <= pa) {
            uint32_t sh = 8u * (pa - OG_AV_UNITS[j].pa);
            uint8_t sb = (uint8_t)(OG_AV_UNITS[j].stock >> sh), tb = (uint8_t)(OG_AV_UNITS[j].target >> sh);
            if (c != sb) all_st = 0;
            if (c != tb) all_tg = 0;
            hb = sb;
            any = 1;
        }
        h ^= hb;
        h *= 0x01000193u;
    }
    if (h != s->fnv) return -1;
    if (all_st) return 0;
    return any && all_tg ? 1 : -1;
}

/* a7mods change 4: state of an OTHER-mode check segment (no unit of the mode being applied lies in it). The bytes
 * of og_coord.h (Pro 422 Advanced 4K 24p / 30p rows, inside Mode-B-only segments; generator-checked) are hashed as
 * their stock value and counted in *p4a when they are not stock; every other byte must be stock. 0 = stock (with
 * that coordination), -1 = other, -2 = mapping failed. For a segment without an og_coord.h byte this is exactly
 * the "fully stock" result of seg_state() for a mode without units in it. */
static int coord_stock(uint32_t pa, uint8_t *sb) {
    for (uint32_t i = 0; i < OG_COORD_N; i++)
        if (pa >= OG_COORD[i].pa && pa < OG_COORD[i].pa + OG_COORD[i].len) {
            *sb = OG_COORD[i].stock[pa - OG_COORD[i].pa];
            return 1;
        }
    return 0;
}
static int xseg_state(pg_t *g, const og_seg_t *s, uint32_t *p4a) {
    const volatile uint8_t *p = pg_at(g, s->pa);
    if (!p) return -2;
    uint32_t h = 0x811c9dc5u;
    for (uint32_t k = 0; k < s->len; k++) {
        uint8_t c = p[k], sb;
        if (coord_stock(s->pa + k, &sb)) {
            if (c != sb) (*p4a)++;
            c = sb;
        }
        h ^= c;
        h *= 0x01000193u;
    }
    return h == s->fnv ? 0 : -1;
}

/* a7mods change 3: lockouts, loads only, through PROT_READ pages on the writer's fd. 6K 24p/30p (its signature
 * block 0x63957624, never written here, must hold the stock bytes), Face Track 120p (its five RTOS sites must be
 * stock), G+0x3c (0x6433ccac, never written here, must be 0, as every Cinema mod requires). The guard byte is read
 * and logged (public build never writes it). Returns 0 = no conflict, -1 = refuse (reason logged). */
#define OG_SIXK_SIG_PA 0x03957624u
#define OG_G3C_PA      0x0433ccacu
static const uint8_t OG_SIXK_SIG_STOCK[4] = {0x01, 0x4b, 0x7b, 0x44};
/* a12: 6K 24p/30p ON = its signature block at its target (movs r0,#1; bx lr) and its XAVC S HD 24p mode id
 * 0x63937d84 at 0x1f (movs r0,#0x1f; stock 0x07): HD 24p then reads the sensor through the 4K 24p drive 0x1f,
 * the path R726 changes (sixk_blocks.h, camera-verified kit hd_6k_native_v3). Both read only, never written here. */
static const uint8_t OG_SIXK_SIG_ON[4] = {0x01, 0x20, 0x70, 0x47};
#define OG_SIXK_HD24_PA 0x03937d84u
static const uint8_t OG_SIXK_HD24_ON[2] = {0x1f, 0x20};
static const uint8_t OG_SIXK_HD24_STOCK[2] = {0x07, 0x20};
/* 0 = 6K stock, 1 = 6K ON (signature and HD 24p mode id at target), 3 = anything else, 2 = map error. */
static int sixk_state(pg_t *r) {
    const volatile uint8_t *p = pg_at(r, OG_SIXK_SIG_PA);
    if (!p) return 2;
    int st = 1, on = 1;
    for (int i = 0; i < 4; i++) { if (p[i] != OG_SIXK_SIG_STOCK[i]) st = 0; if (p[i] != OG_SIXK_SIG_ON[i]) on = 0; }
    const volatile uint8_t *q = pg_at(r, OG_SIXK_HD24_PA);
    if (!q) return 2;
    int qst = q[0] == OG_SIXK_HD24_STOCK[0] && q[1] == OG_SIXK_HD24_STOCK[1];
    int qon = q[0] == OG_SIXK_HD24_ON[0] && q[1] == OG_SIXK_HD24_ON[1];
    return st && qst ? 0 : on && qon ? 1 : 3;
}
static const struct { uint32_t pa; uint8_t len; uint8_t stock[4]; } OG_F120[5] = {
    {0x03b2f67eu, 4, {0x40, 0xeb, 0x03, 0x00}},
    {0x03b2f690u, 2, {0x00, 0x20, 0x00, 0x00}},
    {0x03934eecu, 2, {0x00, 0x22, 0x00, 0x00}},
    {0x03934f0au, 4, {0x42, 0xeb, 0x0c, 0x02}},
    {0x03934f38u, 2, {0x00, 0x23, 0x00, 0x00}},
};
/* a15c (owner 2026-12-23: "we gotta patch the face tracking in opengate 120p"): Face Track 120p may stay ON in the
 * public build. The lockout was a precaution of the first port (2026-12-20); the two mods share no byte (og_footprints:
 * Face Track 120p's 5 av-cam code sites and its im.elf patches are neither written nor checked by Open Gate, and Face
 * Track never touches Open Gate's units). Its five sites are still read and logged; a map error still refuses. */
#ifndef OG_F120_OK
#define OG_F120_OK OG_AUTO
#endif
static int og_lockouts(long fd, int probe, uint32_t *maps, int want6k) {
    lbuf_t l;
    l.n = 0;
    pg_t r;
    r.fd = fd;
    r.page = 0xffffffffu;
    r.va = (volatile uint8_t *)0;
    r.maps = 0;
    r.prot = 1;                                   /* PROT_READ: nothing in here can store */
    int six, f120 = 0, g3c = 0x100, guard = 0x100;
    const volatile uint8_t *p;
    six = sixk_state(&r);
    for (int i = 0; i < 5 && f120 != 2; i++) {
        p = pg_at(&r, OG_F120[i].pa);
        if (!p) { f120 = 2; break; }
        for (int k = 0; k < OG_F120[i].len; k++) if (p[k] != OG_F120[i].stock[k]) f120 = 1;
    }
    p = pg_at(&r, OG_G3C_PA);
    if (p) g3c = *p;
    p = pg_at(&r, OG_GUARD_PA);
    if (p) guard = *p;
    pg_drop(&r);
    if (maps) *maps += r.maps;
    lb_str(&l, " lockout sixk="); lb_str(&l, six == 0 ? "stock" : six == 1 ? "on" : six == 2 ? "map_err" : "mixed");
    if (want6k) lb_str(&l, " path=hd24_via_6k");
    lb_str(&l, " f120="); lb_str(&l, f120 == 0 ? "stock" : f120 == 1 ? "on" : "map_err");
    lb_str(&l, " g3c="); if (g3c < 0x100) lb_hex2(&l, (uint32_t)g3c); else lb_str(&l, "??");
    lb_str(&l, " guard_ro="); if (guard < 0x100) lb_hex2(&l, (uint32_t)guard); else lb_str(&l, "??");
    int rc = 0;
    const char *pre = probe ? " would=" : " st=";
    if (want6k && six != 1) {
        lb_str(&l, pre);
        lb_str(&l, six == 0 ? "refused_hd24_needs_6k (6K 24p/30p ON first)" : "refused_6k_not_on");
        rc = -1;
    }
    else if (!want6k && six) {
#if OG_ROWTEST
        lb_str(&l, pre); lb_str(&l, "refused_6k_on (4K needs 6K OFF; with 6K ON use HD 24p)");
#else
        lb_str(&l, pre); lb_str(&l, "refused_6k_on (4K and HD 30p / 60p / 120p need 6K OFF; with 6K ON use HD 24p)");
#endif
        rc = -1;
    }
    else if (f120 == 2) { lb_str(&l, pre); lb_str(&l, "refused_face120p_unreadable"); rc = -1; }
    else if (f120 && !OG_F120_OK) { lb_str(&l, pre); lb_str(&l, "refused_face120p_on (turn Face Track 120p OFF first)"); rc = -1; }
    else if (g3c != 0) { lb_str(&l, pre); lb_str(&l, "refused_g3c"); rc = -1; }
    if (rc && !probe) lb_str(&l, " nothing_written");
    lb_flush(&l);
    return rc;
}

/* ---------------------------------------------------------------- av-cam write / rollback / restore */
typedef struct { uint32_t units, bytes, pages, rb_err; } wstat_t;

static uint32_t changed_bytes(const og_unit_t *u) {
    uint32_t n = 0;
    for (uint32_t k = 0; k < u->width; k++)
        if (((u->stock ^ u->target) >> (8u * k)) & 0xffu) n++;
    return n;
}

/* Put stock back into every unit of the mode with index <= last, in reverse order, but only where the unit still
 * holds the target this mod stored. A unit holding stock needs nothing; a unit holding anything else changed after
 * the store (firmware, another writer) and is logged as foreign and left alone, as og_restore does.
 * Returns the number of units that are not back to stock (errors + foreign); 0 = complete rollback. */
static uint32_t av_rollback(pg_t *g, uint16_t bit, int sys, int32_t last) {
    uint32_t err = 0, n = 0, foreign = 0;
    for (int32_t i = last; i >= 0; i--) {
        const og_unit_t *u = &OG_AV_UNITS[i];
        if (!unit_on(u, bit, sys)) continue;
        volatile uint8_t *p = pg_at(g, u->pa);
        if (!p) { err++; continue; }
        uint32_t c = ld_w(p, u->width);
        if (c == u->stock) continue;
        if (c != u->target) {
            foreign++;
            lbuf_t s;
            s.n = 0;
            lb_str(&s, " rollback skip pa="); lb_hex(&s, u->pa); lb_str(&s, " cur="); lb_hex(&s, c);
            lb_flush(&s);
            continue;
        }
        st_w(p, u->width, u->stock);
        dmb();
        if (ld_w(p, u->width) != u->stock) err++;
        n++;
    }
    pg_drop(g);
    lbuf_t l;
    l.n = 0;
    lb_str(&l, " rollback units="); lb_dec(&l, n); lb_str(&l, err ? " rb=err n=" : " rb=ok n="); lb_dec(&l, err);
    lb_str(&l, " foreign="); lb_dec(&l, foreign);
    lb_flush(&l);
    return err + foreign;
}

/* Readback of the units [first, upto] of the mode that sit in the current page batch. */
static int batch_readback(pg_t *g, uint16_t bit, int sys, uint32_t first, uint32_t upto) {
    dmb();
    for (uint32_t i = first; i <= upto; i++) {
        const og_unit_t *u = &OG_AV_UNITS[i];
        if (!unit_on(u, bit, sys)) continue;
        volatile uint8_t *p = pg_at(g, u->pa);
        if (!p || ld_w(p, u->width) != u->target) return -1;
    }
    return 0;
}

static void log_batch(uint32_t page, uint32_t n, int ok) {
    lbuf_t l;
    l.n = 0;
    lb_str(&l, " wr pg="); lb_hex(&l, page); lb_str(&l, " n="); lb_dec(&l, n);
    lb_str(&l, ok ? " rb=ok" : " rb=MISMATCH");
    lb_flush(&l);
}

/* Store the target of every unit of the mode in table order, one page batch at a time (map, stores, dmb,
 * readback, munmap). Returns 0, -1 after a complete rollback, -2 after an incomplete one. */
static int av_write(pg_t *g, uint16_t bit, int sys, wstat_t *ws) {
    int32_t last = -1;
    uint32_t batch_first = 0, batch_n = 0, batch_page = 0xffffffffu;
    for (uint32_t i = 0; i <= OG_AV_N_UNITS; i++) {
        const og_unit_t *u = i < OG_AV_N_UNITS ? &OG_AV_UNITS[i] : (const og_unit_t *)0;
        if (u && !unit_on(u, bit, sys)) continue;
        if (batch_n && (!u || (u->pa & ~0xfffu) != batch_page)) {
            int rb = batch_readback(g, bit, sys, batch_first, (uint32_t)last);
            log_batch(batch_page, batch_n, rb == 0);
            pg_drop(g);
            ws->pages++;
            if (rb < 0) return av_rollback(g, bit, sys, last) ? -2 : -1;
            batch_n = 0;
        }
        if (!u) break;
        volatile uint8_t *p = pg_at(g, u->pa);
        if (!p) {
            log1(" wr map_err", "");
            return av_rollback(g, bit, sys, last) ? -2 : -1;
        }
        if (!batch_n) { batch_first = i; batch_page = u->pa & ~0xfffu; }
        st_w(p, u->width, u->target);
        last = (int32_t)i;
        batch_n++;
        ws->units++;
        ws->bytes += changed_bytes(u);
    }
    return 0;
}

/* Final pass after the flags: every unit through a fresh mapping. */
static int av_verify(pg_t *g, uint16_t bit, int sys) {
    pg_drop(g);
    dsb();
    for (uint32_t i = 0; i < OG_AV_N_UNITS; i++) {
        const og_unit_t *u = &OG_AV_UNITS[i];
        if (!unit_on(u, bit, sys)) continue;
        volatile uint8_t *p = pg_at(g, u->pa);
        if (!p || ld_w(p, u->width) != u->target) { pg_drop(g); return -1; }
    }
    pg_drop(g);
    return 0;
}

/* Byte OR of a flag into a hot av-cam object. Returns 1 when this mod set bits, 2 when it set them but the other
 * bits of the byte changed between the read and the re-read after the store (av-cam wrote the byte in that window:
 * one of its updates may have been lost; logged as "+race"), 0 when they were already set, -1 on error.
 * The original byte is saved. The read-to-store window is one ldrb/strb pair; LDREXB/STREXB are not used because
 * exclusives on a /dev/mem alias shared with the av-cam core are not shown to work on this platform. */
static int flag_set(pg_t *g, uint32_t pa, uint8_t bits, uint8_t *orig) {
    volatile uint8_t *p = pg_at(g, pa);
    if (!p) return -1;
    uint8_t c = *p;
    *orig = c;
    if ((c & bits) == bits) { pg_drop(g); return 0; }
    st_w(p, 1, (uint8_t)(c | bits));
    dmb();
    uint8_t r = *p;
    pg_drop(g);
    if ((r & bits) != bits) return -1;
    return (uint8_t)(r & ~bits) == (uint8_t)(c & ~bits) ? 1 : 2;
}

/* Clear only the bits this mod set (orig did not have them), and only while they are still set.
 * Returns 1 cleared (2: cleared, other bits moved meanwhile), 0 nothing of ours to clear, -1 mapping/readback
 * error (the bits stay recorded as ours), -2 the bits are no longer set (not ours any more: left alone). */
static int flag_clear(pg_t *g, uint32_t pa, uint8_t bits, uint8_t orig) {
    uint8_t mine = (uint8_t)(bits & ~orig);
    volatile uint8_t *p = pg_at(g, pa);
    if (!p) return -1;
    uint8_t c = *p;
    int rc = 0;
    if (mine && (c & mine) == mine) {
        st_w(p, 1, (uint8_t)(c & ~mine));
        dmb();
        uint8_t r = *p;
        rc = (r & mine) ? -1 : (uint8_t)(r & ~mine) == (uint8_t)(c & ~mine) ? 1 : 2;
    } else if (mine) {
        rc = -2;                                   /* not ours any more: leave it */
    }
    pg_drop(g);
    return rc;
}

/* Clear one flag this mod set; the FL_* bit is forgotten unless the clear failed with a mapping/readback error
 * (-1), so a later restore retries it. -2 (bits gone) is forgotten but still reported as incomplete. */
static int flag_undo(pg_t *g, lbuf_t *l, uint8_t fl, uint32_t pa, uint8_t bits, uint8_t orig, const char *name) {
    int r = flag_clear(g, pa, bits, orig);
    if (r != -1) ST->flags_set = (uint8_t)(ST->flags_set & ~fl);
    if (l) {
        lb_str(l, name);
        lb_clrres(l, r);
    }
    return r;
}

/* The DFE log byte and bits for a DFE_* selection (DFE_OFF never reaches these). */
static uint32_t dfe_pa(int sel) { return sel == DFE_EVERY ? OG_DFELOG_EVERY_PA : OG_DFELOG_PA; }
static uint8_t dfe_bits(int sel) { return (uint8_t)(sel == DFE_EVERY ? OG_DFELOG_EVERY_BITS : OG_DFELOG_BITS); }
static const char *dfe_name(int sel) { return sel == DFE_EVERY ? " dfelog@243" : " dfelog"; }

/* ---------------------------------------------------------------- a6/a8: LV desqueeze (one av-cam branch)
 * a8: av-cam 0x63D7B202, the bar chooser of the LCD/EVF output (0x635DA380 calls 0x63D7B354 with flag 1; HDMI, flag
 * 0, goes to 0x63D7B338, the a6 site). For display type 0 (getter 0x63A5E2D4; this LCD) it switches on the picture
 * aspect (info+4: 0 = 4:3, 1 = 16:9, 2 = 3:2):
 *   0x63D7B22A 4368  ldr r3,[r0,#4]     0x63D7B22C 012b  cmp r3,#1
 *   0x63D7B22E 03d0  beq 0x63D7B238 (b.w 0x63A6E8E4, 16:9: centred H/8)  -> 05d0 beq 0x63D7B23C (b.w 0x63A6E918, 3:2)
 *   0x63D7B230 06d3  blo (4:3)          0x63D7B232 022b  cmp r3,#2     0x63D7B234 0ed1  bne (return)
 * Unicorn (stock av-cam code, test_dsq_sony_bars_*): 16:9 centred on 640x480 -> 60/60 stock, 26/26 patched (the 3:2
 * still's bars); 3:2 top -> 0/52 either way (photo, as LCD Check measured). Window height 480 - top - bottom; the
 * scaler size and ratio follow it (0x63A73D54, 0x63D7BDD4). */
#define OG_DSQ_CTX_PA 0x03D7B22Au
#define OG_DSQ_OFF    4u
#define OG_DSQ_STOCK  0xD003u
#define OG_DSQ_PATCH  0xD005u
static const uint8_t OG_DSQ_CTX[12] = {0x43, 0x68, 0x01, 0x2b, 0x03, 0xd0, 0x06, 0xd3, 0x02, 0x2b, 0x0e, 0xd1};
/* a9: "top" site, Sony's 3:2 bar function 0x63A6E918 (LCD, display type 0). It reads the placement at info+8: 9 = top
 * (photo: bottom 2*H/18 = 52 on 640x480, top 0), 1 = centred (H/18 = 26 each), 0xa = 800x600 case, else no bars.
 *   0x63A6E928 012b  cmp r3,#1
 *   0x63A6E92A 3bd1  bne 0x63A6E9A4   -> 12d0 beq 0x63A6E952 (centred takes the top code)
 *   0x63A6E92C 408a  ldrh r0,[r0,#0x12] -> 3ae0 b 0x63A6E9A4 (any other placement still leaves with no bars)
 * Two aligned halfwords, written one at a time: each half alone is valid code (only the margins differ). Unicorn on
 * the real code (test_top_*): only display type 0 + placement 1 change: 16:9 with the a8 site -> 0/52 (428 rows),
 * a 3:2 centred picture -> 0/52; photo (placement 9), 4:3, display types 1/2 and placement 0xa unchanged. */
#define OG_TOP_CTX_PA 0x03A6E928u
#define OG_TOP_OFF    2u
static const uint16_t OG_TOP_STOCK[2] = {0xD13Bu, 0x8A40u};
static const uint16_t OG_TOP_PATCH[2] = {0xD012u, 0xE03Au};
static const uint8_t OG_TOP_CTX[12] = {0x01, 0x2b, 0x3b, 0xd1, 0x40, 0x8a, 0x12, 0x21, 0x71, 0xf7, 0x06, 0xf3};
/* Combined state of the two sites (DSQ_PATCHED = the a8 branch alone = centred). MIXED: only stock / patch values but
 * not one of the three layouts (an interrupted write of ours): writing towards a layout is allowed from it. */
enum { DSQ_UNSEEN = 0, DSQ_STOCK = 1, DSQ_PATCHED = 2, DSQ_FOREIGN = 3, DSQ_MAPERR = 4, DSQ_TOP = 5, DSQ_MIXED = 6 };
enum { DSQ_W_OFF = 0, DSQ_W_CENTRED = 1, DSQ_W_TOP = 2 };

/* LV Desqueeze option -> layout: 0 Top (default), 1 Centred, 2 Off. */
static int dsq_want_of(uint8_t c) { return c == 0u ? DSQ_W_TOP : c == 1u ? DSQ_W_CENTRED : DSQ_W_OFF; }
static int dsq_target(int want) { return want == DSQ_W_TOP ? DSQ_TOP : want == DSQ_W_CENTRED ? DSQ_PATCHED : DSQ_STOCK; }

/* One site: 0 stock, 1 patched, 2 between (B only: one halfword each), -1 foreign, -2 maperr. */
static int a_site(pg_t *g) {
    const volatile uint8_t *p = pg_at(g, OG_DSQ_CTX_PA);
    if (!p) return -2;
    for (uint32_t i = 0; i < sizeof OG_DSQ_CTX; i++)
        if ((i < OG_DSQ_OFF || i > OG_DSQ_OFF + 1u) && p[i] != OG_DSQ_CTX[i]) return -1;
    uint32_t v = ld_w(p + OG_DSQ_OFF, 2);
    return v == OG_DSQ_STOCK ? 0 : v == OG_DSQ_PATCH ? 1 : -1;
}
static int b_site(pg_t *g) {
    const volatile uint8_t *p = pg_at(g, OG_TOP_CTX_PA);
    if (!p) return -2;
    for (uint32_t i = 0; i < sizeof OG_TOP_CTX; i++)
        if ((i < OG_TOP_OFF || i > OG_TOP_OFF + 3u) && p[i] != OG_TOP_CTX[i]) return -1;
    int np = 0;
    for (uint32_t k = 0; k < 2u; k++) {
        uint32_t v = ld_w(p + OG_TOP_OFF + 2u * k, 2);
        if (v == OG_TOP_PATCH[k]) np++;
        else if (v != OG_TOP_STOCK[k]) return -1;
    }
    return np == 0 ? 0 : np == 2 ? 1 : 2;
}

/* Live state of both sites (context bytes checked too), DSQ_*. */
static int dsq_state(pg_t *g) {
    int a = a_site(g), b = b_site(g);
    if (a == -2 || b == -2) return DSQ_MAPERR;
    if (a < 0 || b < 0) return DSQ_FOREIGN;
    if (a == 0 && b == 0) return DSQ_STOCK;
    if (a == 1 && b == 0) return DSQ_PATCHED;
    if (a == 1 && b == 1) return DSQ_TOP;
    return DSQ_MIXED;
}

/* Store one halfword only if it differs (the other halfwords of a site are never touched). pg_t holds ONE page, so
 * the pointer is fetched again for every store (the two sites are on different pages). 0 ok, -1 not mapped. */
static int dsq_store(pg_t *g, uint32_t pa, uint32_t v) {
    volatile uint8_t *p = pg_at(g, pa);
    if (!p) return -1;
    if (ld_w(p, 2) == v) return 0;
    st_w(p, 2, v);
    dmb();
    return 0;
}

/* Anamorphic / 3:2 bar-margin stub in unused RTOS scratch RAM (0x04696200..+0x48, verified 0 in av-cam.bin).
 * Redirects 0x63d7b23c (b.w #0x63a6e918) -> 0x64696200, calls 0x63a6e918, then overrides [r4,#8]/[r4,#0xa]
 * from the 8-byte data-RAM mailbox at 0x64696240 when magic == ANAM_MAGIC (zero .text writes on ratio switch). */
#define ANAM_STUB_PA  0x04696200u
#define ANAM_MBOX_PA  0x04696240u
#define ANAM_BR_PA    0x03D7B23Cu
#define ANAM_MAGIC    0x414e414du   /* "ANAM" */
static const uint16_t ANAM_BR_STOCK[2] = {0xf4f3u, 0xbb6cu};
static const uint16_t ANAM_BR_PATCH[2] = {0xf11au, 0x9fe0u};
static const uint32_t ANAM_STUB_WORDS[12] = {
    0x460cb510u, 0x47984b07u, 0x68134a07u, 0x428b4907u,
    0x8893d104u, 0x88d38123u, 0xbf008163u, 0xbf00bd10u,
    0x00000000u, 0x63a6e919u, 0x64696240u, 0x414e414du,
};

static void anam_margins(int is_og, int dsq_want, uint8_t anam, uint16_t *top_out, uint16_t *bot_out) {
    /* Total vertical bar height on 640x480 LCD for 1.0x, 1.33x, 1.5x, 1.8x, 2.0x */
    static const uint16_t TOT_OG[5]  = {52u, 160u, 196u, 244u, 266u};
    static const uint16_t TOT_169[5] = {120u, 210u, 240u, 280u, 300u};
    uint32_t idx = anam <= 4u ? (uint32_t)anam : 0u;
    uint16_t tot = is_og ? TOT_OG[idx] : TOT_169[idx];
    if (anam == 0u && dsq_want == DSQ_W_TOP) { *top_out = 0u; *bot_out = tot; }
    else { *top_out = (uint16_t)(tot / 2u); *bot_out = (uint16_t)(tot - tot / 2u); }
}

static void anam_sync(pg_t *g, int is_og, int dsq_want, uint8_t anam) {
    int active = (dsq_want != DSQ_W_OFF || anam > 0u);
    if (!active) {
        volatile uint8_t *mp = pg_at(g, ANAM_MBOX_PA);
        if (mp) { st_w(mp, 4, 0u); st_w(mp + 4u, 4, 0u); st_w(mp + 8u, 4, 0u); }
        volatile uint8_t *bp = pg_at(g, ANAM_BR_PA);
        if (bp && ld_w(bp, 2) == ANAM_BR_PATCH[0] && ld_w(bp + 2u, 2) == ANAM_BR_PATCH[1]) {
            st_w(bp, 2, ANAM_BR_STOCK[0]);
            st_w(bp + 2u, 2, ANAM_BR_STOCK[1]);
        }
        ST->anam_held = 0u;
        return;
    }
    volatile uint8_t *sp = pg_at(g, ANAM_STUB_PA);
    if (sp) {
        int empty_or_ours = 1;
        for (uint32_t i = 0u; i < 12u; i++) {
            uint32_t v = ld_w(sp + 4u * i, 4);
            if (v != 0u && v != ANAM_STUB_WORDS[i]) { empty_or_ours = 0; break; }
        }
        if (empty_or_ours) {
            for (uint32_t i = 0u; i < 12u; i++)
                if (ld_w(sp + 4u * i, 4) != ANAM_STUB_WORDS[i]) st_w(sp + 4u * i, 4, ANAM_STUB_WORDS[i]);
            volatile uint8_t *bp = pg_at(g, ANAM_BR_PA);
            if (bp && ((ld_w(bp, 2) == ANAM_BR_STOCK[0] && ld_w(bp + 2u, 2) == ANAM_BR_STOCK[1]) ||
                       (ld_w(bp, 2) == ANAM_BR_PATCH[0] && ld_w(bp + 2u, 2) == ANAM_BR_PATCH[1]))) {
                st_w(bp, 2, ANAM_BR_PATCH[0]);
                st_w(bp + 2u, 2, ANAM_BR_PATCH[1]);
                ST->anam_held = 1u;
            }
        }
    }
    uint16_t top = 0u, bot = 0u;
    anam_margins(is_og, dsq_want, anam, &top, &bot);
    volatile uint8_t *mp = pg_at(g, ANAM_MBOX_PA);
    if (mp) {
        st_w(mp + 4u, 4, (uint32_t)top | ((uint32_t)bot << 16));
        st_w(mp + 8u, 4, (uint32_t)(anam <= 4u ? anam : 0u));
        dmb();
        st_w(mp, 4, ANAM_MAGIC);
    }
    dsb();
}

/* Bring both sites to the layout 'want' (DSQ_W_*). Refused with nothing written when either site is foreign or
 * unmapped. ON order: the a8 branch, then the top site; OFF order: the top site, then the a8 branch. Returns 1 written
 * and read back, 0 already so, -1 refused or -2 readback mismatch. */
static int dsq_put_with_anam(pg_t *g, int want, uint8_t anam) {
    if (anam > 4u) anam = 0u;
    int eff_want = (anam > 0u) ? DSQ_W_CENTRED : want;
    int st = dsq_state(g), tg = dsq_target(eff_want);
    ST->dsq_st = (uint8_t)st;
    if (st == DSQ_FOREIGN || st == DSQ_MAPERR || st == DSQ_UNSEEN) return -1;
    if (st != tg) {
        const uint16_t *bv = eff_want == DSQ_W_TOP ? OG_TOP_PATCH : OG_TOP_STOCK;
        const uint32_t a_pa = OG_DSQ_CTX_PA + OG_DSQ_OFF, b_pa = OG_TOP_CTX_PA + OG_TOP_OFF;
        int e = 0;
        if (eff_want != DSQ_W_OFF) {
            e |= dsq_store(g, a_pa, OG_DSQ_PATCH);
            if (!e) e |= dsq_store(g, b_pa, bv[0]);
            if (!e) e |= dsq_store(g, b_pa + 2u, bv[1]);
        } else {
            e |= dsq_store(g, b_pa, bv[0]);
            if (!e) e |= dsq_store(g, b_pa + 2u, bv[1]);
            if (!e) e |= dsq_store(g, a_pa, OG_DSQ_STOCK);
        }
        dsb();
        (void)e;                               /* a page that will not map shows up in the readback below */
        st = dsq_state(g);
        ST->dsq_st = (uint8_t)st;
        if (st != tg) return -2;
    }
    anam_sync(g, og_is32(ST->applied), want, anam);
    return 1;
}

static int dsq_put(pg_t *g, int want) {
    return dsq_put_with_anam(g, want, ST->cfg[CFG_ANAM]);
}

/* fixed-width names in one string: no pointer table (the loader allows no absolute relocation) */
static void lb_dsq_name(lbuf_t *l, int st) {
    static const char nm[] = "unseen\0\0stock\0\0\0centred\0foreign\0maperr\0\0top\0\0\0\0\0mixed\0\0\0";
    uint32_t si = st >= 0 && st <= DSQ_MIXED ? (uint32_t)st : 0u;
    lb_str(l, nm + 8u * si);
}
static const char *dsq_want_name(int want) {
    return want == DSQ_W_TOP ? "top" : want == DSQ_W_CENTRED ? "centred" : "off";
}
static void lb_dsq(lbuf_t *l, const char *what, int r) {
    static const char res[] = "written\0\0\0\0\0already\0\0\0\0\0refused\0\0\0\0\0rb_mismatch";
    uint32_t ri = r == 1 ? 0u : r == 0 ? 1u : r == -1 ? 2u : 3u;
    lb_str(l, what);
    lb_str(l, res + 12u * ri);
    lb_ch(l, '(');
    lb_dsq_name(l, ST->dsq_st);
    lb_ch(l, ')');
}

static long open_devmem(lbuf_t *l) {
    /* mmap.debug: the O_SYNC route turns into -EINVAL (2) or a kernel BUG (other non-zero values) when it is set
     * (r3-coherent-write 1.4). Read only; never written. */
    char d[4] = {0, 0, 0, 0};
    long fd = sc3(5, (long)"/sys/module/mmap/parameters/debug", 0, 0);
    long n = -1;
    if (fd >= 0) {
        n = sc3(3, fd, (long)d, 3);
        sc3(6, fd, 0, 0);
    }
    lb_str(l, " mmdbg=");
    lb_ch(l, n > 0 && d[0] >= '0' && d[0] <= '9' ? d[0] : '?');
#if defined(OG_DEVMEM_OSYNC) && OG_DEVMEM_OSYNC
    if (!(n > 0 && d[0] == '0' && (n == 1 || d[1] == '\n'))) return -1000;
#endif
    return sc3(5, (long)"/dev/mem", OG_OPEN_FLAGS, 0);
}

/* Undo everything this mod holds for the applied mode (libmpr, flags, av-cam units). Returns 0 when all of it
 * is back to stock; otherwise the held mode stays recorded (ST->pending) and a later run retries. */
static int og_restore(uintptr_t mpr_base, int mpr_ident) {
    lbuf_t l;
    l.n = 0;
    int rc = 0;
    lb_str(&l, " restore mode="); lb_mode(&l, ST->applied);
    if (ST->mpr_patched) {
        int r = mpr_ident ? mpr_restore(mpr_base) : -1;
        lb_str(&l, r == 0 ? " mpr=restored" : " mpr=restore_err");
        if (r) rc = -1;
    }
    if (!ST->applied) {
        ST->pending = rc ? 1 : 0;
        lb_flush(&l);
        return rc;
    }
    pg_t g;
    g.page = 0xffffffffu;
    g.maps = 0;
    g.va = (volatile uint8_t *)0;
    g.prot = 3;
    g.fd = open_devmem(&l);
    if (g.fd < 0) {
        lb_str(&l, " st=restore_open_err");
        ST->pending = 1;
        lb_flush(&l);
        return -1;
    }
    int sys = ST->sys;
    uint16_t bit = run_bit(ST->applied, ST->applied_cfg[3]);  /* RC fit as selected at apply */
    if ((ST->flags_set & FL_DFELOG) &&
        flag_undo(&g, &l, FL_DFELOG, dfe_pa(ST->dfelog_sel), dfe_bits(ST->dfelog_sel), ST->dfelog_orig,
                  dfe_name(ST->dfelog_sel)) < 0)
        rc = -1;
    if ((ST->flags_set & FL_GUARD) &&
        flag_undo(&g, &l, FL_GUARD, OG_GUARD_PA, (uint8_t)OG_GUARD_BITS, ST->guard_orig, " guard") < 0)
        rc = -1;
    uint32_t restored = 0, already = 0, skipped = 0, err = 0;
    for (int32_t i = (int32_t)OG_AV_N_UNITS - 1; i >= 0; i--) {
        const og_unit_t *u = &OG_AV_UNITS[i];
        if (!unit_on(u, bit, sys)) continue;
        volatile uint8_t *p = pg_at(&g, u->pa);
        if (!p) { err++; continue; }
        uint32_t c = ld_w(p, u->width);
        if (c == u->target) {
            st_w(p, u->width, u->stock);
            dmb();
            if (ld_w(p, u->width) == u->stock) restored++; else err++;
        } else if (c == u->stock) {
            already++;
        } else {
            skipped++;
            lbuf_t s;
            s.n = 0;
            lb_str(&s, " restore skip pa="); lb_hex(&s, u->pa); lb_str(&s, " cur="); lb_hex(&s, c);
            lb_flush(&s);
        }
    }
    if (og_is32(ST->applied)) {   /* a6: desqueeze branch (only R726 / FHD24 write it); foreign stays as is */
        int r = dsq_put_with_anam(&g, 0, 0);
        lb_dsq(&l, " dsq=", r);
        if (r == -2) rc = -1;
    }
    pg_drop(&g);
    sc3(6, g.fd, 0, 0);
    lb_str(&l, " units restored="); lb_dec(&l, restored);
    lb_str(&l, " stock="); lb_dec(&l, already);
    lb_str(&l, " skipped="); lb_dec(&l, skipped);
    lb_str(&l, " err="); lb_dec(&l, err);
    lb_str(&l, " maps="); lb_dec(&l, g.maps);
    if (skipped || err) rc = -1;
    if (rc == 0 && !ST->mpr_patched && !ST->flags_set) {
        ST->applied = 0;
        ST->sys = 0;
        ST->pending = 0;
    } else {
        rc = -1;
        ST->pending = 1;                            /* keep the record of what is still held */
        lb_str(&l, " held=");
        lb_mode(&l, ST->applied);
    }
    lb_flush(&l);
    return rc;
}

/* Apply mode m. Returns 0 on success (or already applied). Nothing is left written on failure. */
static int og_apply(int m, uintptr_t mpr_base, int mpr_ident) {
    lbuf_t l;
    l.n = 0;
    uint16_t bit = run_bit(m, og_cfgv(CFG_RCFIT));
    lb_str(&l, " apply mode="); lb_mode(&l, m); lb_str(&l, " tbl="); lb_str(&l, OG_AV_TABLE_SHA);
    lb_str(&l, " route="); lb_str(&l, OG_ROUTE);
#if !OG_A3_ENABLED
    if (a3_rule(m)) {                       /* A3r / A3s / A3rL / D1 / A3rL17 / R739-R726: the same rule */
        lb_str(&l, " st=refused_a3_disabled");
        lb_flush(&l);
        return -1;
    }
#endif
    if (m == OG_MODE_B) {
        if (!mpr_ident) { lb_str(&l, " st=refused_mpr_ident"); lb_flush(&l); return -1; }
        if (!ST->mpr_patched && !mpr_all(mpr_base, SITE_STOCK)) {
            lb_str(&l, " st=refused_mpr_not_stock");
            lb_flush(&l);
            return -1;
        }
    } else if (mpr_ident && !mpr_all(mpr_base, SITE_STOCK)) {
        /* Mode B leftovers in libmpr (this mod no longer holds them): never mix them with another mode. */
        lb_str(&l, " st=refused_mpr_not_stock");
        lb_flush(&l);
        return -1;
    }
    pg_t g;
    g.page = 0xffffffffu;
    g.maps = 0;
    g.va = (volatile uint8_t *)0;
    g.prot = 3;
    g.fd = open_devmem(&l);
    if (g.fd < 0) {
        lb_str(&l, g.fd == -1000 ? " st=refused_mmap_debug" : " st=open_err");
        lb_flush(&l);
        return -1;
    }
    int rc = -1;
    uint32_t h28 = 0, h27 = 0;
    int sys = SYS_NONE;
    if (!oril_ok(&g)) { lb_str(&l, " oril=bad st=refused_oril"); goto out; }
    sys = tv_system(&g, &h28, &h27);
    pg_drop(&g);
    lb_str(&l, " oril=ok tv=");
    lb_str(&l, sys == SYS_NTSC ? "59.94" : sys == SYS_PAL ? "50" : "?");
    if (m != OG_MODE_B) { lb_str(&l, " rcfit="); lb_rcfit(&l, og_cfgv(CFG_RCFIT)); }
    if (sys <= SYS_NONE) {
        lb_str(&l, " h28="); lb_hex(&l, h28); lb_str(&l, " h27="); lb_hex(&l, h27);
        lb_str(&l, " st=refused_tv_system");
        goto out;
    }
    if (sys == SYS_PAL && ntsc_only(m)) { lb_str(&l, " st=refused_ntsc_only"); goto out; }
    if (sys == SYS_PAL && m == OG_MODE_B) {
        if (og_cfgv(CFG_PAL) != 1) { lb_str(&l, " st=refused_pal_experimental_off"); goto out; }
        lb_str(&l, " pal=experimental");
    }
    lb_flush(&l);
    if (og_is_fhd(m)) {
        /* a11: the boot-built T14 slot 19 (H2, V2) that FHD24 changes; stock is a copy of ROM row 19 (910, 1154) and is
         * checked with its segment below, like every other unit. Logged for the camera test. */
#ifdef OG_HD120_TABLES
        if (OG_HD120 || m == OG_MODE_FHD2) {   /* a14z: the public build logs row 20 for its HD 120p mode only */
        /* a14t: timing row 20 (HD 120p, drive 0x46), read only. T14: drive, +0x04, H, V (SGC0 source), H2, V2 (the
         * timing variants' segments check H, V, H2, V2 = 455, 1320 before any store). rt_t10: +0x12 (from H at boot),
         * +0x18 V multiplier, +0x24 derived byte. rt_t18 / rt_t40: +0x04, +0x10, +0x18, +0x24. Never written. */
        const volatile uint8_t *t = pg_at(&g, OG_T14_ROW20_PA);
        lb_str(&l, " row20 t14=");
        if (t) {
            lb_hex2(&l, t[0]); lb_ch(&l, ','); lb_dec(&l, ld_w(t + 4, 4));
            for (int k = 0; k < 4; k++) { lb_ch(&l, ','); lb_dec(&l, ld_w(t + (k < 2 ? 8 + 4 * k : 0x60 + 4 * k), 4)); }
        } else lb_str(&l, "map_err");
        pg_drop(&g);
        t = pg_at(&g, OG_RT10_ROW20_PA);
        lb_str(&l, " rt10=");
        if (t) { lb_dec(&l, ld_w(t + 0x12, 2)); lb_ch(&l, ','); lb_dec(&l, ld_w(t + 0x18, 2)); lb_ch(&l, ',');
                 lb_dec(&l, t[0x24]); } else lb_str(&l, "map_err");
        pg_drop(&g);
        for (int k = 0; k < 2; k++) {
            t = pg_at(&g, k ? OG_RT40_ROW20_PA : OG_RT18_ROW20_PA);
            lb_str(&l, k ? " rt40=" : " rt18=");
            if (t) { lb_dec(&l, ld_w(t + 4, 4)); lb_ch(&l, ','); lb_hex(&l, ld_w(t + 0x10, 4)); lb_ch(&l, ',');
                     lb_hex(&l, ld_w(t + 0x18, 4)); lb_ch(&l, ','); lb_dec(&l, ld_w(t + 0x24, 4)); }
            else lb_str(&l, "map_err");
            pg_drop(&g);
        }
        /* a14y: Sony's second sensor list (GOT 0x647538B4 + 0xBCC -> 0x641FECD0, boot-built, same row layout: pointer +
         * 20 column bytes, stride 0x18). 0x637B280C copies column [0x63E20220 + 8n] of it too when the sensor object's
         * +0x244 flag is set; the live-view variants never write it. First row, read only: pointer and columns 5, 17,
         * 19 (column 19 differing from column 5 here would mean the flag path feeds the sensor column-19 zeros). */
        t = pg_at(&g, 0x041FECD0u);
        lb_str(&l, " lst2=");
        if (t) { lb_hex(&l, ld_w(t, 4)); lb_ch(&l, ','); lb_dec(&l, t[4 + 5]); lb_ch(&l, ','); lb_dec(&l, t[4 + 17]);
                 lb_ch(&l, ','); lb_dec(&l, t[4 + 19]); lb_ch(&l, ','); lb_hex(&l, ld_w(t + 0x18, 4)); }
        else lb_str(&l, "map_err");
        pg_drop(&g);
        } else
#endif
        {
        const volatile uint8_t *r19 = pg_at(&g, OG_T14_ROW19_PA);
        lb_str(&l, " fhd row19=");
        if (r19) { lb_dec(&l, ld_w(r19, 4)); lb_ch(&l, ','); lb_dec(&l, ld_w(r19 + 4, 4)); } else lb_str(&l, "map_err");
        pg_drop(&g);
        }
#ifdef OG_HD60_TABLES
        /* a13t: row 18 (HD 60p / 30p) twin and the two derived bytes the pace variants change (read only; their
         * segments check the same stock values before any store) */
        const volatile uint8_t *r18 = pg_at(&g, OG_T14_ROW18_PA);
        lb_str(&l, " row18=");
        if (r18) { lb_dec(&l, ld_w(r18, 4)); lb_ch(&l, ','); lb_dec(&l, ld_w(r18 + 4, 4)); } else lb_str(&l, "map_err");
        pg_drop(&g);
        const volatile uint8_t *dv = pg_at(&g, OG_DERIVED18_PA);
        lb_str(&l, " drv18,19=");
        if (dv) { lb_dec(&l, dv[0]); lb_ch(&l, ','); lb_dec(&l, dv[0x30]); } else lb_str(&l, "map_err");
        pg_drop(&g);
#endif
        lb_flush(&l);
    }
    if (og_lockouts(g.fd, 0, (uint32_t *)0, m == OG_MODE_R726 && ST->want6k) < 0) {   /* a7mods change 3 */
        ST->lk_ref = 1u;                    /* a15: a setting the owner can change (6K, Face Track 120p) */
        goto out;
    }

    /* full-block stock check of every segment of the mode, before any store; every segment of the other modes
     * (same TV system) must be fully stock too, so leftovers of another mode refuse a fresh apply and an adopt */
    uint32_t n_seg = 0, n_st = 0, n_tg = 0, n_other = 0, n_x = 0, n_xbad = 0, n_p4a = 0;
    for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
        const og_seg_t *s = &OG_AV_SEGS[i];
        if (!seg_on(s, bit, sys)) {
            if (s->sys != 0 && s->sys != sys) continue;
            n_x++;
            int st = xseg_state(&g, s, &n_p4a);    /* no unit of this mode in s: fully stock (a7mods: + og_coord.h) */
            if (st != 0) {
                n_xbad++;
                lbuf_t e;
                e.n = 0;
                lb_str(&e, " chk pa="); lb_hex(&e, s->pa); lb_str(&e, st == -2 ? " map_err" : " not_stock_other_mode");
                lb_flush(&e);
            }
            continue;
        }
        n_seg++;
        int st = seg_state(&g, s, bit, sys);
        if (st == 0) {
            n_st++;
        } else if (st == 1) {
            n_tg++;
        } else {
            n_other++;
            lbuf_t e;
            e.n = 0;
            lb_str(&e, " chk pa="); lb_hex(&e, s->pa); lb_str(&e, st == -2 ? " map_err" : " not_stock");
            lb_flush(&e);
        }
    }
    pg_drop(&g);
    {
        lbuf_t c;
        c.n = 0;
        lb_str(&c, " coord p4a_bytes="); lb_dec(&c, OG_COORD_BYTES); lb_str(&c, " nonstock="); lb_dec(&c, n_p4a);
        lb_flush(&c);
    }
    lb_str(&l, " chk segs="); lb_dec(&l, n_seg); lb_str(&l, " stock="); lb_dec(&l, n_st);
    lb_str(&l, " target="); lb_dec(&l, n_tg); lb_str(&l, " other="); lb_dec(&l, n_other);
    lb_str(&l, " xsegs="); lb_dec(&l, n_x); lb_str(&l, " xdirty="); lb_dec(&l, n_xbad);
    if (n_other || n_xbad) { lb_str(&l, " st=refused_not_stock nothing_written"); goto out; }
    if (n_tg) {
        /* Every segment with units of this mode holds the target (an earlier session of this mod): adopt it. */
        uint32_t with_units = 0;
        for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
            const og_seg_t *s = &OG_AV_SEGS[i];
            int has = 0;
            if (!seg_on(s, bit, sys)) continue;
            for (uint32_t j = s->u_first; j < (uint32_t)s->u_first + s->u_count; j++)
                if (unit_on(&OG_AV_UNITS[j], bit, sys)) has = 1;
            with_units += (uint32_t)has;
        }
        if (n_tg != with_units) { lb_str(&l, " st=refused_mixed (battery pull)"); goto out; }
        /* The flag bytes are left as they are (their original values are unknown). */
        lb_str(&l, " adopted_already_applied");
        ST->applied = (uint8_t)m;
        ST->sys = (uint8_t)sys;
        ST->flags_set = 0;
        if (m == OG_MODE_B && !ST->mpr_patched) {
            int r = mpr_apply(mpr_base);
            lb_str(&l, r == 0 ? " mpr=applied" : r == -2 ? " mpr=not_stock" : " mpr=write_err_rb");
            if (r) {
                lb_str(&l, " st=adopt_mpr_failed (av-cam bytes left as found; OFF restores them)");
                goto out;
            }
        }
        if (og_is32(m)) {   /* a6: the desqueeze branch follows the option here too */
            int want = dsq_want_of(ST->cfg[CFG_DSQ]);
            int r = dsq_put(&g, want);
            lb_str(&l, " dsq="); lb_str(&l, dsq_want_name(want)); lb_dsq(&l, ":", r);
            ST->dsq_want = (uint8_t)want;
            ST->dsq_held = (uint8_t)(want && r >= 0);
        }
        lb_str(&l, " st=ok");
        rc = 0;
        goto out;
    }
    lb_flush(&l);

    wstat_t ws;
    ws.units = ws.bytes = ws.pages = ws.rb_err = 0;
    {
        int w = av_write(&g, bit, sys, &ws);
        if (w == -2) {
            ST->applied = (uint8_t)m;               /* foreign or unreadable units left: keep the record */
            ST->sys = (uint8_t)sys;
            ST->flags_set = 0;
            ST->pending = 1;
            lb_str(&l, " st=write_err_rollback_incomplete (held; OFF retries)");
            goto out;
        }
        if (w < 0) { lb_str(&l, " st=write_err_rolled_back"); goto out; }
    }
    ST->applied = (uint8_t)m;
    ST->sys = (uint8_t)sys;
    ST->flags_set = 0;

    /* flags (byte OR into hot objects) */
    if (og_cfgv(CFG_GUARD) == 0) {
        int r = flag_set(&g, OG_GUARD_PA, (uint8_t)OG_GUARD_BITS, &ST->guard_orig);
        lb_str(&l, " guard="); lb_hex2(&l, ST->guard_orig);
        lb_setres(&l, r);
        if (r >= 1) ST->flags_set |= FL_GUARD;
        if (r < 0) goto fail;
    }
    if (og_cfgv(CFG_DFE) == DFE_MODECHG || og_cfgv(CFG_DFE) == DFE_EVERY) {
        ST->dfelog_sel = og_cfgv(CFG_DFE);
        int r = flag_set(&g, dfe_pa(ST->dfelog_sel), dfe_bits(ST->dfelog_sel), &ST->dfelog_orig);
        lb_str(&l, dfe_name(ST->dfelog_sel)); lb_ch(&l, '='); lb_hex2(&l, ST->dfelog_orig);
        lb_setres(&l, r);
        if (r >= 1) ST->flags_set |= FL_DFELOG;
        if (r < 0) goto fail;
    }
    if (av_verify(&g, bit, sys) < 0) { lb_str(&l, " final_rb=MISMATCH"); goto fail; }
    lb_str(&l, " final_rb=ok units="); lb_dec(&l, ws.units); lb_str(&l, " bytes="); lb_dec(&l, ws.bytes);
    lb_str(&l, " batches="); lb_dec(&l, ws.pages);
    {
        uint32_t nc = 0;
        for (uint32_t i = 0; i < OG_AV_N_UNITS; i++)
            if (unit_on(&OG_AV_UNITS[i], bit, sys) && in_code(&OG_AV_UNITS[i])) nc++;
        /* av-cam code patched through the data alias: readback is data side only, I-cache not maintained */
        if (nc) { lb_str(&l, " code_units="); lb_dec(&l, nc); lb_str(&l, " icache=unverified"); }
        for (uint32_t i = 0; i < OG_AV_N_UNITS; i++)       /* the CalcRC byte (data, read by tbb) */
            if (unit_on(&OG_AV_UNITS[i], bit, sys) && OG_AV_UNITS[i].cls == OG_CLS_RCFIT) {
                lb_str(&l, " tbb="); lb_hex2(&l, OG_AV_UNITS[i].stock); lb_str(&l, "->");
                lb_hex2(&l, OG_AV_UNITS[i].target);
            }
    }
    if (m == OG_MODE_B && !ST->mpr_patched) {
        int r = mpr_apply(mpr_base);
        lb_str(&l, r == 0 ? " mpr=applied" : r == -2 ? " mpr=not_stock" : " mpr=write_err_rb");
        if (r) goto fail;
    }
    if (og_is32(m)) {   /* a6/a9: LV desqueeze layout from the option (Top / Centred); Off = both sites stock */
        int want = dsq_want_of(ST->cfg[CFG_DSQ]);   /* menu byte itself (og_cfgv locks the others) */
        int r = dsq_put(&g, want);
        lb_str(&l, " dsq="); lb_str(&l, dsq_want_name(want)); lb_dsq(&l, ":", r);
        ST->dsq_want = (uint8_t)want;
        ST->dsq_held = (uint8_t)(want && r >= 0);
    }
    lb_str(&l, " maps="); lb_dec(&l, g.maps);
    lb_str(&l, " st=ok");
    rc = 0;
    goto out;
fail:
    lb_flush(&l);
    {
        int left = 0;
        if ((ST->flags_set & FL_DFELOG) &&
            flag_undo(&g, (lbuf_t *)0, FL_DFELOG, dfe_pa(ST->dfelog_sel), dfe_bits(ST->dfelog_sel),
                      ST->dfelog_orig, "") < 0)
            left = 1;
        if ((ST->flags_set & FL_GUARD) &&
            flag_undo(&g, (lbuf_t *)0, FL_GUARD, OG_GUARD_PA, (uint8_t)OG_GUARD_BITS, ST->guard_orig, "") < 0)
            left = 1;
        int32_t last = -1;
        for (uint32_t i = 0; i < OG_AV_N_UNITS; i++) if (unit_on(&OG_AV_UNITS[i], bit, sys)) last = (int32_t)i;
        if (av_rollback(&g, bit, sys, last)) left = 1;
        if (og_is32(m) && dsq_put_with_anam(&g, 0, 0) == -2) left = 1;   /* a6: an earlier session's branch too */
        if (left || ST->flags_set || ST->mpr_patched) {
            ST->pending = 1;                        /* keep the record of what is still held */
            lb_str(&l, " st=failed_rollback_incomplete (held; OFF retries)");
        } else {
            ST->applied = 0;
            ST->sys = 0;
            lb_str(&l, " st=failed_rolled_back");
        }
    }
out:
    pg_drop(&g);
    sc3(6, g.fd, 0, 0);
    lb_flush(&l);
    return rc;
}

/* ---------------------------------------------------------------- Probe (read-only, physical test step 0) */
enum { PC_STOCK = 0, PC_TARGET = 1, PC_MIXED = 2, PC_FOREIGN = 3, PC_MAPERR = 4 };

/* Classification of one segment for one mode, through a PROT_READ page: stock (every byte stock), target (every
 * unit of the mode at target, every other byte stock), mixed (units only at stock or target, both present, every
 * other byte stock), foreign (any other byte), maperr. Same FNV-1a rule as seg_state, so stock/target agree with
 * the writer's pre-check; mixed and foreign are the writer's "other". Loads only. */
static int seg_classify(pg_t *g, const og_seg_t *s, uint16_t bit, int sys) {
    const volatile uint8_t *p = pg_at(g, s->pa);
    if (!p) return PC_MAPERR;
    uint32_t h = 0x811c9dc5u, j = s->u_first, jend = (uint32_t)s->u_first + s->u_count;
    int st_any = 0, tg_any = 0, bad = 0, any = 0;
    for (uint32_t k = 0; k < s->len; k++) {
        uint32_t pa = s->pa + k;
        uint8_t c = p[k], hb = c;
        while (j < jend && (!unit_on(&OG_AV_UNITS[j], bit, sys) ||
                            OG_AV_UNITS[j].pa + OG_AV_UNITS[j].width <= pa)) j++;
        if (j < jend && OG_AV_UNITS[j].pa <= pa) {
            uint32_t sh = 8u * (pa - OG_AV_UNITS[j].pa);
            uint8_t sb = (uint8_t)(OG_AV_UNITS[j].stock >> sh), tb = (uint8_t)(OG_AV_UNITS[j].target >> sh);
            if (c != sb && c != tb) bad = 1;
            else if (sb != tb) { if (c == sb) st_any = 1; else tg_any = 1; }
            hb = sb;
            any = 1;
        }
        h ^= hb;
        h *= 0x01000193u;
    }
    if (h != s->fnv || bad) return PC_FOREIGN;
    if (!tg_any) return PC_STOCK;
    if (!st_any && any) return PC_TARGET;
    return PC_MIXED;
}

static int seg_has_units(const og_seg_t *s, uint16_t bit, int sys) {
    for (uint32_t j = s->u_first; j < (uint32_t)s->u_first + s->u_count; j++)
        if (unit_on(&OG_AV_UNITS[j], bit, sys)) return 1;
    return 0;
}

/* Verdict codes, printed as text by offset (no pointer table). */
enum { PV_APPLY = 0, PV_ADOPT, PV_A3_DISABLED, PV_MPR_IDENT, PV_MPR_NOT_STOCK, PV_ORIL, PV_TV, PV_NTSC_ONLY,
       PV_PAL_OFF, PV_NOT_STOCK, PV_MIXED, PV_OPEN, PV_N };
static void lb_verdict(lbuf_t *l, int v) {
    /* fixed 40-byte rows (every text is shorter than 40); the static assert keeps the stride honest */
    static const char t[] =
        "would_apply\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_adopt\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(a3_disabled)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(mpr_ident)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(mpr_not_stock)\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(oril)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(tv_system)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(ntsc_only)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(pal_experimental_off)\0\0\0\0\0\0"
        "would_refuse(not_stock)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(mixed)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0"
        "would_refuse(open)\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0\0";
    _Static_assert(sizeof t == 40 * PV_N + 1, "lb_verdict row stride");
    lb_str(l, t + 40 * (v >= 0 && v < PV_N ? v : PV_OPEN));
}

/* Physical test step 0: everything og_apply checks before its first store, for every mode, with loads only.
 * /dev/mem is opened exactly as the writer opens it (same flags, same mmap.debug gate); every page is mapped
 * PROT_READ (g.prot = 1), one at a time, and unmapped. Nothing is stored anywhere: no av-cam unit, no flag byte,
 * no libmpr site, and a held mode is not restored (the log says so; select Off to restore). */
static void og_probe(uintptr_t mpr_base, int mpr_ident) {
    /* v27: 12 passes; the verdicts go on five lines (v21 4 modes, v22 A3r/A3s, v23 A3rL/D1, v24 A3rL17,
     * v27 R726/R731/R739) */
    static const uint8_t order[13] = {OG_MODE_A3P, OG_MODE_A3, OG_MODE_A2, OG_MODE_B, OG_MODE_A3R, OG_MODE_A3S,
                                      OG_MODE_A3RL, OG_MODE_D1, OG_MODE_A3RL17, OG_MODE_R726, OG_MODE_R731,
                                      OG_MODE_R739, OG_MODE_FHD};
#define OG_PROBE_N ((int)sizeof order)
    uint8_t mcls[sizeof order][OG_AV_N_SEGS];   /* PC_* per (mode pass, segment); 0xff = not a segment of it */
    uint8_t xok[OG_AV_N_SEGS];                   /* a7mods: 1 = stock under the writer's xseg rule (og_coord.h) */
    int verdict[OG_N_MODES];
    lbuf_t l;
    l.n = 0;
    for (int oi = 0; oi < OG_PROBE_N; oi++)
        for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
            mcls[oi][i] = 0xff;
            __asm__ volatile("" ::: "memory");      /* no memset call: the mod links without libc */
        }
    for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
        xok[i] = 0;
        __asm__ volatile("" ::: "memory");
    }
    if (ST->applied || ST->pending) {
        /* The verdicts below read the bytes as they are: segments shared with the held mode are not stock, so
         * other modes report would_refuse(not_stock) although Off + ON of that mode would restore first. */
        lb_str(&l, " probe: held mode left as is (held="); lb_mode(&l, ST->applied);
        if (ST->pending) lb_str(&l, "+incomplete");
        lb_str(&l, "; verdicts of other modes see its bytes, not_stock expected; Probe never restores: select Off"
                   " and toggle the mod)");
        lb_flush(&l);
    }
    lb_str(&l, " probe tbl="); lb_str(&l, OG_AV_TABLE_SHA);
    lb_str(&l, " rcfit="); lb_rcfit(&l, og_cfgv(CFG_RCFIT));
    lb_str(&l, " route="); lb_str(&l, OG_ROUTE);
    lb_str(&l, " open_flags="); lb_hex(&l, (uint32_t)OG_OPEN_FLAGS);
    lb_str(&l, " prot=read");
    pg_t g;
    g.page = 0xffffffffu;
    g.maps = 0;
    g.va = (volatile uint8_t *)0;
    g.prot = 1;                         /* PROT_READ only */
    g.fd = open_devmem(&l);
    if (g.fd < 0) {
        lb_str(&l, g.fd == -1000 ? " st=probe_refused_mmap_debug" : " st=probe_open_err");
        lb_str(&l, " nothing_written");
        lb_flush(&l);
        return;
    }
    lb_str(&l, " fd=ok");
    lb_flush(&l);

    /* ORIL header page: 16 header bytes as 4 words, +0xB8, +0xBC */
    int oril = 0;
    {
        const volatile uint8_t *h = pg_at(&g, OG_AV_ORIL_PA);   /* one attempt: no other page if it fails */
        if (h) {
            oril = 1;
            for (int i = 0; i < 16; i++) if (h[i] != OG_AV_ORIL_HDR[i]) oril = 0;
            if (ld_w(h + 0xb8, 4) != OG_AV_ORIL_B8 || ld_w(h + 0xbc, 4) != OG_AV_ORIL_BC) oril = 0;
        }
        lb_str(&l, " probe oril="); lb_str(&l, oril ? "ok" : h ? "bad" : "map_err");
        if (h) {
            lb_str(&l, " w=");
            for (int i = 0; i < 16; i += 4) { lb_hex(&l, ld_w(h + i, 4)); lb_ch(&l, i < 12 ? ',' : ' '); }
            lb_str(&l, "b8="); lb_hex(&l, ld_w(h + 0xb8, 4));
            lb_str(&l, " bc="); lb_hex(&l, ld_w(h + 0xbc, 4));
        }
        pg_drop(&g);
        lb_flush(&l);
    }
    int sys = SYS_NONE;
    if (oril) {
        /* TV system from the boot-built T14 rows (the writer's rule), the two timing rows, the flag bytes */
        uint32_t h28 = 0, h27 = 0;
        sys = tv_system(&g, &h28, &h27);
        if (sys < 0) sys = SYS_NONE;
        lb_str(&l, " probe tv="); lb_str(&l, sys == SYS_NTSC ? "59.94" : sys == SYS_PAL ? "50" : "?");
        lb_str(&l, " h28="); lb_hex(&l, h28); lb_str(&l, " h27="); lb_hex(&l, h27);
        lb_str(&l, sys > SYS_NONE ? " t14=built" : " t14=not_built");
        for (int r = 0; r < 2; r++) {
            const volatile uint8_t *p = pg_at(&g, r ? OG_T14_ROW_PAL_PA : OG_T14_ROW_NTSC_PA);
            lb_str(&l, r ? " row50=" : " row5994=");
            if (!p) { lb_str(&l, "map_err"); continue; }
            lb_hex(&l, ld_w(p, 4)); lb_ch(&l, ','); lb_hex(&l, ld_w(p + 4, 4));
        }
        for (int f = 0; f < 4; f++) {
            /* f == 3: the CalcRC tbb[0] byte (stock 0x14 = 16:9; A2 writes 0x0e, A3/A3p/A3r/A3s/A3rL/D1/D2/A3rL17
             * 0x33) */
            const volatile uint8_t *p = pg_at(&g, f == 0 ? OG_GUARD_PA : f == 1 ? OG_DFELOG_PA :
                                                  f == 2 ? OG_DFELOG_EVERY_PA : OG_RCFIT_PA);
            lb_str(&l, f == 0 ? " guard=" : f == 1 ? " d242=" : f == 2 ? " d243=" : " tbb=");
            if (p) lb_hex2(&l, *p); else lb_str(&l, "??");
        }
        {   /* v24: the CalcRC 15:9 body immediates num, den (stock 0f 09; A3rL17 writes 11 0a); data side only */
            const volatile uint8_t *n = pg_at(&g, OG_RCCODE_NUM_PA), *d = pg_at(&g, OG_RCCODE_DEN_PA);
            lb_str(&l, " rc159=");
            if (n && d) { lb_hex2(&l, *n); lb_hex2(&l, *d); } else lb_str(&l, "????");
        }
        pg_drop(&g);
        lb_flush(&l);

        /* every check segment of each mode (this TV system), modes A3p, A3, A2, B, A3r, A3s, A3rL, D1, A3rL17,
         * R726, R731, R739: one char per segment */
        for (int oi = 0; oi < OG_PROBE_N; oi++) {
            int m = order[oi];
            uint16_t bit = run_bit(m, og_cfgv(CFG_RCFIT));
            uint32_t n[5];
            for (int k = 0; k < 5; k++) { n[k] = 0; __asm__ volatile("" ::: "memory"); }
            lb_str(&l, " probe "); lb_mode(&l, m); lb_str(&l, " segs=");
            for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
                const og_seg_t *s = &OG_AV_SEGS[i];
                if (!seg_on(s, bit, sys)) continue;
                int c = seg_classify(&g, s, bit, sys);
                mcls[oi][i] = (uint8_t)c;
                n[c]++;
                lb_ch(&l, "STMFE"[c]);
            }
            pg_drop(&g);
            lb_str(&l, " stock="); lb_dec(&l, n[PC_STOCK]); lb_str(&l, " target="); lb_dec(&l, n[PC_TARGET]);
            lb_str(&l, " mixed="); lb_dec(&l, n[PC_MIXED]); lb_str(&l, " foreign="); lb_dec(&l, n[PC_FOREIGN]);
            lb_str(&l, " maperr="); lb_dec(&l, n[PC_MAPERR]);
            lb_flush(&l);
            for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {   /* one line per non-stock segment of this mode */
                int c = mcls[oi][i];
                if (c == 0xff || c == PC_STOCK) continue;
                static const char cn[] = "stock\0\0\0target\0\0mixed\0\0\0foreign\0maperr";
                lb_str(&l, "  seg "); lb_mode(&l, m); lb_str(&l, " pa="); lb_hex(&l, OG_AV_SEGS[i].pa);
                lb_ch(&l, ' '); lb_str(&l, cn + 8 * c);
                lb_flush(&l);
            }
        }
        {   /* a7mods change 4: other-mode segments as the writer checks them (Pro 422 coordination) */
            uint32_t p4a = 0;
            for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
                const og_seg_t *s = &OG_AV_SEGS[i];
                if (s->sys != 0 && s->sys != sys) continue;
                xok[i] = (uint8_t)(xseg_state(&g, s, &p4a) == 0);
            }
            pg_drop(&g);
            lb_str(&l, " probe coord p4a_bytes="); lb_dec(&l, OG_COORD_BYTES); lb_str(&l, " nonstock=");
            lb_dec(&l, p4a);
            lb_flush(&l);
        }
        if (og_lockouts(g.fd, 1, &g.maps, 0) < 0) lb_str(&l, " probe lockout=would_refuse (see the lockout line)");
        else lb_str(&l, " probe lockout=ok");
        lb_flush(&l);
    }
    pg_drop(&g);
    sc3(6, g.fd, 0, 0);

    /* verdicts: og_apply's decisions in its order (libmpr, ORIL, TV system, PAL rules, own segments, other-mode
     * segments, adopt). A segment counts as fully stock for another mode when any pass classified it stock
     * (stock is mode independent: every byte equals the stock image). */
    for (int own = 0; own < OG_PROBE_N; own++) {
        int m = order[own];
        uint16_t bit = run_bit(m, og_cfgv(CFG_RCFIT));
        int v = PV_APPLY;
        if (m == OG_MODE_B) {
            if (!mpr_ident) v = PV_MPR_IDENT;
            else if (!ST->mpr_patched && !mpr_all(mpr_base, SITE_STOCK)) v = PV_MPR_NOT_STOCK;
        } else if (mpr_ident && !mpr_all(mpr_base, SITE_STOCK)) {
            v = PV_MPR_NOT_STOCK;
        }
#if !OG_A3_ENABLED
        if (a3_rule(m))
            v = PV_A3_DISABLED;
#endif
        if (v == PV_APPLY && !oril) v = PV_ORIL;
        if (v == PV_APPLY && sys <= SYS_NONE) v = PV_TV;
        if (v == PV_APPLY && sys == SYS_PAL && ntsc_only(m)) v = PV_NTSC_ONLY;
        if (v == PV_APPLY && sys == SYS_PAL && m == OG_MODE_B && og_cfgv(CFG_PAL) != 1) v = PV_PAL_OFF;
        if (v == PV_APPLY) {
            uint32_t n_tg = 0, n_bad = 0, with_units = 0;
            for (uint32_t i = 0; i < OG_AV_N_SEGS; i++) {
                const og_seg_t *s = &OG_AV_SEGS[i];
                if (s->sys != 0 && s->sys != sys) continue;
                if (seg_on(s, bit, sys)) {
                    int c = mcls[own][i];
                    if (c == PC_TARGET) n_tg++;
                    else if (c != PC_STOCK) n_bad++;
                    with_units += (uint32_t)seg_has_units(s, bit, sys);
                } else if (!xok[i]) {           /* a7mods: the writer's xseg rule (upstream: any pass PC_STOCK) */
                    n_bad++;
                }
            }
            if (n_bad) v = PV_NOT_STOCK;
            else if (n_tg) v = n_tg == with_units ? PV_ADOPT : PV_MIXED;
        }
        verdict[m] = v;
    }
    lb_str(&l, " probe verdict");
    for (int oi = 0; oi < OG_PROBE_N; oi++) {
        if (oi == 4) {                      /* v22: A3r / A3s on a second line (one line holds 199 chars) */
            lb_flush(&l);
            lb_str(&l, " probe verdict22");
        } else if (oi == 6) {               /* v23: A3rL / D1 on a third line */
            lb_flush(&l);
            lb_str(&l, " probe verdict23");
        } else if (oi == 8) {               /* v24: A3rL17 on a fourth line */
            lb_flush(&l);
            lb_str(&l, " probe verdict24");
        } else if (oi == 9) {               /* v27: R726 / R731 / R739 on a fifth line */
            lb_flush(&l);
            lb_str(&l, " probe verdict27");
        } else if (oi == 12) {              /* a11: FHD24 on a sixth line */
            lb_flush(&l);
            lb_str(&l, " probe verdict_fhd");
        }
        lb_ch(&l, ' '); lb_mode(&l, order[oi]); lb_ch(&l, '='); lb_verdict(&l, verdict[order[oi]]);
    }
    lb_flush(&l);
#undef OG_PROBE_N
    lb_str(&l, " probe maps="); lb_dec(&l, g.maps);
    lb_str(&l, " stores=0 st=probe_done nothing_written");
    lb_flush(&l);
}

/* ---------------------------------------------------------------- a7mods change 2: lifecycle gate */
#if defined(OG_HOST_SIM)
/* The host simulator has no im.elf maps, viewUnified2 or libbackup: the gate passes there (upstream host tests
 * exercise the writer); the ARM build's gate is tested in src/opengate_7m3/test_opengate_7m3_unicorn.py. */
static int og_gate_state(void) { return 0; }
static int og_gate_setting(int m) { (void)m; return 0; }
static void og_gate_probe(void) {}
static int og_pick_format(void) { return og_sim_fhd ? OG_MODE_FHD : OG_MODE_R726; }
static int og_want6k(void) { return 0; }
#else
#include "../cinema_common/cinema_settings.h"
/* viewUnified2.so 4.04 WrapperSettingUtil::isMovieRecording, relocated by RLC1 (og_trampoline.S); the 16 bytes
 * are the function's first instructions (the same fingerprint Pro 422 Advanced and Cinema HUD use). */
extern const uint32_t og_vu_api[] __attribute__((visibility("hidden")));
static const uint8_t OG_ISREC_FP[16] = {0x80, 0xb5, 0x16, 0x22, 0x00, 0xaf, 0x03, 0x23,
                                        0xbd, 0xe8, 0x80, 0x40, 0x71, 0xf6, 0x0d, 0xbb};
/* 0 = Sony reports no movie recording; 1 = recording; 2 = the function is not the 4.04 one (counts as recording). */
static int og_recording(void) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(og_vu_api[0] & ~1u);
    for (int i = 0; i < 16; i++) if (p[i] != OG_ISREC_FP[i]) return 2;
    uint32_t (*is_rec)(uint32_t, uint32_t) = (uint32_t (*)(uint32_t, uint32_t))og_vu_api[0];
    return is_rec(0u, 0u) ? 1 : 0;
}
/* viewUnified2.so 4.04 WrapperSettingUtil::isPlaybackOpen() (og_vu_api[1]): static, no arguments; it calls
 * CmnForUseMultipleViewStatus::getCurrentViewPbBase(), which only loads one global view mask, and returns 1 for
 * the playback views 0x10 / 0x20 / 0x40 / 0x80 / 0x20000000. 0 = not open, 1 = open, 2 = not the 4.04 function
 * (counts as not open). a7mods change 2b (2026-12-20): Playback is the second state a store may happen in. */
static const uint8_t OG_ISPB_FP[16] = {0x80, 0xb5, 0x00, 0xaf, 0x6d, 0xf6, 0x94, 0xed,
                                       0x40, 0x28, 0x0b, 0xd0, 0x03, 0xdc, 0x10, 0x28};
static int og_playback(void) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(og_vu_api[1] & ~1u);
    for (int i = 0; i < 16; i++) if (p[i] != OG_ISPB_FP[i]) return 2;
    uint32_t (*is_pb)(void) = (uint32_t (*)(void))og_vu_api[1];
    return is_pb() ? 1 : 0;
}
#define OG_OSD_A_OFF 0x22a80000u
#define OG_OSD_B_OFF 0x22b16000u
#define OG_OSD_BYTES 0x96000u
static uint32_t og_hexw(const char *s, int *i) {
    uint32_t v = 0;
    for (;;) {
        char c = s[*i];
        uint32_t d = c >= '0' && c <= '9' ? (uint32_t)(c - '0') : c >= 'a' && c <= 'f' ? (uint32_t)(c - 'a' + 10) : 16u;
        if (d > 15u) return v;
        v = (v << 4) | d;
        (*i)++;
    }
}
/* One /proc/self/maps line: bit 0 / bit 1 when it is im.elf's shared rw view of photo OSD plane A / B
 * ("lo-hi rw-s 22a80000 .. /dev/stream", 0x96000 bytes). Camera 2026-12-08 (HANDOFF 4.31, logs 20261208_033913):
 * both views exist in photo mode (also with MENU open) and both are gone in movie mode. No Cinema mod maps
 * /dev/stream itself (Recipe Lab / Film Sims 3D own maps are /dev/mem of the movie plane only). */
static int og_stills_line(const char *ln) {
    int i = 0;
    uint32_t lo = og_hexw(ln, &i);
    if (ln[i] != '-') return 0;
    i++;
    uint32_t hi = og_hexw(ln, &i);
    if (ln[i] != ' ' || ln[i + 1] != 'r' || ln[i + 2] != 'w' || ln[i + 4] != 's' || ln[i + 5] != ' ') return 0;
    i += 6;
    uint32_t off = og_hexw(ln, &i);
    if (hi - lo != OG_OSD_BYTES || (off != OG_OSD_A_OFF && off != OG_OSD_B_OFF)) return 0;
    int e = i;
    while (ln[e]) e++;
    static const char dev[] = "/dev/stream";
    int n = (int)sizeof dev - 1;
    if (e - i < n) return 0;
    for (int k = 0; k < n; k++) if (ln[e - n + k] != dev[k]) return 0;
    return off == OG_OSD_A_OFF ? 1 : 2;
}
/* Bitmask of the photo plane views present (3 = both), -1 = /proc/self/maps unreadable. Loads only. */
static int og_stills_views(void) {
    long fd = sc3(5, (long)"/proc/self/maps", 0, 0);
    if (fd < 0) return -1;
    char buf[1024];
    int fill = 0, mask = 0;
    for (;;) {
        long r = sc3(3, fd, (long)(buf + fill), (long)(sizeof buf - 1u - (unsigned)fill));
        if (r <= 0) break;
        fill += (int)r;
        buf[fill] = '\0';
        int pos = 0;
        for (int i = 0; i < fill; i++) {
            if (buf[i] != '\n') continue;
            buf[i] = '\0';
            mask |= og_stills_line(buf + pos);
            pos = i + 1;
        }
        if (pos == 0 && fill == (int)sizeof buf - 1) {
            fill = 0;                               /* a line longer than the buffer: not one of ours */
        } else {
            int rem = fill - pos;
            for (int i = 0; i < rem; i++) buf[i] = buf[pos + i];
            fill = rem;
        }
    }
    sc3(6, fd, 0, 0);
    return mask;
}
/* Before any store (apply or restore): a photo mode or Playback, and not recording. 0 = go, -1 = refused (logged).
 * Playback (a7mods change 2b): with the dial on Movie, Playback is the state in which the movie view is not
 * running; returning to shooting starts 4K again and reads the patched rows. Camera evidence still pending. */
static int og_gate_state(void) {
    lbuf_t l;
    l.n = 0;
    int v = og_stills_views();
    int pb = og_playback();
    int r = og_recording();
    lb_str(&l, " gate stills_views="); lb_ch(&l, v < 0 ? '?' : (char)('0' + v));
    lb_str(&l, " playback="); lb_str(&l, pb == 0 ? "closed" : pb == 1 ? "open" : "unknown_fp");
    lb_str(&l, " rec="); lb_str(&l, r == 0 ? "no" : r == 1 ? "yes" : "unknown_fp");
    int rc = -1;
    if (v != 3 && pb != 1)
        lb_str(&l, " st=refused_not_stills (apply and remove only in a photo mode or in Playback) nothing_written");
    else if (r) lb_str(&l, " st=refused_recording nothing_written");
    else { lb_str(&l, v == 3 ? " gate=ok (photo)" : " gate=ok (playback)"); rc = 0; }
    lb_flush(&l);
    return rc;
}
/* Probe only: the same three readings, logged, never used to refuse (Probe stores nothing anyway). */
static void og_gate_probe(void) {
    lbuf_t l;
    l.n = 0;
    int v = og_stills_views();
    int pb = og_playback();
    int r = og_recording();
    lb_str(&l, " probe state stills_views="); lb_ch(&l, v < 0 ? '?' : (char)('0' + v));
    lb_str(&l, " playback="); lb_str(&l, pb == 0 ? "closed" : pb == 1 ? "open" : "unknown_fp");
    lb_str(&l, " rec="); lb_str(&l, r == 0 ? "no" : r == 1 ? "yes" : "unknown_fp");
    lb_str(&l, (v == 3 || pb == 1) && !r ? " would_gate=ok" : " would_gate=refuse");
    lb_flush(&l);
}
/* Apply only: Record Setting must be XAVC S 4K (format 6) at 24p (fps 3), read through libbackup Backup_read
 * (cinema_settings.h, camera-confirmed ids). 0 = go, -1 = refused (logged). */
/* a11: Record Setting now: 1 = XAVC S 4K 24p, 2 = XAVC S HD 24p, 0 = other, -1 = unreadable (logged by callers). */
static int og_rec_setting(uint32_t *fmt, uint32_t *fps) {
    uint32_t base = ST->lb_base ? ST->lb_base : (ST->lb_base = cset_libbackup());
    *fmt = base ? cset_read_u8(base, CSET_ID_FORMAT) : CSET_UNKNOWN;
    *fps = base ? cset_read_u8(base, CSET_ID_FPS) : CSET_UNKNOWN;
    if (!base) return -1;
#if OG_HD60 || !OG_ROWTEST
    if (*fps == 0u && *fmt == 1u) return 3;       /* a13t: XAVC S HD 60p (HD 60p test build, a13u public) */
#endif
#if !OG_ROWTEST
    if (*fps == 2u && *fmt == 1u) return 4;       /* a13u: XAVC S HD 30p (drive 0x05, the same tables as 60p) */
#endif
#if OG_HD120 || OG_PUB120
    if (*fps == 4u && *fmt == 1u) return 5;       /* a14t-y: XAVC S HD 120p (drive 0x46); a14z: public FHD2 */
#endif
    return *fps != 3u ? 0 : *fmt == 6u ? 1 : *fmt == 1u ? 2 : 0;
}

/* og_rec_setting values the FHD modes of this build accept: 2 = XAVC S HD 24p, 3 = HD 60p, 4 = HD 30p.
 * a12u test build: HD 24p; a13t test build: HD 60p; a13u public: all three (one table, timing rows 18 + 19). */
#if OG_HD120
#define OG_FHD_SET 5
#define OG_FHD_OK(s) ((s) == 5)
#define OG_FHD_REFUSE " st=refused_record_setting (HD 120p test: set XAVC S HD, Record Setting 120p) nothing_written"
#elif OG_HD60
#define OG_FHD_SET 3
#define OG_FHD_OK(s) ((s) == 3)
#define OG_FHD_REFUSE " st=refused_record_setting (HD 60p test: set XAVC S HD, Record Setting 60p) nothing_written"
#elif OG_ROWTEST
#define OG_FHD_SET 2
#define OG_FHD_OK(s) ((s) == 2)
#define OG_FHD_REFUSE " st=refused_record_setting (FHD: set File Format XAVC S HD, Record Setting 24p) nothing_written"
#else
#define OG_FHD_OK(s) ((s) == 2 || (s) == 3 || (s) == 4)
#define OG_FHD_REFUSE " st=refused_record_setting (HD: set XAVC S HD 24p, 30p or 60p) nothing_written"
#endif
#define OG_FHD120_REFUSE " st=refused_record_setting (HD 120p: set XAVC S HD 120p) nothing_written"
/* The Record Setting a held or picked FHD mode needs (a14z: FHD2 = HD 120p only in the public build). */
static int og_fhd_ok(int m, int s) {
#if OG_PUB120
    if (m == OG_MODE_FHD2) return s == 5;
#endif
    (void)m;
    return OG_FHD_OK(s);
}

/* a12: the public "Open Gate" entry always applies R726. XAVC S HD 24p at ON = the 6K path (6K 24p/30p ON: HD 24p
 * reads through the 4K 24p drive 0x1f that R726 changes); the lockout then requires 6K ON. FHD24 (a11, own HD
 * tables, every second frame repeated on the camera) is left to the developer menu. */
#if OG_ROWTEST
/* HD 24p test build (a12u front-end test): XAVC S HD 24p at ON = one test variant (6K must be OFF), picked by the
 * HD Test item: 0 = FHD2, 1 = FHD, 2 = FHD3 (a12u: +16 rows with only the FE fields before the vertical scaler raised;
 * full 3:2 height +208 the same way; +16 rows with FE record 12 stock). XAVC S 4K 24p = R726 as in the public build.
 * (a12s: +0 / +16 D14 / CalcRC 3:2 only. a12t: +4 / +12 / +16 with 48 spare core lines.) */
static int og_pick_format(void) {
    uint32_t fmt, fps;
    if (!OG_FHD_OK(og_rec_setting(&fmt, &fps))) return OG_MODE_R726;   /* a13t: HD 60p in the HD 60p build */
    uint8_t r = ST->cfg[CFG_ROWS];
    return r == 0u ? OG_MODE_FHD2 : r == 1u ? OG_MODE_FHD : OG_MODE_FHD3;
}
#else
/* a13u public: XAVC S HD 30p / 60p, and HD 24p with 6K OFF = FHD (Sony's HD drives, the a13t "Full P800" table);
 * a14z: XAVC S HD 120p = FHD2 (a14y's LV +180 table: live-view sensor readout, 420 x 1430, 3:2);
 * XAVC S HD 24p with 6K ON = R726 through the 6K path (a12, camera-tested); anything else = R726 (4K 24p, or the
 * gate refuses). 6K is read here only to choose; og_lockouts reads it again before any store. */
static int og_six_on(void) {
    lbuf_t l;
    l.n = 0;                                      /* open_devmem's mmdbg note: not logged here */
    long fd = open_devmem(&l);
    if (fd < 0) return 0;                         /* unreadable: FHD, whose lockout then refuses on its own read */
    pg_t r;
    r.fd = fd;
    r.page = 0xffffffffu;
    r.va = (volatile uint8_t *)0;
    r.maps = 0;
    r.prot = 1;                                   /* PROT_READ */
    int six = sixk_state(&r);
    pg_drop(&r);
    sc3(6, fd, 0, 0);
    return six == 1;
}
static int og_pick_format(void) {
    uint32_t fmt, fps;
    int s = og_rec_setting(&fmt, &fps);
#if OG_PUB120
    if (s == 5) return OG_MODE_FHD2;              /* a14z: XAVC S HD 120p = the LV +180 table */
#endif
    if (s == 3 || s == 4) return OG_MODE_FHD;
    if (s == 2) return og_six_on() ? OG_MODE_R726 : OG_MODE_FHD;
    return OG_MODE_R726;
}
#endif
static int og_want6k(void) {
    uint32_t fmt, fps;
    return og_rec_setting(&fmt, &fps) == 2;
}

static int og_gate_setting(int m) {
    lbuf_t l;
    l.n = 0;
    uint32_t fmt, fps;
    int s = og_rec_setting(&fmt, &fps);
    int ok = og_is_fhd(m) ? og_fhd_ok(m, s) : s == 1 || (s == 2 && ST->want6k);
    lb_str(&l, " gate setting fmt="); lb_hex2(&l, fmt); lb_str(&l, " fps="); lb_hex2(&l, fps);
    int rc = -1;
    if (s < 0) lb_str(&l, " st=refused_setting_unreadable nothing_written");
    else if (!ok)
        lb_str(&l, OG_PUB120 && m == OG_MODE_FHD2 ? OG_FHD120_REFUSE : og_is_fhd(m) ? OG_FHD_REFUSE
                                    : " st=refused_record_setting (set XAVC S 4K 24p, or XAVC S HD 24p with 6K 24p/30p"
                                      " ON) nothing_written");
#if OG_HD60 || !OG_ROWTEST
    else if (s == 3) { lb_str(&l, " setting=hd60"); rc = 0; }
#endif
#if !OG_ROWTEST
    else if (s == 4) { lb_str(&l, " setting=hd30"); rc = 0; }
#endif
#if OG_HD120 || OG_PUB120
    else if (s == 5) { lb_str(&l, " setting=hd120"); rc = 0; }
#endif
    else { lb_str(&l, s == 2 ? (og_is_fhd(m) ? " setting=hd24" : " setting=hd24 via=6k") : " setting=4k24"); rc = 0; }
    lb_flush(&l);
    return rc;
}
#endif

/* ---------------------------------------------------------------- a7mods change 5: 3:2 file tag hook
 * Two hooks, written by the loader while the mod is ON (before og_on, removed after og_off). The tag hook acts only while this
 * mod holds R726 (applied == R726, nothing pending) and the Record Setting read at ON was XAVC S 4K 24p; otherwise it
 * is a pass-through. It changes the clip's tkhd display height for the length of one serializer call and puts the
 * original value back: tkhd width x height 3840 x 2160 -> 3840 x 2560 (main clip) and 1280 x 720 -> 1280 x 853.33
 * (proxy), so players that honour tkhd show 3:2. The encoded picture stays 3840 x 2160. The hook runs in the
 * recorder's thread and never calls Sony code except the original serializer: it reads only the cached s4k24 flag.
 * The libObj layout dispatcher hook (UI thread, every live-view layout) only refreshes that flag, as a5's layout
 * hooks did: a 30p clip recorded while Open Gate stays ON keeps 16:9 (camera a5, C0005). It rewrites nothing.
 * (a6: the two layout-message hooks of a4/a5 are gone; LV desqueeze is the av-cam branch, see dsq_put.) */
#define TG_LOG_MAX     8u
#define FP16(v)        ((uint32_t)(v) << 16)

static int og_hooks_live(void) {
    return ST->magic == OG_MAGIC && og_is32(ST->applied) && !ST->pending;
}

#if defined(OG_HOST_SIM)
static void og_hooks_on(void) {}
static void og_hooks_log(lbuf_t *l) { (void)l; }
#else
extern uint32_t og_tkhd_orig(uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3, uint32_t a4, uint32_t a5,
                             uint32_t a6);
extern uint32_t og_avc1_orig(uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3, uint32_t off_lo, uint32_t off_hi,
                             uint32_t codec_type, uint32_t desc, uint32_t out_sz, uint32_t accum_sz);
extern const uint32_t og_mpr_api[] __attribute__((visibility("hidden")));
typedef uint32_t (*og_mpr_seek_fn_t)(uint32_t stream, uint32_t wr, uint32_t off_lo, uint32_t off_hi, uint32_t whence);
typedef uint32_t (*og_mpr_write_fn_t)(uint32_t stream, uint32_t wr, uint32_t buf, uint32_t r3,
                                      uint32_t len_lo, uint32_t len_hi, uint32_t out_sz, uint32_t accum_sz);

/* Record Setting now (two Backup_read calls through the cached libbackup base): 1 = the format of the held 3:2 mode
 * at 24p (R726: XAVC S 4K, a11 FHD24: XAVC S HD), else 0. */
static uint8_t og_read_s4k24(void) {
    uint32_t b = ST->lb_base;
    if (!b) return 0u;
    if (ST->via6k && ST->six_lost) return 0u;      /* a12: 6K seen OFF: HD no longer goes through R726 */
#if !OG_ROWTEST
    if (og_is_fhd(ST->applied) && ST->six_lost) return 0u;   /* a13u: 6K seen ON: HD 24p left Sony's HD drive */
#endif
    uint32_t want = og_is_fhd(ST->applied) || ST->via6k ? 1u : 6u;
#if OG_HD120
    if (og_is_fhd(ST->applied)) return 0u;                          /* a14t: the 120p test variants are not 3:2 */
    uint32_t fps = 3u;
#elif OG_HD60
    uint32_t fps = og_is_fhd(ST->applied) ? 0u : 3u;               /* a13t: the HD 60p variants tag 60p clips */
#elif !OG_ROWTEST
    if (og_is_fhd(ST->applied)) {                                   /* a13u: HD 24p / 30p / 60p */
        uint32_t f = cset_read_u8(b, CSET_ID_FPS);
#if OG_PUB120
        if (ST->applied == OG_MODE_FHD2)                            /* a14z: HD 120p (LV +180 is 3:2) */
            return cset_read_u8(b, CSET_ID_FORMAT) == 1u && f == 4u ? 1u : 0u;
#endif
        return cset_read_u8(b, CSET_ID_FORMAT) == 1u && (f == 0u || f == 2u || f == 3u) ? 1u : 0u;
    }
    uint32_t fps = 3u;
#else
    uint32_t fps = 3u;
#endif
    return cset_read_u8(b, CSET_ID_FORMAT) == want && cset_read_u8(b, CSET_ID_FPS) == fps ? 1u : 0u;
}

/* ON (from og_run, menu thread): cache the libbackup base and the setting for the tag hook. */
static void og_hooks_on(void) {
    ST->lb_base = cset_libbackup();
    ST->s4k24 = og_read_s4k24();
}

/* libObj 0x2A2DA4 entry (OBJRENDERER live layout dispatcher): refresh the tag hook's flag. No rewrite. */
__attribute__((visibility("default"))) void og_ds_col_c(uint32_t cont_mode, uint32_t target) {
    (void)cont_mode;
    (void)target;
    if (ST->magic != OG_MAGIC) return;
    ST->lv_seen++;
    if (og_hooks_live()) ST->s4k24 = og_read_s4k24();
}

static void og_hooks_log(lbuf_t *l) {
    lb_str(l, " dsq="); lb_str(l, dsq_want_name(dsq_want_of(ST->cfg[CFG_DSQ])));
    lb_str(l, " tag="); lb_str(l, ST->cfg[CFG_TAG] ? "off" : "3:2");
    lb_str(l, " live="); lb_ch(l, (char)('0' + og_hooks_live()));
    lb_str(l, " s4k24="); lb_ch(l, (char)('0' + (ST->s4k24 & 1u)));
    lb_str(l, " via6k="); lb_ch(l, (char)('0' + (ST->via6k & 1u)));
    lb_str(l, " layouts="); lb_dec(l, ST->lv_seen);
    lb_str(l, " tkhd seen/rw="); lb_dec(l, ST->tg_seen); lb_ch(l, '/'); lb_dec(l, ST->tg_rw);
    lb_str(l, " pasp seen/rw="); lb_dec(l, ST->pa_seen); lb_ch(l, '/'); lb_dec(l, ST->pa_rw);
    lb_str(l, " ticks="); lb_dec(l, ST->ticks);
    lb_str(l, " repair checks/stored="); lb_dec(l, ST->rp_checks); lb_ch(l, '/'); lb_dec(l, ST->rp_fixed);
}

static uint16_t tg_rd16(uint32_t a) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)a;
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}
static uint32_t tg_rd32(uint32_t a) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)a;
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static void tg_wr32(uint32_t a, uint32_t v) {
    volatile uint8_t *p = (volatile uint8_t *)(uintptr_t)a;
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}
static uint64_t tg_rd64(uint32_t a) {
    return (uint64_t)tg_rd32(a) | ((uint64_t)tg_rd32(a + 4u) << 32);
}
static void tg_wr64(uint32_t a, uint64_t v) {
    tg_wr32(a, (uint32_t)v);
    tg_wr32(a + 4u, (uint32_t)(v >> 32));
}

/* Expected 3:2 display height (16.16) if this track matches the active 3:2 Open Gate mode and CFG_TAG=On; else 0. */
static uint32_t og_tag_height(uint32_t w_px, uint32_t h_px) {
    if (!og_hooks_live() || ST->cfg[CFG_TAG] != 0u || !ST->s4k24) return 0u;
    if (w_px == 3840u && h_px == 2160u && ST->applied == OG_MODE_R726 && !ST->via6k) return FP16(2560);
    if (w_px == 1920u && h_px == 1080u && (og_is_fhd(ST->applied) || ST->via6k)) return FP16(1280);
    if (w_px == 1280u && h_px == 720u) return 0x03555555u;   /* 853.33 = 1280 x 2/3 (proxy) */
    return 0u;
}

/* libmpr tkhd payload serializer entry (hook jumps here with the caller's registers and stack). a4 = desc. */
__attribute__((visibility("default"))) uint32_t og_tkhd_c(uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3,
                                                         uint32_t a4, uint32_t a5, uint32_t a6) {
    uint32_t ver = 0xFFu, w = 0u, h_in = 0u, h_out = 0u;
    int ok = ST->magic == OG_MAGIC;
    if (ok) ST->tg_seen++;
    int want = ok && og_hooks_live() && ST->cfg[CFG_TAG] == 0u && ST->s4k24 && a0 != 0u && a4 != 0u;
    if (want) {
        ver = *(const volatile uint8_t *)(uintptr_t)a4;
        w = tg_rd32(a4 + 0x5Cu);
        h_in = tg_rd32(a4 + 0x60u);
        if (ver <= 1u && (w & 0xFFFFu) == 0u && (h_in & 0xFFFFu) == 0u)
            h_out = og_tag_height(w >> 16, h_in >> 16);
        if (h_out) tg_wr32(a4 + 0x60u, h_out);
    }
    uint32_t r = og_tkhd_orig(a0, a1, a2, a3, a4, a5, a6);
    if (h_out) {
        tg_wr32(a4 + 0x60u, h_in);                     /* the desc is Sony's again after the call */
        ST->tg_rw++;
    }
    if (ok && ST->tg_nlog < TG_LOG_MAX) {
        ST->tg_nlog++;
        lbuf_t l;
        l.n = 0;
        lb_str(&l, "TKHD live="); lb_ch(&l, (char)('0' + og_hooks_live()));
        lb_str(&l, " tag="); lb_str(&l, ST->cfg[CFG_TAG] ? "off" : "3:2");
        lb_str(&l, " s4k24="); lb_ch(&l, (char)('0' + (ST->s4k24 & 1u)));
        lb_str(&l, " v="); lb_hex2(&l, ver);
        lb_str(&l, " w="); lb_hex(&l, w); lb_str(&l, " h="); lb_hex(&l, h_in);
        lb_str(&l, h_out ? " -> h=" : " -> unchanged"); if (h_out) lb_hex(&l, h_out);
        lb_str(&l, " r="); lb_hex(&l, r);
        lb_flush(&l);
    }
    return r;
}

static void og_build_pasp(uint8_t out[16], uint8_t anam) {
    static const uint32_t ANAM_NUM[5] = {1u, 4u, 3u, 9u, 2u};
    static const uint32_t ANAM_DEN[5] = {1u, 3u, 2u, 5u, 1u};
    uint32_t idx = anam <= 4u ? (uint32_t)anam : 0u;
    uint32_t h = 27u * ANAM_NUM[idx];
    uint32_t v = 32u * ANAM_DEN[idx];
    out[0] = 0x00u; out[1] = 0x00u; out[2] = 0x00u; out[3] = 0x10u;
    out[4] = 'p';   out[5] = 'a';   out[6] = 's';   out[7] = 'p';
    out[8]  = (uint8_t)(h >> 24); out[9]  = (uint8_t)(h >> 16); out[10] = (uint8_t)(h >> 8); out[11] = (uint8_t)h;
    out[12] = (uint8_t)(v >> 24); out[13] = (uint8_t)(v >> 16); out[14] = (uint8_t)(v >> 8); out[15] = (uint8_t)v;
}

/* libmpr VisualSampleEntry ('avc1', codec_type == 2) body serializer entry (+0x80D270):
 * ABI note (verified in FW 4.04 libmpr.so): a1 is box_mode_p (non-NULL on both passes, *a1 = 0/1);
 * a2 is write_ctx (0 in Pass 1 sub_80D642 sizing where stream->seek/write must NEVER be called; non-0 in
 * Pass 2 sub_80D514 MP4 mux write).
 * In Pass 1 (a2 == 0) reserves +16 B when active 3:2 Open Gate matches.
 * In Pass 2 (a2 != 0) appends the 16 B 'pasp' 27:32 child box at off64 + body_sz iff Pass 1 reserved
 * those +16 B ([desc+0..7] == 8 + body_sz + 16, or == 0 if unboxed), keeping moov/avc1 sizes exact. */
__attribute__((visibility("default"))) uint32_t og_avc1_c(uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3,
                                                          uint32_t off_lo, uint32_t off_hi, uint32_t codec_type,
                                                          uint32_t desc, uint32_t out_sz, uint32_t accum_sz) {
    uint64_t accum_before = accum_sz ? tg_rd64(accum_sz) : 0ULL;
    int ok = ST->magic == OG_MAGIC;
    if (ok) ST->pa_seen++;
    uint32_t w_px = 0u, h_px = 0u, tag_h = 0u;
    if (ok && codec_type == 2u && a0 != 0u && desc != 0u) {
        w_px = tg_rd16(desc + 0x12u);
        h_px = tg_rd16(desc + 0x14u);
        tag_h = og_tag_height(w_px, h_px);
    }
    uint32_t r = og_avc1_orig(a0, a1, a2, a3, off_lo, off_hi, codec_type, desc, out_sz, accum_sz);
    int emit = 0;
    if (ok && r == 0u && codec_type == 2u && a0 != 0u && desc != 0u) {
        uint64_t body_sz = out_sz ? tg_rd64(out_sz) : (accum_sz ? (tg_rd64(accum_sz) - accum_before) : 0ULL);
        uint64_t expected_total = tg_rd64(desc);
        if (expected_total == 8ULL + body_sz + 16ULL) emit = 1;
        else if (expected_total == 8ULL + body_sz) emit = 0;
        else emit = (tag_h != 0u);
        if (emit) {
            if (a2 != 0u) {
                uint64_t end_off = (((uint64_t)off_hi << 32) | (uint64_t)off_lo) + body_sz;
                og_mpr_seek_fn_t seek_fn = (og_mpr_seek_fn_t)(uintptr_t)og_mpr_api[0];
                og_mpr_write_fn_t write_fn = (og_mpr_write_fn_t)(uintptr_t)og_mpr_api[1];
                uint32_t sr = seek_fn(a0, a2, (uint32_t)end_off, (uint32_t)(end_off >> 32), 0u);
                if (sr != 0u) r = sr;
                else {
                    uint8_t pasp[16];
                    og_build_pasp(pasp, ST->cfg[CFG_ANAM]);
                    uint32_t wr = write_fn(a0, a2, (uint32_t)(uintptr_t)pasp, 0u, 16u, 0u, 0u, 0u);
                    if (wr != 0u) r = wr;
                }
            }
            if (r == 0u) {
                if (out_sz) tg_wr64(out_sz, tg_rd64(out_sz) + 16ULL);
                if (accum_sz) tg_wr64(accum_sz, tg_rd64(accum_sz) + 16ULL);
                if (a2 != 0u) ST->pa_rw++;
            }
        }
    }
    if (ok && a2 != 0u && ST->pa_nlog < TG_LOG_MAX) {
        ST->pa_nlog++;
        lbuf_t l;
        l.n = 0;
        lb_str(&l, "PASP ct="); lb_dec(&l, codec_type);
        lb_str(&l, " "); lb_dec(&l, w_px); lb_ch(&l, 'x'); lb_dec(&l, h_px);
        lb_str(&l, emit ? " -> 27:32" : " -> stock");
        lb_str(&l, " r="); lb_hex(&l, r);
        lb_flush(&l);
    }
    return r;
}
#endif

/* ---------------------------------------------------------------- a7: power-on repair
 * Camera 2026-12-22 (a13): after a power switch OFF/ON with Open Gate ON, the bottom of the 4K picture is black
 * (in the clip too) until Mod Status OFF and ON in Playback. The OFF log found 7 of the 209 R726 units back at
 * stock (most likely the 7 sensor reglist words 0x046F04E0..0x046F1410, the only .data block of R726, set up
 * again when the camera core restarts); the other 202 and the desqueeze branch kept the Open Gate values.
 * The repair: a tick in the shared PRH1 postRender hub (slot 6) reads isPlaybackOpen (one global load in
 * viewUnified2) about 5 times a second. At each Playback entry, not recording, it reads every unit of the held
 * mode through a read-only mapping. All target: nothing more. Some stock and none foreign: av-cam identity, TV
 * system and lockouts are checked again, then only those units get their target, each read back, then every
 * unit is read back through fresh mappings. Any mismatch puts stock back in the units this repair wrote and stops
 * repairs until the next ON (no retry after a failed store). Any foreign value: nothing is written. Leaving
 * Playback then starts 4K with the full table (the rows are read at 4K entry), as after Mod Status OFF and ON. */
#if !defined(OG_HOST_SIM)
#include "../cinema_common/cinema_pr_hub.h"
#include "../cinema_common/fnt_mbox.h"
#define OG_HUB_SLOT   6u    /* PRH1: 0 HUD, 1 Recipe Lab, 2 FS3D, 3 AC, 4 LV Probe, 5 False Color, 6 Open Gate */
#define OG_TICK_MS    200u
#define OG_RP_PA_MAX  12u   /* unit addresses listed per repair */
#define OG_RP_REFUSE_LOG 3u /* refusal reports per ON */
enum { RP_NONE = 0, RP_CLEAN = 1, RP_FIXED = 2, RP_REFUSED = 3, RP_STOPPED = 4 };
/* libObj.so 4.04 (ref base 0x062C0000), relocated by RLC1 (og_trampoline.S): [0] GraphicsEngine::sys_getInstance,
 * [1] GraphicsEngine::postRender (fingerprint only). The same words and bytes as Cinema HUD / False Color. */
extern const uint32_t og_obj_api[] __attribute__((visibility("hidden")));
static const uint8_t OG_GETINST_FP[16] = {0x03, 0x4b, 0x04, 0x4a, 0x7b, 0x44, 0x80, 0xb5,
                                          0x00, 0xaf, 0x9b, 0x58, 0x18, 0x68, 0x80, 0xbd};
static const uint8_t OG_POSTR_FP[16] = {0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
                                        0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32};
static int og_fp16(uint32_t fn, const uint8_t *want) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn & ~1u);
    for (int i = 0; i < 16; i++) if (p[i] != want[i]) return 0;
    return 1;
}
static uint32_t og_now_ms(void) {
    long ts[2] = {0, 0};
    sc3(263 /* clock_gettime */, 1 /* CLOCK_MONOTONIC */, (long)ts, 0);
    return (uint32_t)ts[0] * 1000u + (uint32_t)(ts[1] / 1000000L);
}
static void og_nap_ms(uint32_t ms) {
    long ts[2] = {0, (long)ms * 1000000L};
    sc3(162 /* nanosleep */, (long)ts, 0, 0);
}
/* The lock byte lives in the mod's bss (Linux memory): exclusives are fine there (not on the /dev/mem alias). */
static int og_lock_try(void) { return __atomic_exchange_n(&ST->lock, (uint8_t)1, __ATOMIC_ACQUIRE) == 0; }
static void og_lock_give(void) { __atomic_store_n(&ST->lock, (uint8_t)0, __ATOMIC_RELEASE); }

static void lb_unit(lbuf_t *l, const char *what, const og_unit_t *u, uint32_t cur) {
    lb_str(l, what); lb_hex(l, u->pa);
    lb_str(l, " cur="); lb_hex(l, cur);
    lb_str(l, " stock="); lb_hex(l, u->stock);
    lb_str(l, " og="); lb_hex(l, u->target);
}

/* Runs only from og_tick_cb, with the lock held, at a Playback entry. */
static void og_repair(void) {
    if (!og_hooks_live() || ST->rp_state == RP_STOPPED) return;
    ST->rp_checks++;
    if (og_recording() != 0) return;                /* recording, or not the 4.04 function: never store */
    lbuf_t m;
    m.n = 0;
    pg_t g;
    g.page = 0xffffffffu;
    g.va = (volatile uint8_t *)0;
    g.maps = 0;
    g.prot = 1;                                     /* the check reads only */
    g.fd = open_devmem(&m);
    if (g.fd < 0) {
        if (ST->rp_nlog < OG_RP_REFUSE_LOG) { ST->rp_nlog++; log1("OG_FIX" OG_BUILD_TAG " st=open_err", ""); }
        return;
    }
    int sys = ST->sys;
    uint16_t bit = run_bit(ST->applied, ST->applied_cfg[3]);   /* a11: R726 or FHD24 */
    uint32_t n_tg = 0, n_st = 0, n_fo = 0, n_err = 0;
    for (uint32_t i = 0; i < OG_AV_N_UNITS; i++) {
        const og_unit_t *u = &OG_AV_UNITS[i];
        if (!unit_on(u, bit, sys)) continue;
        const volatile uint8_t *p = pg_at(&g, u->pa);
        if (!p) { n_err++; continue; }
        uint32_t c = ld_w(p, u->width);
        if (c == u->target) n_tg++;
        else if (c == u->stock) n_st++;
        else n_fo++;
    }
    int ds = ST->dsq_held ? dsq_state(&g) : DSQ_UNSEEN;
    if (ST->via6k && !ST->six_lost && sixk_state(&g) != 1) {   /* a12: 6K turned OFF while HD 24p Open Gate is held */
        ST->six_lost = 1u;
        ST->s4k24 = 0;
        log1("OG_FIX" OG_BUILD_TAG " 6k=off_while_held: HD 3:2 tag stopped (Open Gate OFF in Playback, then ON again)",
             "");
    }
#if !OG_ROWTEST
    if (og_is_fhd(ST->applied) && !ST->six_lost && sixk_state(&g) != 0) {   /* a13u: 6K turned ON while FHD is held */
        ST->six_lost = 1u;
        ST->s4k24 = 0;
        log1("OG_FIX" OG_BUILD_TAG " 6k=on_while_held: HD 3:2 tag stopped (HD 24p now uses the 6K drive; Playback, "
             "Open Gate OFF, then ON again)", "");
    }
#endif
    pg_drop(&g);
    int ds_bad = ds == DSQ_FOREIGN || ds == DSQ_MAPERR;
    int ds_need = ST->dsq_held && !ds_bad && ds != dsq_target(ST->dsq_want);   /* a9: either site back at stock */
    int refuse = n_fo || n_err || ds_bad;
    if (!n_st && !ds_need && !refuse) {
        ST->rp_state = RP_CLEAN;
        sc3(6, g.fd, 0, 0);
        return;
    }
    if (refuse && ST->rp_nlog >= OG_RP_REFUSE_LOG) {   /* same refusal again: stay quiet, write nothing */
        ST->rp_state = RP_REFUSED;
        sc3(6, g.fd, 0, 0);
        return;
    }
    {
        lbuf_t h;
        h.n = 0;
        lb_str(&h, "OG_FIX" OG_BUILD_TAG " playback_check="); lb_dec(&h, ST->rp_checks);
        lb_str(&h, " mode="); lb_mode(&h, ST->applied);
        lb_str(&h, " units target="); lb_dec(&h, n_tg);
        lb_str(&h, " stock="); lb_dec(&h, n_st);
        lb_str(&h, " foreign="); lb_dec(&h, n_fo);
        lb_str(&h, " map_err="); lb_dec(&h, n_err);
        if (ST->dsq_held) { lb_str(&h, " dsq="); lb_dsq_name(&h, ds); }
        for (int k = 0; k < m.n && h.n < (int)sizeof(h.b) - 1; k++) lb_ch(&h, m.b[k]);
        lb_flush(&h);
        uint32_t listed = 0;                        /* which units: stock (power-on) and foreign ones */
        for (uint32_t i = 0; i < OG_AV_N_UNITS && listed < OG_RP_PA_MAX; i++) {
            const og_unit_t *u = &OG_AV_UNITS[i];
            if (!unit_on(u, bit, sys)) continue;
            const volatile uint8_t *p = pg_at(&g, u->pa);
            if (!p) continue;
            uint32_t c = ld_w(p, u->width);
            if (c == u->target) continue;
            lbuf_t t;
            t.n = 0;
            lb_unit(&t, c == u->stock ? " at_stock pa=" : " foreign pa=", u, c);
            lb_flush(&t);
            listed++;
        }
        pg_drop(&g);
    }
    if (refuse) {
        ST->rp_nlog++;
        ST->rp_state = RP_REFUSED;
        log1(" st=refused (a value is neither stock nor Open Gate) nothing_written: Playback, MENU, Open Gate "
             "OFF then ON, or a battery pull", "");
        sc3(6, g.fd, 0, 0);
        return;
    }
    /* Before any store: the same av-cam identity, TV system and lockouts as the apply. */
    uint32_t h28 = 0, h27 = 0;
    int ok_id = oril_ok(&g), tv = tv_system(&g, &h28, &h27);
    pg_drop(&g);
    if (!ok_id || tv != sys) {
        ST->rp_state = RP_STOPPED;
        log1(ok_id ? " st=refused_tv_system nothing_written" : " st=refused_avcam_id nothing_written",
             " (repairs stopped until the next ON)");
        sc3(6, g.fd, 0, 0);
        return;
    }
    if (og_lockouts(g.fd, 0, &g.maps, ST->via6k) < 0) {   /* logs its own line */
        ST->rp_state = RP_STOPPED;
        sc3(6, g.fd, 0, 0);
        return;
    }
    g.prot = 3;
    uint8_t done[(OG_AV_N_UNITS + 7u) / 8u];
    for (uint32_t i = 0; i < sizeof done; i++) done[i] = 0;
    uint32_t n_fix = 0;
    int bad = 0, ds_fixed = 0;
    for (uint32_t i = 0; i < OG_AV_N_UNITS && !bad; i++) {
        const og_unit_t *u = &OG_AV_UNITS[i];
        if (!unit_on(u, bit, sys)) continue;
        volatile uint8_t *p = pg_at(&g, u->pa);
        if (!p) { bad = 1; break; }
        uint32_t c = ld_w(p, u->width);
        if (c == u->target) continue;
        if (c != u->stock) { bad = 1; break; }      /* changed since the check: store nothing more */
        st_w(p, u->width, u->target);
        dmb();
        done[i >> 3] |= (uint8_t)(1u << (i & 7u));
        if (ld_w(p, u->width) != u->target) { bad = 1; break; }
        n_fix++;
    }
    int r_ds = 0;
    if (!bad && ds_need) {
        r_ds = dsq_put(&g, ST->dsq_want);
        if (r_ds < 0) bad = 1;
        else ds_fixed = r_ds == 1;
    } else if (!bad && (ST->anam_held || ST->cfg[CFG_ANAM] > 0u)) {
        anam_sync(&g, og_is32(ST->applied), ST->dsq_want, ST->cfg[CFG_ANAM]);
    }
    if (!bad && av_verify(&g, bit, sys) < 0) bad = 1;
    lbuf_t l;
    l.n = 0;
    lb_str(&l, " repair stored="); lb_dec(&l, n_fix);
    if (ds_need) lb_dsq(&l, " dsq=", r_ds);
    if (bad) {
        uint32_t left = 0;
        for (int32_t i = (int32_t)OG_AV_N_UNITS - 1; i >= 0; i--) {
            if (!(done[i >> 3] & (1u << (i & 7)))) continue;
            const og_unit_t *u = &OG_AV_UNITS[i];
            volatile uint8_t *p = pg_at(&g, u->pa);
            if (!p) { left++; continue; }
            uint32_t c = ld_w(p, u->width);
            if (c == u->target) {
                st_w(p, u->width, u->stock);
                dmb();
                if (ld_w(p, u->width) != u->stock) left++;
            } else if (c != u->stock) {
                left++;
            }
        }
        if (ds_fixed && dsq_put_with_anam(&g, 0, 0) < 0) left++;
        ST->rp_state = RP_STOPPED;
        if (left) ST->pending = 1;                  /* hooks pass through; OFF restores what is still held */
        lb_str(&l, " st=store_failed rollback=");
        if (left) { lb_str(&l, "incomplete n="); lb_dec(&l, left); } else lb_str(&l, "ok");
        lb_str(&l, " (repairs stopped until the next ON: Playback, MENU, Open Gate OFF then ON)");
    } else {
        ST->rp_fixed = (uint16_t)(ST->rp_fixed + n_fix);
        ST->rp_state = RP_FIXED;
        lb_str(&l, " final_rb=ok st=ok (leave Playback: 4K reads the rows at entry)");
    }
    lb_str(&l, " maps="); lb_dec(&l, g.maps);
    pg_drop(&g);
    sc3(6, g.fd, 0, 0);
    lb_flush(&l);
}

/* Shared PRH1 postRender hub, slot 6 (render thread, every frame; throttled to OG_TICK_MS). Hidden like
 * fc_tick_cb: its address is taken PC-relative. A default-visibility symbol goes through a GOT word that nothing
 * relocates (the emulator caught the slot holding the function's first instruction word). */
/* a11b (diagnostic, while a 3:2 mode is held): read-only copy of the camera core's own log, the "latest lines" area of the kernel log
 * module (subsystem 3 area 1; layout from ArcaneLantern K2 dump v10/v11, read on this camera model 2026-12-08..11),
 * to /tmp_bt/mods/og_camlog.txt at a Playback entry. It holds Sony's own lines such as Lost CAMOUT_V / S-Ele Refresh
 * and the generator states, which say why FHD24 drops every second frame. The area header must read "RBUF", its own
 * data address as av-cam sees it and its size before one byte is copied. PROT_READ maps only; nothing is stored. */
#define OG_CAMLOG_PA    0x031a20e4u
#define OG_CAMLOG_SIZE  0x2024u
#define OG_CAMLOG_DATA  (OG_CAMLOG_SIZE - 0x24u)
#define OG_CAMLOG_MAGIC 0x46554252u               /* "RBUF" */
#define OG_CAMLOG_MAX   8u
_Static_assert(OG_CAMLOG_PA >= OG_AV_MEMRSV_LO && OG_CAMLOG_PA + OG_CAMLOG_SIZE <= OG_AV_MEMRSV_HI,
               "camera log area inside the av-cam memrsv");
_Static_assert((OG_CAMLOG_DATA & (OG_CAMLOG_DATA - 1u)) == 0, "ring size is a power of two");

static void og_camlog(void) {
    if (ST->cl_n >= OG_CAMLOG_MAX || og_recording() != 0) return;
    long fd = sc3(5, (long)"/tmp_bt/mods/og_camlog.txt", 0x241 /* O_WRONLY|O_CREAT|O_TRUNC */, 0644);
    if (fd < 0) return;
    ST->cl_n++;
    lbuf_t l;                                       /* status line: the file's first line (the main log stays quiet) */
    l.n = 0;
    lb_str(&l, "OG_CAMLOG" OG_BUILD_TAG " n="); lb_dec(&l, ST->cl_n);
    lb_str(&l, " mode="); lb_mode(&l, ST->applied);
    if (ST->via6k) lb_str(&l, " via6k");
    lbuf_t m;
    m.n = 0;
    pg_t g;
    g.page = 0xffffffffu;
    g.va = (volatile uint8_t *)0;
    g.maps = 0;
    g.prot = 1;                                     /* read only */
    g.fd = open_devmem(&m);
    uint32_t h[6], wp = 0;
    int ok = g.fd >= 0;
    for (int i = 0; i < 6 && ok; i++) {
        const volatile uint8_t *p = pg_at(&g, OG_CAMLOG_PA + 4u * (uint32_t)i);
        if (!p) ok = 0;
        else h[i] = ld_w(p, 4);
    }
    if (g.fd < 0) lb_str(&l, " st=open_err");
    else if (!ok) lb_str(&l, " st=map_err");
    else if (h[0] != OG_CAMLOG_MAGIC || h[1] != OG_CAMLOG_PA + 0x24u + 0x60000000u || h[2] != OG_CAMLOG_DATA) {
        lb_str(&l, " st=header_not_as_expected h=");
        lb_hex(&l, h[0]); lb_ch(&l, ' '); lb_hex(&l, h[1]); lb_ch(&l, ' '); lb_hex(&l, h[2]);
        ok = 0;
    } else {
        wp = h[5] - h[1];                           /* written up to (offset in the ring) */
        if (wp >= OG_CAMLOG_DATA) wp = 0;
        lb_str(&l, " st=ok wp="); lb_hex(&l, wp);
    }
    lb_ch(&l, '\n');
    sc3(4, fd, (long)l.b, l.n);
    if (ok) {
        char buf[128];
        int bn = 0;
        for (uint32_t k = 0; k < OG_CAMLOG_DATA; k++) {                /* oldest first: from wp round to wp */
            const volatile uint8_t *p = pg_at(&g, OG_CAMLOG_PA + 0x24u + ((wp + k) & (OG_CAMLOG_DATA - 1u)));
            if (!p) break;
            uint8_t c = *p;
            if (!c) continue;
            buf[bn++] = (char)c;
            if (bn == (int)sizeof buf) { sc3(4, fd, (long)buf, bn); bn = 0; }
        }
        if (bn) sc3(4, fd, (long)buf, bn);
    }
    sc3(6, fd, 0, 0);
    if (g.fd >= 0) {
        pg_drop(&g);
        sc3(6, g.fd, 0, 0);
    }
}

#if OG_AUTO
static void og_run_body(int on, int reason);

/* a15: 6K state (sixk_state: 0 stock, 1 ON, 2 map error, 3 mixed) | Face Track 120p (0 stock, 1 ON, 2 map error)
 * << 2. PROT_READ only: the same reads as og_lockouts. */
static uint32_t og_lk_bits(void) {
    lbuf_t l;
    l.n = 0;                                        /* open_devmem's mmdbg note: not logged here */
    long fd = open_devmem(&l);
    if (fd < 0) return 0xffu;
    pg_t r;
    r.fd = fd;
    r.page = 0xffffffffu;
    r.va = (volatile uint8_t *)0;
    r.maps = 0;
    r.prot = 1;
    uint32_t six = (uint32_t)sixk_state(&r) & 3u, f = 0;
    for (int i = 0; i < 5 && f != 2u; i++) {
        const volatile uint8_t *p = pg_at(&r, OG_F120[i].pa);
        if (!p) { f = 2u; break; }
        for (int k = 0; k < OG_F120[i].len; k++) if (p[k] != OG_F120[i].stock[k]) f = 1u;
    }
    pg_drop(&r);
    sc3(6, fd, 0, 0);
    return six | (f << 2);
}

/* a15: what the mode choice depends on: Record Setting format and frame rate, 6K and Face Track 120p (0 = unread). */
static uint32_t og_sig_now(void) {
    uint32_t fmt, fps;
    if (og_rec_setting(&fmt, &fps) < 0) return 0u;
    return 0x80000000u | (fmt & 0xffu) | ((fps & 0xffu) << 8) | ((og_lk_bits() & 0xffu) << 16);
}

/* a15: runs only from og_tick_cb, with the lock held, at a Playback entry (Sony's UI thread: the same thread as the
 * MODS menu, whose ON already reads the Record Setting). If the Record Setting, 6K or Face Track 120p changed since
 * the last ON or switch, it does what a manual Open Gate ON does in Playback (og_run_body: gate, restore of the held
 * mode with every check, then the apply of the mode the setting asks for, with every check), once per change.
 * A failed restore or apply stops switches until the next manual ON; a refusal by the setting gate or a lockout
 * (nothing written, nothing held) leaves Open Gate idle until the next change. 1 = handled (no repair this entry). */
static int og_auto(void) {
    if (ST->pending || og_recording() != 0) return 0;
    uint32_t sig = og_sig_now();
    if (!sig || sig == ST->sig) return 0;
    uint32_t was = ST->sig;
    ST->sig = sig;
    lbuf_t l;
    l.n = 0;
    lb_str(&l, "OG_AUTO" OG_BUILD_TAG " setting fmt="); lb_hex2(&l, sig & 0xffu);
    lb_str(&l, " fps="); lb_hex2(&l, (sig >> 8) & 0xffu);
    lb_str(&l, " 6k="); lb_dec(&l, (sig >> 16) & 3u);
    lb_str(&l, " f120="); lb_dec(&l, (sig >> 18) & 3u);
    lb_str(&l, " was="); lb_hex(&l, was);
    lb_str(&l, " held="); lb_mode(&l, ST->applied);
    if (ST->via6k) lb_str(&l, "+6k");
    if (ST->auto_stop) {
        if (ST->au_nlog < OG_RP_REFUSE_LOG) {
            ST->au_nlog++;
            lb_str(&l, " st=stopped (a switch failed earlier: Playback, MENU, Open Gate OFF then ON)");
            lb_flush(&l);
        }
        return 1;
    }
    uint32_t fmt, fps;
    int s = og_rec_setting(&fmt, &fps);
    int mode = og_pick_format();
    int w6 = mode == OG_MODE_R726 && s == 2;
    int ok = og_is_fhd(mode) ? og_fhd_ok(mode, s) : s == 1 || (s == 2 && w6);
    /* a15c: with Face Track 120p allowed, only the 6K state and a Face Track map error change the tables' checks */
    uint32_t lkm = OG_F120_OK ? 0x3u : 0xffu;
    uint32_t lkw = ((was >> 16) & lkm) | (OG_F120_OK && ((was >> 18) & 3u) == 2u ? 0x100u : 0u);
    uint32_t lks = ((sig >> 16) & lkm) | (OG_F120_OK && ((sig >> 18) & 3u) == 2u ? 0x100u : 0u);
    if (ST->applied && ST->applied == mode && ST->via6k == (uint8_t)w6 && ok && was && lkw == lks) {
        ST->s4k24 = og_read_s4k24();                /* e.g. HD 24p -> 60p: the same FHD tables */
        lb_str(&l, " st=same_tables (nothing to rewrite)");
        lb_flush(&l);
        return 0;                                   /* the usual repair check follows */
    }
    if (ok) {
        lb_str(&l, " switch->"); lb_mode(&l, mode);
        if (w6) lb_str(&l, "+6k");
    } else {
        lb_str(&l, " not_supported: restore the held mode, then idle");
    }
    lb_flush(&l);
    ST->au_n++;
    og_run_body(1, OG_RSN_AUTO);
    ST->s4k24 = og_hooks_live() ? og_read_s4k24() : 0u;
    ST->rp_state = RP_NONE;
    ST->rp_nlog = 0;
    ST->cl_n = 0;
    if (ST->res == RES_SET)
        log1("OG_AUTO" OG_BUILD_TAG " st=idle", " (nothing held; Open Gate stays ON and applies at the next Playback "
             "press after a supported setting)");
    else if (ST->res != RES_OK) {
        ST->auto_stop = 1u;
        log1("OG_AUTO" OG_BUILD_TAG " st=stopped", " (the switch did not finish: Playback, MENU, Open Gate OFF then ON)");
    }
    return 1;
}
#endif

/* Fast 1-page read-only check of the av-cam .data reglist sentinel (reset to stock on power-OFF/ON). */
static int og_sentinel_at_stock(void) {
    if (!ST->applied || !og_hooks_live()) return 0;
    lbuf_t m; m.n = 0;
    pg_t g; g.page = 0xffffffffu; g.va = (volatile uint8_t *)0; g.maps = 0; g.prot = 1;
    g.fd = open_devmem(&m);
    if (g.fd < 0) return 0;
    uint32_t pa    = og_is_fhd(ST->applied) ? 0x046f04e4u : 0x046f04e0u;
    uint32_t stock = og_is_fhd(ST->applied) ? 0x00101611u : 0x1317ae15u;
    const volatile uint8_t *p = pg_at(&g, pa);
    int r = (p != (const volatile uint8_t *)0) && (ld_w(p, 4) == stock);
    pg_drop(&g);
    sc3(6, g.fd, 0, 0);
    return r;
}

__attribute__((used)) void og_tick_cb(void) {
    if (ST->magic != OG_MAGIC || !ST->tick_live) return;
    uint32_t now = og_now_ms();
    uint32_t prev_ms = ST->tick_ms;
    if (prev_ms && now - prev_ms < OG_TICK_MS) return;
    ST->tick_ms = now ? now : 1u;
    ST->ticks++;
    int pb = og_playback();                         /* 2 = not the 4.04 function: counts as not open */
#if OG_AUTO
    /* a15b: Playback still open: a Record Setting changed from MENU in Playback switches here, before the owner
     * leaves Playback (a change made in movie mode runs the new drive on the old mode's tables until Playback:
     * camera 2026-12-23, 60p -> 120p half-screen glitch). The repair stays at entries only. */
    if (pb == 1 && ST->pb_prev == 1) {
        if (now - ST->au_ms >= OG_AUTO_POLL_MS && og_lock_try()) {
            ST->au_ms = now ? now : 1u;
            if (ST->tick_live) (void)og_auto();
            og_lock_give();
        }
        return;
    }
#endif
    if (pb != 1 || ST->pb_prev == 1) {
        ST->pb_prev = (uint8_t)pb;
        /* Standby power-on repair: if av-cam restarted while camera was OFF->ON in movie mode (pb == 0),
         * repair the .data reglist words before recording starts so no black bar bakes into the footage. */
        if (pb == 0 && ST->applied && ST->rp_state != RP_STOPPED &&
            ((prev_ms && now - prev_ms > 1500u) || ST->rp_poll_t == 0u || ++ST->rp_poll_t >= 5u)) {
            ST->rp_poll_t = 1u;
            if (og_recording() == 0 && og_sentinel_at_stock() && og_lock_try()) {
                if (ST->tick_live) og_repair();
                og_lock_give();
            }
        }
        return;
    }
    if (!og_lock_try()) return;                     /* og_run is busy: the entry is seen again next tick */
    ST->pb_prev = 1u;
#if OG_AUTO
    ST->au_ms = now ? now : 1u;
    if (ST->tick_live && !og_auto()) og_repair();
#else
    if (ST->tick_live) og_repair();
#endif
    if (ST->tick_live && og_is32(ST->applied)) og_camlog();   /* a11b/a12: diagnostic while a 3:2 mode is held */
    og_lock_give();
}

static void og_cfg_dsq(void);

__attribute__((used)) static int og_dsq_get(void) {
    if (ST->magic != OG_MAGIC || !og_hooks_live()) return 0;
    if (ST->cfg[CFG_DSQ] == 2u && ST->cfg[CFG_ANAM] == 0u) return 0;  /* Off */
    uint8_t anam = ST->cfg[CFG_ANAM] <= 4u ? ST->cfg[CFG_ANAM] : 0u;
    return (int)(1u + anam);                                          /* 1=1.0x, 2=1.33x, 3=1.5x, 4=1.8x, 5=2.0x */
}

__attribute__((used)) static int og_dsq_set(int v) {
    if (ST->magic != OG_MAGIC || !og_hooks_live() || v < 0 || v > 5) return 0;
    if (ST->cfg[CFG_DSQ] <= 1u) ST->last_dsq_pos = ST->cfg[CFG_DSQ];
    if (v == 0) {
        ST->cfg[CFG_DSQ] = 2u;
        ST->cfg[CFG_ANAM] = 0u;
    } else {
        ST->cfg[CFG_DSQ] = ST->last_dsq_pos <= 1u ? ST->last_dsq_pos : 0u;
        ST->cfg[CFG_ANAM] = (uint8_t)(v - 1);
    }
    og_cfg_dsq();
    return 1;
}

/* From og_run (menu thread, lock held) after an ON that leaves R726 held. */
static void og_tick_in(void) {
    lbuf_t l;
    l.n = 0;
    lb_str(&l, " repair_tick=");
    if (!og_fp16(og_obj_api[1], OG_POSTR_FP) || !og_fp16(og_obj_api[0], OG_GETINST_FP)) {
        lb_str(&l, "off (libObj is not the 4.04 one)");
        lb_flush(&l);
        return;
    }
    uint8_t *ge = ((uint8_t *(*)(void))og_obj_api[0])();
    if (!ge) {
        lb_str(&l, "off (no GraphicsEngine)");
        lb_flush(&l);
        return;
    }
    ST->ge = (uint32_t)(uintptr_t)ge;
    ST->pb_prev = (uint8_t)og_playback();           /* ON happens in Playback or a photo mode */
    ST->tick_ms = 0;
    ST->rp_state = RP_NONE;
    ST->cl_n = 0;
    ST->tick_live = 1u;
    dmb();
    if (!pr_hub_register(ge, OG_HUB_SLOT, (uint32_t)(uintptr_t)&og_tick_cb)) {
        ST->tick_live = 0;
        ST->ge = 0;
        lb_str(&l, "off (hub)");
    } else {
        fnt_publish(ge, FNT_TILE_GRID, (uint32_t)(uintptr_t)&og_dsq_get, (uint32_t)(uintptr_t)&og_dsq_set);
#if OG_AUTO
        lb_str(&l, "on (slot 6: at each Playback entry the Record Setting check, then the held units)");
#else
        lb_str(&l, "on (slot 6: checks the R726 units at each Playback entry)");
#endif
    }
    lb_flush(&l);
}

/* From og_run (lock held) before any store: the tick stops acting, then the slot is cleared (20 ms drain). */
static void og_tick_out(void) {
    ST->tick_live = 0;
    dmb();
    if (ST->ge) {
        fnt_unpublish((uint8_t *)(uintptr_t)ST->ge, FNT_TILE_GRID);
        pr_hub_unregister((uint8_t *)(uintptr_t)ST->ge, OG_HUB_SLOT);
    }
    ST->ge = 0;
}
#endif

/* ---------------------------------------------------------------- lifecycle */
static void og_run_body(int on, int reason) {
    lbuf_t l;
    l.n = 0;
    if (ST->magic != OG_MAGIC) {
        ST->magic = OG_MAGIC;
        ST->mpr_patched = 0;
        ST->applied = 0;
        ST->flags_set = 0;
        ST->pending = 0;
        ST->via6k = 0;
    }
    ST->run_count++;
    ST->res = RES_FAIL;
    ST->lk_ref = 0;
    int mode = sel_mode();
    if (on && mode == OG_MODE_R726) mode = og_pick_format();   /* a12: R726 (FHD24 only from the developer menu) */
    if (!on) mode = OG_MODE_OFF;
    ST->want6k = (uint8_t)(on && mode == OG_MODE_R726 && og_want6k());   /* a12: HD 24p at ON = the 6K path */

    lb_str(&l, on ? "OG_ON" : "OG_OFF");
    lb_str(&l, OG_BUILD_TAG);
    lb_str(&l, " rsn="); lb_ch(&l, (char)('0' + (reason & 7)));
    lb_str(&l, " mode="); lb_mode(&l, mode);
    lb_str(&l, " guard="); lb_str(&l, og_cfgv(CFG_GUARD) ? "off" : "on");
    lb_str(&l, " dfelog="); lb_dfe(&l, og_cfgv(CFG_DFE));
    lb_str(&l, " pal="); lb_str(&l, og_cfgv(CFG_PAL) == 1 ? "allow" : "refuse");
    lb_str(&l, " rcfit="); lb_rcfit(&l, og_cfgv(CFG_RCFIT));
    lb_str(&l, " held="); lb_mode(&l, ST->applied);
    if (ST->pending) lb_str(&l, "+incomplete");

    uintptr_t base = find_libmpr();
    ST->mpr_base = base;
    lb_str(&l, " mpr="); lb_hex(&l, (uint32_t)base);
    uint32_t id_got = 0, id_bad = base ? mpr_identity_check(base, &id_got) : 0;
    int ident = base && !id_bad;
    lb_str(&l, ident ? " id=ok sites=" : " id=bad sites=");
    for (uint32_t s = 0; s < OG_MPR_N_SITES; s++)
        lb_ch(&l, ident ? (char)("SWO"[site_state(base, s)]) : '-');
    lb_flush(&l);
    if (id_bad) {
        /* Which identity window failed: index, file offset, live hash vs stock hash, first 16 live bytes. */
        uint32_t i = id_bad - 1u;
        const volatile uint8_t *p = (const volatile uint8_t *)(base + OG_MPR_IDENT[i].off);
        lb_str(&l, " mpr_id win="); lb_dec(&l, i);
        lb_str(&l, " off="); lb_hex(&l, OG_MPR_IDENT[i].off);
        lb_str(&l, " fnv="); lb_hex(&l, id_got);
        lb_str(&l, " want="); lb_hex(&l, OG_MPR_IDENT[i].fnv);
        lb_str(&l, " b=");
        for (uint32_t k = 0; k < 16u && k < OG_MPR_IDENT[i].len; k++) lb_hex2(&l, p[k]);
        lb_flush(&l);
    }

    log1(" build=" OG_A7MODS_BUILD, OG_DEV_MENU ? " menu=dev" : " menu=public (guard locked off: never written)");
    if (on) og_hooks_on();
    {
        lbuf_t h;
        h.n = 0;
        lb_str(&h, on ? " hooks(on)" : " hooks(off)");
        og_hooks_log(&h);
        lb_flush(&h);
    }
    if (mode == OG_MODE_PROBE) {
        /* Read-only step 0: no restore of a held mode, no apply, no store of any kind. */
        og_probe(base, ident);
        og_gate_probe();                            /* a7mods change 2b: log photo / Playback / REC readings */
        return;
    }
    /* Mode B counts as applied only while this mod also holds the libmpr gates (an adopt can fail there). */
    int same = reason != OG_RSN_AUTO &&          /* a15: a switch always restores and applies with every check */
               ST->applied && !ST->pending && ST->applied == mode && ST->applied_cfg[0] == og_cfgv(CFG_GUARD) &&
               ST->applied_cfg[1] == og_cfgv(CFG_DFE) && ST->applied_cfg[2] == og_cfgv(CFG_PAL) &&
               ST->applied_cfg[3] == og_cfgv(CFG_RCFIT) && (mode != OG_MODE_B || ST->mpr_patched) &&
               ST->via6k == ST->want6k;
    if (same) {
        ST->res = RES_OK;
        log1(" st=ok_unchanged (already applied)", "");
        return;
    }
    {   /* a7mods change 2: no store of any kind outside stills mode or while recording */
        int held = ST->applied || ST->mpr_patched || ST->flags_set || ST->pending;
        if ((held || mode != OG_MODE_OFF) && og_gate_state() < 0) {
            if (held) log1(" held="  , "kept (go to a photo mode or Playback, then Mod Status ON and OFF to remove)");
            return;
        }
    }
    if (ST->applied || ST->mpr_patched || ST->flags_set || ST->pending) {
        log1(" note: restore only in stills, never in movie mode (A1 OFF in movie mode was followed by a camera "
             "restart)", "");
        int rr = og_restore(base, ident);
        if (!ST->applied) ST->via6k = 0;
        if (rr < 0) {
            /* Something of the held mode is still in place: never apply another mode on top of it. */
            log1(" restore=incomplete st=held_off nothing_applied (OFF/ON retries the restore; a battery pull "
                 "reloads av-cam)", "");
            return;
        }
    }
    if (mode == OG_MODE_OFF) {
        ST->res = RES_OFF;
        log1(" st=off", "");
        return;
    }
    if (og_gate_setting(mode) < 0) {                /* a7mods change 2: R726 4K 24p only, a11: FHD24 HD 24p only */
        ST->res = RES_SET;                          /* a15: nothing written; the next setting change is tried */
        return;
    }
    log1(" note: apply only in stills or Playback, never during movie REC (gate checked)", "");
    ST->applied_cfg[0] = og_cfgv(CFG_GUARD);
    ST->applied_cfg[1] = og_cfgv(CFG_DFE);
    ST->applied_cfg[2] = og_cfgv(CFG_PAL);
    ST->applied_cfg[3] = og_cfgv(CFG_RCFIT);
    int ar = og_apply(mode, base, ident);
    ST->via6k = (uint8_t)(ST->applied == OG_MODE_R726 && ST->want6k);
    ST->six_lost = 0;
    ST->res = ar == 0 ? RES_OK : ST->lk_ref && !ST->applied && !ST->pending ? RES_SET : RES_FAIL;
    if (ar == 0) {
        if (ST->via6k)
#if OG_AUTO
            log1(" NEXT: movie mode in XAVC S HD 24p only (6K path). After a Record Setting or 6K change, press "
                 "Playback once: Open Gate switches to the matching mode", "");
#else
            log1(" NEXT: movie mode in XAVC S HD 24p only (6K path). Keep 6K 24p/30p ON while Open Gate is ON: Playback, "
                 "then Open Gate OFF before 6K OFF or any Record Setting change", "");
#endif
#if OG_HD120
        else if (og_is_fhd(mode))
            log1(" NEXT: movie mode in XAVC S HD 120p only (Face Track 120p OFF). HD 24p / 30p / 60p share the receiver "
                 "tables: before changing the Record Setting, Playback, then Open Gate OFF", "");
#elif OG_HD60
        else if (og_is_fhd(mode))
            log1(" NEXT: movie mode in XAVC S HD 60p only. HD 24p / 30p share these tables: before changing "
                 "the Record Setting, Playback, then Open Gate OFF", "");
#elif !OG_ROWTEST
#if OG_PUB120
        else if (mode == OG_MODE_FHD2)
            log1(OG_F120_OK ? " NEXT: movie mode in XAVC S HD 120p only (6K OFF; Face Track 120p may be ON). After a Record "
                 "Setting change, press Playback once: Open Gate switches to the matching mode"
                 : " NEXT: movie mode in XAVC S HD 120p only (6K and Face Track 120p OFF). After a Record Setting "
                 "change, press Playback once: Open Gate switches to the matching mode", "");
#endif
        else if (og_is_fhd(mode))
            log1(" NEXT: movie mode in XAVC S HD 24p, 30p or 60p (Sony's HD drives, 6K OFF). After a Record Setting "
                 "or 6K change, press Playback once: Open Gate switches to the matching mode", "");
#endif
        else if (og_is_fhd(mode))
            log1(" NEXT: movie mode in XAVC S HD 24p only. HD 30p / 60p / 120p share these tables: before changing "
                 "the Record Setting, Playback, then Open Gate OFF", "");
        else
            log1(" NEXT: toggle to stills, then to movie 4K (boot-built rows are read at 4K entry)", "");
    }
}

/* a7: one store path at a time. og_run waits up to 0.5 s for a running power-on repair, clears the tick before
 * anything else, and publishes it again after an ON that leaves R726 held. */
static void og_run(int on, int reason) {
#if !defined(OG_HOST_SIM)
    int got = og_lock_try();
    for (int i = 0; !got && i < 50; i++) {
        og_nap_ms(10);
        got = og_lock_try();
    }
    if (!got) {
        log1(on ? "OG_ON" : "OG_OFF", " busy (the power-on check did not finish in 0.5 s) nothing_done: toggle again");
        return;
    }
    og_tick_out();
#endif
    og_run_body(on, reason);
#if !defined(OG_HOST_SIM)
    if (on && (og_hooks_live() || (OG_AUTO && ST->res == RES_SET))) {   /* a15: also idle (setting refused) */
        ST->s4k24 = og_hooks_live() ? og_read_s4k24() : 0u;   /* a11: for the mode held now */
#if OG_AUTO
        ST->auto_stop = 0;
        ST->au_nlog = 0;
        ST->au_n = 0;
        ST->sig = og_sig_now();                     /* a15: switches start from what this ON saw */
#endif
        og_tick_in();
    }
    og_lock_give();
#endif
}

__attribute__((visibility("default"))) void og_on(int reason) { og_run(1, reason); }
__attribute__((visibility("default"))) void og_off(int reason) { og_run(0, reason); }
/* a10: LV Desqueeze takes effect without Open Gate OFF/ON. Only while R726 is held and nothing is pending; only the
 * two av-cam layout sites (display code, each intermediate state valid, see dsq_put) and only through dsq_put
 * (context bytes checked, read back). Same rules as ON/OFF: a photo mode or Playback, not recording, the av-cam
 * identity, one store path at a time (repair lock). Picked anywhere else (movie mode with MENU open): the choice is
 * kept and the Playback-entry check (og_repair, ds_need) writes it at the next Playback press. A readback mismatch
 * puts the previous layout back; if that fails too, the mode stays held as pending and OFF restores it. */
static void og_cfg_dsq(void) {
    if (!og_hooks_live()) return;                   /* not held: the next ON applies the selection */
    int want = dsq_want_of(ST->cfg[CFG_DSQ]);
    int cur = ST->dsq_want;
    (void)cur;
    lbuf_t l;
    l.n = 0;
    lb_str(&l, "OG_DSQ" OG_BUILD_TAG " change="); lb_str(&l, dsq_want_name(cur));
    lb_str(&l, "->"); lb_str(&l, dsq_want_name(want));
#if !defined(OG_HOST_SIM)
    int got = og_lock_try();
    for (int i = 0; !got && i < 50; i++) {
        og_nap_ms(10);
        got = og_lock_try();
    }
    if (!got) {
        lb_str(&l, " busy (the power-on check did not finish in 0.5 s) nothing_written: pick it again");
        lb_flush(&l);
        return;
    }
#endif
    lb_flush(&l);
    if (og_recording() != 0) {
        ST->dsq_want = (uint8_t)want;
        ST->dsq_held = 1u;                          /* the Playback-entry check brings the sites to dsq_want */
        log1(" dsq=deferred (recording: written at the next Playback entry)", "");
    } else {
        lbuf_t m;
        m.n = 0;
        pg_t g;
        g.page = 0xffffffffu;
        g.va = (volatile uint8_t *)0;
        g.maps = 0;
        g.prot = 1;
        g.fd = open_devmem(&m);
        if (g.fd < 0) {
            lb_str(&m, " st=open_err nothing_written");
            lb_flush(&m);
        } else if (!oril_ok(&g)) {
            pg_drop(&g);
            lb_str(&m, " st=refused_avcam_id nothing_written");
            lb_flush(&m);
            sc3(6, g.fd, 0, 0);
        } else {
            pg_drop(&g);
            g.prot = 3;
            int r = dsq_put(&g, want);
            lb_dsq(&m, " dsq=", r);
            if (r >= 0) {
                ST->dsq_want = (uint8_t)want;
                ST->dsq_held = 1u;
            } else if (r == -2) {
                int b = dsq_put(&g, cur);
                lb_dsq(&m, " back=", b);
                if (b < 0) {
                    ST->pending = 1;                /* hooks pass through; OFF restores what is still held */
                    lb_str(&m, " st=held_pending (Playback, then Open Gate OFF)");
                }
            }
            lb_str(&m, " maps="); lb_dec(&m, g.maps);
            pg_drop(&g);
            sc3(6, g.fd, 0, 0);
            lb_flush(&m);
        }
    }
#if !defined(OG_HOST_SIM)
    og_lock_give();
#endif
}

/* Menu press on a submenu item: record and log the selection. Every press of the cycling Mode item calls this,
 * so writing the mode here would apply each intermediate mode in turn; the mode options are applied on the next
 * og_on (toggle the mod OFF and ON). a10: LV Desqueeze is the exception (og_cfg_dsq). */
__attribute__((visibility("default"))) void og_cfg(int reason) {
    lbuf_t l;
    l.n = 0;
    int mode = sel_mode();
    lb_str(&l, "OG_CFG");
    lb_str(&l, OG_BUILD_TAG);
    lb_str(&l, " rsn="); lb_ch(&l, (char)('0' + (reason & 7)));
    lb_str(&l, " selected="); lb_mode(&l, mode);
    lb_str(&l, " guard="); lb_str(&l, og_cfgv(CFG_GUARD) ? "off" : "on");
    lb_str(&l, " dfelog="); lb_dfe(&l, og_cfgv(CFG_DFE));
    lb_str(&l, " pal="); lb_str(&l, og_cfgv(CFG_PAL) == 1 ? "allow" : "refuse");
    lb_str(&l, " rcfit="); lb_rcfit(&l, og_cfgv(CFG_RCFIT));
    lb_str(&l, " held="); lb_mode(&l, ST->magic == OG_MAGIC ? ST->applied : 0);
    lb_str(&l, " (mode options: toggle the mod OFF and ON)");
    lb_flush(&l);
    lb_str(&l, " hooks(cfg)");
    og_hooks_log(&l);
    lb_str(&l, " (tag: next clip; desqueeze: now in Playback or a photo mode, else at the next Playback entry)");
    lb_flush(&l);
    og_cfg_dsq();
}
