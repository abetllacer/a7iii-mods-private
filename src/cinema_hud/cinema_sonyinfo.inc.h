/* Sony Info: Hide (test h, 2026-12-23, EXPERIMENTAL, not camera-tested).
 *
 * With MODS -> Cinema HUD -> Sony Info = Hide and Exposure Info = On, Sony's own exposure / status items in the movie
 * live view are hidden, so only our Exposure Info readout shows. Sony's UI does the hiding itself: every widget's
 * display mode goes through ux::wgtsys::Widget::setMode (libObj 4.04 +0x5e255c), and mode 3 is Sony's own "hidden"
 * (it stores the mode at +0x21, calls the widget's vfunc +0x48 and gfxeng::Element::setVisible(this + 0x30, mode != 3)).
 * One loader hook on that function (build_cinema_hud.py HOOKS; the loader checks its 12 stock bytes) passes every call
 * through unchanged, except that a non-3 mode becomes 3 when ALL of these hold:
 *   - Sony Info = Hide, Exposure Info = On, the HUD is ON and our strip's getters hold the 4.04 bytes (EX_NEED);
 *   - the widget is one of 14 movie-rec item classes (vtable compare, hud_si_vt). Their classes, from Sony's own class
 *     registrations and layout files (docs/EXPOSURE_READOUT_RESEARCH.md): shutter, iris, EV, ISO, the two dial guides,
 *     STBY/REC, the two record-time labels, the movie exposure-mode icon, the rec battery icon and level, the movie
 *     media icon and the audio meter. Playback / photo-only classes (ACT_IconBattery, ACT_IconMemCard, ...) are not in
 *     the list;
 *   - Sony's movie rec view is open: CmnForUseMultipleViewStatus::getMovieModeStatus() (vu2 +0x2f37f4, bit 11 of
 *     Sony's view-status word), which ViewMovieRecPatch sets at the very start of opening (+0x5fc9dc) and clears when
 *     it closes (+0x603b00): photo mode never hides, even in the middle of a dial turn;
 *   - no playback view is open: CmnForUseMultipleViewStatus::getCurrentViewPbBase() (vu2 +0x2f35a8) is 0.
 * Both Sony getters only read that status word; each is called only after the class matched, and only if its bytes
 * (code + literal pool) hold the 4.04 values at ON (si_ok bit 0, else nothing is ever hidden).
 *
 * Nothing is written to Sony's memory by us: the mode goes back into Sony's own function. Sony shows an item again the
 * next time its own code sets that item's mode (DISP, a layout change): the hook then passes the mode through again
 * whenever Hide / Exposure Info / the HUD is off.
 *
 * Learning log (no system call inside setMode): the hook stores up to SI_EV_MAX events for distinct widgets in the BSS
 * (class, mode, decision, Sony's widget ID at +0x24 and the IDs of up to SI_ANC ancestors through Sony's own
 * Widget::getParent, libObj +0x5e2808, si_ok bit 1); si_flush() writes them to the log from hud_step on the same UI
 * thread, a few per step. The viewfinder (EVF) uses the same movie rec view, so EVF items may hide too: these IDs are
 * what a later build needs to tell the EVF screens apart. */

#define SI_N        14u
#define SI_EV_MAX   40u
#define SI_ANC      6u
#define SI_OFF      (16u + 256u + EX_SC_BYTES)   /* after the Exposure Info scan state (build_cinema_hud.py BSS) */
#define SI_BYTES    1472u
#define SI_FLUSH_N  2u                            /* events written per hud_step (each = 2..8 short log lines) */

/* hud_si_api (cinema_hud_trampoline.S, RLC1): [0] getMovieModeStatus, [1] getCurrentViewPbBase (viewUnified2),
 * [2] Widget::getParent, [3] its helper +0x5fb828 (libObj, fingerprint only). hud_si_vt: the 14 class vtables. */
extern const uint32_t hud_si_api[] __attribute__((visibility("hidden")));
extern const uint32_t hud_si_vt[] __attribute__((visibility("hidden")));

/* CmnForUseMultipleViewStatus::getMovieModeStatus(): ldr r3/r2 literals; add r3,pc; push; ldr r3,[r3,r2] (GOT);
 * ldr r0,[r3]; ubfx r0,r0,#11,#1; pop; literals 0x005f0038 / 0x5454. */
static const uint8_t SI_MOVST_FP[28] = {
    0x04, 0x4b, 0x05, 0x4a, 0x7b, 0x44, 0x80, 0xb5, 0x00, 0xaf, 0x9b, 0x58, 0x18, 0x68, 0xc0, 0xf3,
    0xc0, 0x20, 0x80, 0xbd, 0x38, 0x00, 0x5f, 0x00, 0x54, 0x54, 0x00, 0x00 };
/* CmnForUseMultipleViewStatus::getCurrentViewPbBase(): the same word read, bits 0x80 / 0x40 / 0x20 / 0x10 /
 * 0x20000000 -> that value, else 0; literals 0x005f0284 / 0x5454. */
static const uint8_t SI_PBBASE_FP[68] = {
    0x0e, 0x4b, 0x0f, 0x4a, 0x7b, 0x44, 0x80, 0xb5, 0x00, 0xaf, 0x9b, 0x58, 0x18, 0x68, 0x10, 0xf0,
    0x80, 0x0f, 0x0b, 0xd1, 0x10, 0xf0, 0x40, 0x0f, 0x0a, 0xd1, 0x10, 0xf0, 0x20, 0x0f, 0x09, 0xd1,
    0x10, 0xf0, 0x10, 0x0f, 0x08, 0xd1, 0x00, 0xf0, 0x00, 0x50, 0x80, 0xbd, 0x80, 0x20, 0x80, 0xbd,
    0x40, 0x20, 0x80, 0xbd, 0x20, 0x20, 0x80, 0xbd, 0x10, 0x20, 0x80, 0xbd, 0x84, 0x02, 0x5f, 0x00,
    0x54, 0x54, 0x00, 0x00 };
/* ux::wgtsys::Widget::getParent(): push {r7,lr}; add r7,sp,#0; bl +0x5fb848; pop {r7,pc}. */
static const uint8_t SI_GP_FP[8] = { 0x80, 0xb5, 0x00, 0xaf, 0x19, 0xf0, 0x1c, 0xf8 };
/* +0x5fb828..+0x5fb866: the tree-node checks (+0x826f4e) and the helper getParent calls (node -> parent widget). */
static const uint8_t SI_GPH_FP[62] = {
    0x98, 0xb5, 0x04, 0x1d, 0x00, 0xaf, 0x20, 0x46, 0x2b, 0xf2, 0x8d, 0xfb, 0x38, 0xb1, 0x20, 0x46,
    0x2b, 0xf2, 0x89, 0xfb, 0x2b, 0xf2, 0x87, 0xfb, 0x00, 0x38, 0x18, 0xbf, 0x01, 0x20, 0x98, 0xbd,
    0xb0, 0xb5, 0x00, 0xaf, 0x04, 0x46, 0xff, 0xf7, 0xeb, 0xff, 0x38, 0xb1, 0x20, 0x1d, 0xf7, 0xf7,
    0x9b, 0xf8, 0x18, 0xb1, 0xbd, 0xe8, 0xb0, 0x40, 0xf7, 0xf7, 0x88, 0xb8, 0xb0, 0xbd };

/* Decisions (logged): */
#define SI_HID      1u   /* hidden (mode -> 3) */
#define SI_NOMOV    2u   /* kept: Sony's movie rec view is not open */
#define SI_PB       3u   /* kept: a playback view is open */
#define SI_NOEX     5u   /* kept: our strip cannot draw (getters not 4.04) */

struct si_ev {
    uint8_t  cls, mode, how, nanc;
    uint32_t w;                   /* widget address (distinct-widget check only) */
    uint32_t wid;                 /* Sony's widget ID (+0x24) */
    uint32_t anc[SI_ANC];         /* ancestor IDs, nearest first */
};
struct si_state {
    uint32_t n, logged;           /* events stored / written to the log this ON */
    uint32_t hides, keeps;        /* decisions this ON */
    uint32_t log_hides, log_keeps;
    uint32_t log_ms;
    uint32_t pad;
    struct si_ev ev[SI_EV_MAX];
};
_Static_assert(sizeof(struct si_state) <= SI_BYTES, "Sony Info state must fit its BSS part");
#define SI ((volatile struct si_state *)(__smod_bss + SI_OFF))

/* bit 0: movie-view and playback getters hold the 4.04 bytes (hiding allowed); bit 1: getParent (ancestor log). */
static uint32_t si_check_fp(void)
{
    uint32_t ok = 0u;
    if (fp_match_n(hud_si_api[0], SI_MOVST_FP, 28) && fp_match_n(hud_si_api[1], SI_PBBASE_FP, 68)) ok |= 1u;
    if (fp_match_n(hud_si_api[2], SI_GP_FP, 8) && fp_match_n(hud_si_api[3], SI_GPH_FP, 62)) ok |= 2u;
    return ok;
}

static void si_on(void)
{
    volatile uint8_t *p = (volatile uint8_t *)SI;
    for (uint32_t i = 0; i < sizeof(struct si_state); i++) p[i] = 0u;
}

static void si_note(volatile struct hud_state *s, uint32_t ci, uint32_t w, uint32_t mode, uint32_t how)
{
    volatile struct si_state *si = SI;
    if (how == SI_HID) si->hides++; else si->keeps++;
    uint32_t n = si->n;
    if (n >= SI_EV_MAX) return;
    for (uint32_t i = 0; i < n; i++)
        if (si->ev[i].w == w && si->ev[i].how == how) return;      /* this widget was logged with this decision */
    volatile struct si_ev *e = &si->ev[n];
    e->cls = (uint8_t)ci;
    e->mode = (uint8_t)mode;
    e->how = (uint8_t)how;
    e->w = w;
    e->wid = *(const volatile uint32_t *)(uintptr_t)(w + 0x24u);
    uint32_t k = 0u;
    if (s->si_ok & 2u) {
        uint32_t (*gp)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[2];
        uint32_t p = gp(w);
        while (p && k < SI_ANC) {
            e->anc[k++] = *(const volatile uint32_t *)(uintptr_t)(p + 0x24u);
            p = gp(p);
        }
    }
    e->nanc = (uint8_t)k;
    si->n = n + 1u;
}

/* Hook body (cinema_hud_trampoline.S hud_setmode_entry): r0 = Widget*, r1 = WidgetMode. Returns the mode Sony's
 * setMode continues with. Runs on Sony's UI thread for every widget of every screen: the option bytes are checked
 * first, and Sony's two status getters run only for the 14 classes. */
__attribute__((used)) uint32_t hud_setmode(uint32_t w, uint32_t mode)
{
    mode &= 0xffu;
    if (mode == 3u || CFG(CFG_SONY) != 1u || CFG(CFG_EXPO) != 1u || !w) return mode;
    volatile struct hud_state *s = S;
    if (s->magic != HUD_MAGIC || !s->on || !(s->si_ok & 1u)) return mode;
    uint32_t vp = *(const volatile uint32_t *)(uintptr_t)w;
    uint32_t ci = 0u;
    while (ci < SI_N && hud_si_vt[ci] != vp) ci++;
    if (ci >= SI_N) return mode;
    uint32_t how;
    if ((s->ex_fp & EX_NEED) != EX_NEED) how = SI_NOEX;
    else if (!((uint32_t (*)(void))hud_si_api[0])()) how = SI_NOMOV;
    else if (((uint32_t (*)(void))hud_si_api[1])()) how = SI_PB;
    else how = SI_HID;
    si_note(s, ci, w, mode, how);
    return how == SI_HID ? 3u : mode;
}

/* Log what the hook saw (hud_step, UI thread, outside setMode). */
static void si_flush(uint32_t now)
{
    volatile struct si_state *si = SI;
    uint32_t n = si->n, k = 0u;
    while (si->logged < n && k < SI_FLUSH_N) {
        volatile struct si_ev *e = &si->ev[si->logged];
        cs_log(HUD_LOG, "hud_si", ((uint32_t)e->cls << 24) | ((uint32_t)e->mode << 16) | ((uint32_t)e->how << 8) | e->nanc);
        cs_log(HUD_LOG, "hud_si_w", e->wid);
        for (uint32_t a = 0; a < e->nanc && a < SI_ANC; a++) cs_log(HUD_LOG, "hud_si_a", e->anc[a]);
        si->logged++;
        k++;
    }
    if ((si->hides != si->log_hides || si->keeps != si->log_keeps) && (!si->log_ms || now - si->log_ms >= 2000u)) {
        si->log_hides = si->hides;
        si->log_keeps = si->keeps;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_n", (si->hides << 16) | (si->keeps & 0xffffu));
    }
}
