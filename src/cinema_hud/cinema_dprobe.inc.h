/* h15 display probe: TEST BUILD ONLY (build_cinema_hud.py --dprobe, HUD_DPROBE=1). READ-ONLY.
 *
 * Question (owner, 2026-12-24): with HDMI Info. Display On, Sony turns the camera screen off ("nothing is displayed on
 * the camera's monitor"); can it stay on? Offline (docs/HDMI_4K_OVERLAY_RESEARCH.md): ObjDisplay decides whether the
 * camera screen / EVF and the HDMI line out exclude each other from a table in the camera's backup data, keyed by the
 * screen's own hardware id (libObj 4.04 +0xcbb7ac, called by GetResourceExclusion01 +0xcbb4..). The values are only in
 * the camera, so this probe logs them, and logs Sony's "model/DISPLAY" values whenever they change (HDMI plugged,
 * Info On / Off), so the owner's steps can be matched to what Sony switches.
 *
 * 1. Backup dump (once per ON, DP_START_MS after ON, DP_BK_PER_STEP ids per HUD step): exactly the ids ObjDisplay reads
 *    there, in its order: the two enable flags 0x2a0003 / 0x2a0040 (Sony skips the table when both are 0), the power
 *    save byte 0x2a0006 (for reference: it is the auto power-off rule, not the screen), the table size 0x2a0024 (n, at
 *    most 14; Read1Byte at +0xcbb804), the screen's ids BKID_PNL_CTRL_000 / _01C (0x5f0007 / 0x5f0023) and the EVF's
 *    (0x600000 / 0x60001c), the type bytes 0x2a0023 (ReadMultiByte at +0xcbb826; 0 = HDMI never excludes, 1 = at
 *    D2/D4 resolutions, 2 = at all), then for each of the n
 *    entries its pair count and its record (device byte + up to 17 id pairs). Each read is Sony's own pair of library
 *    calls, the ones AvbbcBackup::Read1Byte / ReadMultiByte make (libBizFw +0x31905 / +0x31977): Backup_get_datasize(id)
 *    first, then Backup_read(id, buf) only when 0 < size <= DP_BUF (a zeroed buffer on our stack), through libObj's own
 *    PLT stubs for them (ARM code). Every id is checked against Sony's own copy in libObj (its id arrays and literals);
 *    any mismatch = no reads at all (fail closed).
 *    Log: hud_dp_id <id>, hud_dp_sz <size << 16 | bytes read (ffff = not read)>, then hud_dp_d words (bytes in order).
 * 2. "model/DISPLAY" (Sony's settings query, the call its own widgets make): groups 0..DP_GROUPS-1 round robin,
 *    DP_GROUPS_PER_STEP per HUD step, ids 0x12006000..0x1200605f (every model/DISPLAY id Sony's view code uses lies
 *    there), element types 1, 5 (values) and 6 (data block: its next word is logged, the block is never read).
 *    Log, only for what is new or changed: hud_dp_t <ms since ON>, hud_dp_g <group << 16 | answers << 8 | ids found>,
 *    hud_dp_m <group << 24 | id - 0x12006000 << 16 | type << 8 | 0 new (or back after gone), 1 changed, 2 gone>,
 *    hud_dp_v <value> (not after "gone").
 * 3. A hud_dp_t time stamp at least every DP_HB_MS (h15b), so the HUD's other log lines can be placed in time.
 * h15b fix: h15 took 0x2a0023 for the size and 0x2a0024 for the types (the camera: 0x2a0023 = 14 bytes, 0x2a0024 = 1
 * byte = 14); Sony reads the size from 0x2a0024 (literal +0xcbba10) and the types from 0x2a0023 (+0xcbba14).
 * At most DP_LOG_MAX lines per ON. Nothing is written to Sony's memory, settings or backup data, ever: the backup
 * values are the camera's saved settings (the Backup.bin rule). */
extern const uint32_t hud_dp_api[] __attribute__((visibility("hidden")));

#define DP_OFF            (FFC_UI_OFF + FFC_UI_BYTES)
#define DP_BYTES          832u
#define DP_START_MS       3000u
#define DP_HB_MS          2000u            /* h15b: a time stamp at least this often */
#define DP_BK_PER_STEP    4u
#define DP_BUF            40
#define DP_GROUPS         80u
#define DP_GROUPS_PER_STEP 2u
#define DP_ID0            0x12006000u
#define DP_IDS            0x60u
#define DP_VALS           96
#define DP_LOG_MAX        900u
#define DP_N_MAX          14u
#define DP_HEAD           9u               /* flags x2, power save, size, the 4 screen / EVF ids, the type bytes */

struct dp_val { uint8_t g, k, ty, seen; uint32_t v; };
struct dp_state {
    uint32_t fp;                           /* parts that hold the 4.04 bytes (DP_NEED) */
    uint32_t t0;                           /* ON time */
    uint32_t logs;                         /* lines this ON */
    uint8_t phase, idx, n, grp;            /* 0 wait, 1 backup dump, 2 model; next id; table size; next group */
    uint8_t nval, stamped, full, vfull;
    uint32_t hb;                           /* h15b: last time stamp (ms, camera clock) */
    uint32_t cycles;                       /* full model rounds */
    uint32_t gmask[3];                     /* groups that answered last time */
    struct dp_val val[DP_VALS];
};
_Static_assert(sizeof(struct dp_state) <= DP_BYTES, "display probe state must fit its BSS part");
#define DP ((volatile struct dp_state *)(__smod_bss + DP_OFF))

/* ObjDisplay's ids (libObj 4.04): pair counts (Read1Byte) and records (ReadMultiByte), table entries 0..13. */
static const uint32_t DP_CNT[DP_N_MAX] = { 0x2a0026u, 0x2a0028u, 0x2a002au, 0x2a002cu, 0x2a002eu, 0x2a0030u, 0x2a0032u,
                                           0x2a0034u, 0x2a003cu, 0x2a0043u, 0x2a004fu, 0x2a0051u, 0x2a0054u, 0x2a0056u };
static const uint32_t DP_REC[DP_N_MAX] = { 0x2a0025u, 0x2a0027u, 0x2a0029u, 0x2a002bu, 0x2a002du, 0x2a002fu, 0x2a0031u,
                                           0x2a0033u, 0x2a003bu, 0x2a0042u, 0x2a004eu, 0x2a0050u, 0x2a0053u, 0x2a0055u };
/* Head, in read order; index 3 is the table size (0x2a0024), index 8 the type bytes (0x2a0023). */
static const uint32_t DP_HEAD_IDS[DP_HEAD] = { 0x2a0003u, 0x2a0040u, 0x2a0006u, 0x2a0024u,
                                               0x5f0007u, 0x5f0023u, 0x600000u, 0x60001cu, 0x2a0023u };
/* The 4.04 bytes behind hud_dp_api: PLT stubs (add ip,pc,#..; add ip,ip,#..; ldr pc,[ip,#..]!) and Sony's literals. */
static const uint8_t DP_FP_SIZE[12] = { 0x11, 0xc6, 0x8f, 0xe2, 0x69, 0xca, 0x8c, 0xe2, 0xd4, 0xf0, 0xbc, 0xe5 };
static const uint8_t DP_FP_READ[12] = { 0x11, 0xc6, 0x8f, 0xe2, 0x67, 0xca, 0x8c, 0xe2, 0xc8, 0xf2, 0xbc, 0xe5 };
static const uint8_t DP_FP_FLAGS[8] = { 0x03, 0x00, 0x2a, 0x00, 0x40, 0x00, 0x2a, 0x00 };
static const uint8_t DP_FP_TYPES[8] = { 0x24, 0x00, 0x2a, 0x00, 0x23, 0x00, 0x2a, 0x00 };
static const uint8_t DP_FP_PNL[8]   = { 0x07, 0x00, 0x5f, 0x00, 0x23, 0x00, 0x5f, 0x00 };
static const uint8_t DP_FP_EVF0[4]  = { 0x4f, 0xf4, 0xc0, 0x00 };
static const uint8_t DP_FP_EVF1[4]  = { 0x1c, 0x00, 0x60, 0x00 };
static const uint8_t DP_FP_PSAVE[4] = { 0x06, 0x00, 0x2a, 0x00 };
static const char DP_S_DISPLAY[14]  = { 'm', 'o', 'd', 'e', 'l', '/', 'D', 'I', 'S', 'P', 'L', 'A', 'Y', 0 };
#define DP_NEED 0x7ffu                     /* bits 0..10 = hud_dp_api [0]..[10] */

typedef int32_t (*dp_size_t)(int32_t id);
typedef int32_t (*dp_read_t)(int32_t id, void *buf);

static uint32_t dp_words(uint32_t addr, const uint32_t *want, int n)
{
    const volatile uint32_t *p = (const volatile uint32_t *)(uintptr_t)addr;
    for (int i = 0; i < n; i++)
        if (p[i] != want[i]) return 0u;
    return 1u;
}

static uint32_t dp_check_fp(void)
{
    uint32_t b = 0u;
    if (fp_match_n(hud_dp_api[0], DP_FP_SIZE, (int)sizeof(DP_FP_SIZE)))   b |= 1u << 0;
    if (fp_match_n(hud_dp_api[1], DP_FP_READ, (int)sizeof(DP_FP_READ)))   b |= 1u << 1;
    if (dp_words(hud_dp_api[2], DP_CNT, (int)DP_N_MAX))                    b |= 1u << 2;
    if (dp_words(hud_dp_api[3], DP_REC, (int)DP_N_MAX))                    b |= 1u << 3;
    if (fp_match_n(hud_dp_api[4], DP_FP_FLAGS, (int)sizeof(DP_FP_FLAGS))) b |= 1u << 4;
    if (fp_match_n(hud_dp_api[5], DP_FP_TYPES, (int)sizeof(DP_FP_TYPES))) b |= 1u << 5;
    if (fp_match_n(hud_dp_api[6], DP_FP_PNL, (int)sizeof(DP_FP_PNL)))     b |= 1u << 6;
    if (fp_match_n(hud_dp_api[7], DP_FP_EVF0, (int)sizeof(DP_FP_EVF0)))   b |= 1u << 7;
    if (fp_match_n(hud_dp_api[8], DP_FP_EVF1, (int)sizeof(DP_FP_EVF1)))   b |= 1u << 8;
    if (fp_match_n(hud_dp_api[9], DP_FP_PSAVE, (int)sizeof(DP_FP_PSAVE))) b |= 1u << 9;
    if (ex_str_match(hud_dp_api[10], DP_S_DISPLAY, (int)sizeof(DP_S_DISPLAY))) b |= 1u << 10;
    return b;
}

static void dp_log(volatile struct dp_state *d, const char *tag, uint32_t v)
{
    if (d->logs >= DP_LOG_MAX) {
        if (!d->full) { d->full = 1u; cs_log(HUD_LOG, "hud_dp_full", d->logs); }
        return;
    }
    d->logs++;
    cs_log(HUD_LOG, tag, v);
}

/* One time stamp per HUD step, before the first line it logs. */
static void dp_stamp(volatile struct dp_state *d, uint32_t now)
{
    if (d->stamped) return;
    d->stamped = 1u;
    d->hb = now;
    dp_log(d, "hud_dp_t", now - d->t0);
}

static void dp_on(volatile struct hud_state *s)
{
    volatile uint8_t *p = (volatile uint8_t *)DP;
    for (uint32_t i = 0; i < sizeof(struct dp_state); i++) p[i] = 0u;
    volatile struct dp_state *d = DP;
    d->fp = dp_check_fp();
    d->t0 = cs_now_ms();
    cs_log(HUD_LOG, "hud_dp_fp", d->fp | ((s->ex_fp & MR_NEED) == MR_NEED ? 0x8000u : 0u));   /* 87ff = all parts */
}

/* One backup id: Sony's size query, then the read only if it fits. Returns the first byte read, 0xffff if none. */
static uint32_t dp_bk(volatile struct dp_state *d, uint32_t id)
{
    uint8_t buf[DP_BUF];
    for (volatile int i = 0; i < DP_BUF; i++) buf[i] = 0u;
    int32_t sz = ((dp_size_t)(uintptr_t)hud_dp_api[0])((int32_t)id);
    int32_t r = -1;
    if (sz > 0 && sz <= DP_BUF) r = ((dp_read_t)(uintptr_t)hud_dp_api[1])((int32_t)id, buf);
    dp_log(d, "hud_dp_id", id);
    dp_log(d, "hud_dp_sz", ((uint32_t)sz << 16) | (r > 0 ? ((uint32_t)r & 0xffffu) : 0xffffu));
    if (r <= 0) return 0xffffu;
    int n = r < sz ? r : sz;
    for (int i = 0; i < n; i += 4) {
        uint32_t w = 0u;
        for (int j = 0; j < 4; j++) w = (w << 8) | (i + j < n ? buf[i + j] : 0u);
        dp_log(d, "hud_dp_d", w);
    }
    return buf[0];
}

/* Phase 1: the next DP_BK_PER_STEP ids of the dump (head, then entry k's count and record for k < n). */
static void dp_dump(volatile struct dp_state *d)
{
    for (uint32_t c = 0; c < DP_BK_PER_STEP; c++) {
        uint32_t i = d->idx, total = DP_HEAD + 2u * d->n;
        if (i >= total) { d->phase = 2u; dp_log(d, "hud_dp_bk_end", total); return; }
        d->idx = (uint8_t)(i + 1u);
        if (i < DP_HEAD) {
            uint32_t b = dp_bk(d, DP_HEAD_IDS[i]);
            if (i == 3u) d->n = (uint8_t)(b == 0xffffu ? 0u : b > DP_N_MAX ? DP_N_MAX : b);
        } else {
            uint32_t k = (i - DP_HEAD) >> 1;
            dp_bk(d, ((i - DP_HEAD) & 1u) ? DP_REC[k] : DP_CNT[k]);
        }
    }
}

/* A value seen in a model round: logged when new or changed. */
static void dp_note(volatile struct dp_state *d, uint32_t now, uint32_t g, uint32_t k, uint32_t ty, uint32_t v)
{
    volatile struct dp_val *e = (volatile struct dp_val *)0;
    for (uint32_t i = 0; i < d->nval; i++)
        if (d->val[i].g == g && d->val[i].k == k) { e = &d->val[i]; break; }
    uint32_t kind = 0u;
    if (e) {
        e->seen = 1u;
        if (e->ty == ty && e->v == v) return;
        kind = e->ty ? 1u : 0u;
        e->ty = (uint8_t)ty;
        e->v = v;
    } else if (d->nval < DP_VALS) {
        e = &d->val[d->nval++];
        e->g = (uint8_t)g; e->k = (uint8_t)k; e->ty = (uint8_t)ty; e->seen = 1u; e->v = v;
    } else if (!d->vfull) {
        d->vfull = 1u;
        dp_log(d, "hud_dp_vfull", (g << 16) | k);          /* more values than the table: these are not followed */
    }
    dp_stamp(d, now);
    dp_log(d, "hud_dp_m", (g << 24) | (k << 16) | (ty << 8) | kind);
    dp_log(d, "hud_dp_v", v);
}

/* Phase 2: one "model/DISPLAY" group. */
static void dp_group(volatile struct hud_state *s, volatile struct dp_state *d, uint32_t now, uint32_t g)
{
    (void)s;
    for (uint32_t i = 0; i < d->nval; i++)
        if (d->val[i].g == g) d->val[i].seen = 0u;
    struct mr_list pl;
    uint32_t ok = mr_open(&pl, (const char *)(uintptr_t)hud_dp_api[10], g) ? 1u : 0u, found = 0u;
    if (ok) {
        static const uint8_t ty_try[3] = { 1u, 5u, 6u };
        for (uint32_t k = 0; k < DP_IDS; k++) {
            for (int t = 0; t < 3; t++) {
                const uint32_t *e = ((mr_find_t)hud_obj_api[11])(&pl, DP_ID0 + k, ty_try[t]);
                if (!e) continue;
                found++;
                dp_note(d, now, g, k, ty_try[t], ty_try[t] == 6u ? e[5] : e[4]);   /* type 6: never dereferenced */
                break;
            }
        }
    }
    mr_close(&pl);
    uint32_t bit = 1u << (g & 31u), was = (d->gmask[g >> 5] & bit) ? 1u : 0u;
    if (ok) d->gmask[g >> 5] |= bit; else d->gmask[g >> 5] &= ~bit;
    if (ok != was) {
        dp_stamp(d, now);
        dp_log(d, "hud_dp_g", (g << 16) | (ok << 8) | (found & 0xffu));
    }
    for (uint32_t i = 0; i < d->nval; i++) {
        volatile struct dp_val *e = &d->val[i];
        if (e->g != g || e->seen || !e->ty) continue;
        e->ty = 0u;
        dp_stamp(d, now);
        dp_log(d, "hud_dp_m", (g << 24) | ((uint32_t)e->k << 16) | 0xff00u | 2u);
    }
}

/* From hud_step (Sony's UI thread, inside postRender, outside the scene), every HUD step while ON. */
static void dp_step(volatile struct hud_state *s, uint32_t now)
{
    volatile struct dp_state *d = DP;
    if ((d->fp & DP_NEED) != DP_NEED) return;
    d->stamped = 0u;
    if (d->phase == 0u) {
        if (now - d->t0 < DP_START_MS) return;
        d->phase = 1u;
        dp_stamp(d, now);
    }
    if (now - d->hb >= DP_HB_MS) dp_stamp(d, now);
    if (d->phase == 1u) { dp_dump(d); return; }
    if ((s->ex_fp & MR_NEED) != MR_NEED) return;
    for (uint32_t c = 0; c < DP_GROUPS_PER_STEP; c++) {
        uint32_t g = d->grp;
        dp_group(s, d, now, g);
        if (++g >= DP_GROUPS) { g = 0u; d->cycles++; }
        d->grp = (uint8_t)g;
    }
}
