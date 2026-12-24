/* h14: our own audio meter (CH1 / CH2), drawn in design H's top bar while Sony Info is Hide (Sony's own meter is one
 * of the items Hide takes away). Owner's picks, 2026-12-24: all three designs approved ("Sony Info: Hide: Segments /
 * Hide: Lines / Hide: Butterfly"), shown always with Hide, in standby too ("react if sound is detected even not
 * recording").
 *
 * Values: exactly what Sony's own meter widget reads (ACT_AudioLevelMeter, viewUnified2.so 4.04, offline):
 *   update  +0x4a17b8: getModelInfo("model/AUDIO_LEVEL_METER", 2) id 0x104 and (.., 3) id 0x105, both type 6 (a data
 *           block: element +0x10 = pointer to two halfwords, CH1 and CH2, read by +0x1618c0 = ldr r0,[r0,#0x10]);
 *           CH1's bar gets (0x104[0], 0x105[0]), CH2's (0x104[1], 0x105[1]) (+0x5b2040 stores them as level / peak).
 *   steps   +0x4a1738: raw -> 0..15 steps against 15 thresholds the widget fills at start (+0x4a19a0) with
 *           BackupManager::Bkup_Read(0x0107069f + i, &u16), i = 0..14 (table at +0x758178, ids checked offline); the
 *           15th step only when "model/MIC" group 7 id 0x1200c006 == 6. Step = highest i with threshold[i] < raw.
 *   show    +0x4a18c0: Sony shows its meter when Bkup_Read(0x010703d0) byte == 1 and ("model/AUDIO_LEVEL_METER", 1)
 *           id 0x101 == 1. Owner: ours shows always with Hide, so these two are only logged (hud_am_rule).
 * All reads: Sony's model query (the call its widgets make, read-only) and Sony's read-only backup getter, called
 * through viewUnified2's own PLT stub for it (+0x159c54, the stub Sony's widget calls; ARM code). Each part is
 * fingerprinted; any mismatch = no meter (fail closed). Level / peak: which id holds which is not proven, so the bar is
 * the lower of the two step counts and the peak mark the higher. Nothing is written to Sony's memory or settings.
 *
 * Refresh: the render hook asks for a whole-screen repaint every RH_AM_BEAT_MS while the last meter drawn was not
 * silent (Sony's own meter is hidden, so nothing else makes Sony render); in silence the 500 ms Hide beat runs. */
#define AM_OFF      (RH_OFF + RH_BYTES)
#define AM_BYTES    96u
#define AM_N        15                 /* Sony's 15 steps */
#define AM_LOG_MAX  80u                /* sample / change lines per ON */
#define AM_BAND_GAP 16                 /* top band: px between the meter and PP (or the battery) */
#define AM_STRIP_GAP 8                 /* Open Gate Top info row: the same, tighter */
#define AM_STRIP_MIN_X 426             /* Open Gate Top: right of the amber EV value (centre 320 + 90, half label) */
#define AM_BAND_MIN_X 370              /* top band: right of the centred timer */
#define AM_ID_SHOW  0x010703d0u        /* Sony's show byte (Bkup_Read), logged only */
#define AM_ID_THR0  0x0107069fu        /* + i: the 15 step thresholds (Bkup_Read, halfwords) */
#define AM_MIC_ID   0x1200c006u

struct am_state {
    uint32_t fp;                       /* bit 0 meter model name, 1 "model/MIC", 2 Bkup_Read stub, 3 model reader */
    uint16_t thr[AM_N];                /* step thresholds (0xffff = not read: never lit) */
    uint8_t thr_done, mic6;            /* thresholds read this ON / 15th step allowed */
    uint16_t a[2], b[2];               /* raw: id 0x104 CH1, CH2; id 0x105 CH1, CH2 */
    uint8_t lv[2], pk[2];              /* steps drawn: bar (lower) and peak mark (higher), per channel */
    uint32_t reads, data;              /* level reads / reads that found both blocks, this log window */
    uint16_t mx_a[2], mx_b[2];         /* highest raw this log window */
    uint32_t rule, mic;                /* last logged show rule / mic value (logged on change) */
    uint32_t logs;                     /* lines logged this ON (AM_LOG_MAX) */
    uint8_t e_logged, fit_logged, drawn, pad;
    uint32_t n;                        /* level reads this ON */
};
_Static_assert(sizeof(struct am_state) <= AM_BYTES, "audio meter state must fit its BSS part");
#define AM ((volatile struct am_state *)(__smod_bss + AM_OFF))

/* viewUnified2.so 4.04: "model/AUDIO_LEVEL_METER" (+0x743a5e), "model/MIC" (+0x72619c), and the PLT stub Sony's meter
 * calls for BackupManager::Bkup_Read(int, void *) (+0x159c54: add ip,pc,#0x700000; add ip,ip,#0x8a000;
 * ldr pc,[ip,#0x688]! = jump through Bkup_Read's GOT slot +0x8e42e4). */
static const char AM_S_ALM[24] = { 'm', 'o', 'd', 'e', 'l', '/', 'A', 'U', 'D', 'I', 'O', '_', 'L', 'E', 'V', 'E', 'L', '_',
                                   'M', 'E', 'T', 'E', 'R', 0 };
static const char AM_S_MIC[10] = { 'm', 'o', 'd', 'e', 'l', '/', 'M', 'I', 'C', 0 };
static const uint8_t AM_FP_BKUP[12] = { 0x07, 0xc6, 0x8f, 0xe2, 0x8a, 0xca, 0x8c, 0xe2, 0x88, 0xf6, 0xbc, 0xe5 };
#define AM_NEED 0xfu

typedef int32_t (*am_bk_t)(int32_t id, void *buf);

static void am_reset(void)
{
    volatile uint8_t *p = (volatile uint8_t *)AM;
    for (uint32_t i = 0; i < sizeof(struct am_state); i++) p[i] = 0u;
}

static void am_on(volatile struct hud_state *s)
{
    am_reset();
    volatile struct am_state *a = AM;
    uint32_t b = 0u;
    if (ex_str_match(hud_vu_api[18], AM_S_ALM, (int)sizeof(AM_S_ALM))) b |= 1u;
    if (ex_str_match(hud_vu_api[19], AM_S_MIC, (int)sizeof(AM_S_MIC))) b |= 2u;
    if (fp_match_n(hud_vu_api[20], AM_FP_BKUP, (int)sizeof(AM_FP_BKUP))) b |= 4u;
    if ((s->ex_fp & MR_NEED) == MR_NEED) b |= 8u;
    a->fp = b;
    for (int i = 0; i < AM_N; i++) a->thr[i] = 0xffffu;
    a->rule = a->mic = 0xfffffffeu;
    cs_log(HUD_LOG, "hud_am_fp", b);               /* 0xf = the meter can be drawn */
}

static int am_ok(void) { return (AM->fp & AM_NEED) == AM_NEED; }

static void am_log(const char *tag, uint32_t v)
{
    volatile struct am_state *a = AM;
    if (a->logs >= AM_LOG_MAX) return;
    a->logs++;
    cs_log(HUD_LOG, tag, v);
}

/* Sony's read-only backup getter into a zeroed 32-byte buffer (Sony's own slots are 1 or 2 bytes). 0 = read. */
static int32_t am_bk(uint32_t id, uint8_t *buf)
{
    for (volatile int i = 0; i < 32; i++) buf[i] = 0u;
    return ((am_bk_t)(uintptr_t)hud_vu_api[20])((int32_t)id, buf);
}

/* A type-6 element's two halfwords (CH1, CH2); 0 when the element or its data pointer is missing. */
static int am_pair(struct mr_list *pl, uint32_t id, uint16_t *out, uint32_t *e5)
{
    const uint32_t *e = ((mr_find_t)hud_obj_api[11])(pl, id, 6u);
    if (!e) return 0;
    uint32_t p = e[4];
    if (p < 0x10000u || (p & 1u)) return 0;
    const volatile uint16_t *h = (const volatile uint16_t *)(uintptr_t)p;
    out[0] = h[0];
    out[1] = h[1];
    if (e5) *e5 = e[5];
    return 1;
}

static uint32_t am_int(struct mr_list *pl, uint32_t id)
{
    const uint32_t *e = mr_find(pl, id);
    return e ? e[4] : 0xffffffffu;
}

/* Sony's raw -> steps (+0x4a1738): the highest step whose threshold is below raw; step 15 only with mic6. */
static uint32_t am_steps(volatile const struct am_state *a, uint32_t raw)
{
    for (int i = AM_N - 1; i >= 0; i--) {
        if (i == AM_N - 1 && !a->mic6) continue;
        if (a->thr[i] < raw) return (uint32_t)i + 1u;
    }
    return 0u;
}

/* From ex_read (UI thread, inside postRender, outside the scene), with Hide on. n = Exposure Info read count. */
static void am_read(volatile struct hud_state *s, uint32_t n)
{
    volatile struct am_state *a = AM;
    (void)s;
    if (!am_ok()) return;
    const char *alm = (const char *)(uintptr_t)hud_vu_api[18];
    uint8_t buf[32];
    if (!a->thr_done) {                                  /* once per ON, as Sony's widget does at its start */
        a->thr_done = 1u;
        for (int i = 0; i < AM_N; i++) {
            int32_t r = am_bk(AM_ID_THR0 + (uint32_t)i, buf);
            a->thr[i] = r == 0 ? (uint16_t)(buf[0] | ((uint32_t)buf[1] << 8)) : 0xffffu;
            cs_log(HUD_LOG, "hud_am_thr", ((uint32_t)i << 16) | a->thr[i]);
        }
    }
    struct mr_list pl;
    if (n % EX_WB_N == 0u) {                             /* Sony's show rule (logged) and the mic type */
        int32_t r = am_bk(AM_ID_SHOW, buf);
        uint32_t v = 0xffffu;
        if (mr_open(&pl, alm, 1u)) v = am_int(&pl, 0x101u) & 0xffffu;
        mr_close(&pl);
        uint32_t rule = ((r == 0 ? (uint32_t)buf[0] : 0xffu) << 16) | v;
        if (rule != a->rule) { a->rule = rule; am_log("hud_am_rule", rule); }
        uint32_t m = 0xffffffffu;
        if (mr_open(&pl, (const char *)(uintptr_t)hud_vu_api[19], 7u)) m = am_int(&pl, AM_MIC_ID);
        mr_close(&pl);
        a->mic6 = m == 6u ? 1u : 0u;
        if (m != a->mic) { a->mic = m; am_log("hud_am_mic", m); }
    }
    uint16_t x[2] = { 0u, 0u }, y[2] = { 0u, 0u };
    uint32_t e5 = 0u;
    int okx = 0, oky = 0;
    if (mr_open(&pl, alm, 2u)) okx = am_pair(&pl, 0x104u, x, &e5);
    mr_close(&pl);
    if (mr_open(&pl, alm, 3u)) oky = am_pair(&pl, 0x105u, y, (uint32_t *)0);
    mr_close(&pl);
    a->reads++;
    a->n++;
    if (okx && oky) a->data++;
    if (okx && !a->e_logged) { a->e_logged = 1u; am_log("hud_am_e", e5); }   /* the block's next word (a size?) */
    for (int c = 0; c < 2; c++) {
        a->a[c] = okx ? x[c] : 0u;
        a->b[c] = oky ? y[c] : 0u;
        if (a->a[c] > a->mx_a[c]) a->mx_a[c] = a->a[c];
        if (a->b[c] > a->mx_b[c]) a->mx_b[c] = a->b[c];
        uint32_t p = am_steps(a, a->a[c]), q = am_steps(a, a->b[c]);
        a->lv[c] = (uint8_t)(p < q ? p : q);
        a->pk[c] = (uint8_t)(p < q ? q : p);
    }
    if (a->a[0] | a->a[1] | a->b[0] | a->b[1]) {         /* the first sound: raw samples, for the scale */
        am_log("hud_am_s", ((uint32_t)a->a[0] << 16) | a->a[1]);
        am_log("hud_am_p", ((uint32_t)a->b[0] << 16) | a->b[1]);
    }
}

/* Log window (pr_log): reads << 16 | reads with both blocks; highest raw per id. */
static void am_log_window(void)
{
    volatile struct am_state *a = AM;
    if (!a->reads) return;
    uint32_t r = a->reads > 0xffffu ? 0xffffu : a->reads, d = a->data > 0xffffu ? 0xffffu : a->data;
    cs_log(HUD_LOG, "hud_am_n", (r << 16) | d);
    cs_log(HUD_LOG, "hud_am_mx", ((uint32_t)a->mx_a[0] << 16) | a->mx_a[1]);
    cs_log(HUD_LOG, "hud_am_pmx", ((uint32_t)a->mx_b[0] << 16) | a->mx_b[1]);
    a->reads = a->data = 0u;
    a->mx_a[0] = a->mx_a[1] = a->mx_b[0] = a->mx_b[1] = 0u;
}

static const hud_gpu_color_t *am_col(int i)              /* step i (1..15): white, amber 12-13, red 14-15 */
{
    return i >= 14 ? &EX_RED : i >= 12 ? &EX_AMBER : &EX_WHITE;
}

/* Width of the meter for a style: 1 Segments, 2 Lines, 3 Butterfly (compact in the Open Gate Top row). */
static int am_width(uint32_t style, int strip)
{
    return style == 3u ? (strip ? 61 : 93) : 59;
}

/* Design A "twin segments": 15 blocks of 3 x 4 px (1 px apart), CH1 rows y+1..y+4, CH2 rows y+7..y+10. */
static int am_draw_seg(void *canvas, volatile const struct am_state *a, int x, int y)
{
    for (int c = 0; c < 2; c++)
        for (int i = 1; i <= AM_N; i++) {
            int lit = i <= a->lv[c] || i == a->pk[c];
            gpu_fill_rect(canvas, x + (i - 1) * 4, y + 1 + c * 6, 3, 4, lit ? am_col(i) : &EX_DIM);
        }
    return 2 * AM_N;
}

/* Design B "twin lines": a dim 1 px track with a red end (8 px), a 2 px level line (white, amber over the last 16 px,
 * red over the last 8), a 1 x 4 peak tick. CH1 line rows y+2..y+3, CH2 y+8..y+9. */
static int am_draw_lines(void *canvas, volatile const struct am_state *a, int x, int y)
{
    const int L = 59;
    int n = 0;
    for (int c = 0; c < 2; c++) {
        int yy = y + 2 + c * 6, w = a->lv[c] * L / AM_N;
        gpu_fill_rect(canvas, x, yy + 1, L, 1, &EX_DIM);
        gpu_fill_rect(canvas, x + L - 8, yy + 1, 8, 1, &EX_RED);
        n += 2;
        int w1 = w < L - 16 ? w : L - 16, w2 = w < L - 8 ? w : L - 8;
        if (w1 > 0) { gpu_fill_rect(canvas, x, yy, w1, 2, &EX_WHITE); n++; }
        if (w2 > L - 16) { gpu_fill_rect(canvas, x + L - 16, yy, w2 - (L - 16), 2, &EX_AMBER); n++; }
        if (w > L - 8) { gpu_fill_rect(canvas, x + L - 8, yy, w - (L - 8), 2, &EX_RED); n++; }
        if (a->pk[c]) {
            gpu_fill_rect(canvas, x + a->pk[c] * L / AM_N - 1, yy - 1, 1, 4, am_col(a->pk[c]));
            n++;
        }
    }
    return n;
}

/* Design C "butterfly": a grey centre tick (1 x 10), CH1 grows left, CH2 right; 2 px blocks 3 px apart (band) or
 * 1 px blocks 2 px apart (Open Gate Top row), rows y+3..y+6. x = the left edge. */
static int am_draw_fly(void *canvas, volatile const struct am_state *a, int x, int y, int strip)
{
    int pitch = strip ? 2 : 3, bw = strip ? 1 : 2, cx = x + (strip ? 30 : 46);
    gpu_fill_rect(canvas, cx, y, 1, 10, &EX_GREY);
    for (int i = 1; i <= AM_N; i++) {
        for (int c = 0; c < 2; c++) {
            int lit = i <= a->lv[c] || i == a->pk[c];
            int xx = c == 0 ? cx - pitch * i - (bw - 1) : cx + pitch * i;   /* band: 2 px blocks, symmetric gaps */
            gpu_fill_rect(canvas, xx, y + 3, bw, 4, lit ? am_col(i) : &EX_DIM);
        }
    }
    return 1 + 2 * AM_N;
}

/* In the top bar, right-aligned left of PP (or the battery) at xr_pp; text top y. Returns the rectangles drawn. */
static int am_draw_top(void *canvas, volatile const struct hud_state *s, int xr_pp, int y, int strip)
{
    volatile struct am_state *a = AM;
    uint32_t st = CFG(CFG_SONY);
    a->drawn = 0u;
    if (!am_ok() || st < 1u || st > 3u) return 0;
    int w = am_width(st, strip), x = xr_pp - (strip ? AM_STRIP_GAP : AM_BAND_GAP) - w;
    if (x < (strip ? AM_STRIP_MIN_X : AM_BAND_MIN_X)) {  /* does not fit: no meter (logged once per ON) */
        if (!a->fit_logged) { a->fit_logged = 1u; cs_log(HUD_LOG, "hud_am_fit", (uint32_t)x & 0xffffu); }
        return 0;
    }
    a->drawn = 1u;
    (void)s;
    int n = 0;
    if (ex_see()) {                                      /* h18 see-through: one dark backing, 1 px round the meter */
        gpu_fill_rect(canvas, x - 1, st == 3u ? y - 1 : y, w + 2, 12, &EX_BLACK);
        n = 1;
    }
    if (st == 1u) return n + am_draw_seg(canvas, a, x, y);
    if (st == 2u) return n + am_draw_lines(canvas, a, x, y);
    return n + am_draw_fly(canvas, a, x, y, strip);
}

/* Each strip draw starts with no meter drawn (the top bar may be off). */
static void am_begin(void) { AM->drawn = 0u; }

/* For the render hook: 1 = a meter is on screen and it is not silent. */
static uint32_t am_live(void)
{
    volatile struct am_state *a = AM;
    return a->drawn && (a->lv[0] | a->lv[1] | a->pk[0] | a->pk[1]) ? 1u : 0u;
}
