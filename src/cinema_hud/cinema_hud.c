/* cinema_hud.c -> CinemaHUD.mod ("Cinema HUD"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2 with a submenu.
 * EXPERIMENTAL (cinema-update branch). Display only: draws via Sony's GPU GraphicsEngine::postRender callback
 * inside Sony's offscreen GLES frame BEFORE the Display Transfer blit into 0xfe33a000 (zero blink, zero .text hooks).
 * One /dev/mem write route, only for the Focus Frame option (below): 28 halfwords of one av-cam RAM data page.
 *
 * Features (only what stock firmware lacks):
 *   - Recording red frame (thin / medium / thick, optional blink) while the camera reports MOVIE RECORDING.
 *   - v4 (2026-12-22): the Guides tile adds Sony's aspect markers 4:3, 13:9, 14:9, 15:9, 1.66:1, 1.85:1, 2.35:1
 *     (yellow, crops of the recorded picture), and a Grid tile (Wireless Flash in movie mode) draws the rule of
 *     thirds (light grey, 1 px) on top of any guide.
 *   - Social guides 1:1, 4:5, 9:16 (yellow outline), and on the Fn tile also 16:9 + 9:16, 16:9 + 4:5, 16:9 + 1:1
 *     (the 16:9 frame in cyan). v3 (2026-12-22): the guides follow the recorded picture. Normal video: the screen image
 *     is the 16:9 picture. Open Gate R726: the whole 3:2 sensor picture is squeezed into the same screen area, so the
 *     crops are taken from the 3:2 picture (16:9 becomes lines top and bottom). "Guide Area" Auto reads two words of
 *     an Open Gate table in av-cam once a second (read-only /dev/mem, one 4 KiB page, mapped and unmapped each time).
 *
 * How it works:
 *   - Registers hud_post_render_cb in Sony's built-in GraphicsEngine::postRender slot (gfxeng + 0x22c / +0x231)
 *     only after verifying the exact 16-byte FW 4.04 fingerprint of postRender() and that slot +0x22c is free.
 *   - On every UI frame, Sony's renderer calls hud_post_render_cb() right before eglSwapBuffers -> Display
 *     Transfer. We emit thin GPU rectangles via GraphicsContext3DOGL::fillRect(), so our overlay is composited
 *     atomically with Sony's own icons into 0xfe33a000.
 *   - State polling (read-only movie plane check at 2 Hz, WrapperSettingUtil::isMovieRecording at 4 Hz, and
 *     overlay_busy at 20 Hz) runs synchronously on Sony's own UI thread inside hud_post_render_cb() — zero
 *     raw clone() threads, zero /dev/mem writes, zero spin-waits on OFF.
 *   - Fn tile v2 (2026-12-22, camera Fn test a4: the old guide stayed on screen after a change): the guide is read at
 *     draw time from s->guide (not from the 50 ms step), and a tile pick asks Sony to redraw the whole screen at once
 *     (GraphicsEngine full-redraw request, libObj +0x5e1320, the call Sony's updateResource makes on its UI thread),
 *     so the frame after the pick shows only the new guide. The mod is switched ON by the loader when the pack loads.
 *   - Red frame clean-up (2026-12-23, camera: the frame stayed on the LCD after a recording, Open Gate OFF): Sony's
 *     offscreen buffer is not cleared every frame and Sony repaints only what changed (timecode, REC icon), so the
 *     red lines stayed after the HUD stopped drawing them. When the frame goes off, the next HUD_CLR_RENDERS
 *     renders ask Sony to repaint the whole screen (the same full-redraw request, libObj +0x5e1320: it only marks
 *     the current entry of gfxeng+0x94's dirty ring as the whole screen and sets gfxeng+0x224, plain stores, no
 *     lock). Sony repaints the union of its dirty ring (0x829d86) at its next renders, so every buffer is cleaned.
 *   - Blink follows Sony's renders (2026-12-23, camera: with Blink on the frame blinked for a while, then stayed for
 *     the rest of the recording, sometimes went away): the HUD can only change the LCD when Sony renders, and while
 *     recording Sony renders in groups once a second (timecode), the same rhythm as the old 500 ms on / 500 ms off
 *     wall-clock blink, so every render could land in the same phase. Now the blink flips at a render once
 *     HUD_BLINK_MS have passed since the last flip, so each group of renders shows the next phase.
 *   - Clean-up through Sony's "full redraws pending" count (2026-12-23, after camera hud_blink: the frame blinked 3
 *     times, then stayed; method from the private repo's issue #12): a full-redraw request made INSIDE a render is
 *     wiped when Sony advances its dirty ring after present, so the blink-off phases were never cleaned (only Sony's
 *     own repaints around REC start/stop did it). GraphicsEngine::render (+0x5e84a0) instead checks a one-byte count
 *     at libObj +0x12f3430 at the START of every render (table +0x10 = reader +0x614ca8): not 0 = mark the whole screen
 *     dirty, then count it down (+0x614cc0); Sony sets it itself (+0x6156d0 = 1, +0x614fee += 2). When the frame goes
 *     off, the render callback sets that count to 1 if it is 0 (same UI thread as render, no race), so the next render
 *     repaints everything. Used only if the reader, the count-down and render's use of them hold the 4.04 bytes;
 *     otherwise the old 4-render request runs.
 *   - Exposure Info (2026-12-23, EXPERIMENTAL, not camera-tested; layout H "EV scale", micro line when the strip is
 *     short): our own exposure readout in a black strip below the picture, over Sony's exposure line. Values from Sony's own viewUnified2 getters, read on the UI
 *     thread inside the render at most every 100 ms; see cinema_expo.inc.h.
 *   - Sony Info: Hide (2026-12-23, test h2, EXPERIMENTAL, not camera-tested): with Exposure Info on, Sony's own movie
 *     live-view items (shutter, F, EV, ISO, dial guide, STBY/REC, timer, M, battery, card, audio meter) are hidden
 *     through Sony's own Widget::setMode(3) once they are on screen (two loader hooks: setMode records them, the
 *     widget destructor forgets them), only while Sony's movie rec view is open and no playback is; see
 *     cinema_sonyinfo.inc.h.
 *   - HDMI 4K Info+Face (2026-12-24, h12, EXPERIMENTAL, not camera-tested in Cinema HUD): klauckter's three patches
 *     from issue #13 (shooting info, face tracking and the face frame on an HDMI monitor in XAVC S 4K), with
 *     readback, rollback and R-X pages added; see cinema_hdmi.inc.h.
 *   - Focus Frame (2026-12-24, h13b, EXPERIMENTAL, not camera-tested): Sony's idle (grey) AF frame drawn yellow, by
 *     changing the colour of its two run tables in av-cam RAM (MapGen), with full stock check, readback, rollback and
 *     restore of only this mod's values; see cinema_ffc.inc.h. h13 (cacheable write) reached RAM as seen from Linux
 *     but the frame stayed grey on the camera; h13b writes through the O_SYNC alias (as Film Sims 3D).
 */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"
/* Render-paced blink (above), back on with the "full redraws pending" clean-up: Sony draws only 1.6-4.5 times a second
 * while recording (camera hud_pr_rec), so a 500 ms wall-clock phase can land on the same phase at every draw. 0 builds
 * the 500 ms wall-clock blink of final packs v4/v5. */
#ifndef HUD_BLINK_RENDERS
#define HUD_BLINK_RENDERS 1
#endif
#include "../cinema_common/cinema_geom.h"
#include "../cinema_common/cinema_draw.h"
#include "../cinema_common/cinema_pr_hub.h"
#include "../cinema_common/fnt_mbox.h"

#define HUD_LOG    "/tmp_bt/mods/cinema_hud.log"
#define HUD_MAGIC  0x48554433u   /* "HUD3" (GPU postRender layout) */

/* Submenu option bytes at __smod_bss + 0 (pack: --submenu-bss-off 0), in item order. */
enum { CFG_EXPO, CFG_SONY, CFG_FRAME, CFG_BLINK, CFG_SOCIAL, CFG_AREA, CFG_HDMI, CFG_FOCUS, CFG_N };   /* Cine View: 0 Off, 1 On;
                                                                       * Sony Info: 0 Show, 1..3 Hide;
                                                                       * Guide Area: 0 Auto, 1 16:9 video, 2 Open Gate;
                                                                       * HDMI 4K Info+Face: 0 Off, 1 On, 2 Both Screens;
                                                                       * Focus Frame: 0 Stock, 1 Yellow */
#define STATE_OFF 16u

/* GraphicsEngine postRender callback slot offsets (verified in ILCE-7M3 FW 4.04 libObj.so +0x5e1426). */
#define GFXENG_POST_CB_OFF 0x22cu
#define GFXENG_POST_EN_OFF 0x231u
#define CANVAS_IN_SCENE_OFF 0x404u

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
#if HUD_FNTILES
extern void fnt_life(int on) __attribute__((visibility("hidden")));
#endif
extern long hud_spawn_thread(void (*entry)(void), uint32_t stack_top) __attribute__((visibility("hidden")));
/* viewUnified2.so API table (RLC1): [0] WrapperSettingUtil::isMovieRecording, [1..7] Exposure Info getters,
 * [8..14] Exposure Info probes (cinema_expo.inc.h) */
extern const uint32_t hud_vu_api[] __attribute__((visibility("hidden")));
/* libObj.so API table (RLC1): [0] sys_getInstance, [1] postRender (fp only), [2] ux_get_canvas,
 * [3] ux_set_scissor, [4] ux_begin_scene, [5] ux_end_scene, [6] GraphicsContext3DOGL::fillRect,
 * [7] GraphicsEngine full-redraw request (+0x5e1320, no symbol; 32-byte fingerprint below)
 * [8] "full redraws pending" reader (+0x614ca8, no symbol; render's table +0x10; fingerprints below) */
extern const uint32_t hud_obj_api[] __attribute__((visibility("hidden")));
static const uint8_t REDRAW_FP[32] = {
    0x98, 0xb5, 0x00, 0xaf, 0x1e, 0xf7, 0x2c, 0xe5, 0x04, 0x46, 0x40, 0xb1, 0x00, 0xf1, 0x74, 0x00,
    0x24, 0xf2, 0x76, 0xfa, 0x48, 0xf2, 0x09, 0xfc, 0x01, 0x23, 0x84, 0xf8, 0x24, 0x32, 0x98, 0xbd };
/* libObj 4.04 +0x614ca8..+0x614cd8: the reader (ldr r3,=pending-pc; add r3,pc; ldrb r0,[r3]; r0 = r0 != 0) and the
 * count-down (ldrb r2,[r3]; cbz; subs r2,#1; strb r2,[r3]), each with its literal: both resolve to +0x12f3430 (.bss). */
static const uint8_t PEND_FP[48] = {
    0x04, 0x4b, 0x80, 0xb5, 0x7b, 0x44, 0x00, 0xaf, 0x18, 0x78, 0x00, 0x38, 0x18, 0xbf, 0x01, 0x20,
    0x80, 0xbd, 0x00, 0xbf, 0x80, 0xe7, 0xcd, 0x00, 0x04, 0x4b, 0x80, 0xb5, 0x7b, 0x44, 0x00, 0xaf,
    0x1a, 0x78, 0x0a, 0xb1, 0x01, 0x3a, 0x1a, 0x70, 0x80, 0xbd, 0x00, 0xbf, 0x68, 0xe7, 0xcd, 0x00 };
/* GraphicsEngine::render +0x5e84a0..+0x5e84c4: ldrb.w r3,[r4,#0x232]; cbnz; bl table+0x10 (reader); cbz; add.w r0,r4,
 * #0x74; bl; bl (whole screen dirty); bl table+0x14 (count-down); b; mov r0,r4; bl. */
static const uint8_t RENDER_FP[36] = {
    0x94, 0xf8, 0x32, 0x32, 0x73, 0xb9, 0x25, 0xf0, 0xe5, 0xfc, 0x40, 0xb1, 0x04, 0xf1, 0x74, 0x00,
    0x1d, 0xf2, 0xb6, 0xf9, 0x41, 0xf2, 0x49, 0xfb, 0x25, 0xf0, 0xe8, 0xfc, 0x02, 0xe0, 0x20, 0x46,
    0xf8, 0xf7, 0x47, 0xff };
#define PEND_RENDER_BACK 0x2c808u   /* +0x614ca8 - +0x5e84a0 */
#define PEND_BYTE_FWD    0xcde788u  /* +0x12f3430 - +0x614ca8 */

typedef struct {
    uint8_t frame_t;        /* 0 = none, else border px */
    uint8_t social;         /* bit 0 = guides allowed, bit 1 = Exposure Info allowed too (HUD_ALLOW_*) */
} hud_desc_t;
#define HUD_ALLOW_GUIDES 1u  /* plane shown, no Sony menu */
#define HUD_ALLOW_EXPO   2u  /* and Sony's movie rec view open, no playback view (test h3: no strip over Playback) */

typedef struct {
    uint8_t r, g, b, a;     /* CColor verified at libObj.so +0x80add2 */
} hud_gpu_color_t;

typedef struct {
    int16_t x, y, w, h;     /* Rect16 verified at libObj.so +0x80ae42 */
} hud_gpu_rect_t;

struct hud_state {
    uint32_t magic;
    uint32_t on;            /* 1 between on() and off() */
    uint32_t plane_pa;      /* movie plane PA seen in maps (0 = none) */
    uint32_t plane_va;      /* our own READ-ONLY map of plane_pa (overlay_busy only) */
    uint32_t map_pa[2], map_va[2];
    uint32_t rec;           /* last answer of the recording query (0/1) */
    uint32_t busy;          /* Sony overlay (menu) heuristic */
    uint32_t tick;
    uint32_t last_q_ms, last_scan_ms;
    uint32_t last_step_ms;  /* throttle hud_step() inside hud_post_render_cb to ~20 Hz */
    hud_desc_t want;        /* desired elements for hud_post_render_cb */
    uint8_t allow_log;      /* last want.social logged (hud_allow) */
    uint8_t  hdmi;          /* h12 HDMI 4K Info+Face: 0 = stock (or not ours), 1 = patched by this mod, 2 = refused */
    uint8_t  hdmi_seen;     /* h12: the menu value last acted on (0 Off, 1 On) */
    uint8_t  ffc;           /* h13 Focus Frame: 0 = Sony's grey (or not ours), 1 = recoloured by this mod, 2 = refused */
    uint8_t  ffc_seen;      /* h13: the menu value last acted on (0 Stock, 1 Yellow) */
    uint8_t  ex_slot;       /* active SD card recording slot mask: 0 = hidden, 1 = Slot 1, 2 = Slot 2, 3 = Simultaneous 1+2 */
    uint8_t  q_ok;          /* 1 = isMovieRecording holds the 4.04 bytes */
    uint8_t  pr_ok;         /* 1 = postRender holds the 4.04 bytes */
    uint8_t  pr_in_chain;   /* 1 while hud_post_render_cb is linked in the postRender chain */
    uint8_t  redraw_ok;     /* 1 = hud_obj_api[7] holds the 4.04 bytes */
    uint8_t  og;            /* guide geometry: 0 = 16:9 video, 1 = Open Gate 3:2, 2 = Open Gate desqueezed (read at draw time) */
    uint8_t  og_cls;        /* last av-cam check: 0 not read, 1 stock, 2 Open Gate R726, 3 other, 4 map error */
    uint8_t  anam;          /* active anamorphic preset 0..4 (1.0x, 1.33x, 1.5x, 1.8x, 2.0x) from ANAM mailbox */
    uint8_t  grid;          /* Grid tile (FnTiles: Wireless Flash tile in movie mode): 0 Off, 1 rule of thirds */
    uint16_t anam_top, anam_bot; /* active desqueeze bar margins from ANAM mailbox (0/0 when inactive) */
    uint8_t  frame_shown;   /* 1 = the red frame was drawn in an earlier render */
    uint32_t gfxeng;        /* GraphicsEngine* where we registered postRender callback */
    uint32_t prev_pr_cb;    /* chained previous postRender callback (0 if none) */
    uint32_t win_ms, win_left;
    uint32_t pr_calls, pr_drawn, pr_in_scene;
    uint32_t tile_ge;       /* GraphicsEngine the Fn tile was published with (FnTiles mailbox), 0 = not published */
    uint32_t guide;         /* active Social Guide 0..CG_SOCIAL_N-1 (Fn tile; MODS sets 0..3) */
    uint32_t social_seen;   /* Social Guide byte as the loader last wrote it (a tile pick does not touch it) */
    uint32_t last_og_ms;
    uint32_t anam_va;       /* persistent read-only map of ANAM_MBOX_PAGE (zero-syscall 20 Hz guide sync) */
    uint32_t clr_left;      /* renders left that ask Sony for a whole-screen repaint after the frame went off */
    uint32_t pend;          /* address of Sony's "full redraws pending" count (0 = fingerprints did not match) */
    uint32_t clr_n;         /* clean-ups through the count since the last log line */
#if HUD_BLINK_RENDERS
    uint32_t blink_vis;     /* blink phase while recording: 1 = frame shown */
    uint32_t blink_ms;      /* when the blink phase last flipped (0 = not recording) */
#endif
    uint32_t ex_fp;         /* Exposure Info: bit i = hud_vu_api[i] (1..15), bit 16+j = hud_obj_api[9+j] (j 0..3),
                             * bits 20 / 21 = hud_vu_api[16] / [17] match 4.04 */
    uint32_t ex_ms;         /* last fast exposure getter read (0 = none yet) */
    uint32_t ex_aux_ms;     /* last slow/aux read (meter, WB, PP, rec, battery) */
    uint32_t ex_am_ms;      /* last fast audio meter read (~30 Hz while Hide applies) */
    uint8_t  ex_shown;      /* 1 = the strip was drawn in an earlier render */
    uint16_t ex_slot_raw;   /* packed SD slot state for log deduplication (0xffff = unreadable) */
    uint32_t ex_logs, ex_pn, ex_aux_n;  /* value log lines, fast reads, aux reads this ON */
    int16_t  ex_wb_mode;            /* WB mode code ("@M00B" 0x13 id 0x138), -1 = not read */
    uint16_t ex_wb_t;               /* id 0x141: colour temperature / 100 K */
    int16_t  ex_pp;                 /* picture profile ("model/CAMERA" 0x4a id 0x275): 0 Off, 1..10; -1 = not read */
    int8_t   ex_mm_v;               /* h11: Sony's meter ("@M00B" 0x2f id 0x19f) in steps, clamped to +-127 */
    uint8_t  ex_mm_st;              /* h11: 0 = Sony shows no meter (EV = exposure comp), 1 = 1/3 EV steps, 2 = 1/2 */
    uint32_t ex_rec;                /* record setting (movie model 0x0a): 0x206 << 16 | 0x207 << 8 | 0x200; ~0 = not read */
    int16_t  ex_bat;                /* battery % ("model/POWER" 1 id 0x10c, as Sony's battery icon); -1 = not available */
    uint8_t  ex_bat_bad;            /* 1 = the list did not take the request element: no more battery reads this ON */
    uint8_t  ex_mm_logs;            /* h11: meter log lines this ON (EX_MM_LOG_MAX) */
    int32_t  ex_ss_num, ex_ss_den, ex_iso_code, ex_iso, ex_ap[3], ex_ev, ex_ev_step;
    uint16_t ex_rects, ex_max_ms;   /* rectangles in the last strip, slowest strip draw (ms) this log window */
    uint32_t ex_draws;
    uint32_t si_ok;                 /* Sony Info: bit 0 = movie-view / playback getters 4.04, bit 1 = getParent 4.04,
                                     * bit 2 = sibling / child getters 4.04 (tree walk, h4) */
    uint32_t ex_p422;               /* Pro 422 Advanced map (PA 0x03e34000): nibble m (0..5) = 0 Stock, 1 100M, 2 150M,
                                     * 3 194M, 4 200M, 5 other 4:2:2 */
    int32_t  ex_rem_s[2];           /* per-slot remaining movie time (s) from @M00A 0x4f id 0x53; -1 = hidden/unreadable */
};
_Static_assert(sizeof(struct hud_state) + STATE_OFF <= 16 + 256, "hud_state must fit the BSS");
#define S ((volatile struct hud_state *)(__smod_bss + STATE_OFF))
#define CFG(i) (__smod_bss[(i)])
/* Sony Info: 0 Show, 1..3 Hide with our audio meter as Segments / Lines / Butterfly (h14). */
#define HUD_HIDE() (CFG(CFG_SONY) >= 1u && CFG(CFG_SONY) <= 3u)

/* First 16 bytes of WrapperSettingUtil::isMovieRecording in viewUnified2.so 4.04 (sha256 f561a1e5...):
 * push {r7,lr}; movs r2,#0x16; add r7,sp,#0; movs r3,#3; pop.w {r7,lr}; b.w isInhOn@plt. */
static const uint8_t ISREC_FP[16] = { 0x80, 0xb5, 0x16, 0x22, 0x00, 0xaf, 0x03, 0x23,
                                      0xbd, 0xe8, 0x80, 0x40, 0x71, 0xf6, 0x0d, 0xbb };

/* First 16 bytes of ux::gfxeng::GraphicsEngine::postRender in libObj.so 4.04 (+0x5e1426):
 * ldrb.w r3,[r0,#0x231]; push {r4,r5,r7,lr}; mov r5,r0; add r7,sp,#0; cbz r3,+0x26; ldr.w r3,[r0,#0x22c] */
static const uint8_t POSTRENDER_FP[16] = { 0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
                                           0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32 };

static uint32_t fp_match_n(uint32_t fn_addr, const uint8_t *expected, int len)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn_addr & ~1u);
    for (int i = 0; i < len; i++)
        if (p[i] != expected[i]) return 0u;
    return 1u;
}
#define fp_match(fn, expected) fp_match_n((fn), (expected), 16)

/* ---------------- Open Gate check for the guide geometry (read-only) ----------------
 * Two words of Open Gate's fe_rec_0a rows in av-cam (og_avcam_sites.h, class 0, any TV system): stock in normal
 * video, the R726 values while Open Gate holds R726 (A2 and B, both 3:2 too, share them). The page is mapped
 * PROT_READ through /dev/mem opened O_RDONLY without O_SYNC: Normal WBWA, the memory type Open Gate itself writes
 * these rows with, so the read sees its stores. Mapped, read and unmapped every time: no pointer is kept. */
#define OG_DET_PAGE   0x03e0d000u
#define OG_DET_W0     0x798u
#define OG_DET_W1     0x7a0u
#define OG_DET_STOCK0 0x0d620c60u
#define OG_DET_STOCK1 0x0d400c60u
#define OG_DET_R726_0 0x0fd20c60u
#define OG_DET_R726_1 0x0fb00c60u
_Static_assert(OG_DET_PAGE >= 0x02e68000u && OG_DET_PAGE + 0x1000u <= 0x048c6000u, "inside the av-cam memrsv");

static uint32_t og_read_cls(uint32_t *w0, uint32_t *w1)
{
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) return 4u;
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(OG_DET_PAGE >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) return 4u;
    *w0 = *(const volatile uint32_t *)(uintptr_t)((uint32_t)m + OG_DET_W0);
    *w1 = *(const volatile uint32_t *)(uintptr_t)((uint32_t)m + OG_DET_W1);
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
    if (*w0 == OG_DET_STOCK0 && *w1 == OG_DET_STOCK1) return 1u;
    if (*w0 == OG_DET_R726_0 && *w1 == OG_DET_R726_1) return 2u;
    return 3u;
}

/* HD Open Gate (Open Gate a12u+: HD 24p / 30p / 60p FHD, a14z+: HD 120p FHD120) leaves the fe_rec_0a rows above stock
 * (camera 2026-12-23: hud_og 01620c60 all session, so the grid used the 16:9 video geometry). Two words of the HD
 * drive's front-end record fhd_dfe_drv (og_avcam_sites.h, class 0, any TV system), written by FHD and FHD120 only
 * (no other mod, not R726): heights 0x470 stock, 0x540 FHD (+208 rows), 0x524 FHD120 (+180 rows). Same read-only
 * route; read only when the R726 rows are stock. */
#define OG_HD_PAGE    0x03e15000u
#define OG_HD_W0      0x7d0u
#define OG_HD_W1      0x810u
#define OG_HD_STOCK0  0x00080470u
#define OG_HD_STOCK1  0x00060470u
#define OG_HD_FHD0    0x00080540u
#define OG_HD_FHD1    0x00060540u
#define OG_HD_F120_0  0x00080524u
#define OG_HD_F120_1  0x00060524u
_Static_assert(OG_HD_PAGE >= 0x02e68000u && OG_HD_PAGE + 0x1000u <= 0x048c6000u, "inside the av-cam memrsv");

/* 1 stock, 5 FHD, 6 FHD120, 3 other values, 4 map failed. */
static uint32_t og_read_hd(uint32_t *w0, uint32_t *w1)
{
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) return 4u;
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(OG_HD_PAGE >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) return 4u;
    *w0 = *(const volatile uint32_t *)(uintptr_t)((uint32_t)m + OG_HD_W0);
    *w1 = *(const volatile uint32_t *)(uintptr_t)((uint32_t)m + OG_HD_W1);
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
    if (*w0 == OG_HD_STOCK0 && *w1 == OG_HD_STOCK1) return 1u;
    if (*w0 == OG_HD_FHD0 && *w1 == OG_HD_FHD1) return 5u;
    if (*w0 == OG_HD_F120_0 && *w1 == OG_HD_F120_1) return 6u;
    return 3u;
}

/* a13/a17: Open Gate's LV Desqueeze branch in av-cam. a17 (Open Gate a8): the LCD's bar chooser, 0x63D7B22E: 03d0
 * stock, 05d0 = the 16:9 picture is shown in Sony's 3:2 window (the a13 site 0x63D7B33C was the HDMI path).
 * a19 (Open Gate a9): the top site 0x63A6E92A (3bd1 408a -> 12d0 3ae0) moves that window to the top, like photo mode
 * (0/52 bars instead of 26/26). Same read-only route as og_read_cls; the whole 12-byte context must match. The top
 * page is read only when the branch is patched. Returns 0 not desqueezed, 1 centred, 2 top. */
#define DSQ_PAGE 0x03d7b000u
#define DSQ_OFF  0x22au
#define TOP_PAGE 0x03a6e000u
#define TOP_OFF  0x928u
_Static_assert(DSQ_PAGE >= 0x02e68000u && DSQ_PAGE + 0x1000u <= 0x048c6000u, "inside the av-cam memrsv");
_Static_assert(TOP_PAGE >= 0x02e68000u && TOP_PAGE + 0x1000u <= 0x048c6000u, "inside the av-cam memrsv");
static const uint8_t DSQ_CTX[12] = { 0x43, 0x68, 0x01, 0x2b, 0x05, 0xd0, 0x06, 0xd3, 0x02, 0x2b, 0x0e, 0xd1 };
static const uint8_t TOP_CTX[12] = { 0x01, 0x2b, 0x12, 0xd0, 0x3a, 0xe0, 0x12, 0x21, 0x71, 0xf7, 0x06, 0xf3 };

static uint32_t page_has(uint32_t page, uint32_t off, const uint8_t *ctx, uint32_t *error)
{
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) { *error = 1u; return 0u; }
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(page >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) { *error = 1u; return 0u; }
    uint32_t ok = 1u;
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)((uint32_t)m + off);
    for (int i = 0; i < 12; i++)
        if (p[i] != ctx[i]) ok = 0u;
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
    return ok;
}

static uint32_t dsq_read(uint32_t *error)
{
    if (!page_has(DSQ_PAGE, DSQ_OFF, DSQ_CTX, error)) return 0u;
    return page_has(TOP_PAGE, TOP_OFF, TOP_CTX, error) ? 2u : 1u;
}

#define ANAM_MBOX_PAGE 0x04696000u
#define ANAM_MBOX_OFF  0x240u
#define ANAM_MBOX_MAGIC 0x414e414du
_Static_assert(ANAM_MBOX_PAGE >= 0x02e68000u && ANAM_MBOX_PAGE + 0x1000u <= 0x048c6000u, "inside the av-cam memrsv");

static void anam_read(uint8_t *anam_out, uint16_t *top_out, uint16_t *bot_out, uint32_t *error)
{
    *anam_out = 0u; *top_out = 0u; *bot_out = 0u;
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) { *error = 1u; return; }
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(ANAM_MBOX_PAGE >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) { *error = 1u; return; }
    const volatile uint32_t *mp = (const volatile uint32_t *)(uintptr_t)((uint32_t)m + ANAM_MBOX_OFF);
    if (mp[0] == ANAM_MBOX_MAGIC) {
        uint32_t tb = mp[1], idx = mp[2];
        uint16_t top = (uint16_t)(tb & 0xffffu), bot = (uint16_t)(tb >> 16);
        if (top + bot < (uint16_t)CD_H) {
            *top_out = top;
            *bot_out = bot;
            *anam_out = idx <= 4u ? (uint8_t)idx : 0u;
        }
    }
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
}

/* Pro 422 Advanced + XAVC S-I readout for Cine View (read-only /dev/mem, one 4 KiB page PA 0x03e34000 in av-cam memrsv).
 * All 6 NTSC encoder slots in p422a_table.h / xavc_si_table.h live on this page (m = 0:4k24, 1:4k30, 2:hd24..5:hd120).
 * Per 4-bit nibble: bit 3 (0x8) = All-I (M=1,N=1,IDR=1); bits 0..2 = 4:2:2 bitrate (0=stock/!422, 1=100M, 2=150M,
 * 3=194M, 4=200M, 5=300M, 6=other 4:2:2). */
#define P422_PAGE 0x03e34000u
_Static_assert(P422_PAGE >= 0x02e68000u && P422_PAGE + 0x1000u <= 0x048c6000u, "inside the av-cam memrsv");

static uint32_t p422_read(uint32_t *error)
{
    static const uint16_t GOP_OFF[6] = { 0x200u, 0x070u, 0x5e8u, 0x520u, 0x458u, 0x2c8u };
    static const uint16_t AVC_OFF[6] = { 0x209u, 0x079u, 0x5f1u, 0x529u, 0x461u, 0x2d1u };
    static const uint16_t BR_OFF[6]  = { 0x21cu, 0x08cu, 0x604u, 0x53cu, 0x474u, 0x2e4u };
    long fd = cs_sc3(CS_NR_OPEN, (long)"/dev/mem", CS_O_RDONLY_CLOEXEC, 0);
    if (fd < 0) { *error = 1u; return 0u; }
    long m = cs_sc6(CS_NR_MMAP2, 0, 4096, 1 /* PROT_READ */, 1 /* MAP_SHARED */, fd, (long)(P422_PAGE >> 12));
    cs_sc3(CS_NR_CLOSE, fd, 0, 0);
    if (cs_is_err(m) || !m) { *error = 1u; return 0u; }
    uint32_t base = (uint32_t)m, map = 0u;
    for (int i = 0; i < 6; i++) {
        const volatile uint8_t *gop = (const volatile uint8_t *)(uintptr_t)(base + GOP_OFF[i]);
        uint32_t all_i = (gop[0] == 1u && gop[1] == 0u && gop[2] == 1u &&
                          gop[3] == 0u && gop[4] == 1u && gop[5] == 0u) ? 8u : 0u;
        const volatile uint8_t *avc = (const volatile uint8_t *)(uintptr_t)(base + AVC_OFF[i]);
        uint32_t c = 0u;
        if (avc[0] == 0x7au && avc[2] == 0x02u && avc[3] == 0x01u) {
            uint32_t br = *(const volatile uint32_t *)(uintptr_t)(base + BR_OFF[i]);
            c = br == 0x00172068u ? 1u :
                br == 0x0023c346u ? 2u :
                br == 0x002e40d1u ? 3u :
                br == 0x002faf08u ? 4u :
                br == 0x0047868bu ? 5u : 6u;
        }
        map |= (all_i | c) << (i * 4);
    }
    cs_sc3(CS_NR_MUNMAP, m, 4096, 0);
    return map;
}

/* Update s->og from the Guide Area option (Auto reads av-cam, 4K R726 rows then the HD words): 0 16:9 video, 1 Open
 * Gate (squeezed in 16:9),
 * 2 Open Gate with LV Desqueeze (3:2 window centred, rows 26..453), 3 desqueezed at the top (rows 0..427, a19).
 * Returns 1 when the geometry changed. */
static void hud_mode_valid(uint32_t valid);
static int og_update(volatile struct hud_state *s, uint32_t now)
{
    uint32_t area = CFG(CFG_AREA), og = 0u;
    if (area == 2u) {
        og = 1u;
    } else if (area == 0u) {
        uint32_t w0 = 0u, w1 = 0u, cls = og_read_cls(&w0, &w1);
        if (cls == 1u) {                                /* 4K rows stock: HD Open Gate? */
            uint32_t h0 = 0u, h1 = 0u, hd = og_read_hd(&h0, &h1);
            if (hd == 5u || hd == 6u) { cls = hd; w0 = h0; w1 = h1; }
        }
        if (cls != s->og_cls) {
            s->og_cls = cls;
            cs_log(HUD_LOG, "hud_og", (cls << 24) | (w0 & 0xffffffu));
            if (cls == 3u) cs_log(HUD_LOG, "hud_og_w1", w1);
        }
        og = cls == 2u || cls == 5u || cls == 6u ? 1u : 0u;
    }
    uint32_t error = 0u;
    if (og) og += dsq_read(&error);
    uint8_t anam = 0u;
    uint16_t anam_top = 0u, anam_bot = 0u;
    if (s->og_cls != 4u) anam_read(&anam, &anam_top, &anam_bot, &error);
    uint32_t p422 = CFG(CFG_EXPO) == 1u ? p422_read(&error) : 0u;
    if (p422 != s->ex_p422) {
        s->ex_p422 = p422;
        cs_log(HUD_LOG, "hud_p422", p422);
    }
    s->last_og_ms = now ? now : 1u;
    /* A failed page read must not lock in a false layout for the take. */
    hud_mode_valid(!error && (area != 0u || s->og_cls == 6u));
    if (og == s->og && anam == s->anam && anam_top == s->anam_top && anam_bot == s->anam_bot) return 0;
    s->og = og;
    s->anam = anam;
    s->anam_top = anam_top;
    s->anam_bot = anam_bot;
    __sync_synchronize();
    cs_log(HUD_LOG, "hud_area", (area << 8) | og | ((uint32_t)anam << 16));
    return 1;
}

/* Zero-syscall 20 Hz anamorphic mailbox sync while guides/grid are visible. */
static int anam_fast_sync(volatile struct hud_state *s)
{
    if (s->og_cls == 4u) return 0;
    if (!s->anam_va) {
        s->anam_va = cs_map_pa(ANAM_MBOX_PAGE, 4096u, 1 /* PROT_READ */);
        if (!s->anam_va) return 0;
    }
    const volatile uint32_t *mp = (const volatile uint32_t *)(uintptr_t)(s->anam_va + ANAM_MBOX_OFF);
    uint8_t anam = 0u;
    uint16_t anam_top = 0u, anam_bot = 0u;
    if (mp[0] == ANAM_MBOX_MAGIC) {
        uint32_t tb = mp[1], idx = mp[2];
        uint16_t top = (uint16_t)(tb & 0xffffu), bot = (uint16_t)(tb >> 16);
        if (top + bot < (uint16_t)CD_H) {
            anam_top = top;
            anam_bot = bot;
            anam = idx <= 4u ? (uint8_t)idx : 0u;
        }
    }
    if (anam == s->anam && anam_top == s->anam_top && anam_bot == s->anam_bot) return 0;
    s->anam = anam;
    s->anam_top = anam_top;
    s->anam_bot = anam_bot;
    __sync_synchronize();
    cs_log(HUD_LOG, "hud_area", (CFG(CFG_AREA) << 8) | s->og | ((uint32_t)anam << 16));
    return 1;
}

/* Sony's full-redraw request: UI thread only, outside a render (tile pick / MODS callbacks). */
static void hud_redraw(volatile struct hud_state *s)
{
    if (s->redraw_ok) ((void (*)(void))hud_obj_api[7])();
}

/* ---------------- GPU drawing (runs inside GraphicsEngine::postRender) ---------------- */

static int frame_px(uint8_t opt) { return opt == 1 ? 2 : opt == 2 ? 4 : opt == 3 ? 8 : 0; }

static void rh_sig(int x, int y, int w, int h, const hud_gpu_color_t *col);   /* h8, cinema_expo.inc.h */

static void gpu_fill_rect(void *canvas, int x, int y, int w, int h, const hud_gpu_color_t *col)
{
    if (w <= 0 || h <= 0) return;
    rh_sig(x, y, w, h, col);
    hud_gpu_rect_t r = { (int16_t)x, (int16_t)y, (int16_t)w, (int16_t)h };
    void (*fn)(void *, const hud_gpu_color_t *, const hud_gpu_rect_t *) =
        (void (*)(void *, const hud_gpu_color_t *, const hud_gpu_rect_t *))hud_obj_api[6];
    fn(canvas, col, &r);
}

static void gpu_outline(void *canvas, int x, int y, int w, int h, int t, const hud_gpu_color_t *col)
{
    if (t <= 0 || w <= 0 || h <= 0) return;
    if (t * 2 >= w || t * 2 >= h) {
        gpu_fill_rect(canvas, x, y, w, h, col);
        return;
    }
    gpu_fill_rect(canvas, x, y, w, t, col);
    gpu_fill_rect(canvas, x, y + h - t, w, t, col);
    gpu_fill_rect(canvas, x, y + t, t, h - 2 * t, col);
    gpu_fill_rect(canvas, x + w - t, y + t, t, h - 2 * t, col);
}

#include "cinema_expo.inc.h"
static void hud_mode_valid(uint32_t valid) { HP->mode_valid = valid; }
#include "cinema_audio.inc.h"
#include "cinema_ffc_ui.inc.h"
#include "cinema_sonyinfo.inc.h"
#include "cinema_hdmi.inc.h"
#include "cinema_ffc.inc.h"
#if HUD_DPROBE
#include "cinema_dprobe.inc.h"         /* h15: read-only display probe, test build only (build_cinema_hud.py --dprobe) */
#endif
#if HUD_HDINFO
#include "cinema_hdinfo.inc.h"         /* h17: Both Screens test, test build only (build_cinema_hud.py --hdinfo) */
#elif HUD_DSCREEN
#include "cinema_dscreen.inc.h"        /* h16: Keep Screen test, test build only (build_cinema_hud.py --dscreen) */
#endif

/* Renders that ask Sony for a whole-screen repaint once the red frame goes off (Sony renders about 1-3 times a second
 * in movie standby; its dirty ring holds a few entries). */
#define HUD_CLR_RENDERS 4u
#if HUD_BLINK_RENDERS
/* Shortest blink phase: a phase flips at the first render this long after the last flip. */
#define HUD_BLINK_MS 450u
#endif

/* Forward declaration: driven synchronously from hud_post_render_cb() on Sony's UI thread. */
__attribute__((used)) void hud_step(uint32_t now);

/* Built-in Sony GraphicsEngine::postRender callback (runs on Sony's UI thread right before eglSwapBuffers).
 * Must stay hidden so &hud_post_render_cb is pure PC-relative under -fpie (never a GOT load). */
static void hud_draw_frame(void)
{
    volatile struct hud_state *s = S;
    if (!s->on) return;
    uint32_t now = cs_now_ms();
    if (!s->last_step_ms || now - s->last_step_ms >= 50u) {
        s->last_step_ms = now ? now : 1u;
        hud_step(now);
        if (ex_hfr(s)) perf_peak(&HP->step_max, cs_now_ms() - now);
    }
    s->pr_calls++;
    RH->tvis = 0u;                          /* h8: set again if the recording timer is drawn below */
    RH->mm = 0u;                            /* h11: set again if the strip shows Sony's meter below */
    /* Red frame clean-up: Sony repaints only what changed, so lines we stop drawing would stay on the LCD. */
    if (s->frame_shown && !s->want.frame_t) {
        s->frame_shown = 0u;
        if (s->pend) {
            volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
            if (*pend == 0u) *pend = 1u;   /* the next render repaints the whole screen */
            if (!s->rec) s->clr_left = HUD_CLR_RENDERS - 1u; /* flush remaining swapchain backbuffers on REC end */
            s->clr_n++;
        } else {
            s->clr_left = HUD_CLR_RENDERS;
        }
        if (!s->rec) cs_log(HUD_LOG, "hud_clr", s->pend ? 2u : s->redraw_ok);  /* recording ended (blink-off: counted) */
    }
    /* Exposure Info switched off: the strip would stay on the LCD (same clean-up as the red frame). */
    if (s->ex_shown && CFG(CFG_EXPO) != 1u) {
        s->ex_shown = 0u;
        if (s->pend) {
            volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
            if (*pend == 0u) *pend = 1u;
        } else {
            s->clr_left = HUD_CLR_RENDERS;
        }
        cs_log(HUD_LOG, "hud_exp_clr", s->pend ? 2u : s->redraw_ok);
    }
    if (s->clr_n && !s->rec) {             /* once after each recording: clean-ups through Sony's count */
        cs_log(HUD_LOG, "hud_clr_n", s->clr_n);
        s->clr_n = 0u;
    }
    if (s->clr_left) {
        s->clr_left--;
        if (s->pend) {
            volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
            if (*pend == 0u) *pend = 1u;
        } else if (s->redraw_ok) {
            ((void (*)(void))hud_obj_api[7])();
        }
    }
    if (!s->plane_pa || s->busy) {
        RH->want = 0u;
        RH->sig = RH->sig_last;
        RH->am = 0u;
        RH->mm = 0u;
        RH->tvis = 0u;
        return;
    }
    uint8_t ft = s->want.frame_t;
    uint32_t g = s->guide;                                  /* plane/menu gate from the step, guide read now */
    uint8_t soc = (uint8_t)(s->want.social && g < CG_SOCIAL_N ? g : 0u);
    uint8_t grd = (uint8_t)(s->want.social && s->grid == 1u);  /* thirds: same gate as the guides */
    uint8_t exo = (uint8_t)((s->want.social & HUD_ALLOW_EXPO) && CFG(CFG_EXPO) == 1u && (s->ex_fp & EX_NEED) == EX_NEED);
    RH->sig = RH_SEED;                      /* h8: what this render draws, for the render hook */
    if (!(ft | soc | grd | exo)) { rh_done(); return; }
    uint32_t read_ms = ex_interval(s);
    if (exo && (!s->ex_ms || now - s->ex_ms >= read_ms)) {   /* Sony's getters, outside the scene */
        s->ex_ms = now ? now : 1u;
        ex_read(s, now);
    }

    void *(*get_canvas)(void) = (void *(*)(void))hud_obj_api[2];
    void *canvas = get_canvas();
    if (!canvas) { RH->sig = RH->sig_last; return; }

    uint8_t in_scene = (*(const volatile uint8_t *)((const uint8_t *)canvas + CANVAS_IN_SCENE_OFF)) & 1u;
    s->pr_in_scene |= (1u << in_scene);

    void (*set_scissor)(int16_t, int16_t, uint16_t, uint16_t) =
        (void (*)(int16_t, int16_t, uint16_t, uint16_t))hud_obj_api[3];
    void (*begin_scene)(const void *) = (void (*)(const void *))hud_obj_api[4];
    void (*end_scene)(void) = (void (*)(void))hud_obj_api[5];

    set_scissor(0, 0, CD_W, CD_H);
    if (!in_scene) begin_scene((const void *)0);

    cg_rect_t fr, cr;
    if (grd) {
        /* rule of thirds over the recorded picture, 1 px solid white lines (drawn first: guides stay on top). Solid on
         * purpose (a18): Sony's offscreen buffer is not cleared every frame, so a see-through line is blended onto
         * itself again and again and looks different after each Sony repaint (the a17b grid blinked); an opaque line
         * comes out the same every time, like the guides and the red frame. */
        const hud_gpu_color_t grey = { 0xffu, 0xffu, 0xffu, 0xffu };
        cg_rect_t pr;
        cg_anam_pic_rect((int)s->og, s->anam_top, s->anam_bot, &pr);
        for (int i = 1; i <= 2; i++) {
            gpu_fill_rect(canvas, pr.x + (pr.w * i) / 3, pr.y, 1, pr.h, &grey);
            gpu_fill_rect(canvas, pr.x, pr.y + (pr.h * i) / 3, pr.w, 1, &grey);
        }
    }
    int m = soc ? cg_anam_social_rects(soc, (int)s->og, s->anam, s->anam_top, s->anam_bot, &fr, &cr) : 0;
    if (m & 1) {
        const hud_gpu_color_t cyan = { 0x00u, 0xe8u, 0xffu, 0xffu };
        gpu_outline(canvas, fr.x, fr.y, fr.w, fr.h, 2, &cyan);
    }
    if (m & 2) {
        const hud_gpu_color_t yellow = { 0xffu, 0xe8u, 0x00u, 0xffu };
        gpu_outline(canvas, cr.x, cr.y, cr.w, cr.h, 2, &yellow);
    }
    if (m) {
        const hud_gpu_color_t white = { 0xffu, 0xffu, 0xffu, 0xffu };
        cg_rect_t pr;
        cg_anam_pic_rect((int)s->og, s->anam_top, s->anam_bot, &pr);
        int cx = pr.x + pr.w / 2, cy = pr.y + pr.h / 2;
        gpu_fill_rect(canvas, cx - 8, cy, 16, 1, &white);
        gpu_fill_rect(canvas, cx, cy - 8, 1, 16, &white);
    }
    if (exo) ex_draw(canvas, s);   /* below the picture; the red frame stays on top */
    if (ft) {
        const hud_gpu_color_t red = { 0xffu, 0x00u, 0x00u, 0xffu };
        gpu_outline(canvas, 0, 0, CD_W, CD_H, (int)ft, &red);
        s->frame_shown = 1u;
    }

    if (!in_scene) end_scene();
    s->pr_drawn++;
    rh_done();
}

__attribute__((used)) void hud_post_render_cb(void)
{
    uint32_t measure = ex_hfr(S);
    uint32_t start = measure ? cs_now_ms() : 0u;
    hud_draw_frame();
    if (measure && ex_hfr(S)) perf_peak(&HP->post_max, cs_now_ms() - start);
}

/* h8: GraphicsEngine render entry (loader hook, hud_render_entry; every UI frame tick on Sony's UI thread, before
 * Sony reads its "full redraws pending" count): set that count to 1 when the HUD's drawing changed, the timer's second
 * changed, or Hide applies and Sony has not rendered for RH_BEAT_MS (see struct rh_state). Sony then repaints the whole
 * screen this very render and calls our postRender. */
__attribute__((used)) void hud_render_hook(void)
{
    volatile struct hud_state *s = S;
    if (s->magic != HUD_MAGIC || !s->on || !s->pend) return;
    volatile struct rh_state *rh = RH;
    volatile struct tm_state *tm = TM;
    volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
    rh->calls++;
    rh->total++;
    if (SI->fresh || FFC_UI->fresh) {                           /* h9/h13c: new screen / AF widget before Sony draws */
        uint32_t h = si_pre(s);
        rh->pre++;
        rh->pre_hid += h;
    }
    if (!s->plane_pa || s->busy) {
        rh->want = 0u;
        rh->am = 0u;
        rh->mm = 0u;
        rh->tvis = 0u;
    }
    uint8_t exo_pre = (uint8_t)(s->ex_ms && s->plane_pa && !s->busy &&
                                (s->want.social & HUD_ALLOW_EXPO) && CFG(CFG_EXPO) == 1u &&
                                (s->ex_fp & EX_NEED) == EX_NEED);
    uint32_t tmr = tm->t0 && rh->tvis;
#if HUD_DSCREEN
    uint32_t dsw = rh->ds;                                      /* h17c: Both Screens waiting */
#else
    uint32_t dsw = 0u;
#endif
    if (rh->want || tmr || rh->live || dsw || exo_pre) {        /* else nothing changes by itself: no clock read */
        uint32_t now = cs_now_ms(), why = 0u;
        int fast = ex_hfr(s);
        if (fast) {
            if (HP->last_hook) perf_peak(&HP->hook_gap, now - HP->last_hook);
            HP->last_hook = now;
        }
        uint32_t read_ms = ex_interval(s);
        if (exo_pre && (now - s->ex_ms >= read_ms)) {           /* pre-read dial changes BEFORE Sony checks *pend */
            s->ex_ms = now ? now : 1u;
            if (ex_read(s, now)) rh->want = 1u;                 /* Frame-1 repaint: skip 2-render dial lag */
        }
        uint32_t dt = rh->full_ms ? (now - rh->full_ms) : 0xffffffffu;
        uint32_t dial_gap = s->rec ? 100u : RH_DIAL_GAP_MS;
        if (rh->want && dt >= dial_gap) why |= 1u;              /* dial/value changes repaint promptly (60 Hz standby, 10 Hz rec) */
        if (dt >= RH_GAP_MS) {
            /* Keep idle HFR overlays moving even with silent audio. Coalesce
             * the timer, meter and audio requests into this same repaint. */
            uint32_t beat_ms = fast ? 320u : s->rec ? 1000u : RH_BEAT_MS;
            uint32_t mm_beat = s->rec ? 1000u : RH_MM_BEAT_MS;
            uint32_t am_beat = fast ? 320u : s->rec ? 500u : RH_AM_BEAT_MS;
            uint32_t ds_beat = s->rec ? 1000u : RH_DS_BEAT_MS;
            if (tmr && tm->drawn != (now - tm->t0) / 1000u + 1u) why |= 2u;
            /* Merge a heartbeat due just before the timer into that tick.
             * Value changes, the timer itself and HDMI work retain priority. */
            int imminent = fast && tmr && (now - tm->t0) % 1000u >= 940u && now - s->last_step_ms < 360u;
            if (rh->live && !imminent && now - s->last_step_ms >= beat_ms) why |= 4u;
            if (rh->live && rh->mm && now - s->last_step_ms >= mm_beat) why |= 8u;   /* h11: the meter */
            if (rh->live && !imminent && (fast ? (HP->audio_dirty && now - HP->last_full >= am_beat)
                                                : (rh->am && now - s->last_step_ms >= am_beat))) why |= 16u;  /* h14: audio meter */
            if (dsw && now - s->last_step_ms >= ds_beat) why |= 32u;                 /* h17c: Both Screens */
        }
        if (fast && (why || *pend)) {
            HP->last_full = now;
            HP->audio_dirty = 0u;
        }
        if (why) {
            if (*pend == 0u) *pend = 1u;
            rh->full_ms = now ? now : 1u;
            rh->forced++;
            rh->why |= why;
            if (why & 2u) tm->forced++;
        }
    }
    rh->full_now = *pend != 0u ? 1u : 0u;                       /* Sony repaints the whole screen this render */
}

/* ---------------- Sony overlay heuristic (read-only /dev/mem check) ----------------
 * In live view the image area of the plane is almost all transparent. A menu / Fn panel / playback screen paints
 * it opaque. 48 sample points (chosen off every line this mod draws) with alpha >= 8 that are not one of our
 * colours: 36 or more = Sony is showing something big, so the HUD stops drawing until it goes away. */
#define BUSY_MIN 36
static int is_ours(uint16_t px)
{
    return px == CD_RED || px == CD_YELLOW || px == CD_CYAN || px == CD_WHITE ||
           px == 0xffffu;                                                 /* solid white = thirds (a18) */
}

static int overlay_busy(volatile const uint16_t *fb)
{
    int n = 0;
    for (int j = 0; j < 6; j++) {
        int y = CG_IMG_Y + 21 + 67 * j;
        for (int i = 0; i < 8; i++) {
            int x = 47 + 79 * i;
            uint16_t px = fb[y * CD_W + x];
            if ((px & 0xfu) >= 8u && !is_ours(px)) n++;
        }
    }
    return n >= BUSY_MIN;
}

/* ---------------- one keeper step (also called directly by the Unicorn test) ---------------- */

static uint32_t own_map_ro(volatile struct hud_state *s, uint32_t pa)
{
    for (int i = 0; i < 2; i++)
        if (s->map_va[i] && s->map_pa[i] == pa) return s->map_va[i];
    for (int i = 0; i < 2; i++) {
        if (s->map_va[i]) continue;
        uint32_t va = cs_map_pa(pa, CS_OSD_BYTES, 1 /* PROT_READ only: never write /dev/mem */);
        if (!va) { cs_log(HUD_LOG, "hud_map_err", pa); return 0u; }
        s->map_pa[i] = pa;
        s->map_va[i] = va;
        return va;
    }
    return 0u;
}

/* Every 10 s for the first 2 minutes after ON or after a recording starts: log GPU postRender counters. */
static void pr_log(volatile struct hud_state *s, uint32_t now)
{
    if (!s->win_left) return;
    if (!s->win_ms) {
        s->win_ms = now ? now : 1u;
        s->pr_calls = s->pr_drawn = 0u;
        RH->calls = RH->forced = RH->why = 0u;
        return;
    }
    if (now - s->win_ms < 10000u) return;
    uint32_t c = s->pr_calls > 0xffffu ? 0xffffu : s->pr_calls;
    uint32_t d = s->pr_drawn > 0xffffu ? 0xffffu : s->pr_drawn;
    perf_log(s->rec ? "hud_pr_rec" : "hud_pr", (c << 16) | d);
    perf_log("hud_pr_sc", s->pr_in_scene);
    {   /* h8: render hook calls << 16 | whole-screen repaints it asked (max 255) << 8 | reasons (rh_state) */
        volatile struct rh_state *rh = RH;
        uint32_t rc = rh->calls > 0xffffu ? 0xffffu : rh->calls, rf = rh->forced > 0xffu ? 0xffu : rh->forced;
        perf_log("hud_rh", (rc << 16) | (rf << 8) | (rh->why & 0xffu));
        rh->calls = rh->forced = rh->why = 0u;
        if (rh->pre) {   /* h9: hide passes before Sony draws << 16 | items they hid */
            uint32_t pp = rh->pre > 0xffffu ? 0xffffu : rh->pre, ph = rh->pre_hid > 0xffffu ? 0xffffu : rh->pre_hid;
            perf_log("hud_rh_p", (pp << 16) | ph);
            rh->pre = rh->pre_hid = 0u;
        }
    }
    am_log_window();     /* h14: audio meter reads and highest raw levels */
    if (s->ex_draws) {   /* Exposure Info cost: rectangles per strip, slowest strip (ms), strips drawn */
        uint32_t dn = s->ex_draws > 0xffu ? 0xffu : s->ex_draws;
        perf_log("hud_exp_cost", ((uint32_t)s->ex_rects << 16) | ((uint32_t)(s->ex_max_ms & 0xffu) << 8) | dn);
        s->ex_max_ms = 0u;
        s->ex_draws = 0u;
    }
    s->win_ms = now ? now : 1u;
    s->pr_calls = s->pr_drawn = 0u;
    s->win_left--;
}

__attribute__((used)) void hud_step(uint32_t now)
{
    volatile struct hud_state *s = S;
    s->tick++;
    s->last_step_ms = now ? now : 1u;

    /* 1. Which plane is shown (every 500 ms). Mapped READ-ONLY solely for overlay_busy(). */
    if (!s->last_scan_ms || now - s->last_scan_ms >= 500u) {
        s->last_scan_ms = now ? now : 1u;
        uint32_t pa = cs_find_movie_plane();
        if (pa != s->plane_pa) {
            s->last_og_ms = 0u;
            s->plane_pa = pa;
            s->plane_va = pa ? own_map_ro(s, pa) : 0u;
            if (!pa) { s->want.frame_t = 0u; s->want.social = 0u; }
            cs_log(HUD_LOG, "hud_plane", pa);
        }
    }
    volatile const uint16_t *fb = (volatile const uint16_t *)(uintptr_t)s->plane_va;

    /* 2. Recording state (4 Hz, movie plane only, 4.04 bytes only). */
    if (fb && s->q_ok && (!s->last_q_ms || now - s->last_q_ms >= 250u)) {
        s->last_q_ms = now ? now : 1u;
        uint32_t (*is_rec)(uint32_t, uint32_t) = (uint32_t (*)(uint32_t, uint32_t))hud_vu_api[0];
        uint32_t r = is_rec(0u, 0u) ? 1u : 0u;
        if (r != s->rec) {
            s->rec = r;
            s->last_og_ms = 0u;
            if (r) { s->win_left = 12u; s->win_ms = 0u; tm_start(now); }
            else tm_stop(now);                                  /* h7: our rec timer */
            cs_log(HUD_LOG, "hud_rec", r);
        }
    }
    pr_log(s, now);
    int reuse = ex_hfr(s) && HP->last_pre && now - HP->last_pre <= 16u &&
                !SI->fresh && !FFC_UI->fresh && !s->busy;
    HP->last_pre = 0u;
    SI->fresh = 0u;                     /* h9: what the hooks recorded is handled right here */
    FFC_UI->fresh = 0u;
    if (!reuse) {
        si_walk(s, now, 0);
        si_apply(s, 0);
        ffc_ui_apply(s, 0);
    }
    if (!ex_hfr(s)) si_flush(now);  /* defer widget diagnostics until standby */
#if HUD_DPROBE
    dp_step(s, now);                    /* h15: read-only display probe (test build only) */
#endif
#if HUD_DSCREEN
    ds_step(s, now);                    /* h16: Keep Screen test (test build only) */
#endif
    if (!fb) { RH->live = 0u; s->last_og_ms = 0u; return; }

    /* 2b. Guide geometry (Open Gate or not), once a second; zero-syscall 20 Hz anamorphic sync when guides/grid on. */
    int geom_chg = 0;
    if (!s->last_og_ms || ((!ex_hfr(s) || !HP->mode_valid) && now - s->last_og_ms >= 1000u))
        geom_chg = og_update(s, now);
    else if ((s->guide || s->grid) && !ex_hfr(s))
        geom_chg = anam_fast_sync(s);
    if (geom_chg && (s->guide || s->grid) && s->pend) {
        volatile uint8_t *p = (volatile uint8_t *)(uintptr_t)s->pend;
        if (!*p) *p = 1u;
    }

    /* 3. Sony menu / playback on the plane: stop drawing until it goes away. */
    int busy = overlay_busy(fb);
    if (busy != (int)s->busy) { s->busy = (uint32_t)busy; cs_log(HUD_LOG, "hud_busy", (uint32_t)busy); }
    RH->live = (!busy && (s->si_ok & 1u) && si_wanted(s)) ? 1u : 0u;   /* h8: the render hook's heartbeat */
    if (busy) {
        s->want.frame_t = 0u; s->want.social = 0u;
        RH->want = 0u; RH->am = 0u; RH->mm = 0u; RH->tvis = 0u;
        return;
    }

    /* 4. Wanted picture (picked up atomically by hud_post_render_cb on every Sony GPU frame). */
    uint8_t ft = 0u;
#if HUD_BLINK_RENDERS
    if (s->rec && s->on) {
        if (!s->blink_ms) {                              /* recording started: frame shown first */
            s->blink_vis = 1u;
            s->blink_ms = now ? now : 1u;
        } else if (now - s->blink_ms >= HUD_BLINK_MS) {  /* flips only at a render, never between two */
            s->blink_vis ^= 1u;
            s->blink_ms = now ? now : 1u;
        }
        if (!CFG(CFG_BLINK) || s->blink_vis) ft = (uint8_t)frame_px(CFG(CFG_FRAME));
    } else {
        s->blink_ms = 0u;
    }
#else
    if (s->rec && s->on) {
        int blink_off = CFG(CFG_BLINK) && ((now / 500u) & 1u);
        if (!blink_off) ft = (uint8_t)frame_px(CFG(CFG_FRAME));
    }
#endif
    s->want.frame_t = ft;
    /* Guides allowed (plane shown, no Sony menu); which one is read at draw time. test h3: during movie playback the
     * plane stays see-through, so the busy check above lets everything through; Sony's own view-status getters (the
     * ones Sony Info uses, si_ok bit 0) stop the guides when a playback view is open and keep the Exposure Info strip
     * to Sony's movie rec view. Getters not 4.04: as before (both allowed). */
    uint8_t al = (uint8_t)(HUD_ALLOW_GUIDES | HUD_ALLOW_EXPO);
    if (s->si_ok & 1u) {
        if (((uint32_t (*)(void))hud_si_api[1])()) al = 0u;                          /* playback view open */
        else if (!((uint32_t (*)(void))hud_si_api[0])()) al = (uint8_t)HUD_ALLOW_GUIDES;  /* not the movie rec view */
    }
    if (al != s->allow_log) { s->allow_log = al; cs_log(HUD_LOG, "hud_allow", al); }
    s->want.social = al;
}

/* ---------------- postRender registration & lifecycle (zero threads) ---------------- */

static void pr_register(volatile struct hud_state *s)
{
    if (!s->pr_ok) return;
    void *(*get_inst)(void) = (void *(*)(void))hud_obj_api[0];
    uint8_t *ge = (uint8_t *)get_inst();
    if (!ge) { cs_log(HUD_LOG, "hud_pr_null", 0u); return; }
    s->gfxeng = (uint32_t)(uintptr_t)ge;
    if (pr_hub_register(ge, PR_HUB_SLOT_HUD, (uint32_t)(uintptr_t)&hud_post_render_cb)) {
        s->pr_in_chain = 1u;
        cs_log(HUD_LOG, "hud_pr_reg", s->gfxeng);
    }
}

/* Fn tile (FnTiles: Flash Mode tile in movie mode) = the Social Guide: 0 Off, 1 1:1, 2 4:5, 3 9:16. Called by Sony's
 * Fn menu on its UI thread. The pick takes effect in the very next frame (read at draw time), and Sony is asked to
 * redraw the whole screen so no part of the old guide stays. No /dev/mem reads in here (a18): the geometry is the
 * one hud_step refreshes every second, so a tile press runs no system call inside Sony's Fn menu. */
__attribute__((used)) int hud_tile_get(void)
{
    volatile struct hud_state *s = S;
    return (s->magic == HUD_MAGIC && s->on && s->guide < CG_SOCIAL_N) ? (int)s->guide : 0;
}

__attribute__((used)) int hud_tile_set(int v)
{
    volatile struct hud_state *s = S;
    if (v < 0 || v >= CG_SOCIAL_N) return 0;
    if (s->magic != HUD_MAGIC || !s->on) return 0;
    uint32_t old = s->guide;
    s->guide = (uint32_t)v;
    __sync_synchronize();
    cs_log(HUD_LOG, "hud_tile", ((uint32_t)v << 8) | (old & 0xffu));
    if (old != (uint32_t)v) hud_redraw(s);
    return 1;
}

/* Fn tile (FnTiles: Wireless Flash tile in movie mode) = Grid: 0 Off, 1 rule of thirds. Combines with any guide. */
__attribute__((used)) int hud_grid_get(void)
{
    volatile struct hud_state *s = S;
    return (s->magic == HUD_MAGIC && s->on && s->grid == 1u) ? 1 : 0;
}

__attribute__((used)) int hud_grid_set(int v)
{
    volatile struct hud_state *s = S;
    if (v < 0 || v > 1) return 0;
    if (s->magic != HUD_MAGIC || !s->on) return 0;
    uint32_t old = s->grid;
    s->grid = (uint32_t)v;
    __sync_synchronize();
    cs_log(HUD_LOG, "hud_grid", ((uint32_t)v << 8) | (old & 0xffu));
    if (old != (uint32_t)v) hud_redraw(s);
    return 1;
}

__attribute__((used)) void hud_life(int on)
{
    volatile struct hud_state *s = S;
    if (!on) {
#if HUD_HDINFO
        if (s->magic == HUD_MAGIC && s->on) ds_off(s, cs_now_ms());      /* h17d: undo + unpatch Both Screens, only if ours */
#elif HUD_DSCREEN
        if (s->magic == HUD_MAGIC && s->on) ds_undo(DS, cs_now_ms());   /* h16: Sony's Info On request, only if ours */
#endif
        if (s->magic == HUD_MAGIC && s->on) si_apply(s, 1);   /* Sony's items we hid come back (Sony's setMode) */
        if (s->magic == HUD_MAGIC && s->on) ffc_ui_apply(s, 1); /* h13c: Sony's widget filterColor back, only if ours */
        if (s->magic == HUD_MAGIC && s->hdmi == 1u) hdmi_set(s, 0);   /* h12: stock bytes back, only if ours */
        s->hdmi_seen = 0u;
        if (s->magic == HUD_MAGIC && s->ffc == 1u) ffc_set(s, 0);     /* h13: Sony's grey back, only if ours */
        s->ffc_seen = 0u;
#if HUD_FNTILES
        if (s->magic == HUD_MAGIC && s->on) fnt_life(0);
#endif
        if (s->tile_ge) {   /* tiles grey out first */
            fnt_unpublish((uint8_t *)(uintptr_t)s->tile_ge, FNT_TILE_GUIDES);
        }
        s->tile_ge = 0u;
        s->on = 0u;
        s->want.frame_t = 0u;
        s->want.social = 0u;
        tm_stop(cs_now_ms());
        s->rec = 0u;
        __sync_synchronize();
        if (s->gfxeng) pr_hub_unregister((uint8_t *)(uintptr_t)s->gfxeng, PR_HUB_SLOT_HUD);
        if (s->anam_va) { cs_sc3(CS_NR_MUNMAP, s->anam_va, 4096u, 0); s->anam_va = 0u; }
        s->pr_in_chain = 0u;
        cs_log(HUD_LOG, "hud_off", 0u);
        return;
    }
    if (s->magic != HUD_MAGIC) {
        for (uint32_t i = 0; i < sizeof(struct hud_state); i++) ((volatile uint8_t *)s)[i] = 0u;
        s->magic = HUD_MAGIC;
    }
    if (!s->q_ok) {
        s->q_ok = fp_match(hud_vu_api[0], ISREC_FP);
        cs_log(HUD_LOG, "hud_qfp", s->q_ok);
    }
    if (!s->pr_ok) {
        s->pr_ok = fp_match(hud_obj_api[1], POSTRENDER_FP);
        cs_log(HUD_LOG, "hud_prfp", s->pr_ok);
    }
    s->rec = 0u;
    s->want.frame_t = 0u;
    s->want.social = 0u;
    s->last_q_ms = s->last_scan_ms = s->last_step_ms = 0u;
    s->win_left = 12u; s->win_ms = 0u;
    s->pr_calls = s->pr_drawn = s->pr_in_scene = 0u;
    s->guide = s->social_seen = CFG(CFG_SOCIAL) <= 3u ? CFG(CFG_SOCIAL) : 0u;
    s->og = 0u; s->og_cls = 0u; s->last_og_ms = 0u;
    s->grid = 0u;
    s->frame_shown = s->clr_left = 0u;
#if HUD_BLINK_RENDERS
    s->blink_vis = s->blink_ms = 0u;
#endif
    s->ex_fp = ex_check_fp();
    s->ex_ms = s->ex_aux_ms = s->ex_am_ms = s->ex_shown = s->ex_logs = s->ex_draws = s->ex_pn = s->ex_aux_n = 0u;
    s->ex_rects = s->ex_max_ms = 0u;
    s->ex_wb_mode = -1;
    s->ex_wb_t = 0u;
    s->ex_pp = -1;
    s->ex_rec = 0xffffffffu;
    s->ex_bat = -1;
    s->ex_bat_bad = 0u;
    s->ex_mm_v = 0;
    s->ex_mm_st = s->ex_mm_logs = 0u;
    s->ex_p422 = 0u;
    s->ex_slot = 0u;
    s->ex_slot_raw = 0xffffu;
    s->ex_rem_s[0] = s->ex_rem_s[1] = -1;
    tm_reset();
    rh_reset();
    am_on(s);                                  /* h14: audio meter parts (logs hud_am_fp) */
#if HUD_DPROBE
    dp_on(s);                                  /* h15: display probe parts (logs hud_dp_fp; needs s->ex_fp) */
#endif
#if HUD_DSCREEN
    ds_on(s);                                  /* h16: Keep Screen parts (logs hud_ds_fp; needs am_on, dp_on) */
#endif
    si_on();
    s->si_ok = si_check_fp();
    ffc_ui_on(s);
    cs_log(HUD_LOG, "hud_si_fp", s->si_ok);    /* 7 = Sony Info can hide (bit 0), log ancestors (bit 1), walk (bit 2) */
    cs_log(HUD_LOG, "hud_si_ob", hud_si_api[2]);  /* Sony's getParent this boot: libObj's place (names its vtables) */
    cs_log(HUD_LOG, "hud_exp_fp", s->ex_fp);   /* 0x3ffffe = all 21 parts hold the 4.04 bytes (0xfe: the 7 getters) */
    og_update(s, cs_now_ms());
    if (!s->redraw_ok) {
        s->redraw_ok = fp_match_n(hud_obj_api[7], REDRAW_FP, 32);
        if (!s->redraw_ok) cs_log(HUD_LOG, "hud_redraw_fp", 0u);   /* no redraw request; guides still switch */
    }
    if (!s->pend) {
        uint32_t rd = hud_obj_api[8] & ~1u;
        if (fp_match_n(rd, PEND_FP, 48) && fp_match_n(rd - PEND_RENDER_BACK, RENDER_FP, 36))
            s->pend = rd + PEND_BYTE_FWD;
        cs_log(HUD_LOG, "hud_pendfp", s->pend ? 1u : 0u);         /* 0: the old 4-render request cleans up */
    }
    s->clr_n = 0u;
    s->hdmi_seen = CFG(CFG_HDMI) == 1u ? 1u : 0u;
    if (s->hdmi_seen) hdmi_set(s, 1);                     /* h12: HDMI 4K Info+Face was left On */
#if HUD_HDINFO
    else if (CFG(CFG_HDMI) == 2u) ds_patch_set(s, 1);     /* h17d: Both Screens was left selected */
#endif
    s->ffc_seen = CFG(CFG_FOCUS) == 1u ? 1u : 0u;
    if (s->ffc_seen) ffc_set(s, 1);                       /* h13: Focus Frame was left Yellow */
    s->on = 1u;
    __sync_synchronize();
    pr_register(s);
    if (s->gfxeng && fnt_publish((uint8_t *)(uintptr_t)s->gfxeng, FNT_TILE_GUIDES,
                                 (uint32_t)(uintptr_t)&hud_tile_get, (uint32_t)(uintptr_t)&hud_tile_set)) {
        s->tile_ge = s->gfxeng;
    }
#if HUD_FNTILES
    fnt_life(1);
#endif
    cs_log(HUD_LOG, "hud_on", ((uint32_t)CFG(CFG_FOCUS) << 28) | ((uint32_t)CFG(CFG_HDMI) << 24) | ((uint32_t)CFG(CFG_SONY) << 20) | ((uint32_t)CFG(CFG_EXPO) << 16) | ((uint32_t)CFG(CFG_AREA) << 12) | ((uint32_t)CFG(CFG_FRAME) << 8) |
                              ((uint32_t)CFG(CFG_BLINK) << 4) | CFG(CFG_SOCIAL));
}

/* Option changed while ON (reason 2). The loader rewrites every option byte from its own copy, so the Social Guide byte
 * counts as a change only when it differs from what the loader last wrote: a guide picked on the Fn tile survives a
 * Red Frame change in MODS. Red Frame / Blink are read every step. */
__attribute__((used)) void hud_cfg(int reason)
{
    volatile struct hud_state *s = S;
    uint32_t c = CFG(CFG_SOCIAL) <= 3u ? CFG(CFG_SOCIAL) : 0u;
    cs_log(HUD_LOG, "hud_cfg", ((uint32_t)CFG(CFG_SONY) << 28) | ((uint32_t)CFG(CFG_EXPO) << 24) | ((uint32_t)CFG(CFG_HDMI) << 20) |
                               ((uint32_t)reason << 16) | ((uint32_t)CFG(CFG_AREA) << 12) |
                               ((uint32_t)CFG(CFG_FRAME) << 8) | ((uint32_t)CFG(CFG_BLINK) << 4) | c);
    if (s->magic != HUD_MAGIC || !s->on) return;
#if HUD_HDINFO
    if (CFG(CFG_HDMI) != 2u) ds_off(s, cs_now_ms());      /* h17d: restore Both Screens before h12 may patch +0x2d2b80 */
#endif
    uint8_t hw = CFG(CFG_HDMI) == 1u ? 1u : 0u;           /* h12: HDMI 4K Info+Face, acted on only when it changes */
    if (hw != s->hdmi_seen) {
        s->hdmi_seen = hw;
        hdmi_set(s, hw);
    }
#if HUD_HDINFO
    if (CFG(CFG_HDMI) == 2u) ds_patch_set(s, 1);          /* h17d: apply Both Screens after h12 unpatches */
#endif
    uint8_t fw = CFG(CFG_FOCUS) == 1u ? 1u : 0u;          /* h13: Focus Frame, acted on only when it changes */
    if (fw != s->ffc_seen) {
        s->ffc_seen = fw;
        ffc_set(s, fw);
    }
    si_apply(s, 0);                                       /* Sony Info / Exposure Info may have changed */
    ffc_ui_apply(s, 0);
    int redraw = og_update(s, cs_now_ms()) && s->guide;   /* Guide Area may have changed */
    if (c != s->social_seen) {
        s->social_seen = c;
        if (c != s->guide) {
            s->guide = c;
            __sync_synchronize();
            redraw = 1;
        }
    }
    if (redraw) hud_redraw(s);
}
