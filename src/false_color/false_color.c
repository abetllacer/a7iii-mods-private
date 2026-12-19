/* false_color.c -> FalseColor.mod ("False Color"). Sony A7 III (ILCE-7M3 FW 4.04), SMOD v2 toggle + SMNU submenu,
 * 0 hooks, 0 library calls, 0 threads. EXPERIMENTAL (cinema-update).
 *
 * While ON, the rear LCD shows a black-and-white picture with exposure bands in colour. Display-only: the mod changes
 * Sony's own stored copies of the LCD panel colour data in RTOS RAM (what the display processor's panel pipe is loaded
 * from), never the recorded picture, the HDMI output (the HDMI line pipe has no such table) or the viewfinder (its
 * values come from other data: none of its run-2 readings matched these).
 *
 * Firmware facts (av-cam.bin 4.04 offline trace + LV Probe camera runs 2026-12-19, see src/lv_probe/README.md):
 *   - On every LCD panel set-up (LCD<->EVF switch, Gamma Disp. Assist change) 0x63a7f290 programs, for the active
 *     monitor-LUT mode 0..4 (word 0x6439c594):
 *       a 3 x 33-knot table: loader 0x63d7d1e4, getters 0x63a68f8c..0x63a69150 (ch0 at +0, ch1 at +0x50, ch2 at +0xa0)
 *         -> panel registers 0xF3445400/450/4A0;
 *       the chroma corrector: programmer 0x63a7ee38, getters 0x63a68368..0x63a68568 (struct +4..+0x13: 8 gains, 0x40 =
 *         1.0, then 8 cross terms, 0 = none; Sony's own fallback is exactly that) -> 0xF344512C..0xF3445138. The
 *         programmer adds a display-setting offset to the 8 gains (0x63d7d088: clamp(gain + offset, 0, 255)); it was 0
 *         on the test camera (run 2: live registers = stored bytes).
 *     Camera run 2: in every LCD reading (modes 0, 1, 2) both the table and the chroma registers equalled the stored
 *     data of the active mode.
 *   - The chroma corrector works on Y/Cb/Cr before the RGB stage: the EVF (whose output is RGB, last matrix identity)
 *     also gets a non-neutral corrector, which only makes sense on chroma. So all-zero gains and cross terms give
 *     R = G = B = Y into the table: exact luma, whatever matrix the pipe uses. The matrices stay untouched.
 *   - Table channel order c0 = G, c1 = B, c2 = R (the LCD's RGB->YCbCr matrix has Y row 0.586, 0.113, 0.301). Knot k
 *     is input k*64 and 1024 is white, so one knot is 1/16 of the range (about 6 % IRE if 1024 = 100 %).
 *   - These are the display module's private copies, read from the settings store at boot (read service 0x635e39c4).
 *     The only code that writes anything from this area back to the store is the factory adjust handler 0x63a56b3c
 *     (sub-commands 3/4, only after its enable command), and it writes u16 white-balance items, not this data. So the
 *     change lives in RAM only: turning the mod OFF, or a battery pull, brings Sony's back.
 *
 * ON:  fingerprint of the 7 code ranges below in RTOS RAM, both valid flags set, every matrix 1 identity, chroma gains
 *      stock and every table sane; then a backup of all 5 modes in our bss, the chroma bytes zeroed and the palette in
 *      the tables (grey knots keep Sony's curve of that mode); every write is read back and any mismatch restores all.
 * OFF: every entry that still holds one of our values gets Sony's original back; anything else is left alone.
 * CFG: palette change while ON rewrites the entries that hold our values (or Sony's original) with the new palette.
 * The tables take effect at Sony's next LCD set-up: hold the camera to your eye (or cover the eye sensor) for a second,
 * then look at the LCD again. Logs: /tmp_bt/mods/false_color.log.
 */
#include <stdint.h>
#include "../cinema_common/cinema_sys.h"

#define FC_LOG       "/tmp_bt/mods/false_color.log"
#define FC_MAGIC     0x31434646u   /* "FFC1" */
#define CS_NR_MUNMAP 91

#define FC_NMODE     5u
#define FC_NCH       3u
#define FC_NK        33u
#define FC_NM1       9u
#define FC_NYC       16u
#define FC_NGAIN     8u
#define FC_NPAL      2u
#define FC_CH_STEP   0x50u
#define FC_M1_OFF    0x2au         /* matrix 1 (read-only layout check) */
#define FC_YC_OFF    0x04u         /* chroma corrector: 8 gains then 8 cross terms */

#define FC_WIN_PA    0x0462b000u   /* RW window that holds every table and matrix struct below */
#define FC_WIN_LEN   0x8000u
#define FC_FLAG_PG   0x0468b000u
#define FC_FLAG_G    0xc88u        /* byte 0x6468bc88: stored tables valid (all modes) */
#define FC_FLAG_OFF  0x586u        /* byte 0x6468b586: Off-mode tables valid */
#define FC_MODE_PG   0x0439c000u
#define FC_MODE_OFF  0x594u        /* word 0x6439c594: active monitor-LUT mode (log only) */

/* Error codes (log "fc_err"). */
#define FC_E_FP      1u   /* firmware fingerprint mismatch */
#define FC_E_MAP     2u   /* /dev/mem map refused */
#define FC_E_FLAGS   3u   /* Sony's valid flags clear: the tables would not be used */
#define FC_E_MAT     4u   /* matrix 1 is not identity: unknown data, refuse */
#define FC_E_DIRTY   5u   /* chroma gains already zero (left by an earlier run): battery pull needed */
#define FC_E_TABLE   6u   /* a table is not a sane monotonic curve */
#define FC_E_RB      7u   /* a write did not read back: everything restored */
#define FC_E_YC      8u   /* some chroma gains zero, some not: unknown data, refuse */

/* PA of mode m's table and matrix struct (av-cam VA - 0x60000000). Mode 0 = Gamma Disp. Assist off. */
static const uint32_t FC_RGB[FC_NMODE] = { 0x04632af4u, 0x0462e046u, 0x046329f4u, 0x0462fa1au, 0x0462bacau };
static const uint32_t FC_MAT[FC_NMODE] = { 0x046303b0u, 0x04630d50u, 0x046302ceu, 0x04631890u, 0x046309e6u };

/* Code the mod relies on, hashed in RTOS RAM: {PA, length, FNV-1a of the av-cam.bin 4.04 bytes}. */
#define FC_NFP 7u
static const uint32_t FC_FP[FC_NFP][3] = {
    { 0x03a68368u, 0x27cu, 0x77f5fa38u },   /* chroma getters, modes 0..4, with literal pools (struct +4..+0x13) */
    { 0x03a68f8cu, 0x230u, 0xa106585cu },   /* 3x33 table getters, modes 0..4, with literal pools */
    { 0x03a53180u, 0x058u, 0xc6a91ef9u },   /* vph_set_monitor_lut */
    { 0x03d7d1e4u, 0x040u, 0xce0d14b4u },   /* panel table loader (head) */
    { 0x03a7eca8u, 0x00cu, 0x633a0e72u },   /* active mode reader (0x6439c594) */
    { 0x03a7ee38u, 0x15cu, 0x68426e51u },   /* chroma programmer: gains + offset, cross terms copied */
    { 0x03d7d088u, 0x01au, 0xfea8e8b1u },   /* gain offset: clamp(gain + offset, 0, 255) */
};

static const uint16_t FC_IDENT[FC_NM1] = { 0x200u, 0u, 0u, 0u, 0x200u, 0u, 0u, 0u, 0x200u };

/* Palette colours in channel order (G, B, R), 1024 = full scale. Index 0 = grey: keep Sony's curve of that mode. */
static const uint16_t FC_COL[8][3] = {
    {    0u,    0u,    0u },   /* 0 grey (unused) */
    {    0u,  820u,  560u },   /* 1 purple */
    {  300u, 1023u,    0u },   /* 2 blue */
    {  820u,   60u,   60u },   /* 3 green */
    {  470u,  760u, 1023u },   /* 4 pink */
    {  960u,    0u, 1000u },   /* 5 yellow */
    {  560u,    0u, 1023u },   /* 6 orange */
    {    0u,    0u, 1023u },   /* 7 red */
};

/* Colour index per knot, k = 0..32 (knot k = k x 6.25 % IRE; colours blend linearly between knots). */
static const uint8_t FC_PAL[FC_NPAL][FC_NK] = {
    /* Rec709: 0 % purple, 6 % blue, 37.5-43.75 % green (18 % grey), 56 % pink (skin), 94 % yellow, >= 100 % red */
    { 1, 2, 0, 0, 0, 0, 3, 3, 0, 4, 0, 0, 0, 0, 0, 5, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 },
    /* S-Log3: 0 % purple, 6 % blue (noise floor), 37.5-43.75 % green (18 % grey = 41 %), 50 % pink (+1 stop),
     * 81 % yellow, 87.5 % orange, >= 94 % red (the A7 III's S-Log3 clips near 91-94 %) */
    { 1, 2, 0, 0, 0, 0, 3, 3, 4, 0, 0, 0, 0, 5, 6, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7, 7 },
};

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));

struct fc_state {
    uint32_t magic;
    uint32_t armed;       /* 1 = we hold a backup and the user wants false colour (cleared by a clean OFF) */
    uint32_t pal;         /* palette of the values we last wrote */
    uint32_t err;         /* last error code (0 = none) */
    uint16_t orig_rgb[FC_NMODE][FC_NCH][FC_NK];
    uint8_t orig_yc[FC_NMODE][FC_NYC];
};

/* Submenu option byte at __smod_bss + 0 (pack: --submenu-bss-off 0): 0 = Rec709, 1 = S-Log3. */
#define STATE_OFF 8u
#define S ((volatile struct fc_state *)(__smod_bss + STATE_OFF))
#define CFG(i) (__smod_bss[(i)])
_Static_assert(STATE_OFF + sizeof(struct fc_state) <= 1112u, "bss: keep build_false_color.py BSS in sync");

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

static void fc_on(void)
{
    volatile struct fc_state *s = S;
    s->magic = FC_MAGIC;
    s->armed = 0u;
    s->err = 0u;
    uint32_t pal = fc_pal_now();
    if (!fc_fingerprint_ok()) { fc_fail(s, FC_E_FP); return; }
    uint32_t mode = 0u;
    int fl = fc_flags(&mode);
    cs_log(FC_LOG, "fc_flags", ((uint32_t)(fl & 0xff) << 16) | (mode & 0xffffu));
    if (fl < 0) { fc_fail(s, FC_E_MAP); return; }
    if (fl != 3) { fc_fail(s, FC_E_FLAGS); return; }
    uint32_t win = cs_map_pa(FC_WIN_PA, FC_WIN_LEN, 3);
    if (!win) { fc_fail(s, FC_E_MAP); return; }
    uint32_t why = fc_check_stock(win);
    if (why) { fc_unmap(win, FC_WIN_LEN); fc_fail(s, why); return; }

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
        fc_unmap(win, FC_WIN_LEN);
        fc_fail(s, FC_E_RB);
        return;
    }
    fc_unmap(win, FC_WIN_LEN);
    s->pal = pal;
    s->armed = 1u;
    cs_log(FC_LOG, "fc_on", (pal << 24) | ((mode & 0xffu) << 16) | (n & 0xffffu));
}

static void fc_off(void)
{
    volatile struct fc_state *s = S;
    if (s->magic != FC_MAGIC || !s->armed) {
        cs_log(FC_LOG, "fc_off_idle", s->magic == FC_MAGIC ? s->err : 0xffu);
        return;
    }
    uint32_t win = cs_map_pa(FC_WIN_PA, FC_WIN_LEN, 3);
    if (!win) { cs_log(FC_LOG, "fc_off_map", 0u); return; }   /* stays armed: a later OFF/ON can retry */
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
    fc_unmap(win, FC_WIN_LEN);
    s->armed = bad ? 1u : 0u;
    cs_log(FC_LOG, "fc_off", (restored << 16) | (foreign & 0xffffu));
    if (bad) cs_log(FC_LOG, "fc_off_bad", bad);
}

/* Submenu value changed while the mod is enabled (loader reason 2). */
__attribute__((used)) void fc_cfg(int reason)
{
    volatile struct fc_state *s = S;
    uint32_t np = fc_pal_now();
    cs_log(FC_LOG, "fc_cfg", ((uint32_t)reason << 16) | ((s->pal & 0xffu) << 8) | np);
    if (s->magic != FC_MAGIC || !s->armed) return;
    uint32_t win = cs_map_pa(FC_WIN_PA, FC_WIN_LEN, 3);
    if (!win) { cs_log(FC_LOG, "fc_cfg_map", 0u); return; }
    uint32_t n = 0u, foreign = 0u, bad = 0u;
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t j = 0u; j < FC_NYC; j++) {
            volatile uint8_t *p = fc_yc(win, m, j);
            uint8_t cur = *p;
            if (cur == 0u) continue;
            if (cur != s->orig_yc[m][j]) { foreign++; continue; }
            *p = 0u;
            if (*p != 0u) bad++; else n++;
        }
    for (uint32_t m = 0u; m < FC_NMODE; m++)
        for (uint32_t c = 0u; c < FC_NCH; c++)
            for (uint32_t k = 0u; k < FC_NK; k++) {
                volatile uint16_t *p = fc_rgb(win, m, c, k);
                uint16_t cur = *p, v = fc_val(s, np, m, c, k);
                if (cur == v) continue;
                if (cur != s->orig_rgb[m][c][k] && !fc_is_ours(s, m, c, k, cur)) { foreign++; continue; }
                *p = v;
                if (*p != v) bad++; else n++;
            }
    __sync_synchronize();
    fc_unmap(win, FC_WIN_LEN);
    s->pal = np;
    cs_log(FC_LOG, "fc_cfg_done", (n << 16) | (foreign & 0xffffu));
    if (bad) cs_log(FC_LOG, "fc_cfg_bad", bad);
}

__attribute__((used)) void fc_life(int on)
{
    if (on) fc_on();
    else fc_off();
}
