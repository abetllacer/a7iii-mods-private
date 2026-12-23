/* Sony Info: Hide (test h3, 2026-12-23, EXPERIMENTAL, not camera-tested).
 *
 * With MODS -> Cinema HUD -> Sony Info = Hide and Exposure Info = On, Sony's own exposure / status items in the movie
 * live view are hidden, so only our Exposure Info readout shows. Sony's UI does the hiding itself, the way it hides an
 * item at run time: ux::wgtsys::Widget::setMode(3) (libObj 4.04 +0x5e255c; 3 = Sony's hidden: it stores the mode at
 * +0x21, calls Widget::reset(false) and gfxeng::Element::setVisible(this + 0x30, false)) on an item that is built and
 * on screen.
 *
 * Camera test h (12-23) changed the mode inside the FIRST setMode of each item, while Sony was still building the
 * layout (Sony asks mode 2 there; +0x138 then fills the item's pictures and text through +0x1a4): Sony's model said
 * hidden (136 items), yet every item stayed on screen with live values. So h2 leaves the build alone:
 *   1. hook 1, Widget::setMode: an item of the SI_N live-view classes (vtable compare, hud_si_vt) that Sony shows is
 *      only RECORDED (pointer, Sony's widget ID at +0x24, class, the mode Sony asked). The mode passes unchanged.
 *      Only an item we already hid gets 3 again if Sony sets its mode later.
 *   2. hud_step (Sony's UI thread, after a render), when Hide applies (Sony Info = Hide, Exposure Info = On, our
 *      strip's getters 4.04, Sony's movie rec view open (getMovieModeStatus), no playback (getCurrentViewPbBase)):
 *      Sony's own setMode(item, 3) for each recorded item, at most SI_STEP_MAX per step, then Sony's "full redraws
 *      pending" count (the red-frame clean-up) so the next render repaints the whole screen.
 *   3. When it no longer applies (Show, Exposure Info Off, photo mode, playback, the HUD OFF): Sony's own
 *      setMode(item, mode Sony asked) brings each item back, at once (hud_cfg / hud_life on the menu's UI thread, or
 *      hud_step).
 *   4. hook 2, ux::wgtsys::Widget::~Widget (libObj +0x5e25f8, every widget's destructor ends there): a destroyed
 *      item leaves the list before its memory is freed, so we never call Sony on a freed item. Before each call the
 *      item's vtable and widget ID are checked again (both change when C++ destroys it).
 * Photo-only and playback classes are not in the list (docs/EXPOSURE_READOUT_RESEARCH.md). The two Sony getters only
 * read Sony's view-status word; both are used only if their bytes hold the 4.04 values (si_ok bit 0).
 *
 * Camera test h2 (12-23): the hiding works (the EVF went clean, the audio meters went on the LCD), but the LCD
 * shooting screen draws most of its status with classes that were not in the list (WB, focus, PP, DRO, card, format).
 * h3 hides 48 classes: the 14, plus 34 status classes of master_camera.uxc (cinema_hud_trampoline.S hud_si_vt). Every
 * one has the same setMode / reset / getDefWidgetMode slots. Warnings, focus frames, bars, histogram and guides stay
 * Sony's. The table holds SI_TRK_MAX items; hud_si_cs / hud_si_cs2 log the classes seen (bits 0..31 / 32..47), and
 * hud_si_ch / hud_si_ch2 the classes hidden, each time they change.
 *
 * Each hud_step also checks the items we hid: Sony's mode back to not-3 (hud_si_r high half: hidden again next step)
 * or the element's visible bit back on while the mode is still 3 (low half: something showed it without setMode; the
 * first SI_RV_LOG of these are logged as hud_si_rv = class << 24 | mode << 16 | visible bit).
 *
 * No system call inside either hook. Log (hud_step, after the render): each hide with the mode and the element's
 * visible bit before / after (hud_si), Sony's widget ID and up to SI_ANC parent IDs (hud_si_w / hud_si_a, through
 * Sony's Widget::getParent, si_ok bit 1), totals hud_si_n (hidden << 16 | shown again), hud_si_t (items tracked
 * << 16 | table full) and hud_si_r. */

#define SI_N        48u
#define SI_EV_MAX   16u
#define SI_ANC      4u
#define SI_TRK_MAX  128u
#define SI_STEP_MAX 16u                          /* hides per hud_step */
#define SI_OFF      (16u + 256u + EX_SC_BYTES)   /* after the Exposure Info scan state (build_cinema_hud.py BSS) */
#define SI_BYTES    2048u
#define SI_FLUSH_N  2u                            /* events written per hud_step (each = 2..6 short log lines) */
#define SI_RV_LOG   8u                            /* visible-again items logged one by one */

/* hud_si_api (cinema_hud_trampoline.S, RLC1): [0] getMovieModeStatus, [1] getCurrentViewPbBase (viewUnified2),
 * [2] Widget::getParent, [3] its helper +0x5fb828 (libObj, fingerprint only). hud_si_vt: the SI_N class vtables.
 * hud_setmode_orig: Sony's own Widget::setMode without our hook (its first 12 bytes, then Sony's code). */
extern const uint32_t hud_si_api[] __attribute__((visibility("hidden")));
extern const uint32_t hud_si_vt[] __attribute__((visibility("hidden")));
extern void hud_setmode_orig(uint32_t w, uint32_t mode) __attribute__((visibility("hidden")));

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

#define SI_SHOWN    1u   /* tracked, shown by Sony */
#define SI_HIDDEN   2u   /* tracked, hidden by us */

struct si_trk {
    uint32_t w, wid;              /* widget address, Sony's widget ID (+0x24) when recorded */
    uint8_t  cls, asked, st, rv;  /* class index, the mode Sony asked, SI_SHOWN / SI_HIDDEN (0 = free), revis noted */
};
struct si_ev {
    uint8_t  cls, mode, vis, nanc; /* class, mode before, visible bit before << 4 | after, parents logged */
    uint32_t wid;
    uint32_t anc[SI_ANC];         /* parent widget IDs, nearest first */
};
struct si_state {
    uint32_t n, logged;           /* hide events stored / written to the log this ON */
    uint32_t hides, shows;        /* our setMode(3) / setMode(Sony's mode) calls this ON */
    uint32_t trk_n, full;         /* items tracked now; items not tracked (table full) */
    uint32_t remode, revis;       /* items we hid that Sony set to another mode / showed without setMode */
    uint32_t log_hides, log_shows, log_trk, log_full, log_re, log_ms;
    uint32_t rv_n, rv_logged;     /* visible-again items stored / logged */
    uint32_t rv[SI_RV_LOG];       /* class << 24 | mode << 16 | visible bit */
    uint32_t seen[2], hid[2];     /* classes tracked / hidden this ON (bit = class index) */
    uint32_t log_seen[2], log_hid[2];
    struct si_ev ev[SI_EV_MAX];
    struct si_trk trk[SI_TRK_MAX];
};
_Static_assert(sizeof(struct si_state) <= SI_BYTES, "Sony Info state must fit its BSS part");
_Static_assert(SI_N <= 64u && SI_N < 256u, "class index: one byte, two mask words");
#define SI ((volatile struct si_state *)(__smod_bss + SI_OFF))

/* bit 0: movie-view and playback getters hold the 4.04 bytes (tracking and hiding allowed); bit 1: getParent (log). */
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

static uint32_t si_vis(uint32_t w)            /* gfxeng::Element::isVisible(w + 0x30): bit 1 of its node flags */
{
    return (*(const volatile uint32_t *)(uintptr_t)(w + 0x38u) >> 1) & 1u;
}

static int si_alive(volatile struct si_trk *t)  /* still the object we recorded (C++ destruction rewrites the vptr) */
{
    return t->cls < SI_N && *(const volatile uint32_t *)(uintptr_t)t->w == hud_si_vt[t->cls] &&
           *(const volatile uint32_t *)(uintptr_t)(t->w + 0x24u) == t->wid;
}

static void si_drop(volatile struct si_state *si, volatile struct si_trk *t)
{
    t->st = 0u;
    t->w = 0u;
    if (si->trk_n) si->trk_n--;
}

/* Hook 1 body (cinema_hud_trampoline.S hud_setmode_entry): r0 = Widget*, r1 = WidgetMode. Returns the mode Sony's
 * setMode continues with. Runs on Sony's UI thread for every widget of every screen: the cheap checks come first. */
__attribute__((used)) uint32_t hud_setmode(uint32_t w, uint32_t mode)
{
    mode &= 0xffu;
    if (!w) return mode;
    volatile struct hud_state *s = S;
    if (s->magic != HUD_MAGIC || !s->on || !(s->si_ok & 1u)) return mode;
    volatile struct si_state *si = SI;
    uint32_t vp = *(const volatile uint32_t *)(uintptr_t)w;
    uint32_t ci = 0u;
    while (ci < SI_N && hud_si_vt[ci] != vp) ci++;
    if (ci >= SI_N) return mode;
    uint32_t wid = *(const volatile uint32_t *)(uintptr_t)(w + 0x24u);
    volatile struct si_trk *free_t = 0;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++) {
        volatile struct si_trk *t = &si->trk[i];
        if (!t->st) { if (!free_t) free_t = t; continue; }
        if (t->w != w) continue;
        if (t->wid != wid || t->cls != ci) { si_drop(si, t); if (!free_t) free_t = t; break; }   /* reused memory */
        t->asked = (uint8_t)mode;
        if (t->st == SI_HIDDEN && mode != 3u) return 3u;         /* Sony updates an item we hid: it stays hidden */
        return mode;
    }
    if (mode == 3u) return mode;                                 /* Sony hides it itself: nothing to track */
    if (!free_t) { si->full++; return mode; }
    free_t->w = w;
    free_t->wid = wid;
    free_t->cls = (uint8_t)ci;
    free_t->asked = (uint8_t)mode;
    free_t->st = SI_SHOWN;
    si->trk_n++;
    si->seen[ci >> 5] |= 1u << (ci & 31u);
    return mode;                                                 /* the build is left as Sony made it */
}

/* Hook 2 body (hud_wdtor_entry): r0 = the widget Sony is destroying (every widget's destructor ends in
 * Widget::~Widget). Its entry leaves the list before the memory is freed. */
__attribute__((used)) void hud_wdtor(uint32_t w)
{
    volatile struct si_state *si = SI;
    if (!si->trk_n) return;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++)
        if (si->trk[i].st && si->trk[i].w == w) { si_drop(si, &si->trk[i]); return; }
}

static int si_wanted(volatile struct hud_state *s)
{
    if (CFG(CFG_SONY) != 1u || CFG(CFG_EXPO) != 1u || (s->ex_fp & EX_NEED) != EX_NEED) return 0;
    if (!((uint32_t (*)(void))hud_si_api[0])()) return 0;        /* Sony's movie rec view not open */
    return ((uint32_t (*)(void))hud_si_api[1])() ? 0 : 1;        /* a playback view is open */
}


static void si_note(volatile struct hud_state *s, volatile struct si_state *si, volatile struct si_trk *t,
                    uint32_t mode_b, uint32_t vis)
{
    uint32_t n = si->n;
    if (n >= SI_EV_MAX) return;
    volatile struct si_ev *e = &si->ev[n];
    e->cls = t->cls;
    e->mode = (uint8_t)mode_b;
    e->vis = (uint8_t)vis;
    e->wid = t->wid;
    uint32_t k = 0u;
    if (s->si_ok & 2u) {
        uint32_t (*gp)(uint32_t) = (uint32_t (*)(uint32_t))hud_si_api[2];
        uint32_t p = gp(t->w);
        while (p && k < SI_ANC) {
            e->anc[k++] = *(const volatile uint32_t *)(uintptr_t)(p + 0x24u);
            p = gp(p);
        }
    }
    e->nanc = (uint8_t)k;
    si->n = n + 1u;
}

/* Hide the tracked items when Hide applies, show them again when it doesn't. Sony's UI thread only, outside its
 * setMode: hud_step (after a render), hud_cfg and hud_life (menu). force_show: the HUD is going OFF. */
static void si_apply(volatile struct hud_state *s, int force_show)
{
    volatile struct si_state *si = SI;
    if (!(s->si_ok & 1u) || !si->trk_n) return;
    int want = force_show ? 0 : si_wanted(s);
    uint32_t hid = 0u, changed = 0u;
    for (uint32_t i = 0; i < SI_TRK_MAX; i++) {
        volatile struct si_trk *t = &si->trk[i];
        if (!t->st) continue;
        if (!si_alive(t)) { si_drop(si, t); continue; }
        if (t->st == SI_HIDDEN) {                                /* still hidden? */
            uint32_t m = *(const volatile uint8_t *)(uintptr_t)(t->w + 0x21u);
            if (m != 3u) { t->st = SI_SHOWN; t->asked = (uint8_t)m; si->remode++; }
            else if (si_vis(t->w) && !t->rv) {
                t->rv = 1u;
                si->revis++;
                if (si->rv_n < SI_RV_LOG) si->rv[si->rv_n++] = ((uint32_t)t->cls << 24) | (m << 16) | 1u;
            }
        }
        if (want && t->st == SI_SHOWN && t->asked != 3u && hid < SI_STEP_MAX) {
            uint32_t mb = *(const volatile uint8_t *)(uintptr_t)(t->w + 0x21u);
            uint32_t vb = si_vis(t->w);
            hud_setmode_orig(t->w, 3u);
            t->st = SI_HIDDEN;
            t->rv = 0u;
            si->hides++;
            si->hid[t->cls >> 5] |= 1u << (t->cls & 31u);
            hid++;
            changed = 1u;
            si_note(s, si, t, mb, (vb << 4) | si_vis(t->w));
        } else if (!want && t->st == SI_HIDDEN) {
            hud_setmode_orig(t->w, t->asked);
            t->st = SI_SHOWN;
            si->shows++;
            changed = 1u;
        }
    }
    if (changed && s->pend) {                                    /* the next render repaints the whole screen */
        volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
        if (*pend == 0u) *pend = 1u;
    }
}

/* Log what happened (hud_step, after si_apply). */
static void si_flush(uint32_t now)
{
    volatile struct si_state *si = SI;
    uint32_t n = si->n, k = 0u;
    while (si->logged < n && k < SI_FLUSH_N) {
        volatile struct si_ev *e = &si->ev[si->logged];
        cs_log(HUD_LOG, "hud_si", ((uint32_t)e->cls << 24) | ((uint32_t)e->mode << 16) | ((uint32_t)e->vis << 8) | e->nanc);
        cs_log(HUD_LOG, "hud_si_w", e->wid);
        for (uint32_t a = 0; a < e->nanc && a < SI_ANC; a++) cs_log(HUD_LOG, "hud_si_a", e->anc[a]);
        si->logged++;
        k++;
    }
    while (si->rv_logged < si->rv_n && si->rv_logged < SI_RV_LOG) cs_log(HUD_LOG, "hud_si_rv", si->rv[si->rv_logged++]);
    if (si->log_ms && now - si->log_ms < 2000u) return;
    if (si->hides != si->log_hides || si->shows != si->log_shows) {
        si->log_hides = si->hides;
        si->log_shows = si->shows;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_n", (si->hides << 16) | (si->shows & 0xffffu));
    }
    if (si->trk_n != si->log_trk || si->full != si->log_full) {
        si->log_trk = si->trk_n;
        si->log_full = si->full;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_t", (si->trk_n << 16) | (si->full & 0xffffu));
    }
    for (uint32_t k2 = 0; k2 < 2u; k2++) {
        if (si->seen[k2] != si->log_seen[k2]) {
            si->log_seen[k2] = si->seen[k2];
            si->log_ms = now ? now : 1u;
            cs_log(HUD_LOG, k2 ? "hud_si_cs2" : "hud_si_cs", si->seen[k2]);
        }
        if (si->hid[k2] != si->log_hid[k2]) {
            si->log_hid[k2] = si->hid[k2];
            si->log_ms = now ? now : 1u;
            cs_log(HUD_LOG, k2 ? "hud_si_ch2" : "hud_si_ch", si->hid[k2]);
        }
    }
    if (si->remode + si->revis != si->log_re) {
        si->log_re = si->remode + si->revis;
        si->log_ms = now ? now : 1u;
        cs_log(HUD_LOG, "hud_si_r", (si->remode << 16) | (si->revis & 0xffffu));
    }
}
