/* h17 Both Screens: TEST BUILD ONLY (build_cinema_hud.py --hdinfo = the h15b display probe + this). EXPERIMENTAL.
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
 * layer off (group 0x0c id 0x1200600b == 0; camera runs: it follows every {0x12006010} request) for DS_SETTLE_MS, and
 * not recording: one call of Sony's own helper +0x2d196c ({0x12006010: 1}, what Sony itself sends at HDMI unplug).
 * "@M00B" (face frame destination) is left as Sony sets it (3).
 *   - Judged DS_CHECK_MS later: layer 1 = hud_ds_ok; still 0 = hud_ds_fail, and no more requests until HDMI or a
 *     setting changes, or the option is set again (no blind retries).
 *   - Sony setting the layer back to 0 later (its enter runs again about 5 s after each menu) is a new event: at most
 *     DS_SEND_MAX requests per HDMI connection, at least DS_GAP_MS apart.
 *   - Undo: option set away from Both Screens, or Cinema HUD OFF, while the same conditions hold and the layer is 1:
 *     one call of Sony's own helper +0x2d1a0c ({0x12006010: 0} = Sony's own Info Off state).
 *   - HDMI unplugged / Info On: Sony sends its own requests; nothing of ours is left to undo.
 * Fail closed: both helpers (80 bytes each) and the three literals must hold the 4.04 bytes, the probe's
 * "model/DISPLAY" part, the audio meter's Bkup_Read stub and the model reader must match (hud_ds_fp 0000071f).
 * No /dev/mem, no code patch, no backup write: Sony's own request, through Sony's own code, in RAM only.
 * Log (at most DS_LOG_MAX lines per ON): hud_ds_t <ms since ON> before each event, hud_ds_st <line-out type << 24 |
 * screen << 16 | Info << 8 | Bkup 0x01070b63> and hud_ds_ly <layer << 8 | 4K Output Sel.> on change (ff = not read),
 * hud_ds_send <sends>, hud_ds_ok / hud_ds_fail <layer>, hud_ds_max, hud_ds_undo <1 sent, 0 not needed>. */
extern const uint32_t hud_ds_api[] __attribute__((visibility("hidden")));

#define DS_OFF        (DP_OFF + DP_BYTES)
#define DS_BYTES      64u
#define DS_POLL_MS    500u
#define DS_SETTLE_MS  2000u               /* Sony's screen-off must hold this long before we ask (no race with Sony) */
#define DS_CHECK_MS   3000u               /* a request is judged this long after it */
#define DS_GAP_MS     3000u
#define DS_SEND_MAX   40u               /* h17: per HDMI connection (Sony resets the layer after each menu) */
#define DS_LOG_MAX    400u              /* h17: 40 sends x ~8 lines fit */
#define DS_ID_INFO    0x01070a47u         /* Bkup: HDMI Info. Display (Sony's == 1 test, viewUnified2 +0x2d193c) */
#define DS_ID_B63     0x01070b63u         /* Bkup: Sony's enter / exit send their screen request only when == 1 */
#define DS_ID_LOT     0x12006007u         /* model/DISPLAY group 6: line-out type (4 = HDMI connected) */
#define DS_ID_SCR     0x1200600bu         /* model/DISPLAY group 0x20: camera screen (1 on, 0 off) */
#define DS_G_LOT      6u
#define DS_G_SCR      0x20u
#define DS_G_LY       0x0cu               /* h17: group 0x0c id 0x1200600b follows the HDMI info layer (camera runs) */
#define DS_ID_OSS     0x01070ee6u         /* h17: Bkup 4K Output Sel. (klauckter: 0 = memory card + HDMI) */
#define DS_NEED       0x71fu              /* 5 parts + probe name (0x100) + Bkup_Read stub (0x200) + model reader (0x400) */

struct ds_state {
    uint32_t fp, t0, logs, tms;
    uint32_t poll_ms, cond_ms, send_ms, st;
    uint8_t sends, sent, check, failed;
    uint8_t maxed, pad[3];
    uint32_t ly;            /* h17: last (info layer << 8 | 4K Output Sel.) logged */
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

static void ds_log(volatile struct ds_state *d, uint32_t now, const char *tag, uint32_t v)
{
    if (d->logs + 2u > DS_LOG_MAX) return;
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
    if (fp_match_n(hud_ds_api[3], DS_FP_B63, (int)sizeof(DS_FP_B63)))   b |= 1u << 3;
    if (fp_match_n(hud_ds_api[4], DS_FP_LOT, (int)sizeof(DS_FP_LOT)))   b |= 1u << 4;
    if (DP->fp & (1u << 10)) b |= 0x100u;                    /* "model/DISPLAY" (the probe's part 10) */
    if (AM->fp & 4u) b |= 0x200u;                            /* BackupManager::Bkup_Read's PLT stub */
    if ((s->ex_fp & MR_NEED) == MR_NEED) b |= 0x400u;        /* getModelInfo + ParamList */
    d->fp = b;
    d->t0 = cs_now_ms();
    d->st = 0xffffffffu;
    d->ly = 0xffffffffu;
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
    if (mr_open(&pl, (const char *)(uintptr_t)hud_dp_api[10], group)) {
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

/* Option left Both Screens, or Cinema HUD OFF: Sony's own Info Off request, only if ours is still in place. */
static void ds_undo(volatile struct ds_state *d, uint32_t now)
{
    if (!d->sent || (d->fp & DS_NEED) != DS_NEED) return;
    d->sent = 0u;
    d->check = 0u;
    uint32_t lot, scr, info, b63, ly, oss;
    uint32_t st = ds_read(&lot, &scr, &info, &b63);
    uint32_t l = ds_ly(&ly, &oss);
    ds_note(d, now, st, l);
    if (ds_cond(lot, scr, info, b63, oss) && ly == 1u) {
        ((ds_req_t)(uintptr_t)hud_ds_api[0])();
        ds_log(d, now, "hud_ds_undo", 1u);
    } else {
        ds_log(d, now, "hud_ds_undo", 0u);
    }
}

/* From hud_step (Sony's UI thread, inside postRender, outside the scene), every HUD step while ON. */
static void ds_step(volatile struct hud_state *s, uint32_t now)
{
    volatile struct ds_state *d = DS;
    if ((d->fp & DS_NEED) != DS_NEED) return;
    if (CFG(CFG_HDMI) != 2u) {                               /* not Both Screens: undo ours once, then stay idle */
        if (d->sent) ds_undo(d, now);
        d->cond_ms = 0u;
        d->failed = 0u;
        d->check = 0u;
        return;
    }
    if (d->poll_ms && now - d->poll_ms < DS_POLL_MS) return;
    d->poll_ms = now;
    uint32_t lot, scr, info, b63, ly, oss;
    uint32_t st = ds_read(&lot, &scr, &info, &b63);
    uint32_t l = ds_ly(&ly, &oss);
    ds_note(d, now, st, l);
    if (lot != 4u) {                                         /* HDMI unplugged: a new connection starts fresh */
        d->sent = d->check = d->failed = d->maxed = 0u;
        d->sends = 0u;
        d->cond_ms = 0u;
        return;
    }
    if (!ds_cond(lot, scr, info, b63, oss)) {                /* Info On, other settings, or screen off: Sony's way */
        d->sent = d->check = d->failed = 0u;
        d->cond_ms = 0u;
        return;
    }
    if (d->check && now - d->send_ms >= DS_CHECK_MS) {       /* judge the last request */
        d->check = 0u;
        if (ly == 1u) ds_log(d, now, "hud_ds_ok", ly);
        else { d->failed = 1u; ds_log(d, now, "hud_ds_fail", ly); }
    }
    if (ly != 0u || s->rec) { d->cond_ms = 0u; return; }     /* layer on (or not read), or recording: wait */
    if (d->failed || d->check) return;
    if (!d->cond_ms) { d->cond_ms = now; return; }
    if (now - d->cond_ms < DS_SETTLE_MS) return;
    if (d->sends >= DS_SEND_MAX) {
        if (!d->maxed) { d->maxed = 1u; ds_log(d, now, "hud_ds_max", d->sends); }
        return;
    }
    if (d->send_ms && now - d->send_ms < DS_GAP_MS) return;
    ((ds_req_t)(uintptr_t)hud_ds_api[1])();
    d->sends++;
    d->sent = 1u;
    d->check = 1u;
    d->send_ms = now;
    d->cond_ms = 0u;
    ds_log(d, now, "hud_ds_send", d->sends);
}
