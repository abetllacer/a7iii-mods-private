/* false_color.c -> FalseColor.mod ("False Color"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2 toggle + SMNU submenu,
 * 0 hooks, 0 threads; a 10 Hz watcher in the shared PRH1 postRender hub (slot 5). EXPERIMENTAL (cinema-update).
 *
 * While ON, the rear LCD shows a black-and-white picture with exposure bands in colour, and (option) a 0-100 IRE
 * legend bar drawn in Sony's GPU frame like the Cinema HUD. Display-only: the mod changes
 * Sony's own stored copies of the LCD panel colour data in RTOS RAM (what the display processor's panel pipe is loaded
 * from), never the recorded picture, the HDMI output (the HDMI line pipe has no such table) or the viewfinder (its
 * values come from other data: none of its run-2 readings matched these).
 *
 * Firmware facts (av-cam.bin 4.04 offline trace + LV Probe camera runs 2026-12-19, see src/lv_probe/README.md):
 *   - 0x63a7f290 programs, for the active monitor-LUT mode 0..4 (word 0x6439c594):
 *       a 3 x 33-knot table: loader 0x63d7d1e4, getters 0x63a68f8c..0x63a69150 (ch0 at +0, ch1 at +0x50, ch2 at +0xa0)
 *         -> panel registers 0xF3445400/450/4A0;
 *       the chroma corrector: programmer 0x63a7ee38, getters 0x63a68368..0x63a68568 (struct +4..+0x13: 8 gains, 0x40 =
 *         1.0, then 8 cross terms, 0 = none; Sony's own fallback is exactly that) -> 0xF344512C..0xF3445138 (bytes
 *         packed big-endian; the programmer adds a display-setting offset to the 8 gains only, 0x63d7d088).
 *     Camera run 2: in every LCD reading (modes 0, 1, 2) both the table and the chroma registers equalled the stored
 *     data of the active mode.
 *   - The chroma corrector works on Y/Cb/Cr before the RGB stage, so all-zero gains and cross terms give R = G = B = Y
 *     into the table: exact luma, whatever matrix the pipe uses. The matrices stay untouched.
 *   - Table channel order c0 = G, c1 = B, c2 = R. Knot k is input k*64 and 1024 is white (1/16 of the range per knot).
 *   - These are the display module's private copies, read from the settings store (read service 0x635e39c4). Nothing
 *     writes this area back to the store, so the change lives in RAM only: OFF, or a battery pull, brings Sony's back.
 *   - Camera test 1 (2026-12-19, fc_cfg_done 01c20000): every display switch re-reads ALL of them from the store and
 *     programs the panel in the same step (VPH task 0x63d7fb76 -> init 0x63d7f9d8 -> 0x63a55c44: fill 0x63a5fe38, then
 *     loader). So RAM writes alone never reach the LCD: the v1 mod's tables were wiped before the LCD used them.
 *   - How Sony applies a Gamma Disp. Assist change without that re-read: vph_set_monitor_lut 0x63a53180 stores the mode
 *     at 0x64394a24+0x448 and 1 at +0x444 (pending block, 0x4a4 bytes); 0x63728d04(0) -> 0x63728c74 -> commit
 *     0x63a53028 sends the block to the VPH task (msg 0x6605d9) and clears the flags (0x63d7992c); if the commit has to
 *     wait it sets 0x64653192 = 1 and 0x63728ce4 retries it later. The VPH task receives it into 0x643991d8 (0x63a555a4)
 *     and the consumer (0x63a54e9c: +0x444 == 1 -> +0x444/+0x448 to r4+0xc20) calls 0x63a7f290, which reprograms the
 *     panel from these RAM copies.
 *
 * ON:  fingerprint of the 14 code ranges below in RTOS RAM, both valid flags set, every matrix 1 identity, chroma gains
 *      stock and every table sane; then a backup of all 5 modes in our bss, the chroma bytes zeroed and the palette in
 *      the tables (grey knots keep Sony's curve of that mode); every write is read back and any mismatch restores all.
 * TICK (every 100 ms in Sony's render thread): (1) every entry Sony re-read (holds its original again) gets our value
 *      back; (2) if the panel's own chroma registers show Sony's stock LCD values for the active mode on two ticks in a
 *      row, 150 ms after the last re-apply: "re-apply" Sony's current Gamma Disp. Assist mode exactly as its own setter
 *      does (+0x448 = the active mode, +0x444 = 1, only if no change of Sony's is already waiting) and ask for the
 *      commit through Sony's retry flag (0x64653192 = 1). Sony then reprograms the LCD from RAM. Never while the panel
 *      shows anything else (viewfinder, transition); at most one in flight, 100 per session, 3 without effect.
 * OFF: watcher out first (hub slot cleared + drain), then every entry that still holds one of our values gets Sony's
 *      original back, and re-applies (up to 3, each checked on the panel) put Sony's picture back on the LCD at once.
 * CFG: palette change while ON rewrites the entries that hold our values (or Sony's original) and re-applies.
 * Logs: /tmp_bt/mods/false_color.log.
 */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"
#include "../cinema_common/cinema_pr_hub.h"

#define FC_LOG       "/tmp_bt/mods/false_color.log"
#define FC_MAGIC     0x32434646u   /* "FFC2" */
#define CS_NR_MUNMAP 91

#define FC_NMODE     5u
#define FC_NCH       3u
#define FC_NK        33u
#define FC_NM1       9u
#define FC_NYC       16u
#define FC_NGAIN     8u
#define FC_NPAL      4u
#define FC_CH_STEP   0x50u
#define FC_M1_OFF    0x2au         /* matrix 1 (read-only layout check) */
#define FC_YC_OFF    0x04u         /* chroma corrector: 8 gains then 8 cross terms */

#define FC_WIN_PA    0x0462b000u   /* RW window that holds every table and matrix struct below */
#define FC_WIN_LEN   0x8000u
#define FC_FLAG_PG   0x0468b000u
#define FC_FLAG_G    0xc88u        /* byte 0x6468bc88: stored tables valid (all modes) */
#define FC_FLAG_OFF  0x586u        /* byte 0x6468b586: Off-mode tables valid */
#define FC_MODE_PG   0x0439c000u
#define FC_MODE_OFF  0x594u        /* word 0x6439c594: active monitor-LUT mode */
#define FC_VST_PG    0x0439a000u
#define FC_VST_OFF   0x500u        /* word 0x6439a500: display (VPH) state, log only */
#define FC_PEND_PG   0x04394000u   /* Sony's pending display-command block 0x64394a24 (0x4a4 bytes) */
#define FC_PEND_FLAG 0xe68u        /* +0x444 byte: monitor-LUT change waiting */
#define FC_PEND_ID   0xe6cu        /* +0x448 word: monitor-LUT mode */
#define FC_DEF_PG    0x04653000u
#define FC_DEF_OFF   0x192u        /* byte 0x64653192: commit-again flag, polled by 0x63728ce4 */
#define FC_PANEL_PG  0xF3445000u   /* panel pipe registers, mapped read-only */
#define FC_PANEL_YC  0x12cu        /* chroma corrector 0xF344512C..0xF3445138: gains, gains, cross, cross */
#define FC_PANEL_M2  0x340u        /* last matrix, first word (log only) */
#define FC_APP_PG    0x04399000u   /* VPH apply context 0x643984d0: +0xc20 byte = monitor-LUT change to apply, +0xc24 mode */
#define FC_APP_FLAG  0x0f0u        /* (log only, read by the apply step 0x63a5415a) */
#define FC_OFF_TRIES 3u            /* OFF: requests to put Sony's picture back before giving up */
#define FC_ON_TRIES  2u            /* ON / palette change: direct requests before leaving it to the watcher */

#define PR_HUB_SLOT_FC 5u          /* shared PRH1 hub: 0 HUD, 1 Recipe Lab, 2 FS3D, 3 AC, 4 LV Probe, 5 False Color */
#define FC_TICK_MS   100u
#define FC_SETTLE_MS 150u          /* no re-apply for this long before asking Sony to reprogram */
#define FC_WAIT_MS   3000u         /* a request Sony has not taken by then counts as without effect */
#define FC_MAX_KICK  100u
#define FC_MAX_NOEFF 3u            /* per display episode: then wait for Sony's next display set-up (re-read) */
#define FC_EFFECT_MS 1500u         /* after Sony took a request, give its display task this long to apply it */
#define FC_BACKOFF_MS 1500u        /* wait before the next request after one without effect, doubled each time */
#define FC_LATCH_FLAG 0x61cu       /* (log only) VPH copy of the received block 0x643991d8: +0x444 flag, +0x448 mode */
#define FC_MAX_TLOG  160u          /* log lines from the watcher per session */

#define FC_HW_OTHER  0u            /* panel shows something else: viewfinder, transition, unknown */
#define FC_HW_STOCK  1u            /* panel shows Sony's stock LCD chroma for the active mode */
#define FC_HW_OURS   2u            /* panel shows our all-zero chroma: false colour on screen */

/* Error codes (log "fc_err"). */
#define FC_E_FP      1u   /* firmware fingerprint mismatch */
#define FC_E_MAP     2u   /* /dev/mem map refused */
#define FC_E_FLAGS   3u   /* Sony's valid flags clear: the tables would not be used */
#define FC_E_MAT     4u   /* matrix 1 is not identity: unknown data, refuse */
#define FC_E_DIRTY   5u   /* chroma gains already zero (left by an earlier run): battery pull needed */
#define FC_E_TABLE   6u   /* a table is not a sane monotonic curve */
#define FC_E_RB      7u   /* a write did not read back: everything restored */
#define FC_E_YC      8u   /* some chroma gains zero, some not: unknown data, refuse */
#define FC_E_HUB     9u   /* render hub unavailable (unknown libObj or no GraphicsEngine): everything restored */

/* PA of mode m's table and matrix struct (av-cam VA - 0x60000000). Mode 0 = Gamma Disp. Assist off. */
static const uint32_t FC_RGB[FC_NMODE] = { 0x04632af4u, 0x0462e046u, 0x046329f4u, 0x0462fa1au, 0x0462bacau };
static const uint32_t FC_MAT[FC_NMODE] = { 0x046303b0u, 0x04630d50u, 0x046302ceu, 0x04631890u, 0x046309e6u };

/* Code the mod relies on, hashed in RTOS RAM: {PA, length, FNV-1a of the av-cam.bin 4.04 bytes}. */
#define FC_NFP 16u
static const uint32_t FC_FP[FC_NFP][3] = {
    { 0x03a68368u, 0x27cu, 0x77f5fa38u },   /* chroma getters, modes 0..4, with literal pools (struct +4..+0x13) */
    { 0x03a68f8cu, 0x230u, 0xa106585cu },   /* 3x33 table getters, modes 0..4, with literal pools */
    { 0x03a53180u, 0x058u, 0xc6a91ef9u },   /* vph_set_monitor_lut */
    { 0x03d7d1e4u, 0x040u, 0xce0d14b4u },   /* panel table loader (head) */
    { 0x03a7eca8u, 0x00cu, 0x633a0e72u },   /* active mode reader (0x6439c594) */
    { 0x03a7ee38u, 0x15cu, 0x68426e51u },   /* chroma programmer: gains + offset, cross terms copied */
    { 0x03d7d088u, 0x01au, 0xfea8e8b1u },   /* gain offset: clamp(gain + offset, 0, 255) */
    { 0x03a53028u, 0x094u, 0x9742d23bu },   /* commit: pending block -> VPH task (msg 0x6605d9), flags cleared */
    { 0x03728c74u, 0x090u, 0xafd0388eu },   /* commit scheduler + retry 0x63728ce4 (flag 0x64653192) + pools */
    { 0x03a54e9cu, 0x020u, 0x1b07577fu },   /* consumer: received +0x444 == 1 -> +0x444/+0x448 to r4+0xc20 */
    { 0x03a554a4u, 0x004u, 0x963ea414u },   /* consumer's pool word: received block 0x643991d8 */
    { 0x03a555a4u, 0x014u, 0x399afeefu },   /* VPH task: receive 0x4a4 bytes into 0x643991d8, then consumer */
    { 0x03a5c678u, 0x00cu, 0x251d7682u },   /* display state reader (0x6439a500) */
    { 0x03d7992cu, 0x09eu, 0x0d62e526u },   /* post-commit clear of the pending flags (incl. +0x444) */
    { 0x03a54156u, 0x016u, 0x5a745fcfu },   /* apply step: ctx+0xc20 == 1 -> 0x63a7f290(ctx+0xc24) */
    { 0x03a543ecu, 0x004u, 0xfc0e1c54u },   /* its pool word: apply context 0x643984d0 */
};

/* libObj.so (RLC1-relocated, false_color_api.S): [0] GraphicsEngine::sys_getInstance, [1] postRender (fingerprint) */
extern const uint32_t fc_obj_api[] __attribute__((visibility("hidden")));
/* Legend GPU calls (fc_obj_api[2..6]): first 16 bytes of each in libObj.so 4.04 (file offset = ref VA - 0x062c0000). */
static const uint8_t LEG_FP[5][16] = {
    { 0x02, 0x48, 0x80, 0xb5, 0x78, 0x44, 0x00, 0x68, 0x00, 0xaf, 0x80, 0xbd, 0xdc, 0x53, 0xce, 0x00 },   /* get_canvas */
    { 0x2d, 0xe9, 0xf0, 0x47, 0x86, 0xb0, 0x04, 0xaf, 0x99, 0x46, 0x04, 0x46, 0x0d, 0x46, 0x90, 0x46 },   /* set_scissor */
    { 0x90, 0xb5, 0x83, 0xb0, 0x04, 0x46, 0x00, 0xaf, 0xfb, 0xf7, 0x5e, 0xff, 0x5c, 0xb1, 0x22, 0x78 },   /* begin_scene */
    { 0x80, 0xb5, 0x00, 0xaf, 0xfb, 0xf7, 0x45, 0xff, 0x03, 0x68, 0x5b, 0x69, 0x98, 0x47, 0x80, 0xbd },   /* end_scene */
    { 0x2d, 0xe9, 0xf0, 0x41, 0x82, 0xb0, 0x0d, 0x46, 0x02, 0xaf, 0x04, 0x46, 0x90, 0xf8, 0x04, 0x14 },   /* fillRect */
};

/* On-screen legend (v2.7): a 0-100 IRE bar at the bottom of the picture (OSD 640x480; the movie picture is y 37-442),
 * drawn inside Sony's own GPU frame through postRender + fillRect like the Cinema HUD's steady red frame. Top to
 * bottom: a smooth colour gradient (for every pixel column, 1/4 IRE, the colour the LCD shows for that input level
 * with the active palette and Sony's curve of the active mode, blended between knots exactly like the panel
 * table), ticks every 10 IRE, numbers every 20. v2.7 drops v2.6's grey strip and 2-IRE blocks. The OSD plane is
 * RGBA4444 (16 shades per channel), so neighbouring columns whose colour rounds to the same 4-bit shade are merged
 * into one rectangle drawn with their average colour: the smoothest gradient the plane can show, at about the same
 * number of fillRect calls as v2.6 (each costs about 0.14 ms per Sony frame, camera test 6). The runs are worked
 * out once per palette / mode change, not per frame. Shown only while the LCD shows false colour, in movie mode,
 * with no Sony menu up. */
#define CFG_LEGEND     1u          /* submenu byte 1: 0 Off, 1 On, 2 Test patches (v2.8) */
#define FC_CANVAS_IN_SCENE 0x404u  /* canvas byte: 1 = Sony is inside a scene (Cinema HUD, verified) */
#define LEG_X0         120         /* x of 0 IRE; 4 px per IRE, so 100 IRE = x 520 */
#define LEG_BOX_X      100
#define LEG_BOX_Y      398
#define LEG_BOX_W      440
#define LEG_BOX_H      42
#define LEG_BAR_Y      401
#define LEG_BAR_H      15
#define LEG_W          400         /* 0-100 IRE */
#define LEG_T2_Y       419         /* Test: second patch row */
#define LEG_MAX_RUNS   128u        /* 4-bit runs: 75-95 per palette (offline estimate); 3-bit if ever more */
#define LEG_TICK_Y     416
#define LEG_NUM_Y      423         /* digits 8 x 14 px, 2 px strokes, 3 px apart */
#define LEG_SCAN_MS    500u        /* movie plane check (/proc/self/maps), as Cinema HUD */
#define OSD_HUD_RED    0xf00fu     /* Cinema HUD colours on the plane (cinema_draw.h): not Sony's */
#define OSD_HUD_YELLOW 0xfe0fu

static const uint8_t POSTRENDER_FP[16] = { 0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
                                           0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32 };

static const uint16_t FC_IDENT[FC_NM1] = { 0x200u, 0u, 0u, 0u, 0x200u, 0u, 0u, 0u, 0x200u };

/* Palette colours in channel order (G, B, R), 1024 = full scale. Index 0 = grey: keep Sony's curve of that mode. */
static const uint16_t FC_COL[27][3] = {
    {    0u,    0u,    0u },   /* 0 grey (unused) */
    {    0u,  820u,  560u },   /* 1 purple */
    {  300u, 1023u,    0u },   /* 2 blue */
    {  820u,   60u,   60u },   /* 3 green */
    {  470u,  760u, 1023u },   /* 4 pink */
    {  960u,    0u, 1000u },   /* 5 yellow */
    {  560u,    0u, 1023u },   /* 6 orange */
    {    0u,    0u, 1023u },   /* 7 red */
    {    0u,  700u,   80u },   /* 8 dark blue */
    {  750u, 1023u,  150u },   /* 9 light blue */
    {  700u,  600u,    0u },   /* 10 teal (unused) */
    /* Atomos (AtomOS 10 scale, colours sampled from the Ninja V manual's legend): flat bands like the Ninja */
    {  160u,  522u,  361u },   /* 11 purple */
    {  321u,  602u,    0u },   /* 12 dark blue */
    {  501u,  762u,    0u },   /* 13 blue */
    {  682u,  802u,  160u },   /* 14 light blue */
    {  257u,  257u,  257u },   /* 15 dark grey */
    {  722u,  281u,  201u },   /* 16 green */
    {  417u,  417u,  417u },   /* 17 grey */
    {  441u,  441u,  842u },   /* 18 pink */
    {  562u,  562u,  562u },   /* 19 light grey */
    {  802u,  522u,  802u },   /* 20 pale yellow */
    {  822u,  201u,  862u },   /* 21 yellow */
    {  481u,  160u,  883u },   /* 22 orange */
    {  180u,  180u,  862u },   /* 23 red */
    /* Skin: a wide, saturated pink -> peach -> orange zone so faces stand out */
    {  470u,  640u, 1000u },   /* 24 skin pink */
    {  640u,  360u, 1023u },   /* 25 skin peach */
    {  560u,   60u, 1023u },   /* 26 skin orange */
};

/* Colour index per knot, k = 0..32 (knot k = k x 6.25 % IRE; colours blend linearly between knots). */
static const uint8_t FC_PAL[FC_NPAL][FC_NK] = {
    /* Rec709: 0 % purple, 6 % blue, 37.5-43.75 % green (18 % grey), 56 % pink (skin), 94 % yellow, >= 100 % red */
    { 1, 2, 0, 0, 0, 0, 3, 3, 0, 4, 0, 0, 0, 0, 0, 5, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 },
    /* S-Log3: 0 % purple, 6 % blue (noise floor), 37.5-43.75 % green (18 % grey = 41 %), 50 % pink (+1 stop),
     * 81 % yellow, 87.5 % orange, >= 94 % red (the A7 III's S-Log3 clips near 91-94 %) */
    { 1, 2, 0, 0, 0, 0, 3, 3, 4, 0, 0, 0, 0, 5, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 },
    /* Atomos (Ninja V legend, read as linear 0-100 %): purple 0-7.5, dark blue 7.5-13, blue 13-19, light blue 19-27,
     * dark grey 27-43, green 43-47 (18 % grey), grey 47-52.5, pink 52.5-55.5 (skin), light grey 55.5-72.5,
     * pale yellow 72.5-78, yellow 78-86, orange 86-92, red >= 92. Knots sample each band at k x 6.25 %; pink sits on
     * the nearest knot (56.25 %). */
    { 11, 11, 12, 13, 14, 15, 15, 16, 17, 18, 19, 19, 20, 21, 22, 23,
      23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23 },
    /* Skin (camera test 5: Atomos's pink sits on one knot, so on the LCD it is a thin, faded line and faces rarely
     * show it). Knot k = (64k - 64) / 8.76 IRE (README): shadows and clipping as Atomos, green at 44 IRE (18 % grey),
     * then pink 51, peach 58, orange 66 IRE: faces at about 48-70 IRE turn pink (darker) to orange (brighter).
     * Highlights pale yellow 80, yellow 88-95 (no orange, so orange only means skin), red from 102 IRE. */
    { 11, 11, 12, 13, 14, 15, 15, 16, 24, 25, 26, 19, 20, 21, 21, 23,
      23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23, 23 },
};

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));

struct fc_state {
    uint32_t magic;
    uint32_t armed;       /* 1 = we hold a backup and the user wants false colour (cleared by a clean OFF) */
    uint32_t pal;         /* palette of the values we last wrote */
    uint32_t err;         /* last error code (0 = none) */
    uint32_t live;        /* 1 = the watcher may act (set last by ON/CFG, cleared first by OFF/CFG) */
    uint32_t gfxeng;
    uint32_t win, mode_va, vst_va, pend_va, def_va, pnl_va, app_va;   /* mappings, held while armed */
    uint32_t last_tick, due_ms, kick_ms, post_ms, force;
    uint32_t kicks, kick_ok, noeff, stable, hw_last, tlogs, ticks, reapply;
    uint32_t leg_ok, leg_want, leg_busy, osd_pa, osd_va, scan_ms, leg_frames, leg_ms_max;   /* on-screen legend */
    uint16_t orig_rgb[FC_NMODE][FC_NCH][FC_NK];
    uint8_t orig_yc[FC_NMODE][FC_NYC];
    uint32_t leg_key, leg_nrun;                       /* v2.7: gradient runs of palette / mode leg_key */
    struct { uint16_t x, w; uint32_t rgb; } leg_run[LEG_MAX_RUNS];
};

/* Submenu option bytes at __smod_bss + 0 (pack: --submenu-bss-off 0): [0] palette 0 Rec709, 1 S-Log3, 2 Atomos,
 * 3 Skin; [1] legend 0 Off, 1 On, 2 Test. */
#define STATE_OFF 8u
#define S ((volatile struct fc_state *)(__smod_bss + STATE_OFF))
#define CFG(i) (__smod_bss[(i)])
_Static_assert(STATE_OFF + sizeof(struct fc_state) <= 2560u, "bss: keep build_false_color.py BSS in sync");

static void fc_unmap(uint32_t va, uint32_t len)
{
    if (va) cs_sc3(CS_NR_MUNMAP, (long)va, (long)len, 0);
}

static inline volatile uint16_t *fc_rgb(uint32_t win, uint32_t m, uint32_t c, uint32_t k)
{
    return (volatile uint16_t *)(uintptr_t)(win + (FC_RGB[m] - FC_WIN_PA) + c * FC_CH_STEP + 2u * k);
}

static inline volatile uint16_t *fc_m1(uint32_t win, uint32_t m, uint32_t j)
{
    return (volatile uint16_t *)(uintptr_t)(win + (FC_MAT[m] - FC_WIN_PA) + FC_M1_OFF + 2u * j);
}

static inline volatile uint8_t *fc_yc(uint32_t win, uint32_t m, uint32_t j)
{
    return (volatile uint8_t *)(uintptr_t)(win + (FC_MAT[m] - FC_WIN_PA) + FC_YC_OFF + j);
}

static uint32_t fc_pal_now(void)
{
    uint32_t p = CFG(0);
    return p < FC_NPAL ? p : 0u;
}

/* Value palette p puts at (m, c, k). Every value is <= 1023, so it always fits the panel's 11 bits. */
static uint16_t fc_val(volatile struct fc_state *s, uint32_t p, uint32_t m, uint32_t c, uint32_t k)
{
    uint32_t ci = FC_PAL[p][k];
    return ci ? FC_COL[ci][c] : s->orig_rgb[m][c][k];
}

/* 1 if v is a value one of our palettes puts at (m, c, k) and differs from Sony's original there. */
static int fc_is_ours(volatile struct fc_state *s, uint32_t m, uint32_t c, uint32_t k, uint16_t v)
{
    if (v == s->orig_rgb[m][c][k]) return 0;
    for (uint32_t p = 0u; p < FC_NPAL; p++)
        if (fc_val(s, p, m, c, k) == v) return 1;
    return 0;
}

static __attribute__((noinline)) int fc_fingerprint_ok(void)
{
    for (uint32_t i = 0u; i < FC_NFP; i++) {
        uint32_t pa = FC_FP[i][0], len = FC_FP[i][1];
        uint32_t pg = pa & ~0xfffu, span = ((pa + len + 0xfffu) & ~0xfffu) - pg;
        uint32_t va = cs_map_pa(pg, span, 1);
        if (!va) {
            cs_log(FC_LOG, "fc_fp_map", i);
            return 0;
        }
        const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(va + (pa - pg));
        uint32_t h = 0x811c9dc5u;
        for (uint32_t j = 0u; j < len; j++) {
            h ^= p[j];
            h *= 0x01000193u;
        }
        fc_unmap(va, span);
        if (h != FC_FP[i][2]) {
            cs_log(FC_LOG, "fc_fp_bad", i);
            cs_log(FC_LOG, "fc_fp_hash", h);
            return 0;
        }
    }
    return 1;
}

/* Returns bit 0 = global valid flag, bit 1 = Off valid flag, or -1 if the page cannot be mapped; *mode = active mode. */
static __attribute__((noinline)) int fc_flags(uint32_t *mode)
{
    uint32_t va = cs_map_pa(FC_FLAG_PG, 0x1000u, 1);
    if (!va) return -1;
    uint32_t g = *(const volatile uint8_t *)(uintptr_t)(va + FC_FLAG_G);
    uint32_t o = *(const volatile uint8_t *)(uintptr_t)(va + FC_FLAG_OFF);
    fc_unmap(va, 0x1000u);
    *mode = 0xffffffffu;
    uint32_t mv = cs_map_pa(FC_MODE_PG, 0x1000u, 1);
    if (mv) {
        *mode = *(const volatile uint32_t *)(uintptr_t)(mv + FC_MODE_OFF);
        fc_unmap(mv, 0x1000u);
    }
    return (g ? 1 : 0) | (o ? 2 : 0);
}

/* 0 if every mode holds Sony's stock layout: matrix 1 = identity, non-zero chroma gains and three sane curves. */
static __attribute__((noinline)) uint32_t fc_check_stock(uint32_t win)
{
    for (uint32_t m = 0u; m < FC_NMODE; m++) {
        uint32_t zero = 0u;
        for (uint32_t j = 0u; j < FC_NGAIN; j++)
            if (*fc_yc(win, m, j) == 0u) zero++;
        if (zero == FC_NGAIN) { cs_log(FC_LOG, "fc_dirty", m); return FC_E_DIRTY; }
        if (zero) { cs_log(FC_LOG, "fc_yc", (m << 8) | zero); return FC_E_YC; }
        for (uint32_t j = 0u; j < FC_NM1; j++)
            if (*fc_m1(win, m, j) != FC_IDENT[j]) { cs_log(FC_LOG, "fc_mat", m); return FC_E_MAT; }
        for (uint32_t c = 0u; c < FC_NCH; c++) {
            uint16_t prev = *fc_rgb(win, m, c, 0u);
            uint32_t ok = prev <= 0x100u;
            for (uint32_t k = 1u; k < FC_NK; k++) {
                uint16_t v = *fc_rgb(win, m, c, k);
                if (v < prev || v > 0x800u) ok = 0u;
                prev = v;
            }
            if (prev < 0x700u) ok = 0u;
            if (!ok) { cs_log(FC_LOG, "fc_table", (m << 8) | c); return FC_E_TABLE; }
        }
    }
    return 0u;
}

/* Write Sony's originals back to every table entry and chroma byte; returns the number that did not read back. */
static __attribute__((noinline)) uint32_t fc_restore_all(volatile struct fc_state *s, uint32_t win)
{
    uint32_t bad = 0u;
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) {
                volatile uint16_t *p = fc_rgb(win, m, c, k);
                uint16_t o = s->orig_rgb[m][c][k];
                *p = o;
                if (*p != o) bad++;
            }
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t j = 0u; j < FC_NYC; j++) {
            volatile uint8_t *p = fc_yc(win, m, j);
            uint8_t o = s->orig_yc[m][j];
            *p = o;
            if (*p != o) bad++;
        }
    __sync_synchronize();
    return bad;
}

static void fc_fail(volatile struct fc_state *s, uint32_t code)
{
    s->err = code;
    s->armed = 0u;
    cs_log(FC_LOG, "fc_err", code);
}

/* Watcher log: capped, so a misbehaving display cannot fill the log from the render thread. */
static void fc_tlog(volatile struct fc_state *s, const char *tag, uint32_t v)
{
    if (s->tlogs >= FC_MAX_TLOG) return;
    s->tlogs++;
    cs_log(FC_LOG, tag, v);
}

static __attribute__((noinline)) int fc_map_all(volatile struct fc_state *s)
{
    if (!s->win) s->win = cs_map_pa(FC_WIN_PA, FC_WIN_LEN, 3);
    if (!s->mode_va) s->mode_va = cs_map_pa(FC_MODE_PG, 0x1000u, 1);
    if (!s->vst_va) s->vst_va = cs_map_pa(FC_VST_PG, 0x1000u, 1);
    if (!s->pend_va) s->pend_va = cs_map_pa(FC_PEND_PG, 0x1000u, 3);
    if (!s->def_va) s->def_va = cs_map_pa(FC_DEF_PG, 0x1000u, 3);
    if (!s->pnl_va) s->pnl_va = cs_map_pa(FC_PANEL_PG, 0x1000u, 1);
    if (!s->app_va) s->app_va = cs_map_pa(FC_APP_PG, 0x1000u, 1);
    return s->win && s->mode_va && s->vst_va && s->pend_va && s->def_va && s->pnl_va && s->app_va;
}

static __attribute__((noinline)) void fc_unmap_all(volatile struct fc_state *s)
{
    fc_unmap(s->win, FC_WIN_LEN);
    fc_unmap(s->mode_va, 0x1000u);
    fc_unmap(s->vst_va, 0x1000u);
    fc_unmap(s->pend_va, 0x1000u);
    fc_unmap(s->def_va, 0x1000u);
    fc_unmap(s->pnl_va, 0x1000u);
    fc_unmap(s->app_va, 0x1000u);
    fc_unmap(s->osd_va, CS_OSD_BYTES);
    s->win = s->mode_va = s->vst_va = s->pend_va = s->def_va = s->pnl_va = s->app_va = 0u;
    s->osd_va = s->osd_pa = 0u;
}

static uint32_t fc_mode(volatile struct fc_state *s)
{
    return *(const volatile uint32_t *)(uintptr_t)(s->mode_va + FC_MODE_OFF);
}

static uint32_t fc_be(volatile const uint8_t *b)
{
    return ((uint32_t)b[0] << 24) | ((uint32_t)b[1] << 16) | ((uint32_t)b[2] << 8) | b[3];
}

/* What the LCD panel shows, from its own chroma registers. The cross terms (words 2 and 3) never get the display
 * offset, so they identify the data exactly: all zero = ours, Sony's stored bytes of the active mode = stock. */
static __attribute__((noinline)) uint32_t fc_hw(volatile struct fc_state *s, uint32_t mode, uint32_t *y2, uint32_t *y3)
{
    const volatile uint32_t *r = (const volatile uint32_t *)(uintptr_t)(s->pnl_va + FC_PANEL_YC);
    uint32_t a = r[2], b = r[3];
    *y2 = a;
    *y3 = b;
    if (a == 0u && b == 0u) return FC_HW_OURS;
    if (mode < FC_NMODE && a == fc_be(&s->orig_yc[mode][8]) && b == fc_be(&s->orig_yc[mode][12])) return FC_HW_STOCK;
    return FC_HW_OTHER;
}

/* Put palette p into every entry that holds Sony's original (or one of our values), chroma first. Anything else is
 * left alone and counted. Returns the number of entries written. */
static __attribute__((noinline)) uint32_t fc_apply(volatile struct fc_state *s, uint32_t p, uint32_t *foreign,
                                                   uint32_t *bad)
{
    uint32_t win = s->win, n = 0u;
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t j = 0u; j < FC_NYC; j++) {
            volatile uint8_t *q = fc_yc(win, m, j);
            uint8_t cur = *q;
            if (cur == 0u) continue;
            if (cur != s->orig_yc[m][j]) { (*foreign)++; continue; }
            *q = 0u;
            if (*q != 0u) (*bad)++; else n++;
        }
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) {
                volatile uint16_t *q = fc_rgb(win, m, c, k);
                uint16_t cur = *q, v = fc_val(s, p, m, c, k);
                if (cur == v) continue;
                if (cur != s->orig_rgb[m][c][k] && !fc_is_ours(s, m, c, k, cur)) { (*foreign)++; continue; }
                *q = v;
                if (*q != v) (*bad)++; else n++;
            }
    __sync_synchronize();
    return n;
}

/* Re-apply Sony's current Gamma Disp. Assist mode the way its own setter 0x63a53180 does, then ask for the commit via
 * Sony's own retry flag. If a change of Sony's is already waiting, leave it: its commit reprograms from RAM too. */
static __attribute__((noinline)) uint32_t fc_kick(volatile struct fc_state *s, uint32_t mode)
{
    volatile uint8_t *fl = (volatile uint8_t *)(uintptr_t)(s->pend_va + FC_PEND_FLAG);
    uint32_t sony = *fl ? 1u : 0u;
    if (!sony) {
        *(volatile uint32_t *)(uintptr_t)(s->pend_va + FC_PEND_ID) = mode;
        __sync_synchronize();
        *fl = 1u;
        __sync_synchronize();
    }
    *(volatile uint8_t *)(uintptr_t)(s->def_va + FC_DEF_OFF) = 1u;
    __sync_synchronize();
    return sony;
}

/* Log only. Sony's apply context (change still to apply << 24 | its mode << 16) and the VPH task's copy of the last
 * received command block (monitor-LUT flag << 8 | its mode): tells "never received" from "received, not applied". */
static uint32_t fc_app(volatile struct fc_state *s)
{
    const volatile uint8_t *a = (const volatile uint8_t *)(uintptr_t)(s->app_va + FC_APP_FLAG);
    const volatile uint8_t *l = (const volatile uint8_t *)(uintptr_t)(s->app_va + FC_LATCH_FLAG);
    return ((uint32_t)a[0] << 24) | ((uint32_t)a[4] << 16) | ((uint32_t)l[0] << 8) | l[4];
}

/* Log only. The words Sony's commit 0x63a53028 checks: send only if 0x6439a4e0 == 0; wake the display task at once
 * only if 0x6439a510 == 1 and (0x6439a4f8 == 0 or 0x6439a504 == 0), else the block waits for its next run. */
static uint32_t fc_wake(volatile struct fc_state *s)
{
    const volatile uint8_t *v = (const volatile uint8_t *)(uintptr_t)s->vst_va;
    return ((uint32_t)v[0x510] << 24) | ((uint32_t)v[0x4f8] << 16) | ((uint32_t)v[0x504] << 8) | v[0x4e0];
}

/* 1 once Sony took the request: its commit cleared the pending flag and the retry flag. */
static uint32_t fc_taken(volatile struct fc_state *s)
{
    return !*(const volatile uint8_t *)(uintptr_t)(s->pend_va + FC_PEND_FLAG) &&
           !*(const volatile uint8_t *)(uintptr_t)(s->def_va + FC_DEF_OFF);
}

/* Ask Sony to reprogram the LCD now and wait for it, from the loader's thread (watcher out). OFF has done this since
 * v2.1 and Sony answered in 20-60 ms in 4 of 5 camera runs; the watcher only runs when Sony redraws its OSD, which in
 * a still standby screen is rare (camera test 4: 17 ticks in a whole session), so ON and palette changes now ask
 * directly too. want = FC_HW_OURS or FC_HW_STOCK; requests only while the panel shows the other LCD class (never the
 * EVF). force: the panel already shows ours (palette change): one request, success not visible. *took = taken. */
static __attribute__((noinline)) uint32_t fc_sync(volatile struct fc_state *s, uint32_t want, uint32_t tries,
                                                  const char *tag, uint32_t force, uint32_t *took)
{
    uint32_t mode = fc_mode(s), y2 = 0u, y3 = 0u;
    uint32_t hw = fc_hw(s, mode, &y2, &y3);
    uint32_t from = want == FC_HW_OURS ? FC_HW_STOCK : FC_HW_OURS;
    *took = 0u;
    for (uint32_t a = 1u; mode < FC_NMODE && a <= tries; a++) {
        uint32_t forced = force && a == 1u && hw == want;
        if (hw != from && !forced) break;
        if (want == FC_HW_OURS && s->kicks >= FC_MAX_KICK) break;
        uint32_t sony = fc_kick(s, mode);
        s->kicks++;
        uint32_t t = 0u;
        while (!fc_taken(s) && t < 400u) { cs_sleep_ms(20); t += 20u; }
        uint32_t tk = fc_taken(s);
        if (tk) { s->kick_ok++; *took = 1u; }
        hw = fc_hw(s, mode, &y2, &y3);
        if (forced) { if (tk) { cs_sleep_ms(100); t += 100u; } }
        else while (tk && hw == from && t < 700u) { cs_sleep_ms(20); t += 20u; hw = fc_hw(s, mode, &y2, &y3); }
        cs_log(FC_LOG, tag, (a << 28) | (sony << 26) | (tk << 24) | (hw << 16) | (t & 0xffffu));
        if (forced || hw != from) break;
    }
    return hw;
}

static __attribute__((noinline)) void fc_watch(volatile struct fc_state *s, uint32_t now)
{
    uint32_t mode = fc_mode(s);
    uint32_t foreign = 0u, bad = 0u;
    uint32_t n = fc_apply(s, s->pal, &foreign, &bad);
    if (n || bad) {
        s->reapply++;
        s->due_ms = now + FC_SETTLE_MS;
        s->post_ms = 0u;   /* Sony re-read: an earlier request's effect was wiped, not missed */
        s->noeff = 0u;     /* ... and its display task ran: a new episode, so requests may be tried again */
        fc_tlog(s, "fc_reapply", (n << 16) | (foreign & 0xffffu));
        if (bad) fc_tlog(s, "fc_reapply_bad", bad);
    }
    uint32_t y2 = 0u, y3 = 0u;
    uint32_t hw = fc_hw(s, mode, &y2, &y3);
    if (hw != s->hw_last) {
        uint32_t vst = *(const volatile uint32_t *)(uintptr_t)(s->vst_va + FC_VST_OFF);
        fc_tlog(s, "fc_hw", (hw << 28) | ((mode & 0xfu) << 24) | ((vst & 0xffu) << 16) | (s->kicks & 0xffffu));
        if (hw == FC_HW_OTHER) {
            fc_tlog(s, "fc_hw_y2", y2);
            fc_tlog(s, "fc_hw_y3", y3);
            fc_tlog(s, "fc_hw_m2", *(const volatile uint32_t *)(uintptr_t)(s->pnl_va + FC_PANEL_M2));
            s->post_ms = 0u;
        }
        s->hw_last = hw;
        s->stable = 0u;
    } else if (s->stable < 0xffu) {
        s->stable++;
    }
    if (hw == FC_HW_OURS) { s->noeff = 0u; s->post_ms = 0u; }

    if (s->kick_ms) {
        if (fc_taken(s)) {
            s->kick_ok++;
            fc_tlog(s, "fc_kick_taken", ((now - s->kick_ms) << 8) | hw);
            s->kick_ms = 0u;
            s->post_ms = now ? now : 1u;
        } else if (now - s->kick_ms > FC_WAIT_MS) {
            const volatile uint8_t *pb = (const volatile uint8_t *)(uintptr_t)s->pend_va;
            fc_tlog(s, "fc_kick_slow", ((uint32_t)pb[FC_PEND_FLAG] << 8) |
                                       *(const volatile uint8_t *)(uintptr_t)(s->def_va + FC_DEF_OFF));
            s->kick_ms = 0u;
            s->noeff++;
            s->due_ms = now + FC_BACKOFF_MS;
            if (s->noeff >= FC_MAX_NOEFF) fc_tlog(s, "fc_kick_pause", s->kicks);
        }
        return;
    }
    if (mode >= FC_NMODE || s->kicks >= FC_MAX_KICK || s->noeff >= FC_MAX_NOEFF) return;
    if ((int32_t)(now - s->due_ms) < 0 || s->stable < 1u) return;
    if (!(hw == FC_HW_STOCK || (s->force && hw == FC_HW_OURS))) return;
    if (s->post_ms && hw == FC_HW_STOCK) {
        /* Sony took the last request but the LCD still shows its stock chroma. Its display task applies a taken
         * request on its next run, which can come later (camera test 3: judged after 100 ms, three requests in 1 s,
         * then no more for the session). Wait, then back off; after FC_MAX_NOEFF, wait for Sony's next re-read. */
        if (now - s->post_ms < FC_EFFECT_MS) return;
        s->post_ms = 0u;
        s->noeff++;
        fc_tlog(s, "fc_kick_noeff", s->noeff);
        fc_tlog(s, "fc_app", fc_app(s));
        fc_tlog(s, "fc_wake", fc_wake(s));
        s->due_ms = now + (FC_BACKOFF_MS << (s->noeff - 1u));
        if (s->noeff >= FC_MAX_NOEFF) fc_tlog(s, "fc_kick_pause", s->kicks);
        return;
    }
    uint32_t sony = fc_kick(s, mode);
    s->force = 0u;
    s->kicks++;
    s->kick_ms = now ? now : 1u;
    fc_tlog(s, "fc_kick", (s->kicks << 16) | (sony << 12) | (hw << 8) | (mode & 0xffu));
    fc_tlog(s, "fc_wake", fc_wake(s));
}

/* ---------------- on-screen legend ---------------- */

typedef struct { uint8_t r, g, b, a; } fc_color_t;   /* CColor (libObj +0x80add2, as Cinema HUD) */
typedef struct { int16_t x, y, w, h; } fc_rect_t;     /* Rect16 (libObj +0x80ae42, as Cinema HUD) */

static void fc_fill(void *cv, int x, int y, int w, int h, uint32_t rgb)
{
    fc_color_t c = { (uint8_t)(rgb >> 16), (uint8_t)(rgb >> 8), (uint8_t)rgb, 0xffu };
    fc_rect_t r = { (int16_t)x, (int16_t)y, (int16_t)w, (int16_t)h };
    ((void (*)(void *, const fc_color_t *, const fc_rect_t *))fc_obj_api[6])(cv, &c, &r);
}

static uint32_t fc_leg_knot(volatile struct fc_state *s, uint32_t p, uint32_t m, uint32_t c, uint32_t k)
{
    if (k >= FC_NK) k = FC_NK - 1u;
    uint32_t ci = FC_PAL[p][k];
    if (ci) return FC_COL[ci][c];
    return m < FC_NMODE ? s->orig_rgb[m][c][k] : 64u * k;   /* grey knot: Sony's own curve, as written */
}

/* The colour the LCD shows at legend column x (0..399, 1/4 IRE each, sampled at the column centre): video levels
 * code = 64 + 8.76 x IRE, a knot every 64 codes, blended linearly between knots like the panel's table (code kept in
 * 1/16 steps so the blend is smooth). Returns 0xRRGGBB. */
static uint32_t fc_leg_rgb(volatile struct fc_state *s, uint32_t p, uint32_t m, uint32_t x)
{
    uint32_t code16 = (102400u + 3504u * x + 1752u) / 100u;   /* 16 x (64 + 2.19 x (x + 0.5)) */
    uint32_t k = code16 >> 10, f = code16 & 1023u, out = 0u;
    for (uint32_t c = 0u; c < FC_NCH; c++) {
        uint32_t v = (fc_leg_knot(s, p, m, c, k) * (1024u - f) + fc_leg_knot(s, p, m, c, k + 1u) * f) >> 10;
        uint32_t b = v >= 1023u ? 255u : (v * 255u) / 1023u;
        out |= b << (c == 2u ? 16 : c == 0u ? 8 : 0);   /* channels are G, B, R */
    }
    return out;
}

/* Columns whose colour rounds to the same shade (levels per channel: 15 = the plane's 4 bits) form one run, drawn
 * with the run's average colour. */
static uint32_t fc_leg_build(volatile struct fc_state *s, uint32_t p, uint32_t m, uint32_t levels)
{
    uint32_t n = 0u, key = 0xffffffffu, sr = 0u, sg = 0u, sb = 0u;
    for (uint32_t x = 0u; x <= (uint32_t)LEG_W; x++) {
        uint32_t rgb = 0u, q = 0xfffffffeu;
        if (x < (uint32_t)LEG_W) {
            rgb = fc_leg_rgb(s, p, m, x);
            q = (((rgb >> 16 & 255u) * levels + 127u) / 255u) << 16 |
                (((rgb >> 8 & 255u) * levels + 127u) / 255u) << 8 | (((rgb & 255u) * levels + 127u) / 255u);
        }
        if (q != key) {
            if (n) {                                  /* close run n - 1 */
                uint32_t w = s->leg_run[n - 1u].w;
                s->leg_run[n - 1u].rgb = (sr + w / 2u) / w << 16 | (sg + w / 2u) / w << 8 | (sb + w / 2u) / w;
            }
            if (x == (uint32_t)LEG_W) break;
            if (n == LEG_MAX_RUNS) return 0u;          /* too many: caller retries coarser */
            s->leg_run[n].x = (uint16_t)x;
            s->leg_run[n].w = 0u;
            n++;
            key = q;
            sr = sg = sb = 0u;
        }
        s->leg_run[n - 1u].w++;
        sr += rgb >> 16 & 255u;
        sg += rgb >> 8 & 255u;
        sb += rgb & 255u;
    }
    return n;
}

/* 7-segment digits, 8 x 14 px with 2 px strokes: top, middle, bottom, upper/lower left, upper/lower right, full
 * left, full right, centre. */
static const int8_t FC_SEG_R[10][4] = {
    { 0, 0, 8, 2 }, { 0, 6, 8, 2 }, { 0, 12, 8, 2 }, { 0, 0, 2, 8 }, { 0, 6, 2, 8 },
    { 6, 0, 2, 8 }, { 6, 6, 2, 8 }, { 0, 0, 2, 14 }, { 6, 0, 2, 14 }, { 3, 0, 2, 14 },
};
static const uint16_t FC_SEG_D[10] = {
    0x185u, 0x200u, 0x037u, 0x107u, 0x10au, 0x04fu, 0x0c7u, 0x101u, 0x187u, 0x10fu,
};

static void fc_leg_num(void *cv, int cx, int y, uint32_t n)
{
    uint8_t d[3];
    uint32_t nd = 0u;
    do { d[nd++] = (uint8_t)(n % 10u); n /= 10u; } while (n && nd < 3u);
    int x = cx - (int)(11u * nd - 3u) / 2;
    while (nd--) {
        uint16_t mk = FC_SEG_D[d[nd]];
        for (uint32_t b = 0u; b < 10u; b++)
            if (mk & (1u << b))
                fc_fill(cv, x + FC_SEG_R[b][0], y + FC_SEG_R[b][1], FC_SEG_R[b][2], FC_SEG_R[b][3], 0xffffffu);
        x += 11;
    }
}

/* Sony menu / Fn panel / playback on the plane (Cinema HUD's check, read-only): 48 points above the legend, alpha
 * >= 8 and not a Cinema HUD colour; 36 or more = Sony shows something big. */
static uint32_t fc_osd_busy(const volatile uint16_t *fb)
{
    uint32_t n = 0u;
    for (uint32_t j = 0u; j < 6u; j++)
        for (uint32_t i = 0u; i < 8u; i++) {
            uint16_t px = fb[(58u + 67u * j) * 640u + 47u + 79u * i];
            if ((px & 0xfu) >= 8u && px != OSD_HUD_RED && px != OSD_HUD_YELLOW) n++;
        }
    return n >= 36u;
}

/* Every watcher tick: should the legend be drawn? */
static __attribute__((noinline)) void fc_leg_step(volatile struct fc_state *s, uint32_t now)
{
    uint32_t want = 0u;
    if (!s->leg_ok || !CFG(CFG_LEGEND)) {
        if (s->osd_va) { fc_unmap(s->osd_va, CS_OSD_BYTES); s->osd_va = s->osd_pa = 0u; }
        s->leg_want = 0u;
        return;
    }
    if (!s->scan_ms || now - s->scan_ms >= LEG_SCAN_MS) {
        s->scan_ms = now ? now : 1u;
        uint32_t pa = cs_find_movie_plane();
        if (pa != s->osd_pa) {
            fc_unmap(s->osd_va, CS_OSD_BYTES);
            s->osd_va = pa ? cs_map_pa(pa, CS_OSD_BYTES, 1 /* read-only: never written */) : 0u;
            s->osd_pa = s->osd_va ? pa : 0u;
            fc_tlog(s, "fc_leg_plane", s->osd_pa);
        }
    }
    if (s->osd_va) {
        uint32_t busy = fc_osd_busy((const volatile uint16_t *)(uintptr_t)s->osd_va);
        if (busy != s->leg_busy) { s->leg_busy = busy; fc_tlog(s, "fc_leg_busy", busy); }
        want = !busy && s->hw_last == FC_HW_OURS;
    }
    s->leg_want = want;
}

/* Every Sony frame while wanted: box + gradient runs (75-95 for the shipped palettes) + 11 ticks + 47 digit
 * strokes, inside Sony's scene. */
static __attribute__((noinline)) void fc_leg_draw(volatile struct fc_state *s)
{
    void *cv = ((void *(*)(void))fc_obj_api[2])();
    if (!cv) return;
    uint32_t t0 = cs_now_ms();
    uint32_t in_scene = (*(const volatile uint8_t *)((const uint8_t *)cv + FC_CANVAS_IN_SCENE)) & 1u;
    ((void (*)(int16_t, int16_t, uint16_t, uint16_t))fc_obj_api[3])(0, 0, 640u, 480u);
    if (!in_scene) ((void (*)(const void *))fc_obj_api[4])((const void *)0);
    uint32_t p = s->pal < FC_NPAL ? s->pal : 0u, m = fc_mode(s);
    uint32_t key = 0x10000u | (m & 0xffu) << 8 | p;
    if (key != s->leg_key) {                                    /* palette or mode changed: rebuild the runs */
        uint32_t n = fc_leg_build(s, p, m, 15u);
        if (!n) n = fc_leg_build(s, p, m, 7u);
        s->leg_nrun = n;
        s->leg_key = key;
        fc_tlog(s, "fc_leg_runs", n | p << 16 | (m & 0xffu) << 24);
    }
    fc_fill(cv, LEG_BOX_X, LEG_BOX_Y, LEG_BOX_W, LEG_BOX_H, 0x000000u);
    if (CFG(CFG_LEGEND) == 2u) {
        /* Test (v2.8, camera calibration): everything drawn on the OSD also passes the panel table, so the legend's
         * own colours get false-coloured a second time (camera, 2026-12-20: black box green, white digits blue).
         * Row 1: the plane's 16 greys (4-bit level 0..15, left to right); row 2: red, green, blue, cyan, magenta,
         * yellow, half red, half green. One photo per palette shows where each drawn colour lands. */
        for (uint32_t i = 0u; i < 16u; i++)
            fc_fill(cv, LEG_X0 + 25 * (int)i, LEG_BAR_Y, 24, LEG_BAR_H, (i * 17u) * 0x010101u);
        static const uint32_t TCOL[8] = { 0xff0000u, 0x00ff00u, 0x0000ffu, 0x00ffffu,
                                          0xff00ffu, 0xffff00u, 0x880000u, 0x008800u };
        for (uint32_t i = 0u; i < 8u; i++)
            fc_fill(cv, LEG_X0 + 50 * (int)i, LEG_T2_Y, 48, LEG_BAR_H, TCOL[i]);
        goto done;
    }
    for (uint32_t i = 0u; i < s->leg_nrun && i < LEG_MAX_RUNS; i++)   /* smooth gradient, one rect per shade */
        fc_fill(cv, LEG_X0 + s->leg_run[i].x, LEG_BAR_Y, s->leg_run[i].w, LEG_BAR_H, s->leg_run[i].rgb);
    for (uint32_t i = 0u; i <= 10u; i++) {                      /* ticks every 10 IRE, numbers every 20 */
        uint32_t lab = !(i & 1u);
        fc_fill(cv, LEG_X0 + 40 * (int)i - 1, LEG_TICK_Y, 2, lab ? 6 : 4, 0xffffffu);
        if (lab) fc_leg_num(cv, LEG_X0 + 40 * (int)i, LEG_NUM_Y, 10u * i);
    }
done:
    if (!in_scene) ((void (*)(void))fc_obj_api[5])();
    uint32_t dt = cs_now_ms() - t0;
    if (dt > s->leg_ms_max) s->leg_ms_max = dt;
    s->leg_frames++;
}

/* PRH1 hub slot 5: Sony's GraphicsEngine::postRender, every frame. The watcher runs at most every FC_TICK_MS; the
 * legend is drawn in every frame (Sony redraws the whole plane each time). */
__attribute__((used)) void fc_tick_cb(void)
{
    volatile struct fc_state *s = S;
    if (!s->live) return;
    uint32_t now = cs_now_ms();
    if (!s->last_tick || now - s->last_tick >= FC_TICK_MS) {
        s->last_tick = now ? now : 1u;
        s->ticks++;
        fc_watch(s, now);
        fc_leg_step(s, now);
    }
    if (s->leg_want) fc_leg_draw(s);
}

static int fc_fp16(uint32_t fn, const uint8_t *want)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn & ~1u);
    for (int i = 0; i < 16; i++)
        if (p[i] != want[i]) return 0;
    return 1;
}

static void fc_hub_out(volatile struct fc_state *s)
{
    s->live = 0u;
    __sync_synchronize();
    if (s->gfxeng) pr_hub_unregister((uint8_t *)(uintptr_t)s->gfxeng, PR_HUB_SLOT_FC);   /* includes a 20 ms drain */
}

static int fc_hub_in(volatile struct fc_state *s)
{
    s->live = 1u;
    __sync_synchronize();
    if (pr_hub_register((uint8_t *)(uintptr_t)s->gfxeng, PR_HUB_SLOT_FC, (uint32_t)(uintptr_t)&fc_tick_cb)) return 1;
    s->live = 0u;
    return 0;
}

static void fc_on(void)
{
    volatile struct fc_state *s = S;
    s->magic = FC_MAGIC;
    s->armed = 0u;
    s->err = 0u;
    s->live = 0u;
    s->gfxeng = 0u;
    s->win = s->mode_va = s->vst_va = s->pend_va = s->def_va = s->pnl_va = s->app_va = 0u;
    s->last_tick = s->due_ms = s->kick_ms = s->post_ms = 0u;
    s->kicks = s->kick_ok = s->noeff = s->stable = s->tlogs = s->ticks = s->reapply = 0u;
    s->hw_last = 0xffu;
    s->force = 1u;
    s->leg_ok = s->leg_want = s->leg_busy = s->osd_pa = s->osd_va = s->scan_ms = s->leg_frames = s->leg_ms_max = 0u;
    s->leg_key = s->leg_nrun = 0u;
    uint32_t pal = fc_pal_now();
    if (!fc_fingerprint_ok()) { fc_fail(s, FC_E_FP); return; }
    if (!fc_fp16(fc_obj_api[1], POSTRENDER_FP)) { cs_log(FC_LOG, "fc_pr_fp", 0u); fc_fail(s, FC_E_FP); return; }
    uint32_t lfp = 0u;
    for (uint32_t i = 0u; i < 5u; i++)
        if (!fc_fp16(fc_obj_api[2u + i], LEG_FP[i])) lfp |= 1u << i;
    s->leg_ok = lfp == 0u;
    if (lfp) cs_log(FC_LOG, "fc_leg_fp", lfp);   /* legend off; False Color itself still works */
    uint32_t mode = 0u;
    int fl = fc_flags(&mode);
    cs_log(FC_LOG, "fc_flags", ((uint32_t)(fl & 0xff) << 16) | (mode & 0xffffu));
    if (fl < 0) { fc_fail(s, FC_E_MAP); return; }
    if (fl != 3) { fc_fail(s, FC_E_FLAGS); return; }
    if (!fc_map_all(s)) { fc_unmap_all(s); fc_fail(s, FC_E_MAP); return; }
    uint32_t win = s->win;
    uint32_t why = fc_check_stock(win);
    if (why) { fc_unmap_all(s); fc_fail(s, why); return; }

    for (uint32_t m = 0u; m < FC_NMODE; m++) {
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) s->orig_rgb[m][c][k] = *fc_rgb(win, m, c, k);
        for (uint32_t j = 0u; j < FC_NYC; j++) s->orig_yc[m][j] = *fc_yc(win, m, j);
    }

    /* Chroma first, tables second: a panel set-up landing in between shows grey with Sony's own curve. */
    uint32_t bad = 0u, n = 0u;
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t j = 0u; j < FC_NYC; j++) {
            volatile uint8_t *p = fc_yc(win, m, j);
            if (*p == 0u) continue;
            *p = 0u;
            if (*p != 0u) bad++;
            n++;
        }
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) {
                volatile uint16_t *p = fc_rgb(win, m, c, k);
                uint16_t v = fc_val(s, pal, m, c, k);
                if (*p == v) continue;
                *p = v;
                if (*p != v) bad++;
                n++;
            }
    __sync_synchronize();
    if (bad) {
        cs_log(FC_LOG, "fc_rb_bad", bad);
        uint32_t left = fc_restore_all(s, win);
        if (left) cs_log(FC_LOG, "fc_restore_bad", left);
        fc_unmap_all(s);
        fc_fail(s, FC_E_RB);
        return;
    }
    void *(*get_inst)(void) = (void *(*)(void))fc_obj_api[0];
    s->gfxeng = (uint32_t)(uintptr_t)get_inst();
    s->pal = pal;
    s->armed = 1u;
    uint32_t took = 0u;
    if (s->gfxeng) (void)fc_sync(s, FC_HW_OURS, FC_ON_TRIES, "fc_on_kick", 0u, &took);
    if (took) s->force = 0u;   /* Sony took a direct request: no forced watcher request over ours */
    if (!s->gfxeng || !fc_hub_in(s)) {
        cs_log(FC_LOG, "fc_hub_err", s->gfxeng);
        uint32_t left = fc_restore_all(s, win);
        if (left) cs_log(FC_LOG, "fc_restore_bad", left);
        if (s->gfxeng) (void)fc_sync(s, FC_HW_STOCK, FC_OFF_TRIES, "fc_off_kick", 0u, &took);
        s->gfxeng = 0u;
        fc_unmap_all(s);
        fc_fail(s, FC_E_HUB);
        return;
    }
    cs_log(FC_LOG, "fc_on", (pal << 24) | ((mode & 0xffu) << 16) | (n & 0xffffu));
}

static void fc_off(void)
{
    volatile struct fc_state *s = S;
    if (s->magic != FC_MAGIC || !s->armed) {
        cs_log(FC_LOG, "fc_off_idle", s->magic == FC_MAGIC ? s->err : 0xffu);
        return;
    }
    fc_hub_out(s);
    if (!fc_map_all(s)) { cs_log(FC_LOG, "fc_off_map", 0u); return; }   /* stays armed: a later OFF/ON can retry */
    uint32_t win = s->win;
    uint32_t restored = 0u, foreign = 0u, bad = 0u;
    /* Tables first, chroma second: a panel set-up landing in between shows grey with Sony's own curve. */
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) {
                volatile uint16_t *p = fc_rgb(win, m, c, k);
                uint16_t cur = *p, o = s->orig_rgb[m][c][k];
                if (cur == o) continue;
                if (!fc_is_ours(s, m, c, k, cur)) { foreign++; continue; }
                *p = o;
                if (*p != o) bad++; else restored++;
            }
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t j = 0u; j < FC_NYC; j++) {
            volatile uint8_t *p = fc_yc(win, m, j);
            uint8_t cur = *p, o = s->orig_yc[m][j];
            if (cur == o) continue;
            if (cur != 0u) { foreign++; continue; }
            *p = o;
            if (*p != o) bad++; else restored++;
        }
    __sync_synchronize();
    cs_log(FC_LOG, "fc_off", (restored << 16) | (foreign & 0xffffu));
    cs_log(FC_LOG, "fc_stats", (s->kicks << 16) | (s->kick_ok & 0xffffu));
    cs_log(FC_LOG, "fc_stats2", (s->reapply << 16) | (s->ticks & 0xffffu));
    cs_log(FC_LOG, "fc_leg", (s->leg_frames << 16) | (s->leg_ms_max > 0xffffu ? 0xffffu : s->leg_ms_max));
    if (bad) {
        cs_log(FC_LOG, "fc_off_bad", bad);
        fc_unmap_all(s);   /* stays armed: a later OFF re-maps and retries */
        return;
    }
    /* If the LCD shows our picture, re-apply once more so Sony puts its own picture back now (the RAM copies are
     * Sony's again). Camera test 2: after recording, Sony once took the request without redrawing, so check the
     * panel and ask again, up to FC_OFF_TRIES times. */
    uint32_t mode = fc_mode(s), took = 0u;
    uint32_t hw = fc_sync(s, FC_HW_STOCK, FC_OFF_TRIES, "fc_off_kick", 0u, &took);
    if (hw == FC_HW_OURS) {
        uint32_t vst = *(const volatile uint32_t *)(uintptr_t)(s->vst_va + FC_VST_OFF);
        cs_log(FC_LOG, "fc_off_stuck", ((vst & 0xffu) << 24) | (mode & 0xffffffu));   /* eye sensor once restores */
        cs_log(FC_LOG, "fc_app", fc_app(s));
    }
    fc_unmap_all(s);
    s->armed = 0u;
}

/* Submenu value changed while the mod is enabled (loader reason 2). */
__attribute__((used)) void fc_cfg(int reason)
{
    volatile struct fc_state *s = S;
    uint32_t np = fc_pal_now();
    cs_log(FC_LOG, "fc_cfg", ((uint32_t)reason << 16) | ((s->pal & 0xffu) << 8) | np);
    if (s->magic != FC_MAGIC || !s->armed || !s->win) return;
    if (np == s->pal) return;   /* only the legend option changed: the watcher picks it up, nothing to re-apply */
    fc_hub_out(s);
    uint32_t foreign = 0u, bad = 0u;
    uint32_t n = fc_apply(s, np, &foreign, &bad);
    s->pal = np;
    s->noeff = 0u;
    s->post_ms = 0u;
    cs_log(FC_LOG, "fc_cfg_done", (n << 16) | (foreign & 0xffffu));
    if (bad) cs_log(FC_LOG, "fc_cfg_bad", bad);
    uint32_t took = 0u;
    (void)fc_sync(s, FC_HW_OURS, FC_ON_TRIES, "fc_cfg_kick", 1u, &took);
    /* the LCD may still show the old palette: if Sony didn't take it, the watcher re-applies even over ours */
    s->force = took ? 0u : 1u;
    s->due_ms = cs_now_ms();
    if (!fc_hub_in(s)) cs_log(FC_LOG, "fc_hub_err", s->gfxeng);
}

__attribute__((used)) void fc_life(int on)
{
    if (on) fc_on();
    else fc_off();
}
