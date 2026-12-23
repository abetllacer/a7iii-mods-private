/* cinema_expo.inc.h: Cinema HUD "Exposure Info", included by cinema_hud.c after the GPU helpers.
 * EXPERIMENTAL, not camera-tested. Draws our own exposure readout over the bottom of the LCD, where Sony's exposure
 * line sits, in an opaque black strip below the picture:
 *   - layout H "EV scale" (owner's pick 2026-12-23) when the strip has >= 52 rows (16:9 video, Open Gate LV Top):
 *     shutter + iris left, ISO + white balance right (16 px white), a -2..+2 EV scale in the middle with an amber
 *     marker and value;
 *   - the micro line "1/50 · F2.8 · ISO 800 · +0.3 · AWB" (14 px) when it has less (Open Gate centred: 26 rows).
 *
 * Exposure values come from Sony's own menu-library getters in viewUnified2.so 4.04 (all read-only; each one reads one
 * value of Sony's camera model through CmnViewModelIfWrapper::getModelInfo("@M00B", group, ...), the way Sony's
 * widgets do). They are called on Sony's UI thread inside the postRender callback, at most every EX_READ_MS, and only
 * if their first bytes match 4.04 (fingerprints below, taken from viewUnified2.so 4.04):
 *   [1] CmnViewModelWrpCameraShutter::getShutterSpeed()        +0x2e603d  group 0x35 id 0x1b8 (numerator)
 *   [2] CmnViewModelWrpCameraShutter::getShutterSpeedDenom()   +0x2e608d  group 0x35 id 0x1b9 (denominator)
 *   [3] ISO setting (no symbol, used by CmnViewIsoUtil)        +0x2dc27d  group 0x48 id 0x1f4 (ISO code, 0x2a if none)
 *   [4] CmnViewIsoUtil::getISOtoInt(int code)                  +0x2dc429  table lookup code -> ISO (0 if none)
 *   [5] aperture (no symbol, next to CmnViewProcessDataElementCustomAperture; r0 unused) +0x456211
 *       group 0x34 ids 0x1b5, 0x1b6, 0x1b7 -> three ints, returns 1 when all three exist
 *   [6] CmnViewModelWrpCameraExposureBias::getExposureBias()   +0x2ccf9d  group 0x33 id 0x1ae
 *   [7] CmnViewModelWrpCameraExposureBias::getExposureBiasStep() +0x2cd075 group 0x33 id 0x1b1
 * Camera-confirmed (12-23 tests a/b): shutter num/den, ISO code + ISO, aperture = F x 100 (id 0x1b5), EV in 1/3 steps
 * (movie mode stops at +-6 = +-2.0 EV). ISO codes 0 and 0x3a are AUTO (CmnViewIsoUtil::isAutoAct).
 *
 * Model reader (test c): the same query Sony's getters make, called by us directly so one call returns a whole group
 * (Sony's model API, read-only; nothing is written to the model):
 *   ParamList::ParamList(0) on our stack list -> getModelInfo(model, group, &list, NULL) -> ParamList::get(id, 1) for
 *   one value (Sony's int reader takes the word at element +0x10) -> ParamList::~ParamList() (frees what Sony added).
 *   viewUnified2 [8] getModelInfo +0x2db39b, [9] CmnModelAndTreeId::getInstance +0x3de0d1, [10] getCurrentMovieModelId
 *   +0x3de2c9, [11] getCurrentStillRecModelId +0x3de329, [12..15] the model names "@M00B", "@M007", "model/POWER",
 *   "model/CAMERA"; libObj [9..11] ParamList ctor / dtor / get. Every one is fingerprinted (code bytes, or the string
 *   with its NUL); a mismatch leaves that part unused.
 *   - White balance: "@M00B" group 0x13: id 0x138 = WB mode, id 0x141 = colour temperature / 100 K (what Sony's
 *     WrapperWhiteBalance::getWhiteBalance reads; mode codes as it maps them, see ex_fmt_wb). Drawn right of ISO.
 *   - Settings scan (diagnostic, to find picture profile, record setting and battery for the top bar): every
 *     (model, group) pair in expo_scan_slots.h, a few per read, each one a pair Sony itself reads with no request
 *     list. The list's elements are walked the way libObj 4.04 ParamList::get walks them (list +0 -> {begin, end};
 *     element: type +4, id +8, value +0x10), and only after a check on the camera that Sony's own get() returns an
 *     element found that way. A group whose values changed is written to /tmp_bt/mods/cinema_sc<n>.log (all its ids),
 *     at most EX_SC_DUMPS times; files of about 15 kB, at most EX_SC_FILES. Not while recording. A group that
 *     changed on EX_SC_NOISY passes in a row (a live value: metering, timers) gets one "zz" line and is muted for
 *     the rest of the ON, so it cannot fill the files before the owner's setting changes. "Changed" looks at what a
 *     value means (test d): type 5 by its low byte only (the other 3 bytes are leftover memory), types 2, 3 and 6
 *     (heap addresses, new on every read) not at all; the dumps still write every raw word. A scan step that comes
 *     EX_SC_GAP_MS or more after the last one writes "gap <ms> t<time>": a menu, Playback or recording came between. */
#include "expo_font.h"
#include "expo_scan_slots.h"

#define EX_READ_MS   100u
#define EX_LOG_MAX   400u              /* value log lines per ON (one line per changed value) */
#define EX_MIN_H     20                /* strip height when the picture leaves less room */
#define EX_NEED      0x1eu             /* shutter + ISO getters must match; aperture / EV are optional ("--") */
#define EX_SCALE_H   52                /* strip rows needed for layout H */
#define EX_EV_MAX    6                 /* scale ends: +-6 thirds = +-2.0 EV, the movie-mode limit */
#define EX_EV_PX     15                /* px per 1/3 EV: 6 x 15 = 90, half the 181 px scale line */
#define EX_WB_N      3u                /* white balance, picture profile, record setting every 3rd read */
#define EX_BAT_N     6u                /* battery every 6th read (Sony redraws ~1.7 times/s in standby: ~3.5 s) */
#define EX_TOP_MIN   26                /* top bar in the band above a picture that starts this low (16:9 video:
                                          * row 60, Open Gate Centred: row 26); Open Gate Top (row 0): a row in the strip */
#define BAT_NEED     (MR_NEED | (1u << 14) | (1u << 19) | (1u << 20) | (1u << 21))
#define MR_NEED      ((1u << 8) | (1u << 16) | (1u << 17) | (1u << 18))   /* getModelInfo + ParamList ctor/dtor/get */
#define MR_MAX       96u               /* list elements walked at most */
#define EX_SC_PER_READ 16u             /* scan: groups per read (test c: 6 per read took 2-5 ms; Sony redraws only */
#define EX_SC_BUDGET_MS 6u             /* ~1.7 times/s in standby, so a pass took ~22 s) ... or fewer after 6 ms */
#define EX_SC_DUMPS  12u               /* a group is written at most 12 times per ON (first + 11 changes) */
#define EX_SC_NOISY  5u                /* changed on 5 passes in a row: muted (test d: 3 also caught real changes) */
#define EX_SC_GAP_MS 4000u             /* a scan step this long after the last one: the camera was elsewhere (menu) */
#define EX_SC_FILE_MAX 15000u          /* bytes per scan file before the next one */
#define EX_SC_FILES  16u
#define EX_SC_MAGIC  0x53434e31u       /* "SCN1" */
#define EX_SC_OFF    (16u + 256u)      /* scan state after struct hud_state in the BSS (build_cinema_hud.py BSS) */
#define EX_SC_BYTES  1120u

struct ex_scan {
    uint32_t magic;
    uint32_t pass;                     /* full passes this ON */
    uint32_t bytes;                    /* bytes in the current scan file */
    uint16_t cur;                      /* next slot */
    uint16_t max_ms;                   /* slowest scan step this pass */
    uint8_t  file;                     /* current scan file 0..EX_SC_FILES-1 (kept across ON/OFF) */
    uint8_t  walk;                     /* 0 = layout not checked yet, 1 = checked on the camera, 2 = check failed */
    uint8_t  named;                    /* 1 = this ON's header written */
    uint8_t  pad;
    uint16_t pass_dumps;               /* groups written this pass */
    uint16_t pad2;
    uint32_t last_ms;                  /* time of the last scan step (0 = none this ON) */
    uint32_t hash[EX_SC_N];            /* last values of each group (FNV-1a of id, type, value) */
    uint8_t  dumps[EX_SC_N];           /* bits 0-3 times written this ON, 4-6 passes in a row it changed, 7 muted */
};
_Static_assert(sizeof(struct ex_scan) <= EX_SC_BYTES, "scan state must fit its BSS part");
#define SC ((volatile struct ex_scan *)(__smod_bss + EX_SC_OFF))

/* h7: our own recording timer in the top bar ("STBY 0:00:00" grey, a red dot and the running time white while
 * recording). Counted from when the HUD sees the recording start (the 4 Hz isMovieRecording query), so it can run up
 * to about half a second behind Sony's count. With Sony Info: Hide on, Sony renders only about every 2 s while
 * recording (h6 log: 5 renders in 10 s), and the HUD can draw only at Sony's renders, so while recording the setMode
 * hook (Sony's UI thread, outside the render) asks for a whole-screen repaint once the second on screen is stale, at
 * most every TM_KICK_MS. Its own BSS part after the tree walk state (build_cinema_hud.py BSS). */
#define TM_OFF      (16u + 256u + EX_SC_BYTES + 2304u + 3264u)
#define TM_BYTES    64u
#define TM_KICK_MS  400u
struct tm_state {
    uint32_t t0;                       /* cs_now_ms when the HUD saw the recording start (0 = not recording) */
    uint32_t drawn;                    /* the second on screen + 1 (0 = none drawn this recording) */
    uint32_t kick_ms;                  /* the last repaint request */
    uint32_t kicks, hooks;             /* repaint requests / setMode calls seen, this recording */
    uint32_t draws, last_ms, gap_max;  /* timer draws this recording, the last one, longest gap between two (ms) */
    uint32_t forced;                   /* h8: whole-screen repaints the render hook asked for the timer, this recording */
};
_Static_assert(sizeof(struct tm_state) <= TM_BYTES, "timer state must fit its BSS part");
#define TM ((volatile struct tm_state *)(__smod_bss + TM_OFF))

/* h8: Sony draws, and puts on the LCD, only what changed on its own screen: GraphicsEngine render (libObj +0x5e8490)
 * repaints the union of its dirty ring and does nothing at all when that is empty and its "full redraws pending" count
 * is 0. So what the HUD draws reaches the LCD only inside Sony's own changes or at a whole-screen repaint (camera h7:
 * the timer was drawn 11 times in an 11 s recording but stayed "STBY 0:00:00", and with Hide on Sony rendered 5-7 times
 * in 10 s, once 29 s apart). The render hook (loader hook on render's first 12 bytes, every UI frame tick, Sony's UI
 * thread, before Sony reads its count) sets that count to 1, the red-frame clean-up's method, when:
 *   bit 0: what the HUD drew at a render that was not a whole-screen repaint differs from what the last whole-screen
 *          repaint showed (a signature of every rectangle, gpu_fill_rect): Sony may have shown only part of it;
 *   bit 1: recording with the timer on screen, and its second is no longer the one drawn;
 *   bit 2: Hide applies (movie view, no menu) and Sony has not rendered for RH_BEAT_MS (the HUD's step then runs:
 *          recording start / stop, values, battery).
 * At most one every RH_GAP_MS. No log, no file; the clock is read only when bit 1 or 2 can apply. */
#define RH_OFF      (TM_OFF + TM_BYTES)
#define RH_BYTES    64u
#define RH_GAP_MS   150u
#define RH_BEAT_MS  500u
#define RH_SEED     2166136261u
struct rh_state {
    uint32_t calls, forced, why;       /* render hook calls / whole-screen repaints asked / their reasons, this log window */
    uint32_t sig, sig_last;            /* signature of the rectangles drawn at this render / at the last whole-screen one */
    uint32_t want;                     /* 1 = the drawing changed: repaint the whole screen at the next render */
    uint32_t full_ms;                  /* when the last whole-screen repaint was asked (0 = none this ON) */
    uint32_t tvis;                     /* 1 = the recording timer was drawn at the last render */
    uint32_t live;                     /* 1 = Hide applies right now (hud_step): the heartbeat may run */
    uint32_t total;                    /* render hook calls this ON */
    uint32_t full_now;                 /* 1 = this render repaints the whole screen (Sony's count was not 0 after the hook) */
    uint32_t pre, pre_hid;             /* h9: hide passes before Sony draws / items they hid, this log window */
};
_Static_assert(sizeof(struct rh_state) <= RH_BYTES, "render hook state must fit its BSS part");
#define RH ((volatile struct rh_state *)(__smod_bss + RH_OFF))

static void rh_reset(void)
{
    volatile uint8_t *p = (volatile uint8_t *)RH;
    for (uint32_t i = 0; i < sizeof(struct rh_state); i++) p[i] = 0u;
}

/* gpu_fill_rect: every rectangle the HUD draws goes into this render's signature (FNV-1a over x, y, w, h, colour). */
static void rh_sig(int x, int y, int w, int h, const hud_gpu_color_t *col)
{
    volatile struct rh_state *rh = RH;
    const uint8_t *c = (const uint8_t *)col;
    uint32_t v = rh->sig;
    v = (v ^ (((uint32_t)x & 0xffffu) | ((uint32_t)y << 16))) * 16777619u;
    v = (v ^ (((uint32_t)w & 0xffffu) | ((uint32_t)h << 16))) * 16777619u;
    v = (v ^ ((uint32_t)c[0] | ((uint32_t)c[1] << 8) | ((uint32_t)c[2] << 16) | ((uint32_t)c[3] << 24))) * 16777619u;
    rh->sig = v;
}

/* The render callback drew (or drew nothing). At a whole-screen repaint all of it is on the LCD; at any other render
 * Sony shows only its own dirty area, so a drawing that differs from the last whole-screen one asks for a repaint. */
static void rh_done(void)
{
    volatile struct rh_state *rh = RH;
    if (rh->full_now) {
        rh->sig_last = rh->sig;
        rh->want = 0u;
    } else if (rh->sig != rh->sig_last) {
        rh->want = 1u;
    }
}

static void tm_reset(void)
{
    volatile uint8_t *p = (volatile uint8_t *)TM;
    for (uint32_t i = 0; i < sizeof(struct tm_state); i++) p[i] = 0u;
}

static void tm_start(uint32_t now)
{
    tm_reset();
    TM->t0 = now ? now : 1u;
}

/* Recording over (or HUD OFF): what the timer saw, for the log. */
static void tm_stop(uint32_t now)
{
    volatile struct tm_state *tm = TM;
    if (!tm->t0) return;
    uint32_t h = tm->hooks > 0xffffu ? 0xffffu : tm->hooks, g = tm->gap_max > 0xffffu ? 0xffffu : tm->gap_max;
    uint32_t d = tm->draws > 0xffffu ? 0xffffu : tm->draws;
    cs_log(HUD_LOG, "hud_tm", (tm->kicks << 16) | h);          /* repaint requests << 16 | setMode calls */
    cs_log(HUD_LOG, "hud_tm_d", (d << 16) | g);                 /* timer draws << 16 | longest gap (ms) */
    cs_log(HUD_LOG, "hud_tm_s", (now - tm->t0) / 1000u);        /* seconds by our count */
    cs_log(HUD_LOG, "hud_tm_f", tm->forced);                    /* h8: repaints the render hook asked for the timer */
    tm->t0 = 0u;
}

/* From the setMode hook (Sony's UI thread, never inside our render): while recording with Exposure Info and Hide on, ask for
 * a whole-screen repaint (hud_obj_api[7], 4.04 bytes checked) when the second on screen is no longer the current one. */
static void tm_kick(volatile struct hud_state *s)
{
    volatile struct tm_state *tm = TM;
    if (!tm->t0) return;
    tm->hooks++;
    if (!s->redraw_ok || CFG(CFG_EXPO) != 1u || CFG(CFG_SONY) != 1u || !tm->drawn) return;   /* Hide: few renders */
    uint32_t now = cs_now_ms();
    if (tm->drawn == (now - tm->t0) / 1000u + 1u) return;      /* the second on screen is still right */
    if (tm->kick_ms && now - tm->kick_ms < TM_KICK_MS) return;
    tm->kick_ms = now ? now : 1u;
    tm->kicks++;
    ((void (*)(void))hud_obj_api[7])();
}

static const uint8_t EX_FP_SS[38] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x00, 0x21, 0x38, 0x1d, 0x77, 0xf6, 0xf4, 0xe8, 0x0f, 0x48, 0x35, 0x21, 0x3a,
    0x1d, 0x78, 0x44, 0x00, 0x23, 0x77, 0xf6, 0xcc, 0xef, 0x40, 0xb1, 0x38, 0x1d, 0x4f, 0xf4, 0xdc, 0x71, 0x7b, 0xf6 };
static const uint8_t EX_FP_SSD[38] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x00, 0x21, 0x38, 0x1d, 0x77, 0xf6, 0xcc, 0xe8, 0x0f, 0x48, 0x35, 0x21, 0x3a,
    0x1d, 0x78, 0x44, 0x00, 0x23, 0x77, 0xf6, 0xa4, 0xef, 0x40, 0xb1, 0x38, 0x1d, 0x40, 0xf2, 0xb9, 0x11, 0x7b, 0xf6 };
static const uint8_t EX_FP_ISOSET[46] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x00, 0x21, 0x38, 0x1d, 0x80, 0xf6, 0xd4, 0xef, 0x10, 0x48, 0x48, 0x21, 0x3a,
    0x1d, 0x78, 0x44, 0x00, 0x23, 0x81, 0xf6, 0xac, 0xee, 0x48, 0xb1, 0x38, 0x1d, 0x4f, 0xf4, 0xfa, 0x71, 0x85, 0xf6,
    0xb8, 0xfa, 0x18, 0xb1, 0x85, 0xf6, 0xb1, 0xfa };
static const uint8_t EX_FP_ISO2INT[36] = {
    0x00, 0x22, 0x09, 0x4b, 0xb0, 0xb5, 0x11, 0x46, 0x00, 0xaf, 0x7b, 0x44, 0x07, 0x4c, 0x1c, 0x59, 0x15, 0x19, 0x14,
    0x59, 0x84, 0x42, 0x08, 0xbf, 0x69, 0x68, 0x08, 0x32, 0xb2, 0xf5, 0xf0, 0x7f, 0xf4, 0xd1, 0x08, 0x46 };
static const uint8_t EX_FP_AP3[102] = {
    0x2d, 0xe9, 0xf0, 0x4f, 0x87, 0xb0, 0x00, 0x24, 0x00, 0xaf, 0x0c, 0x60, 0x89, 0x46, 0x14, 0x60, 0x21, 0x46, 0x1c,
    0x60, 0x38, 0x1d, 0x92, 0x46, 0x9b, 0x46, 0x07, 0xf5, 0x02, 0xe8, 0x2e, 0x48, 0x34, 0x21, 0x3a, 0x1d, 0x23, 0x46,
    0x78, 0x44, 0x07, 0xf5, 0xda, 0xee, 0x00, 0x28, 0x43, 0xd0, 0x38, 0x1d, 0x40, 0xf2, 0x7e, 0x21, 0x0b, 0xf5, 0x85,
    0xfa, 0x04, 0x46, 0x00, 0x28, 0x3c, 0xd0, 0x38, 0x1d, 0x40, 0xf2, 0xb5, 0x11, 0x0b, 0xf5, 0xdd, 0xfa, 0x05, 0x46,
    0x70, 0xb3, 0x38, 0x1d, 0x4f, 0xf4, 0xdb, 0x71, 0x0b, 0xf5, 0xd6, 0xfa, 0x06, 0x46, 0x48, 0xb3, 0x38, 0x1d, 0x40,
    0xf2, 0xb7, 0x11, 0x0b, 0xf5, 0xcf, 0xfa };
static const uint8_t EX_FP_EVB[38] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x00, 0x21, 0x38, 0x1d, 0x90, 0xf6, 0x44, 0xe9, 0x0f, 0x48, 0x33, 0x21, 0x3a,
    0x1d, 0x78, 0x44, 0x00, 0x23, 0x91, 0xf6, 0x1c, 0xe8, 0x40, 0xb1, 0x38, 0x1d, 0x4f, 0xf4, 0xd7, 0x71, 0x94, 0xf6 };
static const uint8_t EX_FP_EVS[38] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x00, 0x21, 0x38, 0x1d, 0x90, 0xf6, 0xd8, 0xe8, 0x0f, 0x48, 0x33, 0x21, 0x3a,
    0x1d, 0x78, 0x44, 0x00, 0x23, 0x90, 0xf6, 0xb0, 0xef, 0x40, 0xb1, 0x38, 0x1d, 0x40, 0xf2, 0xb1, 0x11, 0x94, 0xf6 };

/* Model reader parts (viewUnified2.so / libObj.so 4.04 bytes). */
static const uint8_t MR_FP_GMI[36] = {
    0x2d, 0xe9, 0xf0, 0x41, 0x82, 0xb0, 0x0d, 0x46, 0x14, 0x46, 0x06, 0x46, 0x02, 0xaf, 0x98, 0x46, 0x7d, 0xf6, 0xee,
    0xef, 0x31, 0x46, 0x2a, 0x46, 0x23, 0x46, 0xcd, 0xf8, 0x00, 0x80, 0xc0, 0xf0, 0xda, 0xfc, 0xbd, 0x46 };
static const uint8_t MR_FP_INST[32] = {
    0xb0, 0xb5, 0x00, 0xaf, 0x0c, 0x4d, 0x0d, 0x4c, 0x7d, 0x44, 0x7c, 0x44, 0x2b, 0x68, 0x13, 0xf0, 0x01, 0x0f, 0x0e,
    0xd1, 0x28, 0x46, 0x7b, 0xf5, 0x6e, 0xee, 0x50, 0xb1, 0x28, 0x46, 0x81, 0xf5 };
static const uint8_t MR_FP_MOV[34] = {
    0xb0, 0xb5, 0x05, 0x46, 0x00, 0xaf, 0x07, 0x4c, 0x16, 0xf7, 0x86, 0xfb, 0x28, 0x46, 0x7c, 0x44, 0xff, 0xf7, 0xe2,
    0xff, 0x10, 0xb1, 0x04, 0x48, 0x78, 0x44, 0xb0, 0xbd, 0x03, 0x4b, 0xe0, 0x58, 0xb0, 0xbd };
static const uint8_t MR_FP_STI[48] = {
    0x90, 0xb5, 0x83, 0xb0, 0x00, 0xaf, 0x04, 0x46, 0x38, 0x1d, 0x7c, 0xf5, 0x32, 0xe9, 0x7f, 0xf5, 0xc2, 0xea, 0x78,
    0xb1, 0x38, 0x1d, 0x00, 0x21, 0x11, 0xf7, 0xb0, 0xf9, 0x10, 0xb3, 0x20, 0x46, 0xff, 0xf7, 0xd6, 0xff, 0xf0, 0xb9,
    0x20, 0x46, 0xff, 0xf7, 0xa6, 0xff, 0x40, 0xb1, 0x0f, 0x4c };
static const char MR_S_M00B[6] = { '@', 'M', '0', '0', 'B', 0 };
static const char MR_S_M007[6] = { '@', 'M', '0', '0', '7', 0 };
static const char MR_S_POWER[12] = { 'm', 'o', 'd', 'e', 'l', '/', 'P', 'O', 'W', 'E', 'R', 0 };
static const char MR_S_CAMERA[13] = { 'm', 'o', 'd', 'e', 'l', '/', 'C', 'A', 'M', 'E', 'R', 'A', 0 };
static const uint8_t MR_FP_CTOR[32] = {
    0x2d, 0xe9, 0xf0, 0x41, 0x04, 0x46, 0x00, 0xaf, 0x0c, 0x20, 0x0e, 0x46, 0x9c, 0xf4, 0xce, 0xe7, 0x4f, 0xf0, 0x00,
    0x08, 0x05, 0x46, 0xff, 0xf7, 0x6c, 0xf9, 0x25, 0x60, 0x04, 0x20, 0x9c, 0xf4 };
static const uint8_t MR_FP_DTOR[32] = {
    0x42, 0x68, 0xb0, 0xb5, 0x04, 0x46, 0x13, 0x68, 0x00, 0xaf, 0x01, 0x3b, 0x13, 0x60, 0xab, 0xb9, 0xff, 0xf7, 0x49,
    0xff, 0x25, 0x68, 0x2d, 0xb1, 0x28, 0x46, 0xff, 0xf7, 0xba, 0xff, 0x28, 0x46 };
/* Battery request element (test f), the calls Sony's battery icon (ACT_IconBattery, viewUnified2 +0x5037d4) makes:
 * libObj ParamList::add, viewUnified2 +0x1617f4 parameter clone (new 0x14 bytes, then +0x1617cc with (*src)+0x10). */
static const uint8_t MR_FP_ADD[48] = {
    0xf0, 0xb5, 0x83, 0xb0, 0x00, 0xaf, 0x04, 0x46, 0x0d, 0x46, 0x7a, 0x60, 0x16, 0x46, 0xca, 0xb1, 0x10, 0x46, 0xff,
    0xf7, 0x07, 0xf8, 0xa8, 0xb9, 0xa3, 0x68, 0x29, 0x46, 0x07, 0xf1, 0x08, 0x05, 0x18, 0x70, 0x30, 0x46, 0xfe, 0xf7,
    0xd4, 0xff, 0xe3, 0x68, 0x55, 0xf8, 0x04, 0x0d, 0x19, 0x68 };
static const uint8_t MR_FP_CLONE[24] = {
    0xb0, 0xb5, 0x05, 0x46, 0x00, 0xaf, 0x14, 0x20, 0xf6, 0xf7, 0x3e, 0xef, 0x29, 0x69, 0x04, 0x46, 0xff, 0xf7, 0xe2,
    0xff, 0x20, 0x46, 0xb0, 0xbd };
static const uint8_t MR_FP_PINT[32] = {
    0xf8, 0xb5, 0x0e, 0x46, 0x00, 0xaf, 0x01, 0x21, 0x05, 0x4c, 0x05, 0x46, 0xfc, 0xf7, 0x5e, 0xeb, 0x04, 0x4b, 0x7c,
    0x44, 0x28, 0x46, 0xe3, 0x58, 0x2e, 0x61, 0x08, 0x33, 0x2b, 0x60, 0xf8, 0xbd };
static const uint8_t MR_FP_GET[48] = {
    0x2d, 0xe9, 0xf0, 0x43, 0x89, 0xb0, 0xdf, 0xf8, 0x0c, 0x81, 0x00, 0xaf, 0x04, 0x46, 0x03, 0x69, 0xf8, 0x44, 0x0e,
    0x46, 0x15, 0x46, 0x1b, 0x78, 0x00, 0x2b, 0x50, 0xd0, 0x83, 0x68, 0x1b, 0x78, 0x00, 0x2b, 0x43, 0xd0, 0x00, 0x21,
    0x38, 0x46, 0xa5, 0xf4, 0xc0, 0xf1, 0x38, 0x46, 0x31, 0x46 };

/* Data bytes (a string may start at an odd address: no Thumb bit to clear). */
static uint32_t ex_str_match(uint32_t addr, const char *expected, int len)
{
    const volatile char *p = (const volatile char *)(uintptr_t)addr;
    for (int i = 0; i < len; i++)
        if (p[i] != expected[i]) return 0u;
    return 1u;
}

static uint32_t ex_check_fp(void)
{
    uint32_t b = 0u;
    if (fp_match_n(hud_vu_api[1], EX_FP_SS, (int)sizeof(EX_FP_SS)))         b |= 1u << 1;
    if (fp_match_n(hud_vu_api[2], EX_FP_SSD, (int)sizeof(EX_FP_SSD)))       b |= 1u << 2;
    if (fp_match_n(hud_vu_api[3], EX_FP_ISOSET, (int)sizeof(EX_FP_ISOSET))) b |= 1u << 3;
    if (fp_match_n(hud_vu_api[4], EX_FP_ISO2INT, (int)sizeof(EX_FP_ISO2INT))) b |= 1u << 4;
    if (fp_match_n(hud_vu_api[5], EX_FP_AP3, (int)sizeof(EX_FP_AP3)))       b |= 1u << 5;
    if (fp_match_n(hud_vu_api[6], EX_FP_EVB, (int)sizeof(EX_FP_EVB)))       b |= 1u << 6;
    if (fp_match_n(hud_vu_api[7], EX_FP_EVS, (int)sizeof(EX_FP_EVS)))       b |= 1u << 7;
    if (fp_match_n(hud_vu_api[8], MR_FP_GMI, (int)sizeof(MR_FP_GMI)))       b |= 1u << 8;
    if (fp_match_n(hud_vu_api[9], MR_FP_INST, (int)sizeof(MR_FP_INST)))     b |= 1u << 9;
    if (fp_match_n(hud_vu_api[10], MR_FP_MOV, (int)sizeof(MR_FP_MOV)))      b |= 1u << 10;
    if (fp_match_n(hud_vu_api[11], MR_FP_STI, (int)sizeof(MR_FP_STI)))      b |= 1u << 11;
    if (ex_str_match(hud_vu_api[12], MR_S_M00B, (int)sizeof(MR_S_M00B)))     b |= 1u << 12;
    if (ex_str_match(hud_vu_api[13], MR_S_M007, (int)sizeof(MR_S_M007)))     b |= 1u << 13;
    if (ex_str_match(hud_vu_api[14], MR_S_POWER, (int)sizeof(MR_S_POWER)))   b |= 1u << 14;
    if (ex_str_match(hud_vu_api[15], MR_S_CAMERA, (int)sizeof(MR_S_CAMERA))) b |= 1u << 15;
    if (fp_match_n(hud_obj_api[9], MR_FP_CTOR, (int)sizeof(MR_FP_CTOR)))    b |= 1u << 16;
    if (fp_match_n(hud_obj_api[10], MR_FP_DTOR, (int)sizeof(MR_FP_DTOR)))   b |= 1u << 17;
    if (fp_match_n(hud_obj_api[11], MR_FP_GET, (int)sizeof(MR_FP_GET)))     b |= 1u << 18;
    if (fp_match_n(hud_obj_api[12], MR_FP_ADD, (int)sizeof(MR_FP_ADD)))     b |= 1u << 19;
    if (fp_match_n(hud_vu_api[16], MR_FP_CLONE, (int)sizeof(MR_FP_CLONE)))  b |= 1u << 20;
    if (fp_match_n(hud_vu_api[17], MR_FP_PINT, (int)sizeof(MR_FP_PINT)))    b |= 1u << 21;
    return b;
}

typedef int32_t (*ex_get0_t)(void);
typedef void *(*mr_ctor_t)(void *list, uint32_t n);
typedef void *(*mr_dtor_t)(void *list);
typedef const uint32_t *(*mr_find_t)(const void *list, uint32_t id, uint32_t type);
typedef uint32_t (*mr_gmi_t)(const char *model, int32_t group, void *list, const void *request);
typedef void *(*mr_inst_t)(void);
typedef const char *(*mr_name_t)(void *inst);
typedef void (*mr_add_t)(void *list, uint32_t id, void *param);
typedef void *(*mr_clone_t)(const void *src);

struct mr_list { uint32_t w[8]; };     /* ParamList is 0x14 bytes (libObj 4.04 ctor); Sony's getters give it 0x18 */

static char *ex_put(char *p, const char *t);

/* One line for one value, only when it changed (the caller decides), at most EX_LOG_MAX lines per ON. */
static void ex_log1(volatile struct hud_state *s, int changed, const char *tag, uint32_t v)
{
    if (!changed || s->ex_logs >= EX_LOG_MAX) return;
    s->ex_logs++;
    cs_log(HUD_LOG, tag, v);
}

/* Model name for a scan kind (expo_scan_slots.h), 0 when its part did not match 4.04. */
static const char *mr_model(volatile struct hud_state *s, uint32_t kind)
{
    uint32_t b = s->ex_fp;
    if (kind == 1u || kind == 2u) {
        uint32_t fn = kind == 1u ? 10u : 11u, need = (1u << 9) | (1u << fn);
        if ((b & need) != need) return (const char *)0;
        void *inst = ((mr_inst_t)hud_vu_api[9])();
        return inst ? ((mr_name_t)hud_vu_api[fn])(inst) : (const char *)0;
    }
    uint32_t k = kind == 0u ? 12u : kind == 3u ? 13u : kind == 4u ? 14u : kind == 5u ? 15u : 0u;
    return k && (b & (1u << k)) ? (const char *)(uintptr_t)hud_vu_api[k] : (const char *)0;
}

static uint32_t mr_open(struct mr_list *pl, const char *model, uint32_t group)
{
    for (volatile int i = 0; i < 8; i++) pl->w[i] = 0u;
    ((mr_ctor_t)hud_obj_api[9])(pl, 0u);
    return ((mr_gmi_t)hud_vu_api[8])(model, (int32_t)group, pl, (const void *)0) & 0xffu;
}

static void mr_close(struct mr_list *pl) { ((mr_dtor_t)hud_obj_api[10])(pl); }

static const uint32_t *mr_find(struct mr_list *pl, uint32_t id) { return ((mr_find_t)hud_obj_api[11])(pl, id, 1u); }

static const uint32_t *mr_find_t5(struct mr_list *pl, uint32_t id) { return ((mr_find_t)hud_obj_api[11])(pl, id, 5u); }

/* The list's element array (ParamList +0 -> {begin, end}), -1 when it does not look like one. */
static int mr_elems(struct mr_list *pl, const uint32_t **beg)
{
    const volatile uint32_t *c = (const volatile uint32_t *)(uintptr_t)pl->w[0];
    if (!c || ((uintptr_t)c & 3u)) return -1;
    uint32_t b = c[0], e = c[1];
    if (b < 0x1000u || (b & 3u) || e < b || ((e - b) & 3u) || e - b > 4u * MR_MAX) return -1;
    *beg = (const uint32_t *)(uintptr_t)b;
    return (int)((e - b) >> 2);
}

/* White balance from "@M00B" group 0x13. The first time per ON it also checks the element layout the scan walks:
 * the element Sony's own get() returns for id 0x138 must be in the array mr_elems() found. */
static void ex_wb_read(volatile struct hud_state *s, int first)
{
    volatile struct ex_scan *sc = SC;
    if ((s->ex_fp & MR_NEED) != MR_NEED) return;
    const char *m = mr_model(s, 0u);
    struct mr_list pl;
    int32_t mode = -1, t = 0;
    if (m && mr_open(&pl, m, 0x13u)) {
        const uint32_t *e = mr_find(&pl, 0x138u);
        if (e) mode = (int32_t)e[4];
        const uint32_t *f = mr_find(&pl, 0x141u);
        if (f) t = (int32_t)f[4];
        if (e && sc->walk == 0u) {
            const uint32_t *beg = (const uint32_t *)0;
            int n = mr_elems(&pl, &beg), hit = 0;
            for (int k = 0; k < n; k++) if (beg[k] == (uint32_t)(uintptr_t)e) hit = 1;
            sc->walk = hit ? 1u : 2u;
            cs_log(HUD_LOG, "hud_sc_walk", ((uint32_t)sc->walk << 16) | ((uint32_t)n & 0xffffu));
        }
    }
    if (m) mr_close(&pl);
    ex_log1(s, first || mode != s->ex_wb_mode || (uint32_t)t != s->ex_wb_t,
            "hud_exp_wb", ((uint32_t)mode << 16) | ((uint32_t)t & 0xffffu));
    s->ex_wb_mode = (int16_t)mode;
    s->ex_wb_t = (uint16_t)t;
    /* Picture profile: "model/CAMERA" group 0x4a id 0x275 (camera test c, 12-23: 0x0a -> 0 -> 8 -> 0x0a as the owner
     * set PP10 -> Off -> PP8 -> PP10; group 0x49 holds that profile's settings and changed with it). */
    const char *mc = (s->ex_fp & (1u << 15)) ? mr_model(s, 5u) : (const char *)0;
    int32_t pp = -1;
    if (mc && mr_open(&pl, mc, 0x4au)) {
        const uint32_t *e = mr_find(&pl, 0x275u);
        if (e) pp = (int32_t)e[4];
    }
    if (mc) mr_close(&pl);
    if (pp < -1 || pp > 0x7fff) pp = 0x7fff;
    ex_log1(s, first || pp != s->ex_pp, "hud_exp_pp", (uint32_t)pp);
    s->ex_pp = (int16_t)pp;
    /* Record setting: movie model group 0x0a (camera test e, 12-23): id 0x206 image size (0 HD, 4 4K), id 0x207 frame
     * rate (0 60p, 2 30p, 3 24p, 4 120p; Sony's own code tests 0x206 == 4 || 0x207 == 4 and 0x206 == 4 && 0x207 == 2),
     * id 0x200 bitrate class (0x0a 50M, 0x0e 100M; logged only). */
    const char *mm = mr_model(s, 1u);
    uint32_t rec = 0xffffffffu;
    if (mm && mr_open(&pl, mm, 0x0au)) {
        const uint32_t *a = mr_find(&pl, 0x206u), *f = mr_find(&pl, 0x207u), *q = mr_find(&pl, 0x200u);
        if (a && f) rec = ((a[4] & 0xffu) << 16) | ((f[4] & 0xffu) << 8) | (q ? (q[4] & 0xffu) : 0xffu);
    }
    if (mm) mr_close(&pl);
    ex_log1(s, first || rec != s->ex_rec, "hud_exp_rec", rec);
    s->ex_rec = rec;
}

/* Battery % the way Sony's battery icon reads it (ACT_IconBattery, viewUnified2 +0x5037d4..0x503a80):
 *   "model/POWER" group 0, no request list: id 0x100 == 2, ids 0x102 / 0x104 (bytes) non-zero, id 0x105 = battery
 *   index; then group 1 with a request list {0x107 = index}: id 0x108 == 1, id 0x10b == 2, id 0x10c = percent (its
 *   icon routine +0x503738 steps at 20 / 40-50 / 60-80 %). The request element is made the way Sony makes it (its
 *   clone helper allocates it, ParamList::add hands it to the list, the list's destructor deletes it). If the list
 *   does not take it, it is not ours to free: no more battery reads this ON, so at most one 20-byte element leaks. */
static void ex_bat_read(volatile struct hud_state *s, int first)
{
    if ((s->ex_fp & BAT_NEED) != BAT_NEED || s->ex_bat_bad) return;
    const char *pw = (const char *)(uintptr_t)hud_vu_api[14];
    struct mr_list l0, req, out;
    int32_t idx = -1, pct = -1;
    if (mr_open(&l0, pw, 0u)) {
        const uint32_t *src = mr_find(&l0, 0x100u), *b2 = mr_find_t5(&l0, 0x102u), *b4 = mr_find_t5(&l0, 0x104u);
        const uint32_t *ix = mr_find(&l0, 0x105u);
        if (src && src[4] == 2u && b2 && (b2[4] & 0xffu) && b4 && (b4[4] & 0xffu) && ix && ix[4] >= 1u && ix[4] <= 4u)
            idx = (int32_t)ix[4];
    }
    mr_close(&l0);
    if (idx > 0) {
        for (volatile int i = 0; i < 8; i++) req.w[i] = 0u;
        ((mr_ctor_t)hud_obj_api[9])(&req, 0u);
        uint32_t tmpl[5] = { 0u, 0u, 0u, 0u, (uint32_t)idx };   /* the clone reads only +0x10 */
        void *el = ((mr_clone_t)hud_vu_api[16])(tmpl);
        if (el) {
            ((mr_add_t)hud_obj_api[12])(&req, 0x107u, el);
            if (mr_find(&req, 0x107u) != (const uint32_t *)el) {
                s->ex_bat_bad = 1u;
                cs_log(HUD_LOG, "hud_exp_bbad", (uint32_t)idx);
            } else {
                for (volatile int i = 0; i < 8; i++) out.w[i] = 0u;
                ((mr_ctor_t)hud_obj_api[9])(&out, 0u);
                if (((mr_gmi_t)hud_vu_api[8])(pw, 1, &out, &req) & 0xffu) {
                    const uint32_t *v = mr_find(&out, 0x108u), *k = mr_find(&out, 0x10bu), *p = mr_find(&out, 0x10cu);
                    if (v && v[4] == 1u && k && k[4] == 2u && p && p[4] <= 100u) pct = (int32_t)p[4];
                }
                mr_close(&out);
            }
        }
        mr_close(&req);
    }
    uint32_t lv = ((uint32_t)(idx < 0 ? 0xffff : idx) << 16) | ((uint32_t)pct & 0xffffu);
    ex_log1(s, first || pct != s->ex_bat, "hud_exp_bat", lv);
    s->ex_bat = (int16_t)pct;
}

/* ---- settings scan (diagnostic) ---- */
struct ex_wr { int fd, n; char b[192]; };

static void ex_wr_flush(struct ex_wr *w)
{
    if (w->n && w->fd >= 0) cs_sc3(CS_NR_WRITE, w->fd, (long)w->b, w->n);
    w->n = 0;
}

static void ex_wr_c(struct ex_wr *w, char c)
{
    if (w->n >= (int)sizeof(w->b)) ex_wr_flush(w);
    w->b[w->n++] = c;
}

static void ex_wr_s(struct ex_wr *w, const char *t) { while (*t) ex_wr_c(w, *t++); }

static void ex_wr_x(struct ex_wr *w, uint32_t v, int nd)
{
    for (int sh = (nd - 1) * 4; sh >= 0; sh -= 4) {
        unsigned d = (v >> sh) & 0xfu;
        ex_wr_c(w, (char)(d < 10u ? '0' + d : 'a' + d - 10u));
    }
}

/* Opens the current scan file (the next one when this one is full); 0 when all EX_SC_FILES are used. */
static int ex_wr_open(volatile struct ex_scan *sc, struct ex_wr *w)
{
    if (sc->bytes >= EX_SC_FILE_MAX) { sc->file++; sc->bytes = 0u; }
    if (sc->file >= EX_SC_FILES) return 0;
    char path[40];
    char *p = ex_put(path, "/tmp_bt/mods/cinema_sc");
    *p++ = (char)('0' + sc->file);
    p = ex_put(p, ".log");
    *p = 0;
    w->n = 0;
    w->fd = (int)cs_sc3(CS_NR_OPEN, (long)path, CS_O_LOGAPPEND, 0644);
    return w->fd >= 0;
}

static void ex_wr_close(volatile struct ex_scan *sc, struct ex_wr *w, uint32_t bytes)
{
    ex_wr_flush(w);
    if (w->fd >= 0) cs_sc3(CS_NR_CLOSE, w->fd, 0, 0);
    sc->bytes += bytes;
}

static void ex_wr_name(struct ex_wr *w, const char *m)       /* a model name, printable characters only */
{
    if (!m) { ex_wr_s(w, "-"); return; }
    for (int i = 0; i < 15 && m[i]; i++) ex_wr_c(w, m[i] > 0x20 && m[i] < 0x7f ? m[i] : '.');
}

/* "scB13 n05 ok1 d0 t0001a2b3" then "scB13 0138/01 0000000e" per element (23 bytes each). d == 0xf: the muted
 * group's one line, "scB13 n05 ok1 df t0001a2b3 zz", no elements. */
static void ex_scan_dump(volatile struct ex_scan *sc, uint32_t kind, uint32_t grp, uint32_t ok, int n,
                         const uint32_t *beg, uint32_t d)
{
    struct ex_wr w;
    if (!ex_wr_open(sc, &w)) return;
    uint32_t bytes = 0u;
    char k = EX_SC_KIND[kind < 6u ? kind : 6u];
    ex_wr_s(&w, "sc"); ex_wr_c(&w, k); ex_wr_x(&w, grp, 2);
    ex_wr_s(&w, " n"); ex_wr_x(&w, (uint32_t)(n < 0 ? 0xff : n), 2);
    ex_wr_s(&w, " ok"); ex_wr_x(&w, ok | (n < 0 ? 2u : 0u), 1);
    ex_wr_s(&w, " d"); ex_wr_x(&w, d, 1);
    ex_wr_s(&w, " t"); ex_wr_x(&w, cs_now_ms(), 8);
    if (d == 0xfu) { ex_wr_s(&w, " zz"); n = 0; bytes += 3u; }
    ex_wr_c(&w, '\n');
    bytes += 30u;
    for (int i = 0; i < n; i++) {
        const uint32_t *el = (const uint32_t *)(uintptr_t)beg[i];
        if (!el || ((uintptr_t)el & 3u)) continue;
        ex_wr_s(&w, "sc"); ex_wr_c(&w, k); ex_wr_x(&w, grp, 2); ex_wr_c(&w, ' ');
        ex_wr_x(&w, el[2], 4); ex_wr_c(&w, '/'); ex_wr_x(&w, el[1], 2); ex_wr_c(&w, ' ');
        ex_wr_x(&w, el[4], 8); ex_wr_c(&w, '\n');
        bytes += 23u;
    }
    ex_wr_close(sc, &w, bytes);
}

static void ex_scan_slot(volatile struct hud_state *s, volatile struct ex_scan *sc, uint32_t i)
{
    uint32_t e = EX_SC_SLOT[i], kind = e >> 8, grp = e & 0xffu;
    const char *m = mr_model(s, kind);
    if (!m) return;
    struct mr_list pl;
    uint32_t ok = mr_open(&pl, m, grp);
    const uint32_t *beg = (const uint32_t *)0;
    int n = ok ? mr_elems(&pl, &beg) : 0;
    uint32_t h = 2166136261u ^ ok ^ ((uint32_t)n << 4);
    for (int k = 0; k < n; k++) {
        const uint32_t *el = (const uint32_t *)(uintptr_t)beg[k];
        if (!el || ((uintptr_t)el & 3u)) { h ^= 0x5a5a0000u; continue; }
        /* The change check uses what the value means (test d): type 5 is a byte, its other 3 bytes are leftover
         * memory; types 2, 3 and 6 held heap addresses that differ on every read. Dumps still write the raw word. */
        uint32_t ty = el[1], v = el[4];
        if (ty == 2u || ty == 3u || ty == 6u) v = 0u;
        else if (ty == 5u) v &= 0xffu;
        h = (h ^ el[2]) * 16777619u;
        h = (h ^ ty) * 16777619u;
        h = (h ^ v) * 16777619u;
    }
    uint32_t v = sc->dumps[i], d = v & 15u, run = (v >> 4) & 7u, muted = v & 0x80u;
    int seen = d != 0u || muted;                          /* written before this ON (first visit: d == 0) */
    if (seen) run = h != sc->hash[i] ? (run < 7u ? run + 1u : 7u) : 0u;
    if (!muted && seen && run >= EX_SC_NOISY) {
        muted = 0x80u;
        sc->pass_dumps++;
        ex_scan_dump(sc, kind, grp, ok, n, beg, 0xfu);
    } else if (!muted && (!seen || run) && d < EX_SC_DUMPS) {
        sc->pass_dumps++;
        ex_scan_dump(sc, kind, grp, ok, n, beg, d);
        d++;
    }
    sc->dumps[i] = (uint8_t)(muted | (run << 4) | d);
    sc->hash[i] = h;
    mr_close(&pl);
}

/* "== on" header with the two runtime model names, once per ON; "pass" line after each full pass. */
static void ex_scan_note(volatile struct hud_state *s, volatile struct ex_scan *sc, int pass_end)
{
    struct ex_wr w;
    if (!ex_wr_open(sc, &w)) return;
    if (pass_end) {
        ex_wr_s(&w, "pass "); ex_wr_x(&w, sc->pass, 4);
        ex_wr_s(&w, " ms "); ex_wr_x(&w, sc->max_ms, 4);
        ex_wr_s(&w, " dumped "); ex_wr_x(&w, sc->pass_dumps, 4);
        ex_wr_s(&w, " movie "); ex_wr_name(&w, mr_model(s, 1u));
        ex_wr_s(&w, " t"); ex_wr_x(&w, cs_now_ms(), 8);
    } else {
        ex_wr_s(&w, "== on fp "); ex_wr_x(&w, s->ex_fp, 8);
        ex_wr_s(&w, " movie "); ex_wr_name(&w, mr_model(s, 1u));
        ex_wr_s(&w, " still "); ex_wr_name(&w, mr_model(s, 2u));
    }
    ex_wr_c(&w, '\n');
    ex_wr_close(sc, &w, pass_end ? 60u : 60u);
}

static void ex_scan_step(volatile struct hud_state *s)
{
    volatile struct ex_scan *sc = SC;
    if (sc->walk != 1u || sc->file >= EX_SC_FILES || s->rec) return;
    if (!sc->named) { sc->named = 1u; ex_scan_note(s, sc, 0); }
    uint32_t t0 = cs_now_ms();
    if (sc->last_ms && t0 - sc->last_ms >= EX_SC_GAP_MS) {     /* back from a menu (or Playback): time mark */
        struct ex_wr w;
        if (ex_wr_open(sc, &w)) {
            ex_wr_s(&w, "gap "); ex_wr_x(&w, t0 - sc->last_ms > 0xffffu ? 0xffffu : t0 - sc->last_ms, 4);
            ex_wr_s(&w, " t"); ex_wr_x(&w, t0, 8);
            ex_wr_c(&w, '\n');
            ex_wr_close(sc, &w, 19u);
        }
    }
    for (uint32_t k = 0; k < EX_SC_PER_READ; k++) {
        uint32_t i = sc->cur;
        ex_scan_slot(s, sc, i);
        if (++i >= EX_SC_N) {
            i = 0u;
            ex_scan_note(s, sc, 1);
            sc->pass++;
            sc->max_ms = 0u;
            sc->pass_dumps = 0u;
        }
        sc->cur = (uint16_t)i;
        if (cs_now_ms() - t0 >= EX_SC_BUDGET_MS) break;
    }
    uint32_t ms = cs_now_ms() - t0;
    if (ms > sc->max_ms) sc->max_ms = (uint16_t)(ms > 0xffffu ? 0xffffu : ms);
    sc->last_ms = cs_now_ms() | 1u;
}

/* ON: a fresh scan pass (every group written once more); the scan files and their fill level are kept. */
static void ex_scan_on(void)
{
    volatile struct ex_scan *sc = SC;
    if (sc->magic != EX_SC_MAGIC) {
        for (uint32_t i = 0; i < sizeof(struct ex_scan); i++) ((volatile uint8_t *)sc)[i] = 0u;
        sc->magic = EX_SC_MAGIC;
    }
    for (uint32_t i = 0; i < EX_SC_N; i++) { sc->hash[i] = 0u; sc->dumps[i] = 0u; }
    sc->pass = 0u; sc->cur = 0u; sc->max_ms = 0u; sc->walk = 0u; sc->named = 0u; sc->pass_dumps = 0u; sc->last_ms = 0u;
}

/* Read every getter whose fingerprint matched (UI thread, inside postRender). Logs the raw values when they change. */
static void ex_read(volatile struct hud_state *s)
{
    uint32_t b = s->ex_fp;
    int32_t v[9];
    for (volatile int i = 0; i < 9; i++) v[i] = 0;          /* no memset in a freestanding mod */
    if (b & (1u << 1)) v[0] = ((ex_get0_t)hud_vu_api[1])();
    if (b & (1u << 2)) v[1] = ((ex_get0_t)hud_vu_api[2])();
    if (b & (1u << 3)) v[2] = ((ex_get0_t)hud_vu_api[3])();
    if ((b & (1u << 4)) && (b & (1u << 3))) v[3] = ((int32_t (*)(int32_t))hud_vu_api[4])(v[2]);
    if (b & (1u << 5)) {
        int32_t a = 0, c = 0, d = 0;
        if (((int32_t (*)(void *, int32_t *, int32_t *, int32_t *))hud_vu_api[5])((void *)0, &a, &c, &d)) {
            v[4] = a; v[5] = c; v[6] = d;
        }
    }
    if (b & (1u << 6)) v[7] = ((ex_get0_t)hud_vu_api[6])();
    if (b & (1u << 7)) v[8] = ((ex_get0_t)hud_vu_api[7])();
    uint32_t n = s->ex_pn++;
    int first = n == 0u;                                    /* first read since ON: log everything once */
    /* One line per value that changed since the last read (12-23: five lines per change filled the 400 too early). */
    ex_log1(s, first || v[0] != s->ex_ss_num || v[1] != s->ex_ss_den,
            "hud_exp_ss", ((uint32_t)v[0] << 16) | ((uint32_t)v[1] & 0xffffu));
    ex_log1(s, first || v[2] != s->ex_iso_code || v[3] != s->ex_iso,
            "hud_exp_iso", ((uint32_t)v[2] << 16) | ((uint32_t)v[3] & 0xffffu));
    ex_log1(s, first || v[4] != s->ex_ap[0] || v[5] != s->ex_ap[1],
            "hud_exp_ap", ((uint32_t)v[4] << 16) | ((uint32_t)v[5] & 0xffffu));
    ex_log1(s, first || v[6] != s->ex_ap[2], "hud_exp_ap3", (uint32_t)v[6]);
    ex_log1(s, first || v[7] != s->ex_ev || v[8] != s->ex_ev_step,
            "hud_exp_ev", ((uint32_t)v[7] << 16) | ((uint32_t)v[8] & 0xffffu));
    s->ex_ss_num = v[0]; s->ex_ss_den = v[1];
    s->ex_iso_code = v[2]; s->ex_iso = v[3];
    s->ex_ap[0] = v[4]; s->ex_ap[1] = v[5]; s->ex_ap[2] = v[6];
    s->ex_ev = v[7]; s->ex_ev_step = v[8];
    if (n % EX_WB_N == 0u) ex_wb_read(s, first);
    if (n % EX_BAT_N == 0u) ex_bat_read(s, first);
    ex_scan_step(s);
}

/* ---- text ---- */
static char *ex_put(char *p, const char *t) { while (*t) *p++ = *t++; return p; }

static char *ex_num(char *p, uint32_t n)
{
    char tmp[10];
    int k = 0;
    do { tmp[k++] = (char)('0' + n % 10u); n /= 10u; } while (n && k < 10);
    while (k) *p++ = tmp[--k];
    return p;
}

static char *ex_tenths(char *p, uint32_t t10)            /* "12", "1.5" or "0.8" from tenths */
{
    p = ex_num(p, t10 / 10u);
    if (t10 % 10u) { *p++ = '.'; *p++ = (char)('0' + t10 % 10u); }
    return p;
}

static char *ex_fmt_shutter(char *p, int32_t n, int32_t d)
{
    if (n <= 0 || d <= 0) return ex_put(p, "--");
    if (n == 1 && d > 1) {                                /* 1/50, 1/8000 */
        p = ex_put(p, "1/");
        return ex_num(p, (uint32_t)d);
    }
    uint32_t t10 = ((uint32_t)n * 10u + (uint32_t)d / 2u) / (uint32_t)d;   /* Sony's seconds: 0.8", 1", 30" */
    p = ex_tenths(p, t10);
    *p++ = '"';
    return p;
}

static char *ex_fmt_iris(char *p, int32_t v)              /* F x 100 (to confirm) */
{
    p = ex_put(p, "F");
    if (v <= 0 || v > 99900) return ex_put(p, "--");
    if (v < 1000) return ex_tenths(p, ((uint32_t)v + 5u) / 10u);
    return ex_num(p, ((uint32_t)v + 50u) / 100u);
}

static char *ex_fmt_iso(char *p, int32_t code, int32_t iso)
{
    p = ex_put(p, "ISO ");
    if (code == 0 || code == 0x3a) return ex_put(p, "AUTO");
    if (iso <= 0) return ex_put(p, "--");
    return ex_num(p, (uint32_t)iso);
}

static char *ex_fmt_ev(char *p, int32_t b)                /* 1/3 EV steps (camera 12-23: step 2, +-6 at +-2.0) */
{
    if (b == 0) return ex_put(p, "0.0");
    uint32_t a = (uint32_t)(b < 0 ? -b : b);
    uint32_t e10 = (a * 10u + 1u) / 3u;
    *p++ = b < 0 ? '-' : '+';
    p = ex_num(p, e10 / 10u);
    *p++ = '.';
    *p++ = (char)('0' + e10 % 10u);
    return p;
}

/* White balance label from Sony's mode code ("@M00B" 0x13 id 0x138) as WrapperWhiteBalance::getWhiteBalance maps it:
 * codes 1, 2, 4, 3, 9, 8, 5, 6, 7, 0x0a, 0x12 are its first 11 values in order, read here as the menu order AWB,
 * Daylight, Shade, Cloudy, Incandescent, Fluor. Warm White (-1), Cool White (0), Day White (+1), Daylight (+2), Flash,
 * Underwater Auto (to confirm on the camera: test c logs the raw code); 0x0e = C.Temp./Filter (id 0x141 x 100 K);
 * 0x0b..0x0d = Custom 1..3. */
static const char EX_WB_TXT[] = "AWB\0DAY\0SHADE\0CLOUD\0TUNG\0FL-1\0FL0\0FL+1\0FL+2\0FLASH\0UW";
static const uint8_t EX_WB_RAW[11] = { 0x01, 0x02, 0x04, 0x03, 0x09, 0x08, 0x05, 0x06, 0x07, 0x0a, 0x12 };

static char *ex_fmt_wb(char *p, int32_t mode, uint32_t t)
{
    if (mode == 0x0e) {
        if (t == 0u || t > 999u) return ex_put(p, "K--");
        p = ex_num(p, t * 100u);
        *p++ = 'K';
        return p;
    }
    if (mode >= 0x0b && mode <= 0x0d) { *p++ = 'C'; *p++ = (char)('1' + mode - 0x0b); return p; }
    const char *q = EX_WB_TXT;
    for (int i = 0; i < 11; i++) {
        if (EX_WB_RAW[i] == mode) return ex_put(p, q);
        while (*q) q++;
        q++;
    }
    return ex_put(p, "WB--");
}

/* "PP OFF", "PP1".."PP10", "PP--" for any other value. */
static char *ex_fmt_pp(char *p, int32_t pp)
{
    if (pp == 0) return ex_put(p, "PP OFF");
    if (pp < 1 || pp > 10) return ex_put(p, "PP--");
    p = ex_put(p, "PP");
    return ex_num(p, (uint32_t)pp);
}

/* "HD 24P", "4K 30P", "HD 120P" from ex_rec; "--" for a value not seen on the camera. */
static char *ex_fmt_rec(char *p, uint32_t rec)
{
    static const char FR[5][5] = { "60P", "60I", "30P", "24P", "120P" };   /* chars, not pointers: no relocation */
    uint32_t a = (rec >> 16) & 0xffu, f = (rec >> 8) & 0xffu;
    *p++ = a == 0u ? 'H' : a == 4u ? '4' : '-';
    *p++ = a == 0u ? 'D' : a == 4u ? 'K' : '-';
    *p++ = ' ';
    return ex_put(p, f < 5u ? FR[f] : "--");
}

static int ex_wb_on(volatile const struct hud_state *s)
{
    return (s->ex_fp & MR_NEED) == MR_NEED && (s->ex_fp & (1u << 12)) && s->ex_wb_mode >= 0;
}

/* The line drawn: "<shutter>  *  <iris>  *  ISO <n>  *  <ev>  *  <wb>" ('*' = grey middle dot). Picture profile is
 * read and logged (hud_exp_pp) but not drawn here: in the owner's design H it belongs in the top bar, with the
 * recording format and battery (still to be found). */
static int ex_build(volatile const struct hud_state *s, char *buf)
{
    char *p = buf;
    uint32_t b = s->ex_fp;
    p = ex_fmt_shutter(p, s->ex_ss_num, s->ex_ss_den);
    p = ex_put(p, "  *  ");
    p = (b & (1u << 5)) ? ex_fmt_iris(p, s->ex_ap[0]) : ex_put(p, "F--");
    p = ex_put(p, "  *  ");
    p = ex_fmt_iso(p, s->ex_iso_code, s->ex_iso);
    if (b & (1u << 6)) { p = ex_put(p, "  *  "); p = ex_fmt_ev(p, s->ex_ev); }
    if (ex_wb_on(s)) { p = ex_put(p, "  *  "); p = ex_fmt_wb(p, s->ex_wb_mode, s->ex_wb_t); }
    *p = 0;
    return (int)(p - buf);
}

static int ex_idx(char c)
{
    for (int i = 0; i < EXF_N; i++) if (EXF_CHARS[i] == c) return i;
    return -1;
}

/* Font: big = 0 -> 14 px (EXF14_*), 1 -> 16 px (EXF16_*), 2 -> 12 px (EXF12_*, the top bar). */
static int ex_text_w(const char *t, int big)
{
    const uint8_t *adv = big == 2 ? EXF12_ADV : big ? EXF16_ADV : EXF14_ADV;
    int w = 0, last = 0;
    for (; *t; t++) { int i = ex_idx(*t); if (i >= 0) { last = adv[i]; w += last; } }
    return last && w > 3 ? w - 3 : w;                       /* the last glyph's trailing gap is about 3 px */
}

/* Draw text with its top-left at (x, y); returns the number of rectangles. */
static int ex_draw_text(void *canvas, int x, int y, const char *t, int big,
                        const hud_gpu_color_t *fg, const hud_gpu_color_t *dot)
{
    const uint8_t *adv = big == 2 ? EXF12_ADV : big ? EXF16_ADV : EXF14_ADV;
    const uint16_t *off = big == 2 ? EXF12_OFF : big ? EXF16_OFF : EXF14_OFF;
    const int8_t *rect = big == 2 ? EXF12_RECT : big ? EXF16_RECT : EXF14_RECT;
    int n = 0;
    for (; *t; t++) {
        int i = ex_idx(*t);
        if (i < 0) continue;
        const hud_gpu_color_t *c = *t == '*' ? dot : fg;
        for (int r = off[i]; r < off[i + 1]; r++) {
            const int8_t *q = &rect[r * 4];
            gpu_fill_rect(canvas, x + q[0], y + q[1], q[2], q[3], c);
            n++;
        }
        x += adv[i];
    }
    return n;
}

/* Strip rows: from the bottom of the picture to the bottom of the screen (16:9 and Open Gate: 420; Open Gate LV Top:
 * 428; LV Desqueeze centred: 454), at least EX_MIN_H rows. */
static int ex_strip_y(int og)
{
    int y = cg_pic_y(og) + cg_pic_h(og);
    return y > CD_H - EX_MIN_H ? CD_H - EX_MIN_H : y;
}

static const hud_gpu_color_t EX_BLACK = { 0x00u, 0x00u, 0x00u, 0xffu };
static const hud_gpu_color_t EX_WHITE = { 0xecu, 0xecu, 0xecu, 0xffu };
static const hud_gpu_color_t EX_GREY = { 0x8cu, 0x8cu, 0x8cu, 0xffu };
static const hud_gpu_color_t EX_DIM = { 0x3au, 0x3au, 0x3au, 0xffu };
static const hud_gpu_color_t EX_AMBER = { 0xffu, 0xb2u, 0x28u, 0xffu };

/* Layout H "EV scale" in a strip of h >= 52 rows at y0: "1/50  F2.8" left, "ISO 800  AWB" right (16 px), between them
 * a -2..+2 EV scale (45 px per EV, ticks every 1/3 EV) with an amber marker and the value above it. -2..+2 is the
 * movie-mode range: Sony's own movie code stops exposure comp at +-6 thirds, and on the camera (12-23) the dial's
 * +-3 read back as +-2.0. */
static int ex_draw_scale(void *canvas, volatile const struct hud_state *s, int y0, int h)
{
    char a[24], c[16], r[24], l[16], w[16];
    *ex_fmt_shutter(a, s->ex_ss_num, s->ex_ss_den) = 0;
    *((s->ex_fp & (1u << 5)) ? ex_fmt_iris(c, s->ex_ap[0]) : ex_put(c, "F--")) = 0;
    *ex_fmt_iso(r, s->ex_iso_code, s->ex_iso) = 0;
    int b = (h - EX_SCALE_H) / 2, n = 0;
    int yv = y0 + b + 22, ly = y0 + b + 30, cx = CD_W / 2, xr = CD_W - 18;
    n += ex_draw_text(canvas, 18, yv, a, 1, &EX_WHITE, &EX_GREY);
    n += ex_draw_text(canvas, 18 + ex_text_w(a, 1) + 20, yv, c, 1, &EX_WHITE, &EX_GREY);
    if (ex_wb_on(s)) {                                     /* white balance at the right edge, ISO left of it */
        *ex_fmt_wb(w, s->ex_wb_mode, s->ex_wb_t) = 0;
        xr -= ex_text_w(w, 1);
        n += ex_draw_text(canvas, xr, yv, w, 1, &EX_WHITE, &EX_GREY);
        xr -= 20;
    }
    n += ex_draw_text(canvas, xr - ex_text_w(r, 1), yv, r, 1, &EX_WHITE, &EX_GREY);
    gpu_fill_rect(canvas, cx - 90, ly, 181, 1, &EX_GREY);
    n++;
    for (int k = -EX_EV_MAX; k <= EX_EV_MAX; k++) {
        if (k % 3 == 0) gpu_fill_rect(canvas, cx + EX_EV_PX * k, ly - 5, 1, 11, k ? &EX_GREY : &EX_WHITE);
        else            gpu_fill_rect(canvas, cx + EX_EV_PX * k, ly - 2, 1, 5, &EX_DIM);
        n++;
    }
    gpu_fill_rect(canvas, cx - 90 - 12, ly, 5, 1, &EX_GREY);          /* '-' and '+' at the ends */
    gpu_fill_rect(canvas, cx + 90 + 7, ly, 5, 1, &EX_GREY);
    gpu_fill_rect(canvas, cx + 90 + 9, ly - 2, 1, 5, &EX_GREY);
    n += 3;
    if (s->ex_fp & (1u << 6)) {
        int e = s->ex_ev < -EX_EV_MAX ? -EX_EV_MAX : s->ex_ev > EX_EV_MAX ? EX_EV_MAX : (int)s->ex_ev;
        int mx = cx + EX_EV_PX * e;
        for (int i = 0; i < 5; i++) gpu_fill_rect(canvas, mx - i, ly + 8 + i, 2 * i + 1, 1, &EX_AMBER);
        *ex_fmt_ev(l, s->ex_ev) = 0;
        n += 5 + ex_draw_text(canvas, mx - ex_text_w(l, 0) / 2, y0 + b + 4, l, 0, &EX_AMBER, &EX_AMBER);
    }
    return n;
}

/* Design H top bar, 12 px grey: "HD 24P" left; "PP8", a battery outline filled to the level and "72%" right. Drawn
 * only while the battery % reads (ex_bat >= 0).
 *  - band above the picture (16:9 video rows 0..59, Open Gate Centred rows 0..25): black, covers Sony's top icons;
 *  - Open Gate Top (picture from row 0): a row inside the 52-row strip, above the values (owner's pick "Top A"). */
/* "0:00:00" (hours capped at 9). */
static char *ex_fmt_hms(char *p, uint32_t sec)
{
    uint32_t h = sec / 3600u, m = sec / 60u % 60u, x = sec % 60u;
    *p++ = (char)('0' + (h > 9u ? 9u : h));
    *p++ = ':';
    *p++ = (char)('0' + m / 10u);
    *p++ = (char)('0' + m % 10u);
    *p++ = ':';
    *p++ = (char)('0' + x / 10u);
    *p++ = (char)('0' + x % 10u);
    return p;
}

static const hud_gpu_color_t EX_RED = { 0xe8u, 0x2cu, 0x2cu, 0xffu };

/* The timer, 12 px, at x (x < 0: centred on the screen); text top at y. Returns the number of rectangles. */
static int ex_draw_timer(void *canvas, int x, int y)
{
    volatile struct tm_state *tm = TM;
    char t[16], *p = t;
    uint32_t now = cs_now_ms(), rec = tm->t0 != 0u;
    uint32_t sec = rec ? (now - tm->t0) / 1000u : 0u;
    if (!rec) p = ex_put(p, "STBY ");
    *ex_fmt_hms(p, sec) = 0;
    int w = ex_text_w(t, 2) + (rec ? 8 + 5 : 0), n = 0;
    if (x < 0) x = CD_W / 2 - w / 2;
    if (rec) {
        gpu_fill_rect(canvas, x + 2, y + 2, 4, 1, &EX_RED);     /* an 8 x 8 dot */
        gpu_fill_rect(canvas, x + 1, y + 3, 6, 1, &EX_RED);
        gpu_fill_rect(canvas, x, y + 4, 8, 4, &EX_RED);
        gpu_fill_rect(canvas, x + 1, y + 8, 6, 1, &EX_RED);
        gpu_fill_rect(canvas, x + 2, y + 9, 4, 1, &EX_RED);
        n = 5;
        x += 8 + 5;
        if (tm->last_ms && now - tm->last_ms > tm->gap_max) tm->gap_max = now - tm->last_ms;
        tm->last_ms = now ? now : 1u;
        tm->draws++;
        tm->drawn = sec + 1u;
        RH->tvis = 1u;
    }
    return n + ex_draw_text(canvas, x, y, t, 2, rec ? &EX_WHITE : &EX_GREY, &EX_DIM);
}

static int ex_top_on(volatile const struct hud_state *s)
{
    if (s->ex_bat < 0) return 0;
    int og = (int)s->og;
    return cg_pic_y(og) >= EX_TOP_MIN || CD_H - ex_strip_y(og) >= EX_SCALE_H;
}

static int ex_draw_top(void *canvas, volatile const struct hud_state *s)
{
    char l[16], r[12], q[8];
    int py = cg_pic_y((int)s->og), n = 1, y, xl, xr;
    if (py >= EX_TOP_MIN) {
        y = (py - 12) / 2 + 2;
        xl = 16;
        xr = CD_W - 16;
        gpu_fill_rect(canvas, 0, 0, CD_W, py, &EX_BLACK);
    } else {                                   /* in the strip (already black), lined up with shutter and WB */
        y = ex_strip_y((int)s->og) + 4;
        xl = 20;
        xr = CD_W - 18;
        n = 0;
    }
    *ex_fmt_rec(l, s->ex_rec) = 0;
    n += ex_draw_text(canvas, xl, y, l, 2, &EX_GREY, &EX_DIM);
    if (CFG(CFG_SONY) == 1u)                   /* h8: with Show, Sony's own STBY / timer is on screen */
        n += ex_draw_timer(canvas, py >= EX_TOP_MIN ? -1 : xl + ex_text_w(l, 2) + 16, y);   /* band: centred; strip: after */
    *ex_put(ex_num(q, (uint32_t)s->ex_bat), "%") = 0;
    int xq = xr - ex_text_w(q, 2), xb = xq - 6 - 24;
    n += ex_draw_text(canvas, xq, y, q, 2, &EX_GREY, &EX_DIM);
    gpu_fill_rect(canvas, xb, y, 22, 1, &EX_GREY);              /* battery outline 22 x 11 with its nub */
    gpu_fill_rect(canvas, xb, y + 10, 22, 1, &EX_GREY);
    gpu_fill_rect(canvas, xb, y, 1, 11, &EX_GREY);
    gpu_fill_rect(canvas, xb + 21, y, 1, 11, &EX_GREY);
    gpu_fill_rect(canvas, xb + 22, y + 3, 2, 5, &EX_GREY);
    int lv = (18 * (int)s->ex_bat + 50) / 100;
    gpu_fill_rect(canvas, xb + 2, y + 2, lv < 1 ? 1 : lv, 7, &EX_GREY);
    n += 6;
    if (s->ex_pp >= 0) {
        *ex_fmt_pp(r, s->ex_pp) = 0;
        n += ex_draw_text(canvas, xb - 22 - ex_text_w(r, 2), y, r, 2, &EX_GREY, &EX_DIM);
    }
    return n;
}

static void ex_draw(void *canvas, volatile struct hud_state *s)
{
    uint32_t t0 = cs_now_ms();
    int y0 = ex_strip_y((int)s->og), h = CD_H - y0, n = 1;
    gpu_fill_rect(canvas, 0, y0, CD_W, h, &EX_BLACK);
    if (h >= EX_SCALE_H) {
        n += ex_draw_scale(canvas, s, y0, h);
    } else {
        char line[80];
        ex_build(s, line);
        n += ex_draw_text(canvas, CD_W / 2 - ex_text_w(line, 0) / 2, y0 + (h - 14) / 2, line, 0, &EX_WHITE, &EX_GREY);
    }
    if (ex_top_on(s)) n += ex_draw_top(canvas, s);
    uint32_t ms = cs_now_ms() - t0;
    s->ex_rects = (uint16_t)n;
    if (ms > s->ex_max_ms) s->ex_max_ms = (uint16_t)(ms > 0xffffu ? 0xffffu : ms);
    s->ex_draws++;
    s->ex_shown = 1u;
}
