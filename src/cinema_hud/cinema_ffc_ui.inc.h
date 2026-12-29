/* h13c: Focus Frame Yellow on Sony's Linux UI GLES AF widgets (viewUnified2.so + libObj.so).
 *
 * cinema_ffc.inc.h recolours av-cam's MapGen run tables (hardware OSD boxes). On live-view standby / Continuous AF /
 * Wide / Zone / Flexible Spot, the idle grey AF box is instead a Linux C++ ux::wgtsys::Widget drawn by GLES
 * (PAS_AfWindow_C / Flex / Square / SemiWide, PAS_ZoneArea_C, PAS_FocusWindow, ACT_IconPinpointAF; never
 * ACT_IconAfArea which is the status-bar badge). Calling Widget::setFilterColor(stella::CColor const&)
 * (libObj 4.04 +0x5e2524 -> RenderAttr::setFilterColor +0x5f6bf4) sets Element.filterColor (widget +0x6c,
 * propagated into worldFilterColor at +0x70 and multiplied by each child icon's rect.color in Sprite::onDraw).
 * Saving each widget's prior 4-byte filterColor before tinting keeps black outlines black, preserves Sony's green
 * in-focus / orange active transitions (Channel mul ((p+1)*(f+1)-1)>>8), preserves alpha, works with Sony Info:
 * Show and in stills mode, and restores Sony's exact prior bytes on Focus Frame: Stock or Cinema HUD: OFF. */

#ifndef CINEMA_FFC_UI_INC_H
#define CINEMA_FFC_UI_INC_H

#define FFC_UI_OFF          (AM_OFF + AM_BYTES)
#define FFC_UI_BYTES        5248u

#define FFC_UI_N            9u
#define FFC_UI_MAX          256u
#define FFC_UI_WALK_MS      150u

/* stella::CColor { R=0xff, G=0xee, B=0x01, A=0xff } stored little-endian as 0xff01eeff. B=0x01 acts as an
 * overdrive sentinel for hud_quad_entry/hud_quaduv_entry so Sony's ~45% grey idle AF bitmaps boost cleanly. */
#define FFC_UI_FILTER_R     0xffu
#define FFC_UI_FILTER_G     0xeeu
#define FFC_UI_FILTER_B     0x01u
#define FFC_UI_FILTER_A     0xffu
#define FFC_UI_YELLOW       0xff01eeffu
#define FFC_UI_BOOST_R_BITS 0x40300000u   /* 2.75f IEEE-754 */
#define FFC_UI_BOOST_G_BITS 0x40233333u   /* 2.55f IEEE-754 */
#define FFC_UI_BOOST_B_BITS 0x00000000u   /* 0.0f  IEEE-754 */

#define FFC_UI_STOCK        1u
#define FFC_UI_TINTED       2u
#define FFC_UI_FOREIGN      3u

extern const uint32_t hud_si_api[] __attribute__((visibility("hidden")));
extern const uint32_t hud_ffc_vt[] __attribute__((visibility("hidden")));

struct ffc_ui_trk {
    uint32_t w;
    uint32_t wid;
    uint32_t orig_col;
    uint32_t applied_col;
    uint8_t  cls;
    uint8_t  st;
    uint8_t  pad[2];
};

struct ffc_ui_state {
    struct ffc_ui_trk trk[FFC_UI_MAX];   /* 256 * 20 = 5120 bytes */
    uint32_t trk_n;
    uint32_t any_w;
    uint32_t any_wid;
    uint32_t any_vt;
    uint32_t tinted;
    uint32_t restored;
    uint32_t walk_ms;
    uint8_t  fp_ok;                      /* bit 0: Widget::setFilterColor, bit 1: RenderAttr::setFilterColor */
    uint8_t  fresh;
    uint8_t  full;
    uint8_t  logged_on;
};

_Static_assert(sizeof(struct ffc_ui_state) <= FFC_UI_BYTES, "ffc_ui_state must fit its BSS part");
#define FFC_UI ((volatile struct ffc_ui_state *)(__smod_bss + FFC_UI_OFF))

/* libObj 4.04 +0x5e2524 (Thumb ux::wgtsys::Widget::setFilterColor(stella::CColor const&), 14B + 2B next fn). */
static const uint8_t FFC_UI_SET_FP[16] = {
    0x80, 0xb5, 0x30, 0x30, 0x00, 0xaf, 0xbd, 0xe8, 0x80, 0x40, 0x14, 0xf0, 0x61, 0xbb, 0x80, 0xb5,
};

/* libObj 4.04 +0x5f6bf4 (Thumb ux::gfxeng::RenderAttr::setFilterColor, 16B). */
static const uint8_t FFC_UI_RA_FP[16] = {
    0xb0, 0xb5, 0x0a, 0x46, 0x00, 0xaf, 0x00, 0xf1, 0x3c, 0x01, 0x04, 0x46, 0xec, 0xf7, 0x48, 0xfc,
};

static void ffc_ui_on(volatile struct hud_state *s)
{
    (void)s;
    volatile uint8_t *p = (volatile uint8_t *)FFC_UI;
    for (uint32_t i = 0; i < sizeof(struct ffc_ui_state); i++) p[i] = 0u;
    uint32_t ok = 0u;
    if (fp_match_n(hud_si_api[12], FFC_UI_SET_FP, 16)) ok |= 1u;
    if (fp_match_n(hud_si_api[13], FFC_UI_RA_FP, 16)) ok |= 2u;
    FFC_UI->fp_ok = (uint8_t)ok;
    if (CFG(CFG_FOCUS) == 1u || ok != 3u) cs_log(HUD_LOG, "hud_fu_fp", ok);
}

static uint32_t ffc_ui_class(uint32_t vp)
{
    if (!vp) return FFC_UI_N;
    for (uint32_t i = 0; i < FFC_UI_N; i++)
        if (hud_ffc_vt[i] == vp) return i;
    return FFC_UI_N;
}

static int ffc_ui_alive(volatile const struct ffc_ui_trk *t)
{
    return t->cls < FFC_UI_N && *(const volatile uint32_t *)(uintptr_t)t->w == hud_ffc_vt[t->cls] &&
           *(const volatile uint32_t *)(uintptr_t)(t->w + 0x24u) == t->wid;
}

static void ffc_ui_drop(volatile struct ffc_ui_state *fu, volatile struct ffc_ui_trk *t)
{
    t->st = 0u;
    t->w = 0u;
    t->orig_col = 0u;
    t->applied_col = 0u;
    if (fu->trk_n) fu->trk_n--;
}

static int ffc_ui_wanted(volatile const struct hud_state *s)
{
    if (s->magic != HUD_MAGIC || !s->on || s->busy || CFG(CFG_FOCUS) != 1u) return 0;
    if (FFC_UI->fp_ok != 3u || !(s->si_ok & 1u)) return 0;
    return ((uint32_t (*)(void))hud_si_api[1])() ? 0 : 1;   /* never in playback */
}

static uint32_t ffc_ui_mul_yellow(uint32_t cur)
{
    uint32_t r = (((((cur >>  0) & 0xffu) + 1u) * (FFC_UI_FILTER_R + 1u)) - 1u) >> 8;
    uint32_t g = (((((cur >>  8) & 0xffu) + 1u) * (FFC_UI_FILTER_G + 1u)) - 1u) >> 8;
    uint32_t b = (((((cur >> 16) & 0xffu) + 1u) * (FFC_UI_FILTER_B + 1u)) - 1u) >> 8;
    uint32_t a = (((((cur >> 24) & 0xffu) + 1u) * (FFC_UI_FILTER_A + 1u)) - 1u) >> 8;
    return (a << 24) | (b << 16) | (g << 8) | r;
}

static void ffc_ui_call_set(uint32_t w, uint32_t col)
{
    uint32_t c = col;
    void (*fn)(uint32_t, const uint32_t *) = (void (*)(uint32_t, const uint32_t *))hud_si_api[12];
    fn(w, &c);
}

static void ffc_ui_track(uint32_t w, uint32_t ci, uint32_t wid)
{
    volatile struct ffc_ui_state *fu = FFC_UI;
    volatile struct ffc_ui_trk *free_t = 0;
    for (uint32_t i = 0; i < FFC_UI_MAX; i++) {
        volatile struct ffc_ui_trk *t = &fu->trk[i];
        if (!t->st) { if (!free_t) free_t = t; continue; }
        if (t->w != w) continue;
        if (t->wid != wid || t->cls != ci) { ffc_ui_drop(fu, t); if (!free_t) free_t = t; break; }
        return;
    }
    if (!free_t) {
        if (!fu->full) { fu->full = 1u; cs_log(HUD_LOG, "hud_fu_full", FFC_UI_MAX); }
        return;
    }
    free_t->w = w;
    free_t->wid = wid;
    free_t->orig_col = 0u;
    free_t->applied_col = 0u;
    free_t->cls = (uint8_t)ci;
    free_t->st = FFC_UI_STOCK;
    fu->trk_n++;
    fu->fresh = 1u;
}

static void ffc_ui_setmode(volatile const struct hud_state *s, uint32_t w, uint32_t vp, uint32_t wid)
{
    volatile struct ffc_ui_state *fu = FFC_UI;
    if (vp && !fu->any_w) {
        fu->any_w = w;
        fu->any_wid = wid;
        fu->any_vt = vp;
    }
    if (CFG(CFG_FOCUS) != 1u || fu->fp_ok != 3u) return;
    (void)s;
    uint32_t ci = ffc_ui_class(vp);
    if (ci < FFC_UI_N) ffc_ui_track(w, ci, wid);
}

static void ffc_ui_wdtor(uint32_t w)
{
    volatile struct ffc_ui_state *fu = FFC_UI;
    if (fu->any_w == w) fu->any_w = 0u;
    if (!fu->trk_n) return;
    for (uint32_t i = 0; i < FFC_UI_MAX; i++) {
        if (fu->trk[i].st && fu->trk[i].w == w) {
            ffc_ui_drop(fu, &fu->trk[i]);
            fu->fresh = 1u;
            return;
        }
    }
}

static void ffc_ui_visit(uint32_t w, uint32_t vp)
{
    uint32_t ci = ffc_ui_class(vp);
    if (ci < FFC_UI_N) ffc_ui_track(w, ci, *(const volatile uint32_t *)(uintptr_t)(w + 0x24u));
}

static uint32_t ffc_ui_alive_any(volatile struct ffc_ui_state *fu)
{
    uint32_t w = fu->any_w;
    if (!w) return 0u;
    if (*(const volatile uint32_t *)(uintptr_t)w == fu->any_vt &&
        *(const volatile uint32_t *)(uintptr_t)(w + 0x24u) == fu->any_wid) return w;
    fu->any_w = 0u;
    return 0u;
}

static uint32_t ffc_ui_apply(volatile struct hud_state *s, int force_show)
{
    volatile struct ffc_ui_state *fu = FFC_UI;
    int want = force_show ? 0 : ffc_ui_wanted(s);
    if (fu->fp_ok != 3u || !fu->trk_n) {
        if (!want && fu->logged_on) fu->logged_on = 0u;
        return 0u;
    }
    uint32_t changed = 0u, now_tinted = 0u;
    for (uint32_t i = 0; i < FFC_UI_MAX; i++) {
        volatile struct ffc_ui_trk *t = &fu->trk[i];
        if (!t->st) continue;
        if (!ffc_ui_alive(t)) { ffc_ui_drop(fu, t); continue; }
        uint32_t cur = *(const volatile uint32_t *)(uintptr_t)(t->w + 0x6cu);
        if (want) {
            if (t->st == FFC_UI_FOREIGN) continue;
            if (t->st == FFC_UI_STOCK) {
                if (cur == FFC_UI_YELLOW) { t->st = FFC_UI_FOREIGN; continue; }
                uint32_t tint = ffc_ui_mul_yellow(cur);
                t->orig_col = cur;
                t->applied_col = tint;
                t->st = FFC_UI_TINTED;
                if (tint != cur) { ffc_ui_call_set(t->w, tint); changed++; }
                fu->tinted++;
            } else if (t->st == FFC_UI_TINTED && cur != t->applied_col && cur != FFC_UI_YELLOW) {
                uint32_t tint = ffc_ui_mul_yellow(cur);
                t->orig_col = cur;
                t->applied_col = tint;
                if (tint != cur) { ffc_ui_call_set(t->w, tint); changed++; }
            }
            if (t->st == FFC_UI_TINTED) now_tinted++;
        } else if (t->st == FFC_UI_TINTED) {
            if (cur == t->applied_col) { ffc_ui_call_set(t->w, t->orig_col); changed++; fu->restored++; }
            t->st = FFC_UI_STOCK;
            t->applied_col = 0u;
        }
    }
    if (changed && s->pend) {
        volatile uint8_t *pend = (volatile uint8_t *)(uintptr_t)s->pend;
        if (*pend == 0u) *pend = 1u;
    }
    if (want && now_tinted && !fu->logged_on) {
        fu->logged_on = 1u;
        cs_log(HUD_LOG, "hud_fu_on", now_tinted);
    } else if (!want && changed && fu->logged_on) {
        fu->logged_on = 0u;
        cs_log(HUD_LOG, "hud_fu_off", fu->restored);
    }
    return changed;
}

/* Called from hud_quad_entry / hud_quaduv_entry in libObj GraphicsContext2D batchers. */
__attribute__((visibility("hidden"))) uint32_t ffc_ui_is_sentinel(uint32_t rgba_ptr)
{
    if (!rgba_ptr) return 0u;
    const volatile uint8_t *c = (const volatile uint8_t *)(uintptr_t)rgba_ptr;
    if (c[0] != FFC_UI_FILTER_R || c[1] != FFC_UI_FILTER_G || c[2] != FFC_UI_FILTER_B) return 0u;
    volatile const struct hud_state *s = (volatile const struct hud_state *)(__smod_bss + STATE_OFF);
    return (s->magic == HUD_MAGIC && s->on && CFG(CFG_FOCUS) == 1u) ? 1u : 0u;
}

__attribute__((visibility("hidden"))) void ffc_ui_boost_quad(uint32_t batcher)
{
    if (!batcher) return;
    uint32_t vptr = *(const volatile uint32_t *)(uintptr_t)(batcher + 0x50u);
    if (vptr < 0x1000u || (vptr & 3u)) return;
    volatile uint32_t *v = (volatile uint32_t *)(uintptr_t)(vptr - 0x100u);
    for (uint32_t i = 0u; i < 4u; i++) {
        v[i * 16u + 3u] = FFC_UI_BOOST_R_BITS;
        v[i * 16u + 4u] = FFC_UI_BOOST_G_BITS;
        v[i * 16u + 5u] = FFC_UI_BOOST_B_BITS;
    }
}

#endif
