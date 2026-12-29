/* h17 Both Screens (h17c timing): TEST BUILD ONLY (build_cinema_hud.py --hdinfo = the h15b display probe + this). EXPERIMENTAL.
 *
 * Owner (2026-12-24): in 1080p with an HDMI monitor, the camera screen must stay on AND the monitor must show the info.
 * Sony's choice (viewUnified4 4.04 +0xfd3ac, viewUnified2 enter / exitConcurrentHdmiMode, see
 * docs/HDMI_4K_OVERLAY_RESEARCH.md): HDMI Info. Display On = HDMI only (camera screen off); Off = camera screen + HDMI,
 * and enterConcurrentHdmiMode(false) sends ("model/DISPLAY", 0x13, {0x12006010: 0}) (+0x2d1a0c), the HDMI info layer
 * off. The h16 run proved 0x12006010 is that info layer (our {0} took the info off the monitor, camera screen stayed
 * off), and klauckter's camera-tested 4K patch sends {0x12006010: 1} in this same concurrent mode instead of 0, which
 * gives camera screen + info on the monitor (owner-verified 4K run, 2026-12-24).
 *
 * This test does the same without a code patch, only with MODS > Cinema HUD > HDMI 4K Info+Face: Both Screens (a third
 * value of the 7th item, this build only; it leaves the HDMI 4K patches off): while HDMI is connected (line-out type
 * 4), Bkup 0x01070a47 == 0 (Info Off), Bkup 0x01070b63 == 1 (Sony's own send condition), Bkup 0x01070ee6 == 0 (4K
 * Output Sel. as in klauckter's patch), Sony reports the camera screen on (group 0x20 id 0x1200600b == 1) and the info
 * layer off (group 0x0c id 0x1200600b == 0; camera runs: it follows every {0x12006010} request) for DS_SETTLE_MS
 * (h17b/h17c; h17 also waited for the end of a recording): one call of Sony's own helper +0x2d196c ({0x12006010: 1},
 * what Sony itself sends at HDMI unplug).
 * "@M00B" (face frame destination) is left as Sony sets it (3).
 *   - Judged DS_CHECK_MS later: layer read on at any poll since = hud_ds_ok.
 *   - Sony sets the layer back to 0 on its own: about 1.5 s after each DISP press and about 5 s after each menu (camera
 *     run hud_hdinfo, 2026-12-24). h17b: a new request follows once the layer reads 0 for DS_SETTLE_MS and Sony's screen
 *     (live-view items tracked by Sony Info, menu, recording, HDMI / Info / screen state) has been still for
 *     DS_QUIET_MS. h17 judged a request that a later DISP press undid as failed and stopped for good: the camera run's
 *     info never came back after DISP. Now a request whose window saw Sony's screen change is hud_ds_skip, not a fail.
 *   - h17c (camera run hud_hdinfo_b, 2026-12-24: the info came back 4-5 s after each DISP press and menu, and not at
 *     all while recording; owner: too slow, and it must come back while recording): Sony's own reset comes ~1.1-1.5 s
 *     after DISP and ~1.3-2.7 s after REC starts; after it we waited 0.5 s polls + 2 s quiet + 1 s settle + 3 s gap. Now
 *     DS_POLL_MS 150 (the render hook steps the HUD that often while we wait: RH bit 5), DS_SETTLE_MS 300,
 *     DS_QUIET_MS 500, DS_GAP_MS 1000, and recording no longer waits: the same request Sony itself sends at HDMI
 *     unplug, also while recording (klauckter's camera-tested 4K patch has Sony's own enter send it at REC start).
 *   - Guards: at least DS_GAP_MS between requests, at most DS_SEND_MAX per HDMI connection. A real fail (layer never
 *     on, Sony's screen unchanged) = hud_ds_fail and a DS_BACK_MS pause; DS_FAIL_MAX fails in a row = hud_ds_stop
 *     (nothing more until HDMI, Info, the camera screen or the option changes). Sony turning the layer off with no
 *     screen change, DS_FLAP_MAX times = hud_ds_flap and a DS_BACK_MS pause; DS_FLAP_MAX such pauses = hud_ds_stop.
 *   - Undo: option set away from Both Screens, or Cinema HUD OFF, while the same conditions hold and the layer is 1:
 *     one call of Sony's own helper +0x2d1a0c ({0x12006010: 0} = Sony's own Info Off state).
 *   - HDMI unplugged / Info On: Sony sends its own requests; nothing of ours is left to undo.
 * Fail closed: both helpers (80 bytes each) and the three literals must hold the 4.04 bytes, the probe's
 * "model/DISPLAY" part, the audio meter's Bkup_Read stub and the model reader must match (hud_ds_fp 0000071f).
 * No /dev/mem, no code patch, no backup write: Sony's own request, through Sony's own code, in RAM only.
 * Log (at most DS_LOG_MAX lines per ON): hud_ds_t <ms since ON> before each event, hud_ds_st <line-out type << 24 |
 * screen << 16 | Info << 8 | Bkup 0x01070b63> and hud_ds_ly <layer << 8 | 4K Output Sel.> on change (ff = not read),
 * hud_ds_send <sends>, hud_ds_ok <layer>, hud_ds_skip <layer>, hud_ds_fail <fails in a row>, hud_ds_flap <pauses>,
 * hud_ds_stop <count>, hud_ds_max, hud_ds_undo <1 sent, 0 not needed>. */
extern const uint32_t hud_ds_api[] __attribute__((visibility("hidden")));

#if HUD_DPROBE
#define DS_OFF        (DP_OFF + DP_BYTES)
#define DS_DISPLAY_STR (hud_dp_api[10])
#else
#define DS_OFF        (FFC_UI_OFF + FFC_UI_BYTES)
static const char DS_S_DISPLAY[14] = { 'm', 'o', 'd', 'e', 'l', '/', 'D', 'I', 'S', 'P', 'L', 'A', 'Y', 0 };
#define DS_DISPLAY_STR (hud_ds_api[8])
#endif
#define DS_BYTES      64u
#define DS_POLL_MS         150u           /* h17c: when HDMI is connected (the render hook steps this often while waiting) */
#define DS_UNPLUG_POLL_MS  500u           /* while HDMI is unplugged: cheap single line-out check every 500 ms */
#define DS_SETTLE_MS  300u                /* h17c (h17b 1000): the layer must read 0 this long before we ask */
#define DS_QUIET_MS   500u                /* h17c (h17b 2000): and Sony's screen must be still this long */
#define DS_CHECK_MS   1500u               /* a request is judged this long after it (h17b 3000) */
#define DS_GAP_MS     1000u               /* h17c (h17b 3000) */
#define DS_WIN_MS     8000u               /* h17b: a reset this soon after a screen change is Sony's (DISP, menu ~5 s) */
#define DS_BACK_MS    30000u              /* h17b: pause after a fail or DS_FLAP_MAX resets with no screen change */
#define DS_FAIL_MAX   3u
#define DS_FLAP_MAX   3u
#define DS_SEND_MAX   200u                /* h17b: per HDMI connection (one per DISP press / menu) */
#define DS_LOG_MAX    600u
#define DS_ID_INFO    0x01070a47u         /* Bkup: HDMI Info. Display (Sony's == 1 test, viewUnified2 +0x2d193c) */
#define DS_ID_B63     0x01070b63u         /* Bkup: Sony's enter / exit send their screen request only when == 1 */
#define DS_ID_LOT     0x12006007u         /* model/DISPLAY group 6: line-out type (4 = HDMI connected) */
#define DS_ID_SCR     0x1200600bu         /* model/DISPLAY group 0x20: camera screen (1 on, 0 off) */
#define DS_G_LOT      6u
#define DS_G_SCR      0x20u
#define DS_G_LY       0x0cu               /* h17: group 0x0c id 0x1200600b follows the HDMI info layer (camera runs) */
#define DS_ID_OSS     0x01070ee6u         /* h17: Bkup 4K Output Sel. (klauckter: 0 = memory card + HDMI) */
#define DS_NEED       0x77fu              /* 7 parts (0..4 + FB_ON/FB_OFF) + probe name (0x100) + Bkup_Read stub (0x200) + model reader (0x400) */
#define DS_PATCH_LEN  18u                 /* viewUnified2 +0x2d2b80..+0x2d2b91 inside enterConcurrentHdmiMode */

struct ds_state {
    uint32_t fp, t0, logs, tms;
    uint32_t poll_ms, cond_ms, send_ms, st;
    uint32_t ly;            /* h17: last (info layer << 8 | 4K Output Sel.) logged */
    uint32_t sig, ev_ms;    /* h17b: Sony's screen signature (ds_sig), when it last changed (0 = not yet) */
    uint32_t back_ms;       /* h17b: pause start (0 = none) */
    uint8_t sends, sent, check, stopped;
    uint8_t maxed, fails, flaps, rounds;   /* h17b: fails in a row; resets with no screen change; flap pauses */
    uint8_t seen_on, was_on, patched, patch_st;   /* h17b layer flags; h17d zero-dropout patch owner + settled flag */
};
_Static_assert(sizeof(struct ds_state) <= DS_BYTES, "Both Screens state must fit its BSS part");
#define DS ((volatile struct ds_state *)(__smod_bss + DS_OFF))

typedef void (*ds_req_t)(void);

/* viewUnified2 4.04 +0x2d1a0c ({0x12006010: 0}) and +0x2d196c ({0x12006010: 1}): push {r4,r5,r7,lr}; operator new
 * (0x14) + ParamList(0); a value param; ParamList::add(0x12006010); requestModelExecute("model/DISPLAY", 0x13) through
 * the veneer +0x15aa54; literal pool (0x12006010, the name's pc offset). They differ in one byte (movs r1, #0 / #1). */
static const uint8_t DS_FP_ON[80] = {
    0xb0,0xb5,0x14,0x20,0x00,0xaf,0x86,0xf6,0x34,0xee,0x00,0x21,0x04,0x46,0x8b,0xf6,0x0a,0xec,0xc4,0xb1,
    0x14,0x20,0x86,0xf6,0x2c,0xee,0x00,0x21,0x05,0x46,0x8f,0xf6,0xcf,0xfe,0x20,0x46,0x2a,0x46,0x08,0x49,
    0x8a,0xf6,0xc0,0xee,0x07,0x48,0x13,0x21,0x22,0x46,0x78,0x44,0xbd,0xe8,0xb0,0x40,0x89,0xf6,0x06,0xb8,
    0x20,0x46,0x88,0xf6,0x0c,0xe9,0x88,0xf6,0xac,0xe8,0xb0,0xbd,0x10,0x60,0x00,0x12,0x9d,0xe6,0x36,0x00 };
static const uint8_t DS_FP_OFF[80] = {
    0xb0,0xb5,0x14,0x20,0x00,0xaf,0x86,0xf6,0x84,0xee,0x00,0x21,0x04,0x46,0x8b,0xf6,0x5a,0xec,0xc4,0xb1,
    0x14,0x20,0x86,0xf6,0x7c,0xee,0x01,0x21,0x05,0x46,0x8f,0xf6,0x1f,0xff,0x20,0x46,0x2a,0x46,0x08,0x49,
    0x8a,0xf6,0x10,0xef,0x07,0x48,0x13,0x21,0x22,0x46,0x78,0x44,0xbd,0xe8,0xb0,0x40,0x89,0xf6,0x56,0xb8,
    0x20,0x46,0x88,0xf6,0x5c,0xe9,0x88,0xf6,0xfc,0xe8,0xb0,0xbd,0x10,0x60,0x00,0x12,0x3d,0xe7,0x36,0x00 };
static const uint8_t DS_FP_INFO[4] = { 0x47, 0x0a, 0x07, 0x01 };   /* +0x2d1968 */
static const uint8_t DS_FP_B63[4]  = { 0x63, 0x0b, 0x07, 0x01 };   /* +0x2d1938 */
static const uint8_t DS_FP_LOT[4]  = { 0x07, 0x60, 0x00, 0x12 };   /* +0x2d1280 */
/* viewUnified2 4.04 +0x2d1a5c (@M00B 0x78 {0x36f: 7}, Face Box on) and +0x2d19bc (@M00B 0x78 {0x36f: 3}, stock). */
static const uint8_t DS_FP_FB_ON[76] = {
    0xb0,0xb5,0x14,0x20,0x00,0xaf,0x86,0xf6,0x0c,0xee,0x00,0x21,0x04,0x46,0x8b,0xf6,0xe2,0xeb,0xcc,0xb1,
    0x14,0x20,0x86,0xf6,0x04,0xee,0x07,0x21,0x05,0x46,0x8f,0xf6,0xa7,0xfe,0x20,0x46,0x2a,0x46,0x40,0xf2,
    0x6f,0x31,0x8a,0xf6,0x98,0xee,0x07,0x48,0x78,0x21,0x22,0x46,0x78,0x44,0xbd,0xe8,0xb0,0x40,0x88,0xf6,
    0xdd,0xbf,0x20,0x46,0x88,0xf6,0xe2,0xe8,0x88,0xf6,0x82,0xe8,0xb0,0xbd,0x00,0xbf };
static const uint8_t DS_FP_FB_OFF[76] = {
    0xb0,0xb5,0x14,0x20,0x00,0xaf,0x86,0xf6,0x5c,0xee,0x00,0x21,0x04,0x46,0x8b,0xf6,0x32,0xec,0xcc,0xb1,
    0x14,0x20,0x86,0xf6,0x54,0xee,0x03,0x21,0x05,0x46,0x8f,0xf6,0xf7,0xfe,0x20,0x46,0x2a,0x46,0x40,0xf2,
    0x6f,0x31,0x8a,0xf6,0xe8,0xee,0x07,0x48,0x78,0x21,0x22,0x46,0x78,0x44,0xbd,0xe8,0xb0,0x40,0x89,0xf6,
    0x2d,0xb8,0x20,0x46,0x88,0xf6,0x32,0xe9,0x88,0xf6,0xd2,0xe8,0xb0,0xbd,0x00,0xbf };
/* viewUnified2 4.04 +0x2d2b80..+0x2d2b91 inside enterConcurrentHdmiMode:
 * stock  = bne +0x2d2b88; mov r0,r4; bl +0x2d1a0c ({0x12006010:0}); mov r0,r4; bl +0x2d19bc ({0x36f:3}); add.w r0,r7,#0x10
 * target = bne +0x2d2b88; mov r0,r4; bl +0x2d196c ({0x12006010:1}); mov r0,r4; bl +0x2d1a5c ({0x36f:7}); add.w r0,r7,#0x10 */
static const uint8_t DS_PATCH_STOCK[DS_PATCH_LEN] = {
    0x02,0xd1,0x20,0x46,0xfe,0xf7,0x42,0xff,0x20,0x46,0xfe,0xf7,0x17,0xff,0x07,0xf1,0x10,0x00 };
static const uint8_t DS_PATCH_TARGET[DS_PATCH_LEN] = {
    0x02,0xd1,0x20,0x46,0xfe,0xf7,0xf2,0xfe,0x20,0x46,0xfe,0xf7,0x67,0xff,0x07,0xf1,0x10,0x00 };

/* h17b: ordinary lines stop DS_LOG_KEEP short of DS_LOG_MAX, which stay for the key ones (stop, max, undo). */
#define DS_LOG_KEEP   16u
#define ds_log(d, now, tag, v)  ds_log_n(d, now, tag, v, DS_LOG_MAX - DS_LOG_KEEP)
#define ds_logk(d, now, tag, v) ds_log_n(d, now, tag, v, DS_LOG_MAX)
static void ds_log_n(volatile struct ds_state *d, uint32_t now, const char *tag, uint32_t v, uint32_t lim)
{
    if (d->logs + 2u > lim) return;
    if (d->tms != now) { d->tms = now; d->logs++; cs_log(HUD_LOG, "hud_ds_t", now - d->t0); }
    d->logs++;
    cs_log(HUD_LOG, tag, v);
}

static void ds_on(volatile struct hud_state *s)
{
    volatile struct ds_state *d = DS;
    volatile uint8_t *p = (volatile uint8_t *)d;
    for (uint32_t i = 0; i < sizeof(struct ds_state); i++) p[i] = 0u;
    uint32_t b = 0u;
    if (fp_match_n(hud_ds_api[0], DS_FP_ON, (int)sizeof(DS_FP_ON)))     b |= 1u << 0;
    if (fp_match_n(hud_ds_api[1], DS_FP_OFF, (int)sizeof(DS_FP_OFF)))   b |= 1u << 1;
    if (fp_match_n(hud_ds_api[2], DS_FP_INFO, (int)sizeof(DS_FP_INFO))) b |= 1u << 2;
    if (fp_match_n(hud_ds_api[3], DS_FP_B63, (int)sizeof(DS_FP_B63)))       b |= 1u << 3;
    if (fp_match_n(hud_ds_api[4], DS_FP_LOT, (int)sizeof(DS_FP_LOT)))       b |= 1u << 4;
    if (fp_match_n(hud_ds_api[5], DS_FP_FB_ON, (int)sizeof(DS_FP_FB_ON)))   b |= 1u << 5;
    if (fp_match_n(hud_ds_api[6], DS_FP_FB_OFF, (int)sizeof(DS_FP_FB_OFF))) b |= 1u << 6;
#if HUD_DPROBE
    if (DP->fp & (1u << 10)) b |= 0x100u;                    /* "model/DISPLAY" (the probe's part 10) */
#else
    if (ex_str_match(hud_ds_api[8], DS_S_DISPLAY, (int)sizeof(DS_S_DISPLAY))) b |= 0x100u;
#endif
    if (AM->fp & 4u) b |= 0x200u;                            /* BackupManager::Bkup_Read's PLT stub */
    if ((s->ex_fp & MR_NEED) == MR_NEED) b |= 0x400u;        /* getModelInfo + ParamList */
    d->fp = b;
    d->t0 = cs_now_ms();
    d->st = 0xffffffffu;
    d->ly = 0xffffffffu;
    d->sig = 0xffffffffu;                                    /* h17b: the first poll counts as a screen change */
    cs_log(HUD_LOG, "hud_ds_fp", b);
}

static uint32_t ds_bk(uint32_t id)
{
    uint8_t buf[32];
    if (am_bk(id, buf) != 0) return 0xffffffffu;
    return buf[0] | ((uint32_t)buf[1] << 8) | ((uint32_t)buf[2] << 16) | ((uint32_t)buf[3] << 24);
}

static uint32_t ds_model(uint32_t group, uint32_t id)
{
    struct mr_list pl;
    uint32_t v = 0xffffffffu;
    if (mr_open(&pl, (const char *)(uintptr_t)DS_DISPLAY_STR, group)) {
        const uint32_t *e = mr_find(&pl, id);
        if (e) v = e[4];
    }
    mr_close(&pl);
    return v;
}

/* Sony's +0x2d193c / +0x2d190c read the backup into a zeroed 32-bit word and test the whole word == 1: same here
 * (a failed read = ff, anything above fd = fe, so "== 1" is Sony's test). */
static uint32_t ds_b1(uint32_t v) { return v == 0xffffffffu ? 0xffu : (v > 0xfdu ? 0xfeu : v); }
static uint32_t ds_m1(uint32_t v) { return v > 0xffu ? 0xffu : v; }

/* Fresh reads: line-out type, screen, Info, Bkup 0x01070b63 (ff = not read); returns them packed. */
static uint32_t ds_read(uint32_t *lot, uint32_t *scr, uint32_t *info, uint32_t *b63)
{
    *lot = ds_m1(ds_model(DS_G_LOT, DS_ID_LOT));
    *scr = ds_m1(ds_model(DS_G_SCR, DS_ID_SCR));
    *info = ds_b1(ds_bk(DS_ID_INFO));
    *b63 = ds_b1(ds_bk(DS_ID_B63));
    return (*lot << 24) | (*scr << 16) | (*info << 8) | *b63;
}

/* Fresh reads of the info layer and 4K Output Sel. (ff = not read), packed layer << 8 | oss. */
static uint32_t ds_ly(uint32_t *ly, uint32_t *oss)
{
    *ly = ds_m1(ds_model(DS_G_LY, DS_ID_SCR));
    *oss = ds_b1(ds_bk(DS_ID_OSS));
    return (*ly << 8) | *oss;
}

/* Sony's concurrent mode with the info layer requested off by Sony: HDMI, Info Off, its send condition, 4K Output Sel.
 * normal, camera screen on. */
static int ds_cond(uint32_t lot, uint32_t scr, uint32_t info, uint32_t b63, uint32_t oss)
{
    return lot == 4u && info == 0u && b63 == 1u && oss == 0u && scr == 1u;
}

static void ds_note(volatile struct ds_state *d, uint32_t now, uint32_t st, uint32_t l)
{
    if (st != d->st) { d->st = st; ds_log(d, now, "hud_ds_st", st); }
    if (l != d->ly) { d->ly = l; ds_log(d, now, "hud_ds_ly", l); }
}

/* h17d: enterConcurrentHdmiMode 18-byte code patch (+0x2d2b80). Returns 1 stock, 2 target, 0 foreign. */
static uint32_t ds_patch_state(void)
{
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)hud_ds_api[7];
    uint32_t s_ok = 1u, t_ok = 1u;
    for (uint32_t k = 0; k < DS_PATCH_LEN; k++) {
        uint8_t b = p[k];
        if (b != DS_PATCH_STOCK[k]) s_ok = 0u;
        if (b != DS_PATCH_TARGET[k]) t_ok = 0u;
    }
    return t_ok ? 2u : (s_ok ? 1u : 0u);
}

static void ds_patch_pages(uint32_t *lo, uint32_t *len)
{
    uint32_t a = hud_ds_api[7];
    *lo = a & ~0xfffu;
    *len = ((a + DS_PATCH_LEN + 0xfffu) & ~0xfffu) - *lo;
}

static void ds_patch_write(int target)
{
    uint32_t a = hud_ds_api[7];
    const uint8_t *src = target ? DS_PATCH_TARGET : DS_PATCH_STOCK;
    for (uint32_t k = 0; k < DS_PATCH_LEN; k += 2u) {
        volatile uint16_t *p = (volatile uint16_t *)(uintptr_t)(a + k);
        uint16_t v = (uint16_t)(src[k] | ((uint16_t)src[k + 1u] << 8));
        if (*p != v) *p = v;
    }
    cs_sc3(HDMI_NR_CACHEFLUSH, (long)a, (long)(a + DS_PATCH_LEN), 0);
}

static void ds_patch_set(volatile struct hud_state *s, int on)
{
    volatile struct ds_state *d = DS;
    if ((d->fp & DS_NEED) != DS_NEED) return;
    if (!on) {
        d->patch_st = 0u;
        if (d->patched != 1u) return;
        uint32_t st = ds_patch_state();
        if (st == 1u) {
            d->patched = 0u;
            return;
        }
        if (st != 2u) {
            d->patched = 0u;
            cs_log(HUD_LOG, "hud_dsp_bad", st);
            return;
        }
        uint32_t lo, len;
        ds_patch_pages(&lo, &len);
        if (cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RWX) != 0) {
            d->patched = 0u;
            cs_log(HUD_LOG, "hud_dsp_mprot", 1u);
            return;
        }
        ds_patch_write(0);
        uint32_t got = ds_patch_state();
        if (got != 1u) {
            ds_patch_write(1);
            uint32_t back = ds_patch_state();
            cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RX);
            cs_log(HUD_LOG, "hud_dsp_rollback", (got << 8) | back);
            d->patched = 0u;
            return;
        }
        cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RX);
        d->patched = 0u;
        cs_log(HUD_LOG, "hud_dsp_off", got);
        return;
    }
    if (d->patched == 1u || d->patch_st) return;
    if (s->hdmi == 1u) {
        d->patch_st = 1u;
        cs_log(HUD_LOG, "hud_dsp_busy", s->hdmi);
        return;
    }
    uint32_t st = ds_patch_state();
    if (st == 2u) {
        d->patch_st = 1u;
        cs_log(HUD_LOG, "hud_dsp_other", st);
        return;
    }
    if (st != 1u) {
        d->patch_st = 1u;
        cs_log(HUD_LOG, "hud_dsp_bad", st);
        return;
    }
    uint32_t lo, len;
    ds_patch_pages(&lo, &len);
    if (cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RWX) != 0) {
        d->patch_st = 1u;
        cs_log(HUD_LOG, "hud_dsp_mprot", 0u);
        return;
    }
    ds_patch_write(1);
    uint32_t got = ds_patch_state();
    if (got != 2u) {
        ds_patch_write(0);
        uint32_t back = ds_patch_state();
        cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RX);
        cs_log(HUD_LOG, "hud_dsp_rollback", (got << 8) | back);
        d->patch_st = 1u;
        return;
    }
    cs_sc3(HDMI_NR_MPROTECT, (long)lo, (long)len, HDMI_PROT_RX);
    d->patched = 1u;
    d->patch_st = 1u;
    cs_log(HUD_LOG, "hud_dsp_on", got);
}

/* Option left Both Screens, or Cinema HUD OFF: Sony's own Info Off + stock Face Box request, only if ours was active. */
static void ds_undo(volatile struct ds_state *d, uint32_t now)
{
    if ((!d->sent && d->patched != 1u) || (d->fp & DS_NEED) != DS_NEED) return;
    d->sent = 0u;
    d->check = 0u;
    uint32_t lot, scr, info, b63, ly, oss;
    uint32_t st = ds_read(&lot, &scr, &info, &b63);
    uint32_t l = ds_ly(&ly, &oss);
    ds_note(d, now, st, l);
    if (ds_cond(lot, scr, info, b63, oss) && ly == 1u) {
        ((ds_req_t)(uintptr_t)hud_ds_api[0])();
        ((ds_req_t)(uintptr_t)hud_ds_api[6])();
        ds_logk(d, now, "hud_ds_undo", 1u);
    } else {
        ds_logk(d, now, "hud_ds_undo", 0u);
    }
}

static void ds_off(volatile struct hud_state *s, uint32_t now)
{
    volatile struct ds_state *d = DS;
    ds_undo(d, now);
    ds_patch_set(s, 0);
}

/* h17b + h17d: Sony's screen signature (bit 31 always 0 so 0xffffffff sentinel forces the first poll as a screen change). */
static uint32_t ds_sig(volatile struct hud_state *s, uint32_t lot, uint32_t scr, uint32_t info)
{
    volatile struct si_state *si = SI;
    uint32_t chg = (si->hides + si->shows + si->ds_chg) & 0x7ffu;
    return (si->trk_n & 0x7fu) | (chg << 7) | ((si->full & 0x3fu) << 18) |
           ((s->busy & 1u) << 24) | ((s->rec & 1u) << 25) |
           ((lot == 4u) << 26) | ((scr == 1u) << 27) | ((info == 0u) << 28);
}

/* Conditions left (or the option): a new start, sends per connection kept. */
static void ds_rest(volatile struct ds_state *d)
{
    d->sent = d->check = d->stopped = 0u;
    d->fails = d->flaps = d->rounds = 0u;
    d->seen_on = d->was_on = 0u;
    d->cond_ms = d->back_ms = 0u;
}

/* From hud_step (Sony's UI thread, inside postRender, outside the scene), every HUD step while ON. */
static void ds_step(volatile struct hud_state *s, uint32_t now)
{
    volatile struct ds_state *d = DS;
    if ((d->fp & DS_NEED) != DS_NEED) return;
    if (CFG(CFG_HDMI) != 2u) {                               /* not Both Screens: undo + unpatch once, then stay idle */
        ds_off(s, now);
        ds_rest(d);
        RH->ds = 0u;
        return;
    }
    if (!d->patch_st) ds_patch_set(s, 1);                    /* h17d: apply zero-dropout patch once per selection */
    uint32_t hdmi_up = (d->st != 0xffffffffu && (d->st >> 24) == 4u) ? 1u : 0u;
    if (d->poll_ms && now - d->poll_ms < (hdmi_up ? DS_POLL_MS : DS_UNPLUG_POLL_MS)) return;
    d->poll_ms = now;
    RH->ds = 0u;                                             /* h17c: set again below only while we wait to send */
    if (!now) now = 1u;                                      /* 0 marks "no time" below */
    uint32_t lot = 0xffffffffu, scr, info, b63, ly, oss;
    if (!hdmi_up && d->st != 0xffffffffu) {
        lot = ds_m1(ds_model(DS_G_LOT, DS_ID_LOT));
        if (lot != 4u) { ds_rest(d); return; }               /* HDMI still unplugged: skip scr/info/b63/ly/oss IPCs */
    }
    uint32_t st = ds_read(&lot, &scr, &info, &b63);
    uint32_t l = ds_ly(&ly, &oss);
    ds_note(d, now, st, l);
    uint32_t sig = ds_sig(s, lot, scr, info);
    if (sig != d->sig) {                                     /* Sony's screen changed: it may reset the layer itself */
        d->sig = sig;
        d->ev_ms = now;
        d->flaps = d->rounds = 0u;
        d->back_ms = 0u;
    }
    if (lot != 4u) {                                         /* HDMI unplugged: a new connection starts fresh */
        ds_rest(d);
        d->sends = d->maxed = 0u;
        return;
    }
    if (!ds_cond(lot, scr, info, b63, oss)) { ds_rest(d); return; }   /* Info On, other settings, screen off: Sony's way */
    if (d->check) {                                          /* judge the last request */
        if (ly == 1u) d->seen_on = 1u;
        if (!d->seen_on) RH->ds = 1u;                        /* h17c: step soon until a poll sees it on (no false fail) */
        if (now - d->send_ms >= DS_CHECK_MS) {
            d->check = 0u;
            if (d->seen_on) { d->fails = 0u; ds_log(d, now, "hud_ds_ok", ly); }
            else if (d->ev_ms && (int32_t)(d->ev_ms - d->send_ms) > 0) ds_log(d, now, "hud_ds_skip", ly);
            else if (++d->fails >= DS_FAIL_MAX) { d->stopped = 1u; ds_logk(d, now, "hud_ds_stop", d->fails); }
            else { d->back_ms = now; ds_log(d, now, "hud_ds_fail", d->fails); }
        }
    }
    if (ly != 0u) {                                          /* layer on (or not read): wait (h17c: recording too) */
        d->was_on = (ly == 1u);
        d->cond_ms = 0u;
        return;
    }
    if (!d->cond_ms) {                                       /* the layer just read 0 */
        d->cond_ms = now;
        if (d->was_on && d->sent && !(d->ev_ms && now - d->ev_ms <= DS_WIN_MS) && ++d->flaps >= DS_FLAP_MAX) {
            d->flaps = 0u;                                   /* Sony keeps turning it off with no screen change */
            if (++d->rounds >= DS_FLAP_MAX) { d->stopped = 1u; ds_logk(d, now, "hud_ds_stop", d->rounds); }
            else { d->back_ms = now; ds_log(d, now, "hud_ds_flap", d->rounds); }
        }
        d->was_on = 0u;
        RH->ds = d->stopped ? 0u : 1u;                       /* h17c: step again soon */
        return;
    }
    if (d->stopped || d->check) return;
    if (d->back_ms && now - d->back_ms < DS_BACK_MS) return;
    if (d->sends >= DS_SEND_MAX) {
        if (!d->maxed) { d->maxed = 1u; ds_logk(d, now, "hud_ds_max", d->sends); }
        return;
    }
    RH->ds = 1u;                                             /* h17c: only time is left to wait: step again soon */
    if (now - d->cond_ms < DS_SETTLE_MS) return;
    if (d->ev_ms && now - d->ev_ms < DS_QUIET_MS) return;
    if (d->send_ms && now - d->send_ms < DS_GAP_MS) return;
    ((ds_req_t)(uintptr_t)hud_ds_api[1])();
    ((ds_req_t)(uintptr_t)hud_ds_api[5])();                  /* h17d: Face Box on HDMI monitor ({0x36f: 7}) */
    d->sends++;
    d->sent = 1u;
    d->check = 1u;
    d->seen_on = 0u;
    d->send_ms = now;
    d->back_ms = 0u;
    ds_log(d, now, "hud_ds_send", d->sends);                 /* RH->ds stays 1: step soon until the layer reads on */
}
