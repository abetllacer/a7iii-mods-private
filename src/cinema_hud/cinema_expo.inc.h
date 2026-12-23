/* cinema_expo.inc.h: Cinema HUD "Exposure Info" (design D, micro line), included by cinema_hud.c after the GPU helpers.
 * EXPERIMENTAL, not camera-tested. Draws our own exposure line over the bottom of the LCD, where Sony's exposure
 * line sits: an opaque black strip below the picture with "1/50 · F2.8 · ISO 800 · +0.3" in small white text.
 *
 * Values come from Sony's own menu-library getters in viewUnified2.so 4.04 (all read-only; each one reads one value of
 * Sony's camera model through CmnViewModelIfWrapper::getModelInfo("@M00B", group, ...), the way Sony's widgets do).
 * They are called on Sony's UI thread inside the postRender callback, at most every EX_READ_MS, and only if their
 * first bytes match 4.04 (fingerprints below, taken from viewUnified2.so 4.04):
 *   [1] CmnViewModelWrpCameraShutter::getShutterSpeed()        +0x2e603d  group 0x35 id 0x1b8 (numerator)
 *   [2] CmnViewModelWrpCameraShutter::getShutterSpeedDenom()   +0x2e608d  group 0x35 id 0x1b9 (denominator)
 *   [3] ISO setting (no symbol, used by CmnViewIsoUtil)        +0x2dc27d  group 0x48 id 0x1f4 (ISO code, 0x2a if none)
 *   [4] CmnViewIsoUtil::getISOtoInt(int code)                  +0x2dc429  table lookup code -> ISO (0 if none)
 *   [5] aperture (no symbol, next to CmnViewProcessDataElementCustomAperture; r0 unused) +0x456211
 *       group 0x34 ids 0x1b5, 0x1b6, 0x1b7 -> three ints, returns 1 when all three exist
 *   [6] CmnViewModelWrpCameraExposureBias::getExposureBias()   +0x2ccf9d  group 0x33 id 0x1ae
 *   [7] CmnViewModelWrpCameraExposureBias::getExposureBiasStep() +0x2cd075 group 0x33 id 0x1b1
 * Units still to confirm on the camera (all raw values are logged when they change): aperture is shown as F x 100 from
 * id 0x1b5, exposure as 1/3 EV steps. ISO codes 0 and 0x3a are AUTO (CmnViewIsoUtil::isAutoAct); the ISO the camera
 * picks in AUTO is not known yet, so the line shows "ISO AUTO". */
#include "expo_font.h"

#define EX_READ_MS   100u
#define EX_LOG_MAX   400u              /* value log lines per ON */
#define EX_MIN_H     20                /* strip height when the picture leaves less room */
#define EX_NEED      0x1eu             /* shutter + ISO getters must match; aperture / EV are optional ("--") */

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
    return b;
}

typedef int32_t (*ex_get0_t)(void);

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
    uint32_t h = 2166136261u;                               /* FNV-1a of the raw values */
    for (int i = 0; i < 9; i++) { h ^= (uint32_t)v[i]; h *= 16777619u; }
    s->ex_ss_num = v[0]; s->ex_ss_den = v[1];
    s->ex_iso_code = v[2]; s->ex_iso = v[3];
    s->ex_ap[0] = v[4]; s->ex_ap[1] = v[5]; s->ex_ap[2] = v[6];
    s->ex_ev = v[7]; s->ex_ev_step = v[8];
    if (h != s->ex_hash && s->ex_logs < EX_LOG_MAX) {
        s->ex_hash = h;
        s->ex_logs += 5u;
        cs_log(HUD_LOG, "hud_exp_ss", ((uint32_t)v[0] << 16) | ((uint32_t)v[1] & 0xffffu));
        cs_log(HUD_LOG, "hud_exp_iso", ((uint32_t)v[2] << 16) | ((uint32_t)v[3] & 0xffffu));
        cs_log(HUD_LOG, "hud_exp_ap", ((uint32_t)v[4] << 16) | ((uint32_t)v[5] & 0xffffu));
        cs_log(HUD_LOG, "hud_exp_ap3", (uint32_t)v[6]);
        cs_log(HUD_LOG, "hud_exp_ev", ((uint32_t)v[7] << 16) | ((uint32_t)v[8] & 0xffffu));
    }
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

static char *ex_fmt_ev(char *p, int32_t b)                /* 1/3 EV steps (to confirm) */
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

/* The line drawn: "<shutter>  *  <iris>  *  ISO <n>  *  <ev>" ('*' = grey middle dot). */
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
    *p = 0;
    return (int)(p - buf);
}

static int ex_idx(char c)
{
    for (int i = 0; i < EXF_N; i++) if (EXF_CHARS[i] == c) return i;
    return -1;
}

static int ex_text_w(const char *t)
{
    int w = 0, last = 0;
    for (; *t; t++) { int i = ex_idx(*t); if (i >= 0) { last = EXF_ADV[i]; w += last; } }
    return last && w > 3 ? w - 3 : w;                       /* the last glyph's trailing gap is about 3 px */
}

/* Draw text with its top-left at (x, y); returns the number of rectangles. */
static int ex_draw_text(void *canvas, int x, int y, const char *t,
                        const hud_gpu_color_t *fg, const hud_gpu_color_t *dot)
{
    int n = 0;
    for (; *t; t++) {
        int i = ex_idx(*t);
        if (i < 0) continue;
        const hud_gpu_color_t *c = *t == '*' ? dot : fg;
        for (int r = EXF_OFF[i]; r < EXF_OFF[i + 1]; r++) {
            const int8_t *q = &EXF_RECT[r * 4];
            gpu_fill_rect(canvas, x + q[0], y + q[1], q[2], q[3], c);
            n++;
        }
        x += EXF_ADV[i];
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

static void ex_draw(void *canvas, volatile struct hud_state *s)
{
    static const hud_gpu_color_t black = { 0x00u, 0x00u, 0x00u, 0xffu };
    static const hud_gpu_color_t white = { 0xecu, 0xecu, 0xecu, 0xffu };
    static const hud_gpu_color_t grey = { 0x8cu, 0x8cu, 0x8cu, 0xffu };
    uint32_t t0 = cs_now_ms();
    char line[64];
    ex_build(s, line);
    int y0 = ex_strip_y((int)s->og), h = CD_H - y0;
    gpu_fill_rect(canvas, 0, y0, CD_W, h, &black);
    int x = CD_W / 2 - ex_text_w(line) / 2;
    int n = 1 + ex_draw_text(canvas, x, y0 + (h - EXF_CAP) / 2, line, &white, &grey);
    uint32_t ms = cs_now_ms() - t0;
    s->ex_rects = (uint16_t)n;
    if (ms > s->ex_max_ms) s->ex_max_ms = (uint16_t)(ms > 0xffffu ? 0xffffu : ms);
    s->ex_draws++;
    s->ex_shown = 1u;
}
