/* cinema_expo.inc.h: Cinema HUD "Exposure Info", included by cinema_hud.c after the GPU helpers.
 * EXPERIMENTAL, not camera-tested. Draws our own exposure readout over the bottom of the LCD, where Sony's exposure
 * line sits, in an opaque black strip below the picture:
 *   - layout H "EV scale" (owner's pick 2026-12-23) when the strip has >= 52 rows (16:9 video, Open Gate LV Top):
 *     shutter + iris left, ISO right (16 px white), a -2..+2 EV scale in the middle with an amber marker and value;
 *   - the micro line "1/50 · F2.8 · ISO 800 · +0.3" (14 px) when it has less (Open Gate centred: 26 rows).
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
 * picks in AUTO is not known yet, so the line shows "ISO AUTO".
 * Probes (read about once a second, raw values logged when they change, nothing drawn yet): the same shape of
 * no-argument getter (one value of Sony's model, read-only), for the next layout's top bar and WB:
 *   [8]  +0x2b1db1 group 0x30 id 0x1bd (read by Sony's picture-profile widget)   [9] +0x2b1d61 group 0x30 id 0x1bc
 *   [10] +0x2b1905 group 0x16 id 0x158 (read by Sony's frame-rate widget; 3 if missing)
 *   [11] +0x2b1811 group 0x16 id 0x154   [12] +0x2b1863 group 0x16 id 0x155   [13] +0x2ae389 group 0x6f id 0x2fd
 *   [14] +0x2c86ad group 0x13 id 0x141 (WB group; f(unused, int *out), returns 1 when present) */
#include "expo_font.h"

#define EX_READ_MS   100u
#define EX_LOG_MAX   400u              /* value log lines per ON (one line per changed value) */
#define EX_MIN_H     20                /* strip height when the picture leaves less room */
#define EX_NEED      0x1eu             /* shutter + ISO getters must match; aperture / EV are optional ("--") */
#define EX_PROBE_N   10u               /* probes every 10th read (about 1 s) */
#define EX_SCALE_H   52                /* strip rows needed for layout H */
#define EX_EV_MAX    6                 /* scale ends: +-6 thirds = +-2.0 EV, the movie-mode limit */
#define EX_EV_PX     15                /* px per 1/3 EV: 6 x 15 = 90, half the 181 px scale line */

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

static const uint8_t EX_FP_P8[52] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x38, 0x1d, 0x00, 0x21, 0xab, 0xf6, 0x3a, 0xea, 0xa7, 0xf6, 0x2e, 0xea, 0xad,
    0xf6, 0x4a, 0xea, 0x30, 0x21, 0x3a, 0x1d, 0x00, 0x23, 0xac, 0xf6, 0x10, 0xe9, 0x40, 0xb1, 0x38, 0x1d, 0x40, 0xf2,
    0xbd, 0x11, 0xaf, 0xf6, 0x1c, 0xfd, 0x04, 0x46, 0x10, 0xb1, 0xaf, 0xf6, 0x14, 0xfd };
static const uint8_t EX_FP_P9[52] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x38, 0x1d, 0x00, 0x21, 0xab, 0xf6, 0x62, 0xea, 0xa7, 0xf6, 0x56, 0xea, 0xad,
    0xf6, 0x72, 0xea, 0x30, 0x21, 0x3a, 0x1d, 0x00, 0x23, 0xac, 0xf6, 0x38, 0xe9, 0x40, 0xb1, 0x38, 0x1d, 0x4f, 0xf4,
    0xde, 0x71, 0xaf, 0xf6, 0x44, 0xfd, 0x04, 0x46, 0x10, 0xb1, 0xaf, 0xf6, 0x3c, 0xfd };
static const uint8_t EX_FP_P10[50] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x38, 0x1d, 0x00, 0x21, 0xab, 0xf6, 0x90, 0xec, 0xa7, 0xf6, 0x84, 0xec, 0xad,
    0xf6, 0xa0, 0xec, 0x16, 0x21, 0x3a, 0x1d, 0x00, 0x23, 0xac, 0xf6, 0x66, 0xeb, 0x48, 0xb1, 0x38, 0x1d, 0x4f, 0xf4,
    0xac, 0x71, 0xaf, 0xf6, 0x72, 0xff, 0x18, 0xb1, 0xaf, 0xf6, 0x6b, 0xff };
static const uint8_t EX_FP_P11[50] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x38, 0x1d, 0x00, 0x21, 0xab, 0xf6, 0x0a, 0xed, 0xa7, 0xf6, 0xfe, 0xec, 0xad,
    0xf6, 0x1a, 0xed, 0x16, 0x21, 0x3a, 0x1d, 0x00, 0x23, 0xac, 0xf6, 0xe0, 0xeb, 0x48, 0xb1, 0x38, 0x1d, 0x4f, 0xf4,
    0xaa, 0x71, 0xaf, 0xf6, 0xec, 0xff, 0x18, 0xb1, 0xaf, 0xf6, 0xe5, 0xff };
static const uint8_t EX_FP_P12[50] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x38, 0x1d, 0x00, 0x21, 0xab, 0xf6, 0xe0, 0xec, 0xa7, 0xf6, 0xd4, 0xec, 0xad,
    0xf6, 0xf0, 0xec, 0x16, 0x21, 0x3a, 0x1d, 0x00, 0x23, 0xac, 0xf6, 0xb8, 0xeb, 0x48, 0xb1, 0x38, 0x1d, 0x40, 0xf2,
    0x55, 0x11, 0xaf, 0xf6, 0xc3, 0xff, 0x18, 0xb1, 0xaf, 0xf6, 0xbc, 0xff };
static const uint8_t EX_FP_P13[48] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x00, 0x21, 0x38, 0x1d, 0xae, 0xf6, 0x4e, 0xef, 0x0f, 0x48, 0x6f, 0x21, 0x3a,
    0x1d, 0x78, 0x44, 0x00, 0x23, 0xaf, 0xf6, 0x26, 0xee, 0x40, 0xb1, 0x38, 0x1d, 0x40, 0xf2, 0xfd, 0x21, 0xb3, 0xf6,
    0x32, 0xfa, 0x04, 0x46, 0x10, 0xb1, 0xb3, 0xf6, 0x2a, 0xfa };
static const uint8_t EX_FP_P14[48] = {
    0x90, 0xb5, 0x87, 0xb0, 0x00, 0xaf, 0x0c, 0x46, 0x38, 0x1d, 0x00, 0x21, 0x94, 0xf6, 0xba, 0xed, 0x11, 0x48, 0x13,
    0x21, 0x3a, 0x1d, 0x78, 0x44, 0x00, 0x23, 0x95, 0xf6, 0x94, 0xec, 0x50, 0xb1, 0x38, 0x1d, 0x40, 0xf2, 0x41, 0x11,
    0x99, 0xf6, 0x9f, 0xf8, 0x30, 0xb1, 0x99, 0xf6, 0x98, 0xf8 };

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
    if (fp_match_n(hud_vu_api[8], EX_FP_P8, (int)sizeof(EX_FP_P8)))         b |= 1u << 8;
    if (fp_match_n(hud_vu_api[9], EX_FP_P9, (int)sizeof(EX_FP_P9)))         b |= 1u << 9;
    if (fp_match_n(hud_vu_api[10], EX_FP_P10, (int)sizeof(EX_FP_P10)))      b |= 1u << 10;
    if (fp_match_n(hud_vu_api[11], EX_FP_P11, (int)sizeof(EX_FP_P11)))      b |= 1u << 11;
    if (fp_match_n(hud_vu_api[12], EX_FP_P12, (int)sizeof(EX_FP_P12)))      b |= 1u << 12;
    if (fp_match_n(hud_vu_api[13], EX_FP_P13, (int)sizeof(EX_FP_P13)))      b |= 1u << 13;
    if (fp_match_n(hud_vu_api[14], EX_FP_P14, (int)sizeof(EX_FP_P14)))      b |= 1u << 14;
    return b;
}

typedef int32_t (*ex_get0_t)(void);

/* Probes: about once a second; raw values logged when they change (separate hash and log budget share). */
/* One log line for one value, only when it changed (the caller decides), at most EX_LOG_MAX lines per ON. */
static void ex_log1(volatile struct hud_state *s, int changed, const char *tag, uint32_t v)
{
    if (!changed || s->ex_logs >= EX_LOG_MAX) return;
    s->ex_logs++;
    cs_log(HUD_LOG, tag, v);
}

/* Probe value -> its 16-bit fingerprint, kept to spot a change (the state has no room for 5 full words; a change that
 * keeps the fingerprint only skips one diagnostic line). */
static uint32_t ex_fold(uint32_t v) { return (v ^ (v >> 16) ^ (v >> 24 << 8)) & 0xffffu; }

static void ex_plog(volatile struct hud_state *s, int first, int i, const char *tag, uint32_t v)
{
    uint32_t f = ex_fold(v);
    int changed = first || f != s->ex_plv[i];
    s->ex_plv[i] = (uint16_t)f;
    ex_log1(s, changed, tag, v);
}

static void ex_probe(volatile struct hud_state *s, int first)
{
    uint32_t b = s->ex_fp;
    int32_t v[8];
    for (volatile int i = 0; i < 8; i++) v[i] = 0;
    for (int i = 8; i <= 13; i++)
        if (b & (1u << i)) v[i - 8] = ((ex_get0_t)hud_vu_api[i])();
    if (b & (1u << 14)) {
        int32_t w = 0;
        v[7] = ((int32_t (*)(void *, int32_t *))hud_vu_api[14])((void *)0, &w);
        v[6] = w;
    }
    ex_plog(s, first, 0, "hud_exp_pp", ((uint32_t)v[0] << 16) | ((uint32_t)v[1] & 0xffffu));   /* 0x1bd << 16 | 0x1bc */
    ex_plog(s, first, 1, "hud_exp_fr", (uint32_t)v[2]);                                         /* 0x158 */
    ex_plog(s, first, 2, "hud_exp_rs", ((uint32_t)v[3] << 16) | ((uint32_t)v[4] & 0xffffu));   /* 0x154 << 16 | 0x155 */
    ex_plog(s, first, 3, "hud_exp_g6f", (uint32_t)v[5]);                                        /* 0x2fd */
    ex_plog(s, first, 4, "hud_exp_wb", ((uint32_t)v[7] << 24) | ((uint32_t)v[6] & 0xffffffu));  /* ok << 24 | 0x141 */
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
    if (n % EX_PROBE_N == 0u) ex_probe(s, first);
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

/* Font: big = 0 -> 14 px (EXF14_*), 1 -> 16 px (EXF16_*). */
static int ex_text_w(const char *t, int big)
{
    const uint8_t *adv = big ? EXF16_ADV : EXF14_ADV;
    int w = 0, last = 0;
    for (; *t; t++) { int i = ex_idx(*t); if (i >= 0) { last = adv[i]; w += last; } }
    return last && w > 3 ? w - 3 : w;                       /* the last glyph's trailing gap is about 3 px */
}

/* Draw text with its top-left at (x, y); returns the number of rectangles. */
static int ex_draw_text(void *canvas, int x, int y, const char *t, int big,
                        const hud_gpu_color_t *fg, const hud_gpu_color_t *dot)
{
    const uint8_t *adv = big ? EXF16_ADV : EXF14_ADV;
    const uint16_t *off = big ? EXF16_OFF : EXF14_OFF;
    const int8_t *rect = big ? EXF16_RECT : EXF14_RECT;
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

/* Layout H "EV scale" in a strip of h >= 52 rows at y0: "1/50  F2.8" left, "ISO 800" right (16 px), and between them
 * a -2..+2 EV scale (45 px per EV, ticks every 1/3 EV) with an amber marker and the value above it. -2..+2 is the
 * movie-mode range: Sony's own movie code stops exposure comp at +-6 thirds, and on the camera (12-23) the dial's
 * +-3 read back as +-2.0. */
static int ex_draw_scale(void *canvas, volatile const struct hud_state *s, int y0, int h)
{
    char a[24], c[16], r[24], l[16];
    *ex_fmt_shutter(a, s->ex_ss_num, s->ex_ss_den) = 0;
    *((s->ex_fp & (1u << 5)) ? ex_fmt_iris(c, s->ex_ap[0]) : ex_put(c, "F--")) = 0;
    *ex_fmt_iso(r, s->ex_iso_code, s->ex_iso) = 0;
    int b = (h - EX_SCALE_H) / 2, n = 0;
    int yv = y0 + b + 22, ly = y0 + b + 30, cx = CD_W / 2;
    n += ex_draw_text(canvas, 18, yv, a, 1, &EX_WHITE, &EX_GREY);
    n += ex_draw_text(canvas, 18 + ex_text_w(a, 1) + 20, yv, c, 1, &EX_WHITE, &EX_GREY);
    n += ex_draw_text(canvas, CD_W - 18 - ex_text_w(r, 1), yv, r, 1, &EX_WHITE, &EX_GREY);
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

static void ex_draw(void *canvas, volatile struct hud_state *s)
{
    uint32_t t0 = cs_now_ms();
    int y0 = ex_strip_y((int)s->og), h = CD_H - y0, n = 1;
    gpu_fill_rect(canvas, 0, y0, CD_W, h, &EX_BLACK);
    if (h >= EX_SCALE_H) {
        n += ex_draw_scale(canvas, s, y0, h);
    } else {
        char line[64];
        ex_build(s, line);
        n += ex_draw_text(canvas, CD_W / 2 - ex_text_w(line, 0) / 2, y0 + (h - 14) / 2, line, 0, &EX_WHITE, &EX_GREY);
    }
    uint32_t ms = cs_now_ms() - t0;
    s->ex_rects = (uint16_t)n;
    if (ms > s->ex_max_ms) s->ex_max_ms = (uint16_t)(ms > 0xffffu ? 0xffffu : ms);
    s->ex_draws++;
    s->ex_shown = 1u;
}
