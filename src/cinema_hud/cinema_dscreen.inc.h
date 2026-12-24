/* h16 Keep Screen: TEST BUILD ONLY (build_cinema_hud.py --dscreen = the h15b display probe + this). EXPERIMENTAL.
 *
 * Owner (2026-12-24): with HDMI Info. Display On, the camera screen goes black; it should stay on. Camera runs of the
 * h15 probe + offline (docs/HDMI_4K_OVERLAY_RESEARCH.md, experimental/hud_dispprobe_b/README.md):
 *   - Sony's display resource table has no entry for this camera screen (IDs 0x10 / 0x02): no hardware rule;
 *   - viewUnified4 4.04 +0xfd3ac: with HDMI connected (model/DISPLAY group 6 id 0x12006007 == 4) Sony reads
 *     Bkup 0x01070a47 (HDMI Info. Display) and calls CmnViewDisplayDeviceControl::enterConcurrentHdmiMode(false) for 0
 *     or exitConcurrentHdmiMode() for 1;
 *   - viewUnified2 4.04: those send, through CmnViewModelIfWrapper::requestModelExecute (an event pushed to Sony's
 *     EventManager queue: no work done inside our call), ("model/DISPLAY", 0x13, {0x12006010: 0}) = camera screen +
 *     HDMI (helper +0x2d1a0c) or {0x12006010: 1} = HDMI only (helper +0x2d196c), plus ("@M00B", 0x78, {0x36f: 3 / 7}).
 *
 * This test, only with MODS > Cinema HUD > HDMI 4K Info+Face: Keep Screen (a third value of the 7th item, this build
 * only; it leaves the HDMI 4K patches off), only while HDMI is connected (line-out type 4), Bkup 0x01070a47 == 1
 * (Info On) and Bkup 0x01070b63 == 1 (the condition Sony's own enter / exit test before they send this request), only
 * when Sony reports the camera screen off (model/DISPLAY group 0x20 id 0x1200600b == 0, camera runs: 1 = on) for
 * DS_SETTLE_MS: one call of Sony's own helper +0x2d1a0c (the request Sony itself sends for Info Off). Nothing else:
 * "@M00B" keeps Sony's Info On value (7), Sony's other step +0x2d26bc is not run.
 * Offline checks (2026-12-24): the wrapper pushes an Event (EventManager::push) and returns; its Bkup_Write branch is
 * only for "model/STILL_REC" groups 0x28 / 0x29; libObj's display model (ModelDisplay, +0x538970..+0x540a90) has no
 * call to any backup write stub.
 *   - Judged DS_CHECK_MS later: screen on = hud_ds_ok; still off = hud_ds_fail, and no more requests until HDMI or the
 *     Info setting changes, or the option is set again (no blind retries).
 *   - Sony turning it off again later (e.g. after its menu) counts as a new event: at most DS_SEND_MAX requests per
 *     ON, at least DS_GAP_MS apart.
 *   - Undo: option set away from Keep Screen, or Cinema HUD OFF, while HDMI + Info On and the screen is on: one call of
 *     Sony's own helper +0x2d196c (the request Sony itself sends for Info On = Sony's normal state).
 *   - Info Off / HDMI unplugged: Sony sends its own request; nothing of ours is left to undo.
 * Fail closed: both helpers (80 bytes each) and the three literals must hold the 4.04 bytes, the probe's
 * "model/DISPLAY" part, the audio meter's Bkup_Read stub and the model reader must match (hud_ds_fp 0000071f).
 * No /dev/mem, no code patch, no backup write: Sony's own request, through Sony's own code, in RAM only.
 * Log (at most DS_LOG_MAX lines per ON): hud_ds_t <ms since ON> before each event, hud_ds_st <line-out type << 24 |
 * screen << 16 | Info << 8 | Bkup 0x01070b63> on change (ff = not read), hud_ds_send <sends>, hud_ds_ok / hud_ds_fail
 * <screen>, hud_ds_max, hud_ds_undo <1 sent, 0 not needed>. */
extern const uint32_t hud_ds_api[] __attribute__((visibility("hidden")));

#define DS_OFF        (DP_OFF + DP_BYTES)
#define DS_BYTES      64u
#define DS_POLL_MS    500u
#define DS_SETTLE_MS  2000u               /* Sony's screen-off must hold this long before we ask (no race with Sony) */
#define DS_CHECK_MS   3000u               /* a request is judged this long after it */
#define DS_GAP_MS     3000u
#define DS_SEND_MAX   10u
#define DS_LOG_MAX    200u
#define DS_ID_INFO    0x01070a47u         /* Bkup: HDMI Info. Display (Sony's == 1 test, viewUnified2 +0x2d193c) */
#define DS_ID_B63     0x01070b63u         /* Bkup: Sony's enter / exit send their screen request only when == 1 */
#define DS_ID_LOT     0x12006007u         /* model/DISPLAY group 6: line-out type (4 = HDMI connected) */
#define DS_ID_SCR     0x1200600bu         /* model/DISPLAY group 0x20: camera screen (1 on, 0 off) */
#define DS_G_LOT      6u
#define DS_G_SCR      0x20u
#define DS_NEED       0x71fu              /* 5 parts + probe name (0x100) + Bkup_Read stub (0x200) + model reader (0x400) */

struct ds_state {
    uint32_t fp, t0, logs, tms;
    uint32_t poll_ms, cond_ms, send_ms, st;
    uint8_t sends, sent, check, failed;
    uint8_t maxed, pad[3];
};
_Static_assert(sizeof(struct ds_state) <= DS_BYTES, "Keep Screen state must fit its BSS part");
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

/* Option left Keep Screen, or Cinema HUD OFF: Sony's own Info On request, only if HDMI + Info On and the screen is on. */
static void ds_undo(volatile struct ds_state *d, uint32_t now)
{
    if (!d->sent || (d->fp & DS_NEED) != DS_NEED) return;
    d->sent = 0u;
    d->check = 0u;
    uint32_t lot, scr, info, b63;
    uint32_t st = ds_read(&lot, &scr, &info, &b63);
    if (st != d->st) { d->st = st; ds_log(d, now, "hud_ds_st", st); }
    if (lot == 4u && info == 1u && b63 == 1u && scr == 1u) {
        ((ds_req_t)(uintptr_t)hud_ds_api[1])();
        ds_log(d, now, "hud_ds_undo", 1u);
    } else {
        ds_log(d, now, "hud_ds_undo", 0u);
    }
}

/* From hud_step (Sony's UI thread, inside postRender, outside the scene), every HUD step while ON. */
static void ds_step(volatile struct hud_state *s, uint32_t now)
{
    (void)s;
    volatile struct ds_state *d = DS;
    if ((d->fp & DS_NEED) != DS_NEED) return;
    if (CFG(CFG_HDMI) != 2u) {                               /* not Keep Screen: undo ours once, then stay idle */
        if (d->sent) ds_undo(d, now);
        d->cond_ms = 0u;
        d->failed = 0u;
        d->check = 0u;
        return;
    }
    if (d->poll_ms && now - d->poll_ms < DS_POLL_MS) return;
    d->poll_ms = now;
    uint32_t lot, scr, info, b63;
    uint32_t st = ds_read(&lot, &scr, &info, &b63);
    if (st != d->st) { d->st = st; ds_log(d, now, "hud_ds_st", st); }
    if (lot != 4u || info != 1u || b63 != 1u) {              /* no HDMI, Info Off, or not Sony's request path */
        d->sent = d->check = d->failed = 0u;
        d->cond_ms = 0u;
        return;
    }
    if (d->check && now - d->send_ms >= DS_CHECK_MS) {       /* judge the last request */
        d->check = 0u;
        if (scr == 1u) ds_log(d, now, "hud_ds_ok", scr);
        else { d->failed = 1u; ds_log(d, now, "hud_ds_fail", scr); }
    }
    if (scr != 0u) { d->cond_ms = 0u; return; }              /* on, or not read: nothing to do */
    if (d->failed || d->check) return;
    if (!d->cond_ms) { d->cond_ms = now; return; }
    if (now - d->cond_ms < DS_SETTLE_MS) return;
    if (d->sends >= DS_SEND_MAX) {
        if (!d->maxed) { d->maxed = 1u; ds_log(d, now, "hud_ds_max", d->sends); }
        return;
    }
    if (d->send_ms && now - d->send_ms < DS_GAP_MS) return;
    ((ds_req_t)(uintptr_t)hud_ds_api[0])();
    d->sends++;
    d->sent = 1u;
    d->check = 1u;
    d->send_ms = now;
    d->cond_ms = 0u;
    ds_log(d, now, "hud_ds_send", d->sends);
}
