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
 * v2.11 (Fn tile as the shortcut; FalseColor.mod is switched ON by the loader when the pack loads, palette Off):
 *   - Submenu byte 0 = Fn tile value: 0 Off, 1 Rec709, 2 S-Log3, 3 Atomos, 4 Skin. ON with Off writes nothing; the
 *     mod only holds its backup and watcher until a palette is picked.
 *   - A tile or submenu change never waits on Sony's UI thread (camera Fn test a4: OFF slept 3 x 1.1 s and Sony's
 *     display task never ran meanwhile, fc_off_stuck). It rewrites the RAM copies (palette, or Sony's originals for
 *     Off, mod still ON), sends one request and asks Sony to redraw the screen (GraphicsEngine full-redraw request,
 *     libObj +0x5e1320, the call Sony's own updateResource makes). The watcher then checks the LCD exactly: chroma
 *     class AND all 3 x 33 panel table registers (0xF3445400/450/4A0, two 11-bit values per word) against the RAM
 *     copies of the active mode, and asks again every 250 ms until they match (12 per change, then wait for Sony's
 *     next display set-up).
 * v2.12 (camera Fn test a5: works, but about half the picks needed 2-4 requests and showed after 0.4-3.9 s): while a
 *   pick is not on the LCD, the watcher runs at every render (at most every 20 ms instead of 100 ms) and arms the next
 *   request in the same tick it sees Sony took the last one, with no 250 ms wait; up to 30 requests or 4 s per pick.
 *   Sony's display task (av-cam 0x63a53fd8) copies a queued request into its apply context only on frames where its
 *   state checks pass (0x63a5d5b4 / 0x63d7ad36), so one request can be passed over; one re-armed every render keeps a
 *   request waiting until a frame takes it. Per-pick requests are summed into fc_shown (ms << 16 | requests << 8 | pick).
 * Logs: /tmp_bt/mods/false_color.log.
 */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"
#include "../cinema_common/cinema_pr_hub.h"
#include "../cinema_common/fnt_mbox.h"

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
#define FC_OFF_TRIES 3u            /* MODS OFF: requests to put Sony's picture back before giving up */
#define FC_PANEL_RGB 0x400u        /* panel tables: ch c at 0x400 + c * 0x50, 17 words, value 2i | value 2i+1 << 16 */
#define FC_RETRY_MS  250u          /* display-switch rounds: Sony took the last request, LCD differs: ask again after */
#define FC_CHG_KICKS 30u           /* requests per pick, then wait for Sony's next display set-up (re-read) */
#define FC_CHG_MS    4000u         /* ... or this long after the pick */
#define FC_PEND_TICK_MS 20u        /* v2.12: while a pick is not on the LCD yet, the watcher runs at every render */

#define PR_HUB_SLOT_FC 5u          /* shared PRH1 hub: 0 HUD, 1 Recipe Lab, 2 FS3D, 3 AC, 4 LV Probe, 5 False Color */
#define FC_TICK_MS   100u
#define FC_SETTLE_MS 150u          /* no re-apply for this long before asking Sony to reprogram */
#define FC_WAIT_MS   3000u         /* a request Sony has not taken by then counts as without effect */
#define FC_MAX_KICK  2000u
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

/* libObj.so (RLC1-relocated, false_color_api.S): [0] GraphicsEngine::sys_getInstance, [1] postRender (fingerprint),
 * [2..6] legend GPU calls, [7] GraphicsEngine full-redraw request (+0x5e1320, no symbol): sys_getInstance, dirty
 * region of gfxeng+0x74 = whole screen (0x829b4a), gfxeng+0x224 = 1. Sony calls it from updateResource (0x5e1bb6) on
 * its UI thread; we call it only there too (Fn tile / MODS callbacks), never inside a render. */
extern const uint32_t fc_obj_api[] __attribute__((visibility("hidden")));
static const uint8_t REDRAW_FP[32] = {
    0x98, 0xb5, 0x00, 0xaf, 0x1e, 0xf7, 0x2c, 0xe5, 0x04, 0x46, 0x40, 0xb1, 0x00, 0xf1, 0x74, 0x00,
    0x24, 0xf2, 0x76, 0xfa, 0x48, 0xf2, 0x09, 0xfc, 0x01, 0x23, 0x84, 0xf8, 0x24, 0x32, 0x98, 0xbd };
/* Legend GPU calls (fc_obj_api[2..6]): first 16 bytes of each in libObj.so 4.04 (file offset = ref VA - 0x062c0000). */
static const uint8_t LEG_FP[5][16] = {
    { 0x02, 0x48, 0x80, 0xb5, 0x78, 0x44, 0x00, 0x68, 0x00, 0xaf, 0x80, 0xbd, 0xdc, 0x53, 0xce, 0x00 },   /* get_canvas */
    { 0x2d, 0xe9, 0xf0, 0x47, 0x86, 0xb0, 0x04, 0xaf, 0x99, 0x46, 0x04, 0x46, 0x0d, 0x46, 0x90, 0x46 },   /* set_scissor */
    { 0x90, 0xb5, 0x83, 0xb0, 0x04, 0x46, 0x00, 0xaf, 0xfb, 0xf7, 0x5e, 0xff, 0x5c, 0xb1, 0x22, 0x78 },   /* begin_scene */
    { 0x80, 0xb5, 0x00, 0xaf, 0xfb, 0xf7, 0x45, 0xff, 0x03, 0x68, 0x5b, 0x69, 0x98, 0x47, 0x80, 0xbd },   /* end_scene */
    { 0x2d, 0xe9, 0xf0, 0x41, 0x82, 0xb0, 0x0d, 0x46, 0x02, 0xaf, 0x04, 0x46, 0x90, 0xf8, 0x04, 0x14 },   /* fillRect */
};

/* On-screen legend (v2.9): a 0-100 IRE bar at the bottom of the picture (OSD 640x480; the movie picture is y 37-442),
 * drawn inside Sony's own GPU frame through postRender + fillRect like the Cinema HUD's steady red frame.
 * Camera test 2026-12-20 (Legend: Test): everything drawn on the OSD passes the panel table too, channel by channel,
 * so a colour we draw gets false-coloured a second time (that is why v2.6 / v2.7 never matched). But a GREY drawn
 * on the OSD goes through all three tables at the same knot, so it shows exactly the colour the picture shows at
 * that level. v2.9 therefore draws grey steps and lets the panel colour them: the legend matches the false colour
 * by construction, for every palette and mode. The plane is RGBA4444, so there are 16 greys; grey level v lands at
 * knot ~1.17 v (fit to the test photo: v1 knot 1, v5-6 knots 6-7, v8 knot 9, v13 knot 15, v14 past 16), so each
 * step is about one knot (6.25 %). Step v is placed where the picture reaches that knot, taking 100 % = knot 16 (the
 * palettes' design; the lens-cap test shows black at knot 0). Ticks every 10 IRE, numbers every 20, drawn white
 * (they show the palette's above-100 % colour, like Sony's own text). Shown only while the LCD shows false colour,
 * in movie mode, with no Sony menu up. */
#define CFG_LEGEND     1u          /* submenu byte 1: 0 Off, 1 On (v2.10: the v2.8 Test patches are removed; a stale 2
                                    * draws the normal legend) */
#define FC_CANVAS_IN_SCENE 0x404u  /* canvas byte: 1 = Sony is inside a scene (Cinema HUD, verified) */
#define LEG_X0         120         /* x of 0 IRE; 4 px per IRE, so 100 IRE = x 520 */
#define LEG_BOX_X      100
#define LEG_BOX_Y      398
#define LEG_BOX_W      440
#define LEG_BOX_H      42
#define LEG_BAR_Y      401
#define LEG_BAR_H      15
#define LEG_NSTEP      15u         /* grey levels 0..14 shown (level 15 lands past 105 %) */
#define LEG_TICK_Y     416
#define LEG_NUM_Y      423         /* digits 8 x 14 px, 2 px strokes, 3 px apart */
#define LEG_SCAN_MS    500u        /* movie plane check (/proc/self/maps), as Cinema HUD */
#define OSD_HUD_RED    0xf00fu     /* Cinema HUD colours on the plane (cinema_draw.h): not Sony's */
#define OSD_HUD_YELLOW 0xfe0fu

static const uint8_t POSTRENDER_FP[16] = { 0x90, 0xf8, 0x31, 0x32, 0xb0, 0xb5, 0x05, 0x46,
                                           0x00, 0xaf, 0x9b, 0xb1, 0xd0, 0xf8, 0x2c, 0x32 };

/* Left edge of grey step v, px from LEG_X0 (4 px per IRE): midpoint between the knots of levels v-1 and v,
 * 4 x 6.25 x 1.17 x (v - 0.5) = 29.25 (v - 0.5); the last step ends at the box edge (105 IRE). */
static const uint16_t LEG_STEP_X[LEG_NSTEP + 1u] = { 0u, 15u, 44u, 73u, 102u, 132u, 161u, 190u,
                                                    219u, 249u, 278u, 307u, 336u, 366u, 395u, 420u };

static const uint16_t FC_IDENT[FC_NM1] = { 0x200u, 0u, 0u, 0u, 0x200u, 0u, 0u, 0u, 0x200u };

/* Palette colours in table channel order (R, G, B), 1024 = full scale. Index 0 = grey: keep Sony's curve of that mode.
 * v2.9: up to v2.8 these rows were in (G, B, R) order (from reading matrix 2 as GBR -> YCbCr), so every colour showed
 * with its channels rotated: Rec709's green showed red, pink light blue, yellow magenta, red blue, purple mint.
 * Camera test 2026-12-20 (Legend: Test, Rec709): all 8 colour patches and the 16 grey steps match "table channel
 * 0, 1, 2 = red, green, blue" and nothing else. */
static const uint16_t FC_COL[27][3] = {
    {     0u,     0u,     0u },   /* 0 grey (unused) */
    {   560u,     0u,   820u },   /* 1 purple */
    {     0u,   300u,  1023u },   /* 2 blue */
    {    60u,   820u,    60u },   /* 3 green */
    {  1023u,   470u,   760u },   /* 4 pink */
    {  1000u,   960u,     0u },   /* 5 yellow */
    {  1023u,   560u,     0u },   /* 6 orange */
    {  1023u,     0u,     0u },   /* 7 red */
    {    80u,     0u,   700u },   /* 8 dark blue */
    {   150u,   750u,  1023u },   /* 9 light blue */
    {     0u,   700u,   600u },   /* 10 teal (unused) */
    /* Atomos (AtomOS 10 scale, colours sampled from the Ninja V manual's legend): flat bands like the Ninja */
    {   361u,   160u,   522u },   /* 11 purple */
    {     0u,   321u,   602u },   /* 12 dark blue */
    {     0u,   501u,   762u },   /* 13 blue */
    {   160u,   682u,   802u },   /* 14 light blue */
    {   257u,   257u,   257u },   /* 15 dark grey */
    {   201u,   722u,   281u },   /* 16 green */
    {   417u,   417u,   417u },   /* 17 grey */
    {   842u,   441u,   441u },   /* 18 pink */
    {   562u,   562u,   562u },   /* 19 light grey */
    {   802u,   802u,   522u },   /* 20 pale yellow */
    {   862u,   822u,   201u },   /* 21 yellow */
    {   883u,   481u,   160u },   /* 22 orange */
    {   862u,   180u,   180u },   /* 23 red */
    /* Skin: a wide, saturated pink -> peach -> orange zone so faces stand out */
    {  1000u,   470u,   640u },   /* 24 skin pink */
    {  1023u,   640u,   360u },   /* 25 skin peach */
    {  1023u,   560u,    60u },   /* 26 skin orange */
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
     * show it). Knot k = k x 6.25 % like the other palettes (v2.9: the lens-cap test puts black at knot 0; the
     * earlier (64k - 64) / 8.76 IRE reading was wrong by up to one knot): shadows and clipping as Atomos, green at
     * 44 % (18 % grey), then pink 50, peach 56, orange 62.5 %: faces turn pink (darker) to orange (brighter).
     * Highlights pale yellow 75, yellow 81-88 (no orange, so orange only means skin), red from 94 %. */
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
    uint32_t tile_ge;     /* GraphicsEngine the Fn tile was published with (FnTiles mailbox), 0 = not published */
    uint32_t sel;         /* v2.11: what the user picked: 0 Off, 1.. palette + 1 (Fn tile value) */
    uint32_t show;        /* 1 = the RAM copies hold our palette (s->pal), 0 = Sony's originals */
    uint32_t cfg0_seen;   /* submenu byte 0 as the loader last wrote it (a tile change does not touch it) */
    uint32_t chg_kicks;   /* requests since the last change / re-read */
    uint32_t pend;        /* 1 from a change until the LCD shows it */
    uint32_t chg_ms;      /* time of that change */
    uint32_t redraw_ok;   /* 1 = fc_obj_api[7] holds the 4.04 bytes */
};

/* Submenu option bytes at __smod_bss + 0 (pack: --submenu-bss-off 0): [0] 0 Off, 1 Rec709, 2 S-Log3, 3 Atomos,
 * 4 Skin (= Fn tile value); [1] legend 0 Off, 1 On. */
#define STATE_OFF 8u
#define S ((volatile struct fc_state *)(__smod_bss + STATE_OFF))
#define CFG(i) (__smod_bss[(i)])
_Static_assert(STATE_OFF + sizeof(struct fc_state) <= 1280u, "bss: keep build_false_color.py BSS in sync");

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

static uint32_t fc_sel_cfg(void)
{
    uint32_t v = CFG(0);
    return v <= FC_NPAL ? v : 0u;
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

/* Put Sony's original back into every entry that holds one of our values, tables first, chroma second (a panel set-up
 * landing in between shows grey with Sony's own curve). Anything else is left alone and counted. */
static __attribute__((noinline)) uint32_t fc_unapply(volatile struct fc_state *s, uint32_t *foreign, uint32_t *bad)
{
    uint32_t win = s->win, n = 0u;
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) {
                volatile uint16_t *p = fc_rgb(win, m, c, k);
                uint16_t cur = *p, o = s->orig_rgb[m][c][k];
                if (cur == o) continue;
                if (!fc_is_ours(s, m, c, k, cur)) { (*foreign)++; continue; }
                *p = o;
                if (*p != o) (*bad)++; else n++;
            }
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t j = 0u; j < FC_NYC; j++) {
            volatile uint8_t *p = fc_yc(win, m, j);
            uint8_t cur = *p, o = s->orig_yc[m][j];
            if (cur == o) continue;
            if (cur != 0u) { (*foreign)++; continue; }
            *p = o;
            if (*p != o) (*bad)++; else n++;
        }
    __sync_synchronize();
    return n;
}

/* 1 if the LCD panel's 3 x 33 table registers equal the RAM copies of mode m (what Sony programs from), 11 bits each.
 * LV Probe camera run 2: on the LCD they always equalled the stored table of the active mode. Read-only. */
static __attribute__((noinline)) uint32_t fc_pnl_tables(volatile struct fc_state *s, uint32_t m)
{
    const volatile uint32_t *r = (const volatile uint32_t *)(uintptr_t)(s->pnl_va + FC_PANEL_RGB);
    for (uint32_t c = 0u; c < FC_NCH; c++)
        for (uint32_t k = 0u; k < FC_NK; k++) {
            uint32_t w = r[c * (FC_CH_STEP / 4u) + (k >> 1)];
            uint32_t v = ((k & 1u) ? (w >> 16) : w) & 0x7ffu;
            if (v != ((uint32_t)*fc_rgb(s->win, m, c, k) & 0x7ffu)) return 0u;
        }
    return 1u;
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

/* MODS OFF only (the watcher is gone afterwards): ask Sony to reprogram the LCD now and wait for it. In the MODS menu
 * Sony answered in 20-60 ms in 4 of 5 camera runs. v2.11: never used on a Fn tile press (camera Fn test a4: in live
 * view Sony's display task did not run while we slept on its UI thread). want = FC_HW_OURS or FC_HW_STOCK; requests
 * only while the panel shows the other LCD class (never the EVF). *took = taken. */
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

/* Every watcher tick (Sony's render thread, at most every FC_TICK_MS):
 *   1. while showing: every entry Sony re-read (its original again) gets our value back;
 *   2. is the wanted picture on the LCD? Showing: the panel's chroma is ours AND its 3 x 33 tables equal the RAM copies
 *      of the active mode (the exact palette). Off: the panel's chroma is Sony's stock LCD data (Sony's tables are back
 *      in RAM, so a reprogram can only give Sony's picture);
 *   3. if not, and the panel is on the LCD (never the EVF or a transition): one request in flight. After a pick
 *      (v2.12, camera Fn test a5: about half the picks needed 2-4 requests, each 250 ms + a render apart): as soon as
 *      Sony took a request and the LCD still differs, ask again in the same tick, at every render, up to FC_CHG_KICKS
 *      or FC_CHG_MS per pick. Sony's display task copies a waiting request only on some frames, and a request can be
 *      passed over; one armed at every render is not. Other rounds (display switch): again every FC_RETRY_MS.
 *      Then wait for Sony's next display set-up (a re-read starts a new round). Per-pick requests are not logged one
 *      by one: fc_shown = ms since the pick << 16 | requests << 8 | pick. */
static __attribute__((noinline)) void fc_watch(volatile struct fc_state *s, uint32_t now)
{
    uint32_t mode = fc_mode(s);
    if (s->show) {
        uint32_t foreign = 0u, bad = 0u;
        uint32_t n = fc_apply(s, s->pal, &foreign, &bad);
        if (n || bad) {
            s->reapply++;
            s->due_ms = now + FC_SETTLE_MS;
            s->post_ms = 0u;     /* Sony re-read: an earlier request's effect was wiped, not missed */
            s->noeff = 0u;       /* ... and its display task ran: a new round */
            s->chg_kicks = 0u;
            fc_tlog(s, "fc_reapply", (n << 16) | (foreign & 0xffffu));
            if (bad) fc_tlog(s, "fc_reapply_bad", bad);
        }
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
        if (!s->show && hw == FC_HW_STOCK && s->hw_last != 0xffu) {
            s->noeff = 0u;
            if (!s->pend) s->chg_kicks = 0u;   /* a pick keeps its count for fc_shown */
        }
        s->hw_last = hw;
        s->stable = 0u;
    } else if (s->stable < 0xffu) {
        s->stable++;
    }
    uint32_t done = mode < FC_NMODE &&
                    (s->show ? (hw == FC_HW_OURS && fc_pnl_tables(s, mode)) : hw == FC_HW_STOCK);
    if (done) {
        s->noeff = 0u;
        s->post_ms = 0u;
        if (s->pend) {
            s->pend = 0u;
            uint32_t ms = now - s->chg_ms;
            fc_tlog(s, "fc_shown", ((ms > 0xffffu ? 0xffffu : ms) << 16) | ((s->chg_kicks & 0xffu) << 8) |
                                   (s->sel & 0xffu));
        }
    }

    if (s->kick_ms) {
        if (fc_taken(s)) {
            s->kick_ok++;
            if (!s->pend) fc_tlog(s, "fc_kick_taken", ((now - s->kick_ms) << 8) | hw);
            s->kick_ms = 0u;
            s->post_ms = now ? now : 1u;
            if (!s->pend || done) return;
            /* a pick still not on the LCD: arm the next request in this same tick (below) */
        } else if (now - s->kick_ms > FC_WAIT_MS) {
            const volatile uint8_t *pb = (const volatile uint8_t *)(uintptr_t)s->pend_va;
            fc_tlog(s, "fc_kick_slow", ((uint32_t)pb[FC_PEND_FLAG] << 8) |
                                       *(const volatile uint8_t *)(uintptr_t)(s->def_va + FC_DEF_OFF));
            s->kick_ms = 0u;
            s->noeff++;
            s->due_ms = now + FC_BACKOFF_MS;
            if (s->noeff >= FC_MAX_NOEFF) fc_tlog(s, "fc_kick_pause", s->kicks);
            return;
        } else {
            return;
        }
    }
    if (done) return;
    if (mode >= FC_NMODE || hw == FC_HW_OTHER || s->kicks >= FC_MAX_KICK || s->noeff >= FC_MAX_NOEFF) return;
    if ((int32_t)(now - s->due_ms) < 0) return;
    if (!s->pend && s->stable < 1u) return;   /* not a fresh change: let a display switch settle first */
    if (s->post_ms) {
        if (!s->pend && now - s->post_ms < FC_RETRY_MS) return;
        s->post_ms = 0u;
        if (s->chg_kicks >= FC_CHG_KICKS || (s->pend && now - s->chg_ms >= FC_CHG_MS)) {
            s->noeff = FC_MAX_NOEFF;            /* until Sony's next re-read */
            fc_tlog(s, "fc_kick_pause", s->kicks);
            fc_tlog(s, "fc_app", fc_app(s));
            fc_tlog(s, "fc_wake", fc_wake(s));
            return;
        }
    }
    uint32_t sony = fc_kick(s, mode);
    s->kicks++;
    s->chg_kicks++;
    s->kick_ms = now ? now : 1u;
    if (!s->pend) {
        fc_tlog(s, "fc_kick", (s->kicks << 16) | (sony << 12) | (hw << 8) | (mode & 0xffu));
        if (s->chg_kicks == 1u) fc_tlog(s, "fc_wake", fc_wake(s));
    }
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
    /* The panel watcher still handles pending changes. A hidden legend
     * has no reason to scan the process map or sample the movie plane. */
    if (!s->show || !s->leg_ok || !CFG(CFG_LEGEND)) {
        s->scan_ms = 0u;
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
        want = s->show && !busy && s->hw_last == FC_HW_OURS;
    }
    s->leg_want = want;
}

/* Every Sony frame while wanted: box + 15 grey steps + 11 ticks + 47 digit strokes (74 rects), inside Sony's
 * scene. */
static __attribute__((noinline)) void fc_leg_draw(volatile struct fc_state *s)
{
    void *cv = ((void *(*)(void))fc_obj_api[2])();
    if (!cv) return;
    uint32_t t0 = cs_now_ms();
    uint32_t in_scene = (*(const volatile uint8_t *)((const uint8_t *)cv + FC_CANVAS_IN_SCENE)) & 1u;
    ((void (*)(int16_t, int16_t, uint16_t, uint16_t))fc_obj_api[3])(0, 0, 640u, 480u);
    if (!in_scene) ((void (*)(const void *))fc_obj_api[4])((const void *)0);
    fc_fill(cv, LEG_BOX_X, LEG_BOX_Y, LEG_BOX_W, LEG_BOX_H, 0x000000u);
    for (uint32_t v = 0u; v < LEG_NSTEP; v++)                    /* grey steps: the panel colours them */
        fc_fill(cv, LEG_X0 + LEG_STEP_X[v], LEG_BAR_Y, LEG_STEP_X[v + 1u] - LEG_STEP_X[v], LEG_BAR_H,
                (v * 17u) * 0x010101u);
    for (uint32_t i = 0u; i <= 10u; i++) {                      /* ticks every 10 IRE, numbers every 20 */
        uint32_t lab = !(i & 1u);
        fc_fill(cv, LEG_X0 + 40 * (int)i - 1, LEG_TICK_Y, 2, lab ? 6 : 4, 0xffffffu);
        if (lab) fc_leg_num(cv, LEG_X0 + 40 * (int)i, LEG_NUM_Y, 10u * i);
    }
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
    if (!s->last_tick || now - s->last_tick >= (s->pend ? FC_PEND_TICK_MS : FC_TICK_MS)) {
        s->last_tick = now ? now : 1u;
        s->ticks++;
        fc_watch(s, now);
        fc_leg_step(s, now);
    }
    if (s->leg_want) fc_leg_draw(s);
}

static int fc_fpn(uint32_t fn, const uint8_t *want, int len)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(fn & ~1u);
    for (int i = 0; i < len; i++)
        if (p[i] != want[i]) return 0;
    return 1;
}
#define fc_fp16(fn, want) fc_fpn((fn), (want), 16)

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

/* Sony's full-redraw request (UI thread only, outside a render): the Fn menu and our watcher run in the next frame. */
static void fc_redraw(volatile struct fc_state *s)
{
    if (s->redraw_ok) ((void (*)(void))fc_obj_api[7])();
}

/* One request for the active mode, no waiting; the watcher checks the LCD and asks again if needed. */
static void fc_request(volatile struct fc_state *s, uint32_t now)
{
    uint32_t mode = fc_mode(s), y2 = 0u, y3 = 0u;
    uint32_t hw = fc_hw(s, mode, &y2, &y3);
    s->noeff = 0u;
    s->post_ms = 0u;
    s->chg_kicks = 0u;
    s->due_ms = now;
    s->last_tick = 0u;         /* the next render runs the watcher */
    s->pend = 1u;
    s->chg_ms = now ? now : 1u;
    if (mode < FC_NMODE && hw != FC_HW_OTHER && s->kicks < FC_MAX_KICK) {
        uint32_t sony = fc_kick(s, mode);
        s->kicks++;
        s->chg_kicks = 1u;
        s->kick_ms = now ? now : 1u;
        cs_log(FC_LOG, "fc_req", (s->kicks << 16) | (sony << 12) | (hw << 8) | (mode & 0xffu));
    }
}

/* What the user picked, v = 0 Off or palette + 1: rewrite the RAM copies and request, never waiting (UI thread). */
static __attribute__((noinline)) void fc_set(volatile struct fc_state *s, uint32_t v, const char *tag)
{
    uint32_t foreign = 0u, bad = 0u, n;
    s->live = 0u;              /* the watcher never sees a half-written palette */
    __sync_synchronize();
    if (v) {
        n = fc_apply(s, v - 1u, &foreign, &bad);
        s->pal = v - 1u;
        s->show = 1u;
    } else {
        n = fc_unapply(s, &foreign, &bad);
        s->show = 0u;
    }
    s->sel = v;
    cs_log(FC_LOG, tag, (v << 24) | ((n & 0xfffu) << 12) | (foreign & 0xfffu));
    if (bad) cs_log(FC_LOG, "fc_set_bad", bad);
    fc_request(s, cs_now_ms());
    __sync_synchronize();
    s->live = 1u;
    fc_redraw(s);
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
    s->last_tick = s->due_ms = s->kick_ms = s->post_ms = s->force = 0u;
    s->kicks = s->kick_ok = s->noeff = s->stable = s->tlogs = s->ticks = s->reapply = 0u;
    s->hw_last = 0xffu;
    s->leg_ok = s->leg_want = s->leg_busy = s->osd_pa = s->osd_va = s->scan_ms = s->leg_frames = s->leg_ms_max = 0u;
    s->sel = s->show = s->chg_kicks = s->pend = s->chg_ms = s->redraw_ok = 0u;
    uint32_t sel = fc_sel_cfg();
    s->cfg0_seen = sel;
    if (!fc_fingerprint_ok()) { fc_fail(s, FC_E_FP); return; }
    if (!fc_fp16(fc_obj_api[1], POSTRENDER_FP)) { cs_log(FC_LOG, "fc_pr_fp", 0u); fc_fail(s, FC_E_FP); return; }
    uint32_t lfp = 0u;
    for (uint32_t i = 0u; i < 5u; i++)
        if (!fc_fp16(fc_obj_api[2u + i], LEG_FP[i])) lfp |= 1u << i;
    s->leg_ok = lfp == 0u;
    if (lfp) cs_log(FC_LOG, "fc_leg_fp", lfp);   /* legend off; False Color itself still works */
    s->redraw_ok = (uint32_t)fc_fpn(fc_obj_api[7], REDRAW_FP, 32);
    if (!s->redraw_ok) cs_log(FC_LOG, "fc_redraw_fp", 0u);   /* no redraw request; the watcher still follows up */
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

    /* Palette picked: chroma first, tables second (a panel set-up landing in between shows grey with Sony's own
     * curve). Off: nothing is written until a palette is picked. */
    uint32_t bad = 0u, foreign = 0u, n = 0u;
    if (sel) {
        n = fc_apply(s, sel - 1u, &foreign, &bad);
        if (bad || foreign) {
            cs_log(FC_LOG, "fc_rb_bad", (bad << 16) | (foreign & 0xffffu));
            uint32_t left = fc_restore_all(s, win);
            if (left) cs_log(FC_LOG, "fc_restore_bad", left);
            fc_unmap_all(s);
            fc_fail(s, FC_E_RB);
            return;
        }
        s->pal = sel - 1u;
        s->show = 1u;
    }
    s->sel = sel;
    void *(*get_inst)(void) = (void *(*)(void))fc_obj_api[0];
    s->gfxeng = (uint32_t)(uintptr_t)get_inst();
    s->armed = 1u;
    if (!s->gfxeng || !fc_hub_in(s)) {
        cs_log(FC_LOG, "fc_hub_err", s->gfxeng);
        uint32_t left = fc_restore_all(s, win);
        if (left) cs_log(FC_LOG, "fc_restore_bad", left);
        uint32_t took = 0u;
        if (s->gfxeng && sel) (void)fc_sync(s, FC_HW_STOCK, FC_OFF_TRIES, "fc_off_kick", 0u, &took);
        s->gfxeng = 0u;
        s->show = 0u;
        fc_unmap_all(s);
        fc_fail(s, FC_E_HUB);
        return;
    }
    if (sel) { fc_request(s, cs_now_ms()); fc_redraw(s); }
    cs_log(FC_LOG, "fc_on", (sel << 24) | ((mode & 0xffu) << 16) | (n & 0xffffu));
}

/* MODS OFF: watcher out, Sony's originals back, the LCD checked (and asked) before the maps go. */
static void fc_off(void)
{
    volatile struct fc_state *s = S;
    if (s->magic != FC_MAGIC || !s->armed) {
        cs_log(FC_LOG, "fc_off_idle", s->magic == FC_MAGIC ? s->err : 0xffu);
        return;
    }
    fc_hub_out(s);
    if (!fc_map_all(s)) { cs_log(FC_LOG, "fc_off_map", 0u); return; }   /* stays armed: a later OFF/ON can retry */
    uint32_t foreign = 0u, bad = 0u;
    uint32_t restored = fc_unapply(s, &foreign, &bad);
    s->show = 0u;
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
    s->sel = 0u;
}

/* Submenu value changed while the mod is enabled (loader reason 2). The loader rewrites every option byte from its
 * own copy, so byte 0 counts as a palette change only when it differs from what the loader last wrote: a palette
 * picked on the Fn tile survives a legend change in MODS. */
__attribute__((used)) void fc_cfg(int reason)
{
    volatile struct fc_state *s = S;
    uint32_t c0 = fc_sel_cfg();
    cs_log(FC_LOG, "fc_cfg", ((uint32_t)reason << 16) | ((s->sel & 0xffu) << 8) | c0);
    if (s->magic != FC_MAGIC || !s->armed || !s->win) return;
    if (c0 == s->cfg0_seen) return;   /* only the legend option changed: the watcher picks it up */
    s->cfg0_seen = c0;
    if (c0 != s->sel || (c0 && !s->show)) fc_set(s, c0, "fc_cfg_set");
}

/* Fn tile (FnTiles: Drive Mode tile in movie mode), value 0 = Off, 1.. = palette + 1. Called by Sony's Fn menu on its
 * UI thread, the same thread as MODS ON/OFF and the submenu, so it never overlaps fc_on / fc_off / fc_cfg. Never
 * waits: Off puts Sony's tables back and keeps the mod ON, ready for the next pick. */
__attribute__((used)) int fc_tile_get(void)
{
    volatile struct fc_state *s = S;
    return (s->magic == FC_MAGIC && s->armed && s->sel <= FC_NPAL) ? (int)s->sel : 0;
}

__attribute__((used)) int fc_tile_set(int v)
{
    volatile struct fc_state *s = S;
    if (v < 0 || v > (int)FC_NPAL) return 0;
    uint32_t armed = s->magic == FC_MAGIC && s->armed && s->win;
    cs_log(FC_LOG, "fc_tile", ((uint32_t)v << 8) | armed);
    if (!armed) return 0;
    if ((uint32_t)v == s->sel && (v ? (s->show && s->pal == (uint32_t)v - 1u) : !s->show)) {
        if (s->pend) fc_redraw(s);   /* same pick again while the LCD catches up: one more redraw, no request */
        return 1;
    }
    fc_set(s, (uint32_t)v, "fc_tile_set");
    return 1;
}

__attribute__((used)) void fc_life(int on)
{
    volatile struct fc_state *s = S;
    if (on) {
        fc_on();
        /* sys_getInstance is only called when fc_on found Sony's libObj as expected */
        if (s->magic == FC_MAGIC && s->err != FC_E_FP) {
            void *(*get_inst)(void) = (void *(*)(void))fc_obj_api[0];
            uint8_t *ge = (uint8_t *)get_inst();
            if (fnt_publish(ge, FNT_TILE_FC, (uint32_t)(uintptr_t)&fc_tile_get, (uint32_t)(uintptr_t)&fc_tile_set))
                s->tile_ge = (uint32_t)(uintptr_t)ge;
            else cs_log(FC_LOG, "fc_tile_pub_err", 0u);
        }
    } else {
        if (s->tile_ge) fnt_unpublish((uint8_t *)(uintptr_t)s->tile_ge, FNT_TILE_FC);
        s->tile_ge = 0u;
        fc_off();
    }
}
